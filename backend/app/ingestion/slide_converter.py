"""Turns a PowerPoint file into a PDF with LibreOffice, so the browser can
show the real slides (browsers can draw a PDF, not a .pptx).

LibreOffice runs as a separate program, one file at a time (it is heavy),
with its own throwaway profile folder and a time limit. Macros never run:
a headless conversion does not execute them."""

import asyncio
import shutil
import tempfile
from pathlib import Path

from app.core.errors import AppError

TIMEOUT_SECONDS = 180

_one_at_a_time = asyncio.Lock()


class ConversionFailed(AppError):
    status_code = 500
    code = "conversion_failed"


def converter_available() -> bool:
    return shutil.which("soffice") is not None


async def pptx_to_pdf(content: bytes) -> bytes:
    if not converter_available():
        raise ConversionFailed("The slide converter is not installed.")
    async with _one_at_a_time:
        with tempfile.TemporaryDirectory(prefix="slides-") as tmp:
            folder = Path(tmp)
            source = folder / "slides.pptx"
            source.write_bytes(content)
            process = await asyncio.create_subprocess_exec(
                "soffice",
                f"-env:UserInstallation=file://{folder / 'profile'}",
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                str(folder),
                str(source),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await asyncio.wait_for(process.wait(), TIMEOUT_SECONDS)
            except TimeoutError:
                process.kill()
                await process.wait()
                raise ConversionFailed("Converting the slides took too long.") from None
            result = folder / "slides.pdf"
            if process.returncode != 0 or not result.exists():
                raise ConversionFailed("Could not convert the slides.")
            return result.read_bytes()
