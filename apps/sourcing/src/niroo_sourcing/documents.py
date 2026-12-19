import asyncio
from importlib import resources
from pathlib import Path
from typing import Any

from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration
from weasyprint.urls import URLFetcher

FONTS = Path(str(resources.files("niroo_sourcing").joinpath("fonts")))
FONTS_URL = f"{FONTS.as_uri()}/"
PERSIAN = "U+0600-06FF, U+0750-077F, U+08A0-08FF, U+200C-200F, U+FB50-FDFF, U+FE70-FEFF"
FONT_CSS = f"""
@font-face {{ font-family: Vazirmatn; font-weight: 400; src: url(Vazirmatn-Regular.ttf); unicode-range: {PERSIAN}; }}
@font-face {{ font-family: Vazirmatn; font-weight: 700; src: url(Vazirmatn-Bold.ttf); unicode-range: {PERSIAN}; }}
@font-face {{ font-family: Vazirmatn; font-weight: 800; src: url(Vazirmatn-ExtraBold.ttf); unicode-range: {PERSIAN}; }}
body {{ font-family: Vazirmatn, "DejaVu Sans", sans-serif; }}
"""


class LocalOnly(URLFetcher):
    def fetch(self, url: str, headers: Any = None) -> Any:
        if url.startswith("data:") or url.startswith(FONTS_URL):
            return super().fetch(url, headers)
        raise ValueError(f"blocked resource: {url[:80]}")


def _render(html: str) -> bytes:
    fonts = FontConfiguration()
    fetcher = LocalOnly(allowed_protocols=("file", "data"), allow_redirects=False)
    document = HTML(string=html, base_url=FONTS_URL, url_fetcher=fetcher)
    stylesheet = CSS(string=FONT_CSS, base_url=FONTS_URL, font_config=fonts, url_fetcher=fetcher)
    pdf: bytes = document.write_pdf(stylesheets=[stylesheet], font_config=fonts)
    return pdf


async def render_pdf(html: str) -> bytes:
    return await asyncio.to_thread(_render, html)
