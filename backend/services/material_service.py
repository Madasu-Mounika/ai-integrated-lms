"""Learning material storage validation and text extraction helpers."""

from pathlib import Path
import uuid
from pypdf import PdfReader
from werkzeug.utils import secure_filename

ALLOWED_MATERIAL_EXTENSIONS = {".pdf", ".txt", ".md"}
MAX_EXTRACTED_CHARS = 12000


def is_allowed_material_file(filename: str) -> bool:
    """Return True if the file extension is supported for upload."""
    if not filename or "." not in filename:
        return False
    return Path(filename).suffix.lower() in ALLOWED_MATERIAL_EXTENSIONS


def save_material_file(file_storage, upload_folder: str) -> tuple[str, str]:
    """Safely persist an uploaded material and return (original_filename, stored_filename)."""
    original_name = secure_filename(file_storage.filename or "")
    if not original_name or not is_allowed_material_file(original_name):
        raise ValueError("Only PDF, TXT, and MD files are allowed.")

    ext = Path(original_name).suffix.lower()
    stored_name = f"{uuid.uuid4().hex}{ext}"
    target_path = Path(upload_folder) / stored_name
    file_storage.save(str(target_path))
    return original_name, stored_name


def extract_text_from_material(stored_filename: str, upload_folder: str) -> str:
    """Extract readable text from a stored PDF, TXT, or MD learning material."""
    file_path = Path(upload_folder) / stored_filename
    if not file_path.exists():
        raise FileNotFoundError("Uploaded material file was not found on disk.")

    ext = file_path.suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(str(file_path))
        chunks = []
        total_len = 0
        for page in reader.pages:
            text = (page.extract_text() or "").strip()
            if text:
                chunks.append(text)
                total_len += len(text)
                if total_len >= MAX_EXTRACTED_CHARS:
                    break
        extracted = "\n".join(chunks).strip()
    else:
        extracted = file_path.read_text(encoding="utf-8", errors="ignore").strip()

    if not extracted:
        raise ValueError("No readable text could be extracted from the selected material.")

    return extracted[:MAX_EXTRACTED_CHARS]
