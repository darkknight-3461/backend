"""Parse uploaded files (.pdf, .pptx, .ppt, .docx) to plain text for context."""
import io
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".pptx", ".ppt", ".docx"}


def parse_file(filename: str, content: bytes) -> str:
    """
    Extract text from file. Supported: .pdf, .pptx, .ppt, .docx.
    Returns plain text to be used as context in the user message.
    """
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}. Allowed: {ALLOWED_EXTENSIONS}")
    if ext == ".pdf":
        return _parse_pdf(content)
    if ext in (".pptx", ".ppt"):
        return _parse_pptx(content)
    if ext == ".docx":
        return _parse_docx(content)
    return ""


def _parse_pdf(content: bytes) -> str:
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        try:
            import pypdf
            PdfReader = pypdf.PdfReader
        except ImportError:
            logger.warning("PyPDF2 or pypdf not installed; PDF parsing skipped")
            return ""
    out: list[str] = []
    reader = PdfReader(io.BytesIO(content))
    for page in reader.pages:
        try:
            t = page.extract_text()
            if t:
                out.append(t)
        except Exception:
            pass
    return "\n\n".join(out)


def _parse_pptx(content: bytes) -> str:
    try:
        from pptx import Presentation
    except ImportError:
        logger.warning("python-pptx not installed; PPTX parsing skipped")
        return ""
    out: list[str] = []
    prs = Presentation(io.BytesIO(content))
    for slide in prs.slides:
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text:
                out.append(shape.text)
    return "\n\n".join(out)


def _parse_docx(content: bytes) -> str:
    try:
        from docx import Document
    except ImportError:
        logger.warning("python-docx not installed; DOCX parsing skipped")
        return ""
    doc = Document(io.BytesIO(content))
    return "\n\n".join(p.text for p in doc.paragraphs if p.text)


def is_allowed_extension(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS
