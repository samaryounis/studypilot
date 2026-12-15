"""File safety checks, run before any parsing (plan §9.2)."""

import hashlib
import re
import unicodedata
from pathlib import PurePath

from app.core.errors import ValidationFailed

PDF_MIME = "application/pdf"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

_EXTENSIONS = {".pdf": PDF_MIME, ".pptx": PPTX_MIME}


class FileValidator:
    def validate(self, filename: str, content: bytes, max_bytes: int) -> str:
        """Return the detected MIME type, or raise ValidationFailed."""
        if not content:
            raise ValidationFailed("The file is empty")
        if len(content) > max_bytes:
            raise ValidationFailed(
                f"File is larger than {max_bytes // (1024 * 1024)} MB",
                details={"max_bytes": max_bytes},
            )
        ext = PurePath(filename).suffix.lower()
        expected = _EXTENSIONS.get(ext)
        if expected is None:
            raise ValidationFailed("Only PDF and PPTX files are supported")
        if self._sniff(content) != expected:
            # The name says one thing, the bytes say another: refuse.
            raise ValidationFailed("The file content does not match its extension")
        return expected

    @staticmethod
    def _sniff(content: bytes) -> str | None:
        if content.startswith(b"%PDF-"):
            return PDF_MIME
        # PPTX is a zip; a real one contains the ppt/ folder near the start.
        if content.startswith(b"PK\x03\x04") and b"ppt/" in content[:200_000]:
            return PPTX_MIME
        return None

    @staticmethod
    def sha256(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def safe_filename(name: str) -> str:
        """Drop folders and odd characters; keep letters (Arabic too), digits, . - _"""
        base = PurePath(name.replace("\\", "/")).name
        base = unicodedata.normalize("NFKC", base)
        base = re.sub(r"[^\w.\- ]", "_", base).strip(" .")
        return base[:200] or "file"
