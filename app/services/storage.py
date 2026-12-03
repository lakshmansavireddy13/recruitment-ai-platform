import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class RecruiterSettingsData:
    shortlist_threshold: int = 75
    consider_threshold: int = 50
    weight_technical: int = 35
    weight_communication: int = 25
    weight_experience: int = 20
    weight_problem_solving: int = 10
    weight_customer_focus: int = 10


def _state_dir(upload_folder: str) -> str:
    path = os.path.join(upload_folder, ".talentrank_state")
    os.makedirs(path, exist_ok=True)
    return path


def load_recruiter_settings(upload_folder: str, recruiter_id: int) -> RecruiterSettingsData:
    path = os.path.join(_state_dir(upload_folder), f"settings_{recruiter_id}.json")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return RecruiterSettingsData(**{
                k: int(data.get(k, getattr(RecruiterSettingsData(), k)))
                for k in RecruiterSettingsData.__dataclass_fields__
            })
        except (OSError, ValueError, TypeError):
            pass
    return RecruiterSettingsData()


def save_recruiter_settings(upload_folder: str, recruiter_id: int, settings: RecruiterSettingsData):
    path = os.path.join(_state_dir(upload_folder), f"settings_{recruiter_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(asdict(settings), f, indent=2)


def load_chat_history(upload_folder: str, user_id: int) -> list[dict]:
    path = os.path.join(_state_dir(upload_folder), f"chat_{user_id}.json")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return []


def append_chat_message(upload_folder: str, user_id: int, role: str, content: str, sources: list | None = None, job_title: str = "All Positions"):
    history = load_chat_history(upload_folder, user_id)
    history.append({
        "role": role,
        "content": content,
        "sources": sources or [],
        "job_title": job_title,
        "created_at": datetime.now().strftime("%H:%M"),
    })
    history = history[-40:]
    path = os.path.join(_state_dir(upload_folder), f"chat_{user_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)


def clear_chat_history(upload_folder: str, user_id: int):
    path = os.path.join(_state_dir(upload_folder), f"chat_{user_id}.json")
    if os.path.exists(path):
        os.remove(path)
