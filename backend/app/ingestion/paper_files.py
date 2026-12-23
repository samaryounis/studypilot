"""The pages of an old exam paper, made ready for the AI to read (P11).

A paper comes as a PDF, or as photos of its pages (one file per page, in
order). Each file is checked by its bytes, not its name. Big phone photos are
made smaller (JPEG, at most MAX_SIDE pixels on the long side): the AI reads a
page just as well, and the request stays well under the AI's size limit.
A scanned PDF too big to send as it is gets the same treatment, page by page.

Pure functions on bytes; PyMuPDF is synchronous, so callers run them in a
thread.
"""

from dataclasses import dataclass

import pymupdf

from app.core.errors import ValidationFailed

PDF, JPEG, PNG, WEBP, HEIC = (
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
)
EXTENSIONS = {PDF: "pdf", JPEG: "jpg", PNG: "png", WEBP: "webp", HEIC: "heic"}

MAX_FILES = 20
MAX_PAGES = 30
MAX_FILE_BYTES = 20 * 1024 * 1024  # each file as uploaded
MAX_TOTAL_BYTES = 16 * 1024 * 1024  # all pages as sent to the AI (its limit: 20 MB)
MAX_SIDE = 2000  # pixels, long side of a photo sent to the AI
SMALL_PHOTO = 1_500_000  # bytes: photos up to this size and MAX_SIDE go as they are
BIG_PDF = 10 * 1024 * 1024  # a PDF over this is sent as page photos
PDF_PAGE_DPI = 150
JPEG_QUALITY = 80
MIN_TEXT = 40  # characters: a PDF with less text than this is a scan
MAX_TEXT = 40_000

_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}

UNSUPPORTED = "Upload the exam as a PDF, or as photos (JPG or PNG) of its pages."
TOO_MANY_FILES = f"Upload at most {MAX_FILES} files for one exam."
TOO_MANY_PAGES = f"That's more than {MAX_PAGES} pages. Upload one exam at a time."
TOO_BIG = "This exam is too big to read at once. Try fewer pages, or smaller photos."


@dataclass(frozen=True)
class PaperFile:
    content: bytes
    mime: str
    pages: int


def sniff(content: bytes) -> str | None:
    """The file's real type, from its first bytes."""
    if content.startswith(b"%PDF-"):
        return PDF
    if content.startswith(b"\xff\xd8\xff"):
        return JPEG
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return WEBP
    if content[4:8] == b"ftyp" and content[8:12] in _HEIF_BRANDS:
        return HEIC
    return None


def prepare_files(files: list[bytes]) -> list[PaperFile]:
    """Check the uploaded files and make them ready to store and send, in
    the order given. Raises ValidationFailed with a message for the student."""
    if not files:
        raise ValidationFailed("Choose the exam's PDF, or photos of its pages.")
    if len(files) > MAX_FILES:
        raise ValidationFailed(TOO_MANY_FILES)
    out: list[PaperFile] = []
    for content in files:
        if not content:
            raise ValidationFailed("One of the files is empty.")
        if len(content) > MAX_FILE_BYTES:
            raise ValidationFailed(
                f"Each file can be up to {MAX_FILE_BYTES // (1024 * 1024)} MB.",
                details={"max_bytes": MAX_FILE_BYTES},
            )
        mime = sniff(content)
        if mime is None:
            raise ValidationFailed(UNSUPPORTED)
        out += _prepare_pdf(content) if mime == PDF else [_prepare_photo(content, mime)]
    if sum(f.pages for f in out) > MAX_PAGES:
        raise ValidationFailed(TOO_MANY_PAGES)
    if sum(len(f.content) for f in out) > MAX_TOTAL_BYTES:
        raise ValidationFailed(TOO_BIG)
    return out


def text_layer(files: list[PaperFile]) -> str:
    """The text printed in the PDFs, page by page, when they have any (a
    scan has none). Helps the AI copy code and formulas exactly; the pages
    themselves are always sent too."""
    parts: list[str] = []
    page_no = 0
    for f in files:
        if f.mime != PDF:
            page_no += f.pages
            continue
        try:
            doc = pymupdf.open(stream=f.content, filetype="pdf")
        except Exception:  # checked on upload; a broken one just has no text
            page_no += f.pages
            continue
        with doc:
            for page in doc:
                page_no += 1
                text = page.get_text().strip()
                if text:
                    parts.append(f"--- page {page_no} ---\n{text}")
    joined = "\n".join(parts)
    if len(joined.replace("--- page", "").strip()) < MIN_TEXT:
        return ""
    return joined[:MAX_TEXT]


def _prepare_pdf(content: bytes) -> list[PaperFile]:
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ValidationFailed("This PDF can't be opened. Is it damaged?") from exc
    with doc:
        if doc.needs_pass:
            raise ValidationFailed("This PDF is password-protected. Upload one without a password.")
        if doc.page_count == 0:
            raise ValidationFailed("This PDF has no pages.")
        if doc.page_count > MAX_PAGES:
            raise ValidationFailed(TOO_MANY_PAGES)
        if len(content) <= BIG_PDF:
            return [PaperFile(content, PDF, doc.page_count)]
        # A big scan: each page as a photo is much smaller, and reads the same.
        scale = PDF_PAGE_DPI / 72
        return [
            PaperFile(
                page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes(
                    "jpeg", jpg_quality=JPEG_QUALITY
                ),
                JPEG,
                1,
            )
            for page in doc
        ]


def _prepare_photo(content: bytes, mime: str) -> PaperFile:
    if mime in (WEBP, HEIC):
        # Can't be resized here; the AI reads them as they are.
        return PaperFile(content, mime, 1)
    try:
        pix = pymupdf.Pixmap(content)
    except Exception as exc:
        raise ValidationFailed("One of the photos can't be opened. Is it damaged?") from exc
    long_side = max(pix.width, pix.height)
    if len(content) <= SMALL_PHOTO and long_side <= MAX_SIDE:
        return PaperFile(content, mime, 1)
    if pix.colorspace is None or pix.colorspace.n != 3:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)  # gray or CMYK: JPEG wants RGB here
    if pix.alpha:
        pix = pymupdf.Pixmap(pix, 0)  # JPEG has no transparency
    if long_side > MAX_SIDE:
        ratio = MAX_SIDE / long_side
        width, height = max(1, round(pix.width * ratio)), max(1, round(pix.height * ratio))
        pix = pymupdf.Pixmap(pix, width, height)
    return PaperFile(pix.tobytes("jpeg", jpg_quality=JPEG_QUALITY), JPEG, 1)
