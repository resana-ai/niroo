import re
from dataclasses import dataclass, replace
from enum import StrEnum

from niroo_domain import abuse, bias
from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_domain.factsheet import FactSheet
from niroo_domain.intake import EMPLOYMENT_LABELS
from niroo_domain.text import loose, to_ascii_digits


class Channel(StrEnum):
    RESANA = "resana"
    CHANNEL = "channel"
    DIVAR = "divar"
    BOARDS = "boards"


class Tone(StrEnum):
    FRIENDLY = "friendly"
    FORMAL = "formal"


LIMITS: dict[Channel, int] = {
    Channel.RESANA: 3000,
    Channel.CHANNEL: 700,
    Channel.DIVAR: 1000,
    Channel.BOARDS: 3000,
}
DIVAR_TITLE_LIMIT = 50
URL = re.compile(r"https?://[^\s<>«»]+")
NUMBER = re.compile(r"\d+")


@dataclass(frozen=True, slots=True)
class AdOptions:
    tone: Tone = Tone.FRIENDLY
    short: bool = False
    show_salary: bool = True


@dataclass(frozen=True, slots=True)
class Variant:
    channel: Channel
    title: str
    body: str

    def to_dict(self) -> dict[str, str]:
        return {"channel": self.channel.value, "title": self.title, "body": self.body}


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def title(sheet: FactSheet) -> str:
    shift = ""
    if sheet.days_hours and "shift" not in sheet.role_title.lower():
        match = re.search(r"(morning|evening|night) shift", sheet.days_hours)
        if match:
            shift = f" ({match.group(0)})"
    count = f" ×{sheet.headcount}" if sheet.headcount > 1 else ""
    return f"Hiring: {sheet.role_title}{count}{shift}"


def _intro(sheet: FactSheet, tone: Tone) -> str:
    where = f" in {sheet.location_text}" if sheet.location_text else ""
    role = sheet.role_title
    if tone is Tone.FORMAL:
        return f"{sheet.business_name}{where} is hiring {_article(role)} {role} to join its team."
    return f"{sheet.business_name}{where} is looking for a great {role} to join the team!"


def _salary(sheet: FactSheet, options: AdOptions) -> str | None:
    if not (options.show_salary and sheet.show_salary) or not sheet.salary_text:
        return None
    return sheet.salary_text


def _employment(sheet: FactSheet) -> str | None:
    label = EMPLOYMENT_LABELS.get(sheet.employment_type or "")
    return label.capitalize() if label else None


def _section(heading: str, items: list[str]) -> str:
    return heading + "\n" + "\n".join(f"• {item}" for item in items if item)


def _apply_cta(link: str) -> str:
    return f"To apply, no CV needed: open this link and chat with us (about 3 minutes):\n{link}"


def resana(sheet: FactSheet, link: str, options: AdOptions) -> Variant:
    parts = [_intro(sheet, options.tone)]
    if sheet.duties and not options.short:
        parts.append(_section("Duties", sheet.duties))
    hours = [sheet.days_hours]
    employment = _employment(sheet)
    if employment and employment.lower() not in sheet.days_hours.lower():
        hours.append(employment)
    if any(hours):
        parts.append(_section("Days and hours", [h for h in hours if h]))
    salary = _salary(sheet, options)
    benefits = [] if options.short else sheet.benefits
    if salary or benefits:
        parts.append(_section("Pay and benefits", [x for x in [salary, *benefits] if x]))
    if sheet.requirements:
        parts.append(_section("Requirements", sheet.requirements))
    if sheet.nice_to_have and not options.short:
        parts.append(_section("Nice to have", sheet.nice_to_have))
    if sheet.location_text:
        parts.append(
            f"Location: {sheet.location_text} (exact address shared with invited candidates)"
        )
    if sheet.start:
        parts.append(f"Start: {sheet.start}")
    parts.append(_apply_cta(link))
    parts.append(ANTI_FRAUD_LINE)
    return Variant(Channel.RESANA, title(sheet), "\n\n".join(parts))


def channel(sheet: FactSheet, link: str, options: AdOptions) -> Variant:
    lines = [f"📣 {title(sheet)} — {sheet.business_name}"]
    if sheet.days_hours:
        lines.append(f"🕓 {sheet.days_hours}")
    salary = _salary(sheet, options)
    if salary:
        lines.append(f"💰 {salary}")
    if sheet.location_text:
        lines.append(f"📍 {sheet.location_text}")
    if sheet.requirements and not options.short:
        lines.append("✔️ " + "; ".join(sheet.requirements[:2]))
    lines.append(f"Apply in 3 minutes, no CV needed: {link}")
    lines.append(ANTI_FRAUD_LINE)
    return Variant(Channel.CHANNEL, title(sheet), "\n".join(lines))


def divar(sheet: FactSheet, link: str, options: AdOptions) -> Variant:
    head = title(sheet)
    if sheet.area:
        head = f"{head} {sheet.area}"
    head = head[:DIVAR_TITLE_LIMIT].strip()
    body = [_intro(sheet, options.tone)]
    if sheet.days_hours:
        body.append(f"Working hours: {sheet.days_hours}")
    salary = _salary(sheet, options)
    if salary:
        body.append(f"Pay: {salary}")
    if sheet.requirements:
        body.append("Requirements: " + "; ".join(sheet.requirements))
    if sheet.benefits and not options.short:
        body.append("Benefits: " + "; ".join(sheet.benefits))
    body.append("Please don't call; apply through this link instead:")
    body.append(link)
    body.append(ANTI_FRAUD_LINE)
    return Variant(Channel.DIVAR, head, "\n".join(body))


def boards(sheet: FactSheet, link: str, options: AdOptions) -> Variant:
    base = resana(sheet, link, options)
    return Variant(Channel.BOARDS, base.title, base.body)


WRITERS = {
    Channel.RESANA: resana,
    Channel.CHANNEL: channel,
    Channel.DIVAR: divar,
    Channel.BOARDS: boards,
}


def write_all(sheet: FactSheet, link: str, options: AdOptions | None = None) -> dict[str, Variant]:
    options = options or AdOptions()
    return {c.value: _fit(WRITERS[c](sheet, link, options), sheet, link, options) for c in Channel}


def _fit(variant: Variant, sheet: FactSheet, link: str, options: AdOptions) -> Variant:
    limit = LIMITS[variant.channel]
    if len(variant.body) <= limit or options.short:
        return replace(variant, body=variant.body[:limit])
    shorter = WRITERS[variant.channel](sheet, link, replace(options, short=True))
    return replace(shorter, body=shorter.body[:limit])


@dataclass(frozen=True, slots=True)
class RewriteRequest:
    options: AdOptions
    understood: bool


def parse_rewrite(command: str, current: AdOptions) -> RewriteRequest:
    norm = loose(command)
    options = current
    understood = False
    if re.search(r"کوتاه ?تر|خلاصه|کمتر|\bshort(?:er)?\b|\bconcise\b|\bbrief(?:er)?\b", norm):
        options, understood = replace(options, short=True), True
    if re.search(r"بلند ?تر|کامل ?تر|جزئیات|\blonger\b|\bmore detail", norm):
        options, understood = replace(options, short=False), True
    if re.search(r"رسمی ?تر|رسمی|\bformal\b|\bmore formal\b", norm):
        options, understood = replace(options, tone=Tone.FORMAL), True
    if re.search(r"صمیمی ?تر|خودمونی|دوستانه|\bfriendl(?:y|ier)\b|\bcasual\b|\bwarmer\b", norm):
        options, understood = replace(options, tone=Tone.FRIENDLY), True
    if re.search(
        r"حقوق (?:را|رو)? ?(?:هم)? ?(?:بنویس|بذار|اضافه)|\b(?:show|include|add|mention)\b.{0,12}\b(?:salary|pay)\b",
        norm,
    ):
        options, understood = replace(options, show_salary=True), True
    if re.search(
        r"حقوق (?:را|رو)? ?(?:ننویس|نذار|حذف|بردار)|\b(?:hide|remove|drop)\b.{0,12}\b(?:salary|pay)\b",
        norm,
    ):
        options, understood = replace(options, show_salary=False), True
    return RewriteRequest(options, understood)


@dataclass(frozen=True, slots=True)
class AdCheck:
    bias_flags: list[bias.BiasFlag]
    abuse: abuse.AbuseVerdict

    @property
    def ok(self) -> bool:
        return not self.bias_flags and not self.abuse.blocked


def check(sheet: FactSheet, variants: dict[str, Variant] | None = None) -> AdCheck:
    texts = [sheet.text(), *(f"{v.title}\n{v.body}" for v in (variants or {}).values())]
    joined = "\n".join(texts)
    return AdCheck(bias.check(joined), abuse.detect(joined))


def _numbers(text: str) -> set[str]:
    return set(NUMBER.findall(to_ascii_digits(text)))


def rewrite_problems(current: Variant, title: str, body: str, sheet: FactSheet) -> list[str]:
    title, body = title.strip(), body.strip()
    if not title or not body:
        return ["empty"]
    problems: list[str] = []
    if len(body) > LIMITS[current.channel]:
        problems.append(f"body longer than {LIMITS[current.channel]} characters")
    if current.channel is Channel.DIVAR and len(title) > DIVAR_TITLE_LIMIT:
        problems.append(f"title longer than {DIVAR_TITLE_LIMIT} characters")
    missing = [link for link in URL.findall(current.body) if link not in body]
    if missing:
        problems.append(f"apply link missing: {missing[0]}")
    if ANTI_FRAUD_LINE in current.body and ANTI_FRAUD_LINE not in body:
        problems.append(f"anti-fraud sentence missing: {ANTI_FRAUD_LINE}")
    invented = _numbers(f"{title}\n{body}") - _numbers(
        f"{current.title}\n{current.body}\n{sheet.text()}"
    )
    if invented:
        problems.append(f"numbers not in the facts: {', '.join(sorted(invented))}")
    verdict = check(sheet, {current.channel.value: Variant(current.channel, title, body)})
    problems.extend(
        f"remove the {flag.attribute.value} requirement “{flag.span}”; Niroo never filters by it"
        for flag in verdict.bias_flags
    )
    if verdict.abuse.blocked:
        problems.append("asks candidates for money, codes or documents")
    return problems


def accept_rewrite(current: Variant, title: str, body: str, sheet: FactSheet) -> Variant | None:
    if rewrite_problems(current, title, body, sheet):
        return None
    return Variant(current.channel, title.strip(), body.strip())
