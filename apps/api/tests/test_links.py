"""Every page a message to a candidate or an owner links to exists in the web app."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PAGES = ROOT / "apps/web/src/app"
LINK = re.compile(r"web_url\}(/(?!api/)[^\"?#\s]*)")


def pages() -> list[re.Pattern[str]]:
    found = []
    for page in PAGES.rglob("page.tsx"):
        parts = page.parent.relative_to(PAGES).parts
        path = "/".join(p for p in parts if not p.startswith("(") and p != "[locale]")
        found.append(re.compile(re.sub(r"\\\[.+?\\\]", "[^/]+", re.escape(path))))
    return found


def test_links_in_messages_lead_to_a_page() -> None:
    known = pages()
    links = set()
    for source in (ROOT / "apps").glob("*/src/**/*.py"):
        for link in LINK.findall(source.read_text(encoding="utf-8")):
            # a value, or the end of an address that a token is added to
            links.add(re.sub(r"\{[^{}]*\}", "x", link).strip("/") + ("/x" * link.endswith("/")))
    assert "privacy" in links
    assert [x for x in sorted(links) if not any(p.fullmatch(x) for p in known)] == []
