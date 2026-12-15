import pytest

from app.core.errors import ValidationFailed
from app.ingestion.validators import PDF_MIME, PPTX_MIME, FileValidator
from tests.factories.files import make_pdf, make_pptx

MB = 1024 * 1024


def test_accepts_real_pdf_and_pptx():
    v = FileValidator()
    assert v.validate("a.pdf", make_pdf([("T", "x")]), MB) == PDF_MIME
    assert v.validate("a.PPTX", make_pptx([("T", "x", None)]), MB) == PPTX_MIME


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("a.pdf", b"", "empty"),
        ("a.docx", b"%PDF-1.7 ...", "Only PDF and PPTX"),
        ("a.pdf", b"MZ\x90\x00 not a pdf", "does not match"),
        ("a.pptx", b"%PDF-1.7 ...", "does not match"),
    ],
)
def test_rejects_bad_files(name, content, message):
    with pytest.raises(ValidationFailed, match=message):
        FileValidator().validate(name, content, MB)


def test_rejects_too_large():
    with pytest.raises(ValidationFailed, match="larger than"):
        FileValidator().validate("a.pdf", b"%PDF-" + b"0" * 100, max_bytes=50)


@pytest.mark.parametrize(
    ("raw", "safe"),
    [
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("C:\\Users\\me\\Lecture 3.pdf", "Lecture 3.pdf"),
        ("محاضرة ١.pdf", "محاضرة ١.pdf"),
        ("a<b>|c.pdf", "a_b__c.pdf"),
        ("...", "file"),
    ],
)
def test_safe_filename(raw, safe):
    assert FileValidator.safe_filename(raw) == safe
