"""A person who answered a hire's ad somewhere else (a job board, a messenger) and whom the Resana
browser overlay read on that page, brought into the hire as a candidate.

The person has not chatted with Niroo yet, so they join with status new and nothing is sent to
them: the owner decides whether to text them the chat link. The same page never makes a second
candidate, and neither does the same mobile on the same hire.
"""

import hashlib
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import select

from niroo_api.models import Candidate, HireProject
from niroo_api.services import candidates
from niroo_api.services.context import Ctx
from niroo_common.problems import Problem
from niroo_domain.autonomy import Power
from niroo_domain.text import hash_phone, normalize_phone

NOTE_LIMIT = 2000


def page_ref(url: str) -> str:
    """The page a person was read from, kept as a hash: the address itself is not stored."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Problem(422, "validation-error", "source.url must be an http(s) address")
    host = parts.hostname.lower()
    netloc = f"{host}:{parts.port}" if parts.port else host
    page = urlunsplit((parts.scheme, netloc, parts.path.rstrip("/") or "/", parts.query, ""))
    return f"page:{hashlib.sha256(page.encode()).hexdigest()[:40]}"


def note_for(note: str | None, profile_url: str | None, provider: str) -> str | None:
    lines = [line for line in ((note or "").strip(), (profile_url or "").strip()) if line]
    if not lines:
        return None
    return f"From {provider}: " + "\n".join(lines)[:NOTE_LIMIT]


async def import_found(
    ctx: Ctx,
    hire: HireProject,
    *,
    name: str,
    phone: str | None,
    profile_url: str | None,
    note: str | None,
    provider: str,
    url: str,
) -> tuple[Candidate, bool]:
    ctx.require_power(Power.PROJECT)
    ref = page_ref(url)
    e164 = None
    if phone and phone.strip():
        e164 = normalize_phone(phone)
        if e164 is None:
            raise Problem(
                422, "validation-error", "That mobile number isn't valid", field="candidate.phone"
            )
    seen = await ctx.session.scalar(
        select(Candidate).where(Candidate.hire_id == hire.id, Candidate.channel_identity_ref == ref)
    )
    if seen is None and e164 is not None:
        pepper = ctx.rt.settings.phone_pepper.get_secret_value().encode()
        seen = await ctx.session.scalar(
            select(Candidate).where(
                Candidate.hire_id == hire.id, Candidate.phone_hash == hash_phone(e164, pepper)
            )
        )
    if seen is not None:
        return seen, False
    clean = " ".join(name.split())
    if len(clean) < 2:
        raise Problem(422, "validation-error", "The person's name is required", field="name")
    candidate, _, _ = await candidates.create_candidate(
        ctx,
        hire,
        name=clean,
        phone=e164,
        channel="sms" if e164 else "web",
        source=provider[:40],
        added_by="owner",
        identity_ref=ref,
    )
    written = note_for(note, profile_url, provider)
    if written:
        await candidates.add_note(ctx, candidate, written)
    await ctx.log(
        "candidate_added",
        f"Candidate added from {provider}: {candidate.display_name}",
        hire_id=hire.id,
    )
    return candidate, True
