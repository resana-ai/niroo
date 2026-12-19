from dataclasses import dataclass, field
from enum import StrEnum


class ActionClass(StrEnum):
    READ = "read"
    WRITE = "write"
    OUTWARD = "outward"
    CRITICAL = "critical"


class Profile(StrEnum):
    OBSERVE = "observe"
    SUGGEST = "suggest"
    ACT_WITH_APPROVAL = "act_with_approval"
    AUTONOMOUS_WITHIN_LIMITS = "autonomous_within_limits"


class Action(StrEnum):
    SAVE_DRAFT = "save_draft"
    PUBLISH = "publish"
    REPLY_CANDIDATE = "reply_candidate"
    FIRST_CONTACT_BATCH = "first_contact_batch"
    MESSAGE_ACK = "message_ack"
    MESSAGE_REVIEWING = "message_reviewing"
    INVITE = "invite"
    INVITE_BATCH = "invite_batch"
    FREE_MESSAGE = "message"
    PROPOSE_REJECTION = "propose_rejection"
    REJECT_BATCH = "reject_batch"
    RECORD_HIRE = "hire"
    ANNOUNCE_TERMS = "announce_terms"
    SMS_LINK = "sms_link"
    POOL_INVITE = "pool_invite"


ACTION_CLASS: dict[Action, ActionClass] = {
    Action.SAVE_DRAFT: ActionClass.WRITE,
    Action.PUBLISH: ActionClass.OUTWARD,
    Action.REPLY_CANDIDATE: ActionClass.OUTWARD,
    Action.FIRST_CONTACT_BATCH: ActionClass.OUTWARD,
    Action.MESSAGE_ACK: ActionClass.OUTWARD,
    Action.MESSAGE_REVIEWING: ActionClass.OUTWARD,
    Action.INVITE: ActionClass.OUTWARD,
    Action.INVITE_BATCH: ActionClass.OUTWARD,
    Action.FREE_MESSAGE: ActionClass.OUTWARD,
    Action.SMS_LINK: ActionClass.OUTWARD,
    Action.POOL_INVITE: ActionClass.OUTWARD,
    Action.PROPOSE_REJECTION: ActionClass.WRITE,
    Action.REJECT_BATCH: ActionClass.CRITICAL,
    Action.RECORD_HIRE: ActionClass.CRITICAL,
    Action.ANNOUNCE_TERMS: ActionClass.CRITICAL,
}

ALWAYS_AUTO = frozenset({Action.REPLY_CANDIDATE})
TEMPLATED = frozenset({Action.MESSAGE_ACK, Action.MESSAGE_REVIEWING})
DEFAULT_AUTO_ACTIONS = frozenset({Action.MESSAGE_ACK, Action.MESSAGE_REVIEWING})
CAPPED_AUTO = frozenset({Action.INVITE, Action.MESSAGE_ACK, Action.MESSAGE_REVIEWING})


class Decision(StrEnum):
    ALLOW = "allow"
    NEEDS_APPROVAL = "needs_approval"
    REQUIRES_HUMAN = "requires_human"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class DailyCaps:
    auto_messages: int = 50
    invites: int = 20


@dataclass(frozen=True, slots=True)
class Usage:
    auto_messages: int = 0
    invites: int = 0


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    decision: Decision
    action_class: ActionClass
    reason: str


@dataclass(frozen=True, slots=True)
class AutonomySettings:
    profile: Profile = Profile.ACT_WITH_APPROVAL
    auto_actions: frozenset[Action] = field(default_factory=lambda: DEFAULT_AUTO_ACTIONS)
    caps: DailyCaps = field(default_factory=DailyCaps)


def decide(
    action: Action, settings: AutonomySettings, usage: Usage | None = None
) -> PolicyDecision:
    usage = usage or Usage()
    klass = ACTION_CLASS[action]
    if klass is ActionClass.CRITICAL:
        return PolicyDecision(
            Decision.REQUIRES_HUMAN, klass, "critical actions are only taken by a human"
        )
    if klass is ActionClass.READ:
        return PolicyDecision(Decision.ALLOW, klass, "read")
    if settings.profile is Profile.OBSERVE:
        return PolicyDecision(Decision.DENY, klass, "observe profile: the agent only watches")
    if klass is ActionClass.WRITE:
        return PolicyDecision(Decision.ALLOW, klass, "internal, reversible")
    if action in ALWAYS_AUTO and settings.profile is not Profile.SUGGEST:
        return PolicyDecision(
            Decision.ALLOW, klass, "reply inside a conversation the candidate started"
        )
    if settings.profile is Profile.SUGGEST:
        return PolicyDecision(Decision.NEEDS_APPROVAL, klass, "suggest profile")
    within_caps = _within_caps(action, settings.caps, usage)
    if action in TEMPLATED and action in settings.auto_actions:
        if within_caps:
            return PolicyDecision(Decision.ALLOW, klass, "approved template")
        return PolicyDecision(Decision.NEEDS_APPROVAL, klass, "daily cap reached")
    if (
        settings.profile is Profile.AUTONOMOUS_WITHIN_LIMITS
        and action in CAPPED_AUTO
        and action in settings.auto_actions
        and within_caps
    ):
        return PolicyDecision(Decision.ALLOW, klass, "autonomous within the owner's daily cap")
    return PolicyDecision(
        Decision.NEEDS_APPROVAL, klass, "outward action needs the owner's approval"
    )


def _within_caps(action: Action, caps: DailyCaps, usage: Usage) -> bool:
    if action in {Action.INVITE, Action.INVITE_BATCH}:
        return usage.invites < caps.invites
    return usage.auto_messages < caps.auto_messages


class Power(StrEnum):
    PROJECT = "project"
    PUBLISH = "publish"
    MESSAGE = "message"
    DECIDE = "decide"


class MemberRole(StrEnum):
    OWNER = "owner"
    DELEGATE = "delegate"
    VIEWER = "viewer"


POWER_FOR_ACTION: dict[str, Power] = {
    "publish": Power.PUBLISH,
    "first_contact_batch": Power.MESSAGE,
    "invite_batch": Power.MESSAGE,
    "message": Power.MESSAGE,
    "sms_link": Power.MESSAGE,
    "pool_invite": Power.MESSAGE,
    "answer_question": Power.MESSAGE,
    "reject_batch": Power.DECIDE,
    "hire": Power.DECIDE,
}


def has_power(
    role: MemberRole, powers: frozenset[Power] | set[Power], needed: Power | None
) -> bool:
    if role is MemberRole.OWNER:
        return True
    if role is MemberRole.VIEWER:
        return False
    return needed is None or needed in powers


def can_read(role: MemberRole) -> bool:
    return role in {MemberRole.OWNER, MemberRole.DELEGATE, MemberRole.VIEWER}
