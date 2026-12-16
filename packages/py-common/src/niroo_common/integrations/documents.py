import io
import re

from docx import Document
from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_CHARS = 20_000
RTL = re.compile(r"[\u0600-\u06ff]")
DIGITS = re.compile(r"[0-9\u06f0-\u06f9\u0660-\u0669]{2,}")
ASCII = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _year(run: str) -> bool:
    value = run.translate(ASCII)
    return len(value) == 4 and (value.startswith(("13", "14", "19", "20")))


def fix_rtl_digits(text: str) -> str:
    runs = [
        m.group(0) for line in text.splitlines() if RTL.search(line) for m in DIGITS.finditer(line)
    ]
    forward = sum(_year(r) for r in runs)
    backward = sum(_year(r[::-1]) for r in runs)
    if backward <= forward:
        return text
    return "\n".join(
        DIGITS.sub(lambda m: m.group(0)[::-1], line) if RTL.search(line) else line
        for line in text.splitlines()
    )


def extract_text(content: bytes, content_type: str) -> str:
    try:
        text = _extract(content, content_type)
    except PyPdfError, ValueError, KeyError, OSError:
        return ""
    if content_type == "application/pdf":
        text = fix_rtl_digits(text)
    return re.sub(r"[ \t]+", " ", text).strip()[:MAX_CHARS]


def _extract(content: bytes, content_type: str) -> str:
    match content_type:
        case "application/pdf":
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join((page.extract_text() or "") for page in reader.pages[:20])
        case "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            document = Document(io.BytesIO(content))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        case _:
            text = ""
    return text
