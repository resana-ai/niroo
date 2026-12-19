import re
from dataclasses import dataclass, field
from enum import StrEnum

from niroo_domain.catalog import find_role
from niroo_domain.text import ZWNJ, loose, normalize


class OwnerIntent(StrEnum):
    START = "start"
    NEW_HIRE = "new_hire"
    PROJECTS = "projects"
    STATUS = "status"
    SHORTLIST = "shortlist"
    APPROVALS = "approvals"
    HOURS = "hours"
    PAUSE = "pause"
    RESUME = "resume"
    STOP_COLLECTING = "stop_collecting"
    CANCEL = "cancel"
    HIRE = "hire"
    SETTINGS = "settings"
    HELP = "help"
    YES = "yes"
    NO = "no"
    ANSWER = "answer"


EFFECTFUL = frozenset(
    {
        OwnerIntent.HIRE,
        OwnerIntent.PAUSE,
        OwnerIntent.CANCEL,
        OwnerIntent.STOP_COLLECTING,
        OwnerIntent.HOURS,
    }
)


@dataclass(frozen=True, slots=True)
class OwnerCommand:
    intent: OwnerIntent
    slots: dict[str, str] = field(default_factory=dict)

    @property
    def effectful(self) -> bool:
        return self.intent in EFFECTFUL


_SLASH: dict[str, OwnerIntent] = {
    "/start": OwnerIntent.START,
    "/new": OwnerIntent.NEW_HIRE,
    "/hires": OwnerIntent.PROJECTS,
    "/shortlist": OwnerIntent.SHORTLIST,
    "/approvals": OwnerIntent.APPROVALS,
    "/hours": OwnerIntent.HOURS,
    "/pause": OwnerIntent.PAUSE,
    "/resume": OwnerIntent.RESUME,
    "/settings": OwnerIntent.SETTINGS,
    "/help": OwnerIntent.HELP,
}
_RULES: tuple[tuple[OwnerIntent, re.Pattern[str]], ...] = (
    (
        OwnerIntent.HIRE,
        re.compile(
            r"(?P<name>[\w]+(?: [\w]+)?)\s+(?:رو|را)\s+(?:گرفتم|استخدام کردم|انتخاب کردم|برداشتم|استخدام کن|بگیر|استخدامش کن)"
            r"|\b(?:i|we)(?:'ve| have)?\s+(?:just\s+)?(?:hired|chose|picked|selected|took on|went with)\s+(?!(?:a|an|the|someone|somebody)\b)(?P<english>[a-z]+\b(?: [a-z](?:\.|\b))?)"
            r"|^hire\s+(?!(?:a|an|the|someone|somebody)\b)(?P<imperative>[a-z]+)\b"
        ),
    ),
    (
        OwnerIntent.STOP_COLLECTING,
        re.compile(
            r"دیگه کاندید نمی ?خوام|دیگر کاندید نمی ?خواهم|کاندید بسه|بسه دیگه|جمع آوری رو متوقف|آگهی رو ببند|دیگه کسی نفرست"
            r"|\b(?:no more candidates|stop (?:collecting|taking) (?:candidates|applications)|close the ad|enough candidates)\b"
        ),
    ),
    (
        OwnerIntent.CANCEL,
        re.compile(
            r"لغو کن|کنسل کن|منصرف شدم|پروژه رو لغو|دیگه نیرو نمی ?خوام"
            r"|^cancel(?: it)?$|\b(?:cancel (?:the |this )?(?:hire|project|search)|i don'?t need (?:anyone|someone) anymore|called it off)\b"
        ),
    ),
    (
        OwnerIntent.PAUSE,
        re.compile(
            r"متوقف کن|نگه دار|فعلا صبر کن|استپ کن|توقف|^pause$|\bpause (?:the |this )?(?:hire|ad|project)\b|\bput (?:it )?on hold\b"
        ),
    ),
    (
        OwnerIntent.RESUME,
        re.compile(
            r"ادامه بده|دوباره شروع کن|از سر بگیر|ادامه|^resume$|^continue$|\b(?:resume|continue|restart) (?:the |this )?(?:hire|ad|project)\b"
        ),
    ),
    (
        OwnerIntent.SHORTLIST,
        re.compile(
            r"شورت ?لیست|shortlist|بهترین ها|کاندیدهای برتر|فهرست کوتاه|لیست نهایی"
            r"|\b(?:best candidates|top candidates|who are the best|show (?:me )?the best)\b"
        ),
    ),
    (
        OwnerIntent.STATUS,
        re.compile(
            r"وضعیت|چی شد|چه خبر|به کجا رسید|چند نفر"
            r"|^status$|\b(?:how(?:'s| is| are) (?:it|things|(?:the|my|our) [\w ]{0,30}?(?:hire|hiring|search|ad)) going|any news|what'?s new|how many (?:people|candidates)|progress|status of)\b"
        ),
    ),
    (
        OwnerIntent.APPROVALS,
        re.compile(
            r"تاییدها|تأییدها|کارت ها|منتظر تایید|\b(?:approvals|pending approvals|what needs my approval)\b"
        ),
    ),
    (
        OwnerIntent.PROJECTS,
        re.compile(
            r"پروژه ها|موقعیت ها|استخدام ها|\b(?:my hires|my projects|all hires|open hires)\b"
        ),
    ),
    (OwnerIntent.HELP, re.compile(r"^(?:راهنما|کمک|help|what can you do\??)$")),
    (
        OwnerIntent.YES,
        re.compile(
            r"^(?:بله|آره|اره|درسته|درست است|درست|تایید|تأیید|اوکی|باشه|ok|منتشر کن|انتشار|همین|قبول"
            r"|yes|yeah|yep|sure|correct|right|okay|approve|publish|publish it|go ahead|looks good|that's right)[.!]?$"
        ),
    ),
    (
        OwnerIntent.NO,
        re.compile(
            r"^(?:نه|خیر|نخیر|اصلاح|غلط|ویرایش|no|nope|wrong|not right|edit|change it)[.!]?$"
        ),
    ),
)
_NEW_HIRE = re.compile(
    r"(?:یه|یک|دو|سه|چند|\d+)\s+(?:تا\s+|نفر\s+)?[\w ]{2,30}?\s*(?:می ?خوام|می ?خواهم|میخوام|لازم دارم|نیاز دارم|لازم داریم|میخوایم|می خواهیم|استخدام کنم)|نیرو لازم|نیرو می ?خوام|استخدام می ?کنیم"
    r"|\b(?:i|we) (?:need|want|am looking for|are looking for|'re looking for|'m looking for)\s+(?:an?|one|two|three|\d+|some|another)\s+\w+"
    r"|\b(?:hiring|looking for) (?:an?|one|two|three|\d+|another)\s+\w+"
)
_HOURS = re.compile(
    r"(?:شنبه|یکشنبه|دوشنبه|سه شنبه|چهارشنبه|پنجشنبه|جمعه|هر روز|روزهای زوج|روزهای فرد).*\d.*(?:تا|الی)|ساعت های آزاد|ساعات آزاد"
    r"|\b(?:saturday|sunday|monday|tuesday|wednesday|thursday|friday|sat|sun|mon|tue|wed|thu|fri|every day|weekdays)\b.*\d.*(?:\bto\b|-|until|\bpm\b|\bam\b)"
    r"|\b(?:free hours|interview hours|i(?:'m| am) free|available for interviews)\b"
)


def _cased(raw: str, norm: str, match: re.Match[str], group: str) -> str:
    original = normalize(raw).replace(ZWNJ, " ")
    start, end = match.span(group)
    name = original[start:end] if len(original) == len(norm) else match.group(group)
    if name.isascii() and name.islower():
        return name.title()
    return name


def parse_owner(text: str, *, in_intake: bool = False) -> OwnerCommand:
    raw = text.strip()
    norm = loose(raw)
    if raw.startswith("/"):
        word, _, payload = raw.partition(" ")
        intent = _SLASH.get(word.split("@")[0].lower())
        if intent is not None:
            return OwnerCommand(intent, {"payload": payload.strip()} if payload.strip() else {})
    for intent, pattern in _RULES:
        match = pattern.search(norm)
        if match:
            if intent is OwnerIntent.HIRE:
                group = next(g for g in ("name", "english", "imperative") if match.group(g))
                return OwnerCommand(intent, {"name": _cased(raw, norm, match, group)})
            if in_intake and intent in {OwnerIntent.STATUS, OwnerIntent.PAUSE, OwnerIntent.RESUME}:
                break
            return OwnerCommand(intent)
    if not in_intake and _NEW_HIRE.search(norm) and find_role(norm) is not None:
        return OwnerCommand(OwnerIntent.NEW_HIRE, {"text": raw})
    if not in_intake and _NEW_HIRE.search(norm):
        return OwnerCommand(OwnerIntent.NEW_HIRE, {"text": raw})
    if not in_intake and _HOURS.search(norm):
        return OwnerCommand(OwnerIntent.HOURS, {"text": raw})
    return OwnerCommand(OwnerIntent.ANSWER, {"text": raw})


class CandidateIntent(StrEnum):
    HUMAN = "human"
    STATUS = "status"
    WITHDRAW = "withdraw"
    ERASE = "erase"
    STOP = "stop"
    REVIEW = "review"
    MESSAGE = "message"


_CANDIDATE: tuple[tuple[CandidateIntent, re.Pattern[str]], ...] = (
    (
        CandidateIntent.ERASE,
        re.compile(
            r"اطلاعاتم (?:را|رو) پاک کن|اطلاعات منو پاک کن|حذف اطلاعات|داده هامو پاک کن|پاک کردن اطلاعات"
            r"|\b(?:delete|erase|remove) my (?:data|information|info)\b"
        ),
    ),
    (
        CandidateIntent.STOP,
        re.compile(
            r"^/stop$|پیام نده|پیام نفرست|دیگه پیام ندید|^stop$|^unsubscribe$|stop messag(?:e|ing)"
        ),
    ),
    (
        CandidateIntent.WITHDRAW,
        re.compile(
            r"^انصراف$|انصراف می ?دم|منصرف شدم|نمی ?خوام ادامه بدم|لغو درخواست"
            r"|^withdraw$|withdraw my application|cancel my application|i (?:want to|would like to) withdraw"
        ),
    ),
    (
        CandidateIntent.REVIEW,
        re.compile(r"^بازبینی$|بازبینی انسانی|درخواست بازبینی|^review$|human review"),
    ),
    (
        CandidateIntent.HUMAN,
        re.compile(
            r"^انسان$|^آدم$|با یک انسان|با صاحب کار|اپراتور|می ?خوام با خودش حرف بزنم"
            r"|^human$|talk to (?:a )?(?:human|person|the owner|someone)|^operator$"
        ),
    ),
    (
        CandidateIntent.STATUS,
        re.compile(
            r"^وضعیت$|وضعیت من|وضعیتم|چی شد درخواستم|نتیجه چی شد|^status$|my status|application status"
        ),
    ),
)


def parse_candidate(text: str) -> CandidateIntent:
    norm = loose(text).strip()
    for intent, pattern in _CANDIDATE:
        if pattern.search(norm):
            return intent
    return CandidateIntent.MESSAGE
