import os
import uuid

from flask import current_app
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Application, Resume
from app.utils.file_validation import looks_like_pdf


class ResumeError(Exception):
    """A problem the user should be told about (bad file, resume in use, ...)."""


def save_resume(candidate, file_storage):
    original = secure_filename(file_storage.filename or "") or "resume.pdf"
    if not original.lower().endswith(".pdf"):
        raise ResumeError("Only PDF files are allowed.")
    if not looks_like_pdf(file_storage):
        raise ResumeError("This file is not a valid PDF.")

    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.pdf"       # random name; never the user's
    path = os.path.join(folder, stored_name)
    file_storage.save(path)

    try:
        resume = Resume(
            candidate_id=candidate.id,
            original_filename=original[:255],
            stored_filename=stored_name,
            file_size_bytes=os.path.getsize(path),
        )
        db.session.add(resume)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if os.path.exists(path):
            os.remove(path)                       # don't leave orphan files
        raise
    return resume


def delete_resume(resume):
    if Application.query.filter_by(resume_id=resume.id).first():
        raise ResumeError("This resume was used in an application, so it can't be deleted.")

    path = os.path.join(current_app.config["UPLOAD_FOLDER"], resume.stored_filename)
    db.session.delete(resume)
    db.session.commit()
    if os.path.exists(path):
        os.remove(path)