import html
import io
from typing import Any, Literal

import segno

from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_domain.factsheet import FactSheet
from niroo_domain.intake import SALARY_NOT_STATED

Size = Literal["A4", "A5"]
INK = "#0B1020"
PAPER = "#F6F4EF"


def qr_svg(url: str) -> str:
    buffer = io.BytesIO()
    segno.make(url, error="m").save(
        buffer, kind="svg", scale=6, border=2, dark=INK, light="#FFFFFF", xmldecl=False, svgns=True
    )
    return buffer.getvalue().decode()


def key_facts(facts: dict[str, Any]) -> list[str]:
    sheet = FactSheet.from_dict(facts)
    candidates = [
        sheet.days_hours,
        sheet.salary_text
        if sheet.show_salary and not sheet.salary_text.startswith(SALARY_NOT_STATED)
        else "",
        sheet.location_text,
        "Insurance included" if sheet.insurance else "",
        *sheet.benefits,
        *sheet.duties,
    ]
    return [c for c in candidates if c][:3]


def poster_html(
    *, title: str, business: str, facts: dict[str, Any], url: str, size: Size = "A4"
) -> str:
    bullets = "".join(f"<li>{html.escape(item)}</li>" for item in key_facts(facts))
    scale = "1" if size == "A4" else "0.72"
    return f"""<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
@page {{ size: {size}; margin: 0; }}
:root {{ --ink: {INK}; --paper: {PAPER}; --copper: #FF9A4D; --red: #FF5C47; --violet: #8B5CF6; --sky: #38BDF8; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: Vazirmatn, "DejaVu Sans", sans-serif; color: var(--ink); background: var(--paper); }}
.page {{ width: 100%; height: 100vh; display: flex; flex-direction: column; padding: calc(48px * {scale}); gap: calc(28px * {scale}); }}
.flow {{ height: calc(14px * {scale}); border-radius: 999px; background: linear-gradient(90deg, var(--copper), var(--red), var(--violet), var(--sky)); }}
.eyebrow {{ font-size: calc(22px * {scale}); color: #5B6275; margin: 0; letter-spacing: 0.02em; }}
h1 {{ font-size: calc(58px * {scale}); line-height: 1.15; margin: 0; font-weight: 700; }}
ul {{ list-style: none; padding: 0; margin: 0; display: grid; gap: calc(14px * {scale}); }}
li {{ font-size: calc(28px * {scale}); padding: calc(16px * {scale}) calc(22px * {scale}); background: #fff; border-radius: 20px; border: 1px solid #E7E3DA; }}
.apply {{ margin-top: auto; display: flex; align-items: center; gap: calc(28px * {scale}); background: #fff; border-radius: 20px; padding: calc(24px * {scale}); }}
.apply svg {{ width: calc(220px * {scale}); height: calc(220px * {scale}); }}
.apply strong {{ display: block; font-size: calc(34px * {scale}); margin-bottom: 8px; }}
.apply span {{ font-size: calc(20px * {scale}); color: #0369A1; word-break: break-all; }}
.note {{ font-size: calc(16px * {scale}); color: #5B6275; margin: 0; }}
.brand {{ font-size: calc(18px * {scale}); color: #6D28D9; font-weight: 700; }}
</style>
</head>
<body>
<main class="page">
<div class="flow"></div>
<p class="eyebrow">{html.escape(business)} is hiring</p>
<h1>{html.escape(title)}</h1>
<ul>{bullets}</ul>
<section class="apply">
{qr_svg(url)}
<div><strong>Scan to apply in a few minutes</strong><span>{html.escape(url)}</span></div>
</section>
<p class="note">{html.escape(ANTI_FRAUD_LINE)}</p>
<p class="brand">Niroo · Resana</p>
</main>
</body>
</html>"""
