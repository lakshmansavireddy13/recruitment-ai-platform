def looks_like_pdf(file_storage):
    """Real PDFs start with the bytes '%PDF-'. We check the content, not just the name."""
    header = file_storage.stream.read(5)
    file_storage.stream.seek(0)          # rewind so the file can still be saved
    return header == b"%PDF-"