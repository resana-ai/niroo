import io
import time
import zlib

import pytest
from pypdf import PdfWriter

from niroo_common.integrations.documents import extract_text

LINE = "Sara Karimi - accountant - sara@example.com - seven years of payroll work"
PDF = "application/pdf"


def pdf(texts: list[str], filler: bytes = b"") -> bytes:
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids = []
    for text in texts:
        number = len(objects) + 1
        body = zlib.compress(b"BT /F1 12 Tf 40 700 Td (" + text.encode() + b") Tj ET " + filler)
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R "
            b"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"
            % (number + 1)
        )
        objects.append(
            b"<< /Length %d /Filter /FlateDecode >>\nstream\n%s\nendstream" % (len(body), body)
        )
        kids.append(b"%d 0 R" % number)
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))
    out = bytearray(b"%PDF-1.7\n")
    offsets = []
    for number, item in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, item)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        start,
    )
    return bytes(out)


def locked(algorithm: str) -> bytes:
    writer = PdfWriter(clone_from=io.BytesIO(pdf([LINE])))
    writer.encrypt("secret", algorithm=algorithm)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def damaged() -> list[bytes]:
    whole = pdf([LINE, LINE])
    cut = [whole[: len(whole) * part // 8] for part in range(8)]
    torn = [whole[:at] + b"\x00\xff/(<<" + whole[at + 6 :] for at in range(9, len(whole) - 6, 61)]
    return [*cut, *torn]


def test_a_text_resume_is_read() -> None:
    assert extract_text(pdf([LINE, "page two"]), PDF) == f"{LINE}\npage two"


@pytest.mark.parametrize("algorithm", ["RC4-128", "AES-128", "AES-256"])
def test_a_locked_resume_gives_no_text(algorithm: str) -> None:
    assert extract_text(locked(algorithm), PDF) == ""


def test_a_damaged_resume_never_raises() -> None:
    started = time.perf_counter()
    for data in damaged():
        assert isinstance(extract_text(data, PDF), str)
    assert time.perf_counter() - started < 30


def test_a_very_long_resume_is_cut_after_twenty_pages() -> None:
    started = time.perf_counter()
    assert extract_text(pdf([LINE] * 3000), PDF).count("Sara Karimi") == 20
    assert time.perf_counter() - started < 20


def test_a_page_that_unpacks_to_a_huge_size_gives_no_text() -> None:
    data = pdf([LINE], filler=b" " * 120_000_000)
    assert len(data) < 1_000_000
    assert extract_text(data, PDF) == ""


def test_a_scanned_resume_has_no_text() -> None:
    assert extract_text(pdf(["", ""]), PDF) == ""
