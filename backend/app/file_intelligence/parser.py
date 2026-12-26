from io import BytesIO
from pathlib import Path
import re

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".markdown",
    ".csv",
    ".json",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".log",
    ".yaml",
    ".yml",
    ".ini",
    ".env",
}


IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def is_image_filename(filename: str) -> bool:
    return Path(filename).suffix.lower() in IMAGE_MIME_TYPES


def get_image_mime_type(filename: str) -> str:
    return IMAGE_MIME_TYPES.get(Path(filename).suffix.lower(), "application/octet-stream")


def sanitize_filename(filename: str) -> str:
    base = Path(filename.replace("\x00", "")).name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip(" .")
    return cleaned[:200] or "uploaded.txt"


def extract_text_from_bytes(filename: str, raw: bytes) -> tuple[str, str]:
    """Extract readable text and media type from uploaded PDF, DOCX, XLSX, or text files."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext == ".xlsx":
        try:
            wb = load_workbook(BytesIO(raw), read_only=True, data_only=True)
            sheets: list[str] = []
            for sheet_name in wb.sheetnames[:10]:
                ws = wb[sheet_name]
                rows = []
                for row in ws.iter_rows(values_only=True):
                    cells = [str(c).strip() if c is not None else "" for c in row]
                    if any(cells):
                        rows.append(" | ".join(cells))
                    if len(rows) >= 500:
                        break
                if rows:
                    sheets.append(f"[Sheet: {sheet_name}]\n" + "\n".join(rows))
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted XLSX workbook: {exc}") from exc
        extracted = "\n\n".join(sheets).strip()
        if not extracted:
            raise ValueError("XLSX workbook contains no readable cells.")
        return (
            extracted[:100_000],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    if ext == ".pdf":
        try:
            reader = PdfReader(BytesIO(raw))
            pages = []
            for idx, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if text:
                    pages.append(f"[Page {idx}]\n{text}")
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted PDF file: {exc}") from exc
        extracted = "\n\n".join(pages).strip()
        if not extracted:
            raise ValueError("PDF contains no extractable text.")
        return extracted[:100_000], "application/pdf"

    if ext == ".docx":
        try:
            doc = DocxDocument(BytesIO(raw))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted DOCX file: {exc}") from exc
        extracted = "\n\n".join(paragraphs).strip()
        if not extracted:
            raise ValueError("DOCX document contains no readable paragraphs.")
        return (
            extracted[:100_000],
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    if ext in TEXT_EXTENSIONS or ext == "":
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1", errors="replace")
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Uploaded file is empty.")
        return cleaned[:100_000], "text/plain"

    raise ValueError(
        f"Unsupported file type '{ext}'. Supported: .pdf, .docx, {', '.join(sorted(TEXT_EXTENSIONS))}"
    )
