import re
from dataclasses import dataclass, field
from enum import StrEnum

from niroo_domain.text import loose


class Risk(StrEnum):
    NONE = "none"
    LOW = "low"
    HIGH = "high"


class Reason(StrEnum):
    ASKS_MONEY = "asks_money"
    ASKS_OTP = "asks_otp"
    ASKS_ID_DOCUMENT = "asks_id_document"
    UNREALISTIC_PROMISE = "unrealistic_promise"
    OFF_PLATFORM_CONTACT = "off_platform_contact"


@dataclass(frozen=True, slots=True)
class AbuseVerdict:
    risk: Risk
    reasons: list[Reason] = field(default_factory=list)
    spans: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return self.risk is Risk.HIGH


ANTI_FRAUD_LINE = "Niroo and this business will never ask you for money, SMS codes or ID documents."
_LEGACY_ANTI_FRAUD_LINE = (
    "نیرو و این کسب‌وکار هرگز از شما پول، کد پیامکی یا تصویر مدرک شناسایی نمی‌خواهند."
)
_SAFE_SENTENCES = (ANTI_FRAUD_LINE, _LEGACY_ANTI_FRAUD_LINE)

_W = r"(?<![\w])"
_HIGH: tuple[tuple[Reason, re.Pattern[str]], ...] = (
    (
        Reason.ASKS_MONEY,
        re.compile(
            rf"{_W}(?:واریز|ودیعه|بیعانه|هزینه ی? ?(?:ثبت نام|ثبتنام|استخدام|آموزش|پرونده|عضویت)|حق عضویت|کارت به کارت|شارژ حساب|پیش ?پرداخت|مبلغ\s*\S*\s*(?:برای|جهت)\s*(?:استخدام|ثبت نام|شروع)|ضمانت نقدی|پرداخت\s*(?:هزینه|مبلغ|وجه)|خرید (?:بسته|پکیج) (?:آموزشی|شروع))"
        ),
    ),
    (
        Reason.ASKS_OTP,
        re.compile(
            rf"{_W}(?:کد (?:تایید|تأیید|پیامک|پیامکی|ارسالی|ارسال شده|یکبار مصرف|یک بار مصرف|فعالسازی|فعال سازی)|رمز (?:دوم|پویا|کارت|عبور)|otp|cvv2?)"
        ),
    ),
    (
        Reason.ASKS_ID_DOCUMENT,
        re.compile(
            rf"{_W}(?:(?:تصویر|عکس|اسکن|کپی)\s*(?:از\s*)?(?:کارت ملی|شناسنامه|پاسپورت|گذرنامه|کارت بانکی|مدارک شناسایی)|ارسال (?:کارت ملی|شناسنامه)|کارت ملی (?:را|رو) بفرستید|مشخصات کارت بانکی|شماره کارت)"
        ),
    ),
    (
        Reason.UNREALISTIC_PROMISE,
        re.compile(
            rf"{_W}(?:درآمد (?:روزانه|میلیونی|تضمینی|نجومی)|روزانه\s*\d+\s*میلیون|ماهی\s*\d{{3,}}\s*میلیون|پولدار شو|ثروتمند شو|بدون سرمایه.*درآمد|کار در منزل با درآمد|درآمد دلاری)"
        ),
    ),
)
_HIGH = (
    *_HIGH,
    (
        Reason.ASKS_MONEY,
        re.compile(
            r"\b(?:deposit|(?:registration|application|training|joining|membership|processing|recruitment) fee|pay (?:a |an |the )?(?:fee|deposit)|upfront payment|advance payment|card to card|transfer (?:money|funds|the fee)|buy (?:a |the )?starter (?:kit|pack(?:age)?)|cash guarantee)\b"
        ),
    ),
    (
        Reason.ASKS_OTP,
        re.compile(
            r"\b(?:verification code|sms code|one[- ]time (?:code|password)|otp|cvv2?|card pin|second password|activation code)\b"
        ),
    ),
    (
        Reason.ASKS_ID_DOCUMENT,
        re.compile(
            r"\b(?:(?:photo|picture|scan|copy) of (?:your |the )?(?:national id|id card|identity card|id|passport|bank card|birth certificate|id documents?)|(?:send|bring|upload|share|attach|provide|submit)\b.{0,24}\b(?:national id|id card|identity card|passport|birth certificate|military (?:service )?card)|bank card (?:number|details)|card number)\b"
        ),
    ),
    (
        Reason.UNREALISTIC_PROMISE,
        re.compile(
            r"\b(?:guaranteed income|earn \d+\s*(?:m|million)?\s*(?:a|per) day|get rich|work from home and earn|dollar income|no investment (?:needed|required).*earn)\b"
        ),
    ),
)
_LOW: tuple[tuple[Reason, re.Pattern[str]], ...] = (
    (
        Reason.OFF_PLATFORM_CONTACT,
        re.compile(rf"{_W}(?:فقط در واتساپ|فقط واتساپ|آیدی تلگرام|پیوی|دایرکت بدید)"),
    ),
    (
        Reason.OFF_PLATFORM_CONTACT,
        re.compile(
            r"\b(?:whatsapp only|only on whatsapp|dm me|telegram id|message me privately)\b"
        ),
    ),
)


def detect(text: str) -> AbuseVerdict:
    norm = loose(text)
    for sentence in _SAFE_SENTENCES:
        norm = norm.replace(loose(sentence), " ")
    reasons: list[Reason] = []
    spans: list[str] = []
    for reason, pattern in _HIGH:
        for match in pattern.finditer(norm):
            if reason not in reasons:
                reasons.append(reason)
            spans.append(match.group(0).strip())
    if reasons:
        return AbuseVerdict(Risk.HIGH, reasons, spans)
    for reason, pattern in _LOW:
        for match in pattern.finditer(norm):
            if reason not in reasons:
                reasons.append(reason)
            spans.append(match.group(0).strip())
    return AbuseVerdict(Risk.LOW if reasons else Risk.NONE, reasons, spans)
