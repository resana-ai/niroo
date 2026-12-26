from datetime import UTC, date, datetime, timedelta
from itertools import pairwise

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from niroo_domain import autonomy, commands, messages, plans, scheduling, states
from niroo_domain.autonomy import (
    Action,
    AutonomySettings,
    DailyCaps,
    Decision,
    MemberRole,
    Power,
    Profile,
    Usage,
)
from niroo_domain.jalali import TEHRAN, HolidayCalendar, default_holidays, fa_weekday
from niroo_domain.states import CandidateStatus as C
from niroo_domain.states import HireState as H
from niroo_domain.states import InterviewStatus as I
from niroo_domain.timeparse import Availability, WeeklySlot

NOW = datetime(2026, 10, 8, 6, 0, tzinfo=UTC)


def test_happy_path_hire_states() -> None:
    path = [
        H.INTAKE,
        H.SALARY,
        H.AD_DRAFT,
        H.AWAITING_PUBLISH_APPROVAL,
        H.PUBLISHED,
        H.COLLECTING,
        H.SCREENING,
        H.SHORTLIST_READY,
        H.INTERVIEWING,
        H.DECIDING,
        H.COMPLETED,
    ]
    for current, target in pairwise(path):
        assert states.hire_transition(current, target) is target


def test_agent_cannot_skip_publish_approval() -> None:
    with pytest.raises(states.InvalidTransition) as error:
        states.hire_transition(H.AD_DRAFT, H.PUBLISHED)
    assert error.value.entity == "hire"
    assert not states.can_hire(H.INTAKE, H.PUBLISHED)


def test_pause_and_resume_to_last_state() -> None:
    assert states.hire_transition(H.COLLECTING, H.PAUSED) is H.PAUSED
    assert states.hire_transition(H.PAUSED, H.COLLECTING, paused_from=H.COLLECTING) is H.COLLECTING
    with pytest.raises(states.InvalidTransition):
        states.hire_transition(H.PAUSED, H.SCREENING, paused_from=H.COLLECTING)
    with pytest.raises(states.InvalidTransition):
        states.hire_transition(H.PAUSED, H.SCREENING)
    assert states.hire_transition(H.PAUSED, H.CANCELLED) is H.CANCELLED
    assert states.hire_transition(H.PAUSED, H.COMPLETED) is H.COMPLETED
    assert states.hire_transition(H.DECIDING, H.INTERVIEWING) is H.INTERVIEWING
    assert H.COLLECTING in states.RUNNING
    assert H.COMPLETED in states.TERMINAL
    assert H.INTAKE in states.OPEN


def test_candidate_states_human_only_targets() -> None:
    assert states.candidate_transition(C.NEW, C.SCREENING) is C.SCREENING
    assert states.candidate_transition(C.INTERVIEWED, C.HIRED) is C.HIRED
    with pytest.raises(states.InvalidTransition):
        states.candidate_transition(C.SCREENING, C.HIRED)
    with pytest.raises(states.InvalidTransition):
        states.candidate_transition(C.HIRED, C.WITHDRAWN)
    assert states.can_candidate(C.SHORTLISTED, C.REJECTED)
    assert states.can_candidate(C.INTERVIEW_SCHEDULED, C.REJECTED)
    assert C.HIRED in states.HUMAN_ONLY_STATUSES
    assert states.CORE_STATUS[C.SHORTLISTED] == "in_review"


def test_interview_states() -> None:
    assert states.interview_transition(I.PROPOSED, I.SCHEDULED) is I.SCHEDULED
    assert states.interview_transition(I.SCHEDULED, I.SCHEDULED) is I.SCHEDULED
    with pytest.raises(states.InvalidTransition):
        states.interview_transition(I.EXPIRED, I.SCHEDULED)
    assert I.CONFIRMED in states.INTERVIEW_BOOKED


def test_critical_actions_are_never_automatic() -> None:
    for profile in Profile:
        for action in (Action.RECORD_HIRE, Action.REJECT_BATCH, Action.ANNOUNCE_TERMS):
            decision = autonomy.decide(action, AutonomySettings(profile=profile))
            assert decision.decision is Decision.REQUIRES_HUMAN


def test_default_profile_needs_approval_for_publish_and_invites() -> None:
    settings = AutonomySettings()
    assert autonomy.decide(Action.PUBLISH, settings).decision is Decision.NEEDS_APPROVAL
    assert autonomy.decide(Action.INVITE_BATCH, settings).decision is Decision.NEEDS_APPROVAL
    assert autonomy.decide(Action.FIRST_CONTACT_BATCH, settings).decision is Decision.NEEDS_APPROVAL
    assert autonomy.decide(Action.MESSAGE_ACK, settings).decision is Decision.ALLOW
    assert autonomy.decide(Action.REPLY_CANDIDATE, settings).decision is Decision.ALLOW
    assert autonomy.decide(Action.SAVE_DRAFT, settings).decision is Decision.ALLOW
    assert autonomy.decide(Action.PROPOSE_REJECTION, settings).decision is Decision.ALLOW


def test_caps_and_other_profiles() -> None:
    capped = autonomy.decide(Action.MESSAGE_ACK, AutonomySettings(), Usage(auto_messages=50))
    assert capped.decision is Decision.NEEDS_APPROVAL
    auto = AutonomySettings(
        profile=Profile.AUTONOMOUS_WITHIN_LIMITS,
        auto_actions=frozenset({Action.INVITE}),
        caps=DailyCaps(invites=2),
    )
    assert autonomy.decide(Action.INVITE, auto, Usage(invites=1)).decision is Decision.ALLOW
    assert (
        autonomy.decide(Action.INVITE, auto, Usage(invites=2)).decision is Decision.NEEDS_APPROVAL
    )
    assert (
        autonomy.decide(Action.PUBLISH, AutonomySettings(profile=Profile.OBSERVE)).decision
        is Decision.DENY
    )
    assert (
        autonomy.decide(Action.MESSAGE_ACK, AutonomySettings(profile=Profile.SUGGEST)).decision
        is Decision.NEEDS_APPROVAL
    )
    assert (
        autonomy.decide(Action.REPLY_CANDIDATE, AutonomySettings(profile=Profile.SUGGEST)).decision
        is Decision.NEEDS_APPROVAL
    )


def test_powers() -> None:
    assert autonomy.has_power(MemberRole.OWNER, frozenset(), Power.DECIDE)
    assert not autonomy.has_power(MemberRole.DELEGATE, frozenset({Power.PUBLISH}), Power.DECIDE)
    assert autonomy.has_power(MemberRole.DELEGATE, frozenset({Power.DECIDE}), Power.DECIDE)
    assert autonomy.has_power(MemberRole.DELEGATE, frozenset(), None)
    assert not autonomy.has_power(MemberRole.VIEWER, frozenset(Power), Power.PROJECT)
    assert autonomy.can_read(MemberRole.VIEWER)
    assert autonomy.POWER_FOR_ACTION["hire"] is Power.DECIDE


AVAILABILITY = Availability([WeeklySlot(0, "16:00", "19:00"), WeeklySlot(1, "16:00", "19:00")])


def test_free_slots_follow_availability_and_skip_holidays() -> None:
    holidays = HolidayCalendar(frozenset({date(2026, 10, 11)}))
    pool = scheduling.free_slots(AVAILABILITY, now=NOW, busy=[], holidays=holidays)
    assert pool
    for slot in pool:
        local = slot.start.astimezone(TEHRAN)
        assert fa_weekday(local.date()) in {0, 1}
        assert local.date() != date(2026, 10, 11)
        assert local.hour * 60 + local.minute >= 16 * 60
        assert slot.end - slot.start == timedelta(minutes=20)
    first = pool[0].start.astimezone(TEHRAN)
    assert (first.hour, first.minute) == (16, 0)
    assert (pool[1].start - pool[0].start) == timedelta(minutes=30)


def test_proposals_are_distinct_when_possible() -> None:
    proposals = scheduling.propose(
        AVAILABILITY, candidates=4, now=NOW, busy=[], holidays=default_holidays(NOW.date())
    )
    assert len(proposals) == 4
    flat = [s for p in proposals for s in p]
    assert len(flat) == len(set(flat)) == 12
    assert all(len(p) == 3 for p in proposals)


def test_proposals_share_when_scarce_and_respect_busy() -> None:
    tiny = Availability([WeeklySlot(0, "16:00", "16:50")])
    busy = [
        scheduling.Slot(
            datetime(2026, 10, 10, 12, 30, tzinfo=UTC), datetime(2026, 10, 10, 12, 50, tzinfo=UTC)
        )
    ]
    proposals = scheduling.propose(
        tiny, candidates=3, now=NOW, busy=busy, holidays=HolidayCalendar(), per_candidate=3
    )
    assert all(proposals)
    for proposal in proposals:
        assert all(not s.overlaps(busy[0], timedelta(minutes=10)) for s in proposal)
    assert scheduling.propose(
        Availability(), candidates=2, now=NOW, busy=[], holidays=HolidayCalendar()
    ) == [[], []]
    assert (
        scheduling.propose(AVAILABILITY, candidates=0, now=NOW, busy=[], holidays=HolidayCalendar())
        == []
    )


def test_slot_allowed() -> None:
    slot = scheduling.Slot(
        datetime(2026, 10, 10, 12, 30, tzinfo=UTC), datetime(2026, 10, 10, 12, 50, tzinfo=UTC)
    )
    assert scheduling.slot_allowed(slot, AVAILABILITY, holidays=HolidayCalendar(), busy=[])
    friday = scheduling.Slot(
        datetime(2026, 10, 9, 12, 30, tzinfo=UTC), datetime(2026, 10, 9, 12, 50, tzinfo=UTC)
    )
    assert not scheduling.slot_allowed(friday, AVAILABILITY, holidays=HolidayCalendar(), busy=[])
    assert not scheduling.slot_allowed(slot, AVAILABILITY, holidays=HolidayCalendar(), busy=[slot])
    late = scheduling.Slot(
        datetime(2026, 10, 10, 15, 30, tzinfo=UTC), datetime(2026, 10, 10, 15, 50, tzinfo=UTC)
    )
    assert not scheduling.slot_allowed(late, AVAILABILITY, holidays=HolidayCalendar(), busy=[])
    assert scheduling.Slot.from_dict(slot.to_dict()) == slot
    assert slot.label() == "Saturday, 10 October at 16:00"


@settings(max_examples=40)
@given(st.integers(min_value=1, max_value=6), st.integers(min_value=0, max_value=72))
def test_no_proposal_overlaps_busy_or_falls_on_friday(candidates: int, hours: int) -> None:
    now = NOW + timedelta(hours=hours)
    busy = [scheduling.Slot(now + timedelta(days=2), now + timedelta(days=2, minutes=20))]
    every_day = Availability([WeeklySlot(d, "10:00", "13:00") for d in range(7)])
    for proposal in scheduling.propose(
        every_day, candidates=candidates, now=now, busy=busy, holidays=default_holidays(now.date())
    ):
        for slot in proposal:
            assert fa_weekday(slot.start.astimezone(TEHRAN).date()) != 6
            assert not slot.overlaps(busy[0])
            assert slot.start >= now + scheduling.MIN_LEAD


def test_reminders_and_quiet_hours() -> None:
    start = datetime(2026, 10, 10, 12, 30, tzinfo=UTC)
    times = scheduling.reminder_times(start, now=NOW)
    assert times[0].astimezone(TEHRAN).hour == 18
    assert times[0].astimezone(TEHRAN).date() == date(2026, 10, 9)
    assert times[1] == start - timedelta(hours=1)
    assert scheduling.reminder_times(start, now=start) == []
    late = datetime(2026, 10, 8, 19, 0, tzinfo=UTC)
    assert scheduling.in_quiet_hours(late)
    allowed = scheduling.next_allowed(late)
    assert allowed.astimezone(TEHRAN).hour == 8
    assert allowed.astimezone(TEHRAN).date() == date(2026, 10, 9)
    early = datetime(2026, 10, 8, 2, 0, tzinfo=UTC)
    assert scheduling.next_allowed(early).astimezone(TEHRAN).date() == date(2026, 10, 8)
    assert scheduling.next_allowed(NOW) == NOW
    assert scheduling.in_quiet_hours(NOW, start="09:00", end="12:00")


def test_ics() -> None:
    slot = scheduling.Slot(
        datetime(2026, 10, 10, 12, 30, tzinfo=UTC), datetime(2026, 10, 10, 12, 50, tzinfo=UTC)
    )
    ics = scheduling.build_ics(
        uid="int_1",
        slot=slot,
        summary="مصاحبه, باریستا",
        description="خط۱\nخط۲",
        location="شیراز; زند",
        stamp=NOW,
    )
    assert "DTSTART:20261010T123000Z" in ics
    assert "SUMMARY:مصاحبه\\, باریستا" in ics
    assert "LOCATION:شیراز\\; زند" in ics
    assert "DESCRIPTION:خط۱\\nخط۲" in ics
    assert ics.endswith("\r\n")


def test_plans() -> None:
    assert plans.can_assess("free", 19)
    assert not plans.can_assess("free", 20)
    assert plans.can_assess("purchase", 299)
    assert not plans.can_collect(300)
    assert plans.expires_at("free", NOW) == NOW + timedelta(days=30)
    assert plans.expires_at("purchase", NOW) == NOW + timedelta(days=60)
    assert plans.expiry_warning_due(NOW + timedelta(days=6), NOW)
    assert not plans.expiry_warning_due(NOW + timedelta(days=8), NOW)
    assert plans.always_on_until(NOW, NOW) == NOW + timedelta(days=30)
    assert plans.always_on_until(NOW - timedelta(days=65), NOW) == NOW + timedelta(days=25)
    assert plans.refund_due(
        kind="purchase", started=NOW - timedelta(days=14), now=NOW, completed_conversations=0
    )
    assert not plans.refund_due(
        kind="free", started=NOW - timedelta(days=14), now=NOW, completed_conversations=0
    )
    assert plans.checkout_price("project") == 14_900_000
    assert plans.checkout_price("extension") == 7_450_000
    assert plans.quota("plus").concurrent_projects == 3
    assert "divar" not in plans.quota("free").channels


def test_messages() -> None:
    text = messages.render(
        "reject", tone="formal", name="Sara", business="Rezaei Cafe", role="Barista"
    )
    assert "review" in text
    assert text.startswith("Dear Sara,")
    assert "“Barista”" in text
    assert messages.render("ack", tone="unknown", name="Ali", business="x", role="y")
    custom = messages.render("ack", body="Hi {name}", name="Mina")
    assert custom == "Hi Mina"
    assert messages.validate_template("reject", "Sorry {name}") == ["missing:review"]
    assert "forbidden:score" in messages.validate_template(
        "reject", "Your score was low; write review"
    )
    assert messages.validate_template("reject", "Scoreboard aside, write review") == []
    assert messages.validate_template("ack", "{unknown}") == ["placeholders"]
    assert messages.validate_template("ack", "Thanks {name}") == []
    intro = messages.disclosure(
        business="Rezaei Cafe", owner="Mr Rezaei", privacy_url="https://niroo.resana.ai/privacy"
    )
    assert "AI assistant" in intro
    assert "“human”" in intro
    assert "money" in intro
    assert messages.owner_message("Mr Rezaei", "Hello").startswith("Message from Mr Rezaei:")


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("/start link_abc", commands.OwnerIntent.START),
        ("/new", commands.OwnerIntent.NEW_HIRE),
        ("/shortlist@niroo_bot", commands.OwnerIntent.SHORTLIST),
        ("یه صندوقدار دیگه هم می‌خوام", commands.OwnerIntent.NEW_HIRE),
        ("وضعیت باریستا چی شد؟", commands.OwnerIntent.STATUS),
        ("الان شورت لیست بده", commands.OwnerIntent.SHORTLIST),
        ("سارا رو گرفتم", commands.OwnerIntent.HIRE),
        ("دیگه کاندید نمی‌خوام", commands.OwnerIntent.STOP_COLLECTING),
        ("پروژه رو لغو کن", commands.OwnerIntent.CANCEL),
        ("فعلا صبر کن", commands.OwnerIntent.PAUSE),
        ("ادامه بده", commands.OwnerIntent.RESUME),
        ("شنبه و یکشنبه ۴ تا ۷", commands.OwnerIntent.HOURS),
        ("درسته", commands.OwnerIntent.YES),
        ("اصلاح", commands.OwnerIntent.NO),
        ("راهنما", commands.OwnerIntent.HELP),
        ("پروژه‌ها", commands.OwnerIntent.PROJECTS),
        ("تأییدها", commands.OwnerIntent.APPROVALS),
        ("نیرو لازم دارم", commands.OwnerIntent.NEW_HIRE),
        ("۱۵ میلیون", commands.OwnerIntent.ANSWER),
        ("I need another cashier", commands.OwnerIntent.NEW_HIRE),
        ("How’s the barista hire going?", commands.OwnerIntent.STATUS),
        ("Show me the shortlist", commands.OwnerIntent.SHORTLIST),
        ("I hired Sara", commands.OwnerIntent.HIRE),
        ("No more candidates", commands.OwnerIntent.STOP_COLLECTING),
        ("cancel", commands.OwnerIntent.CANCEL),
        ("Cancel the hire", commands.OwnerIntent.CANCEL),
        ("pause", commands.OwnerIntent.PAUSE),
        ("continue", commands.OwnerIntent.RESUME),
        ("I’m free Saturday and Sunday 4 to 7 pm", commands.OwnerIntent.HOURS),
        ("yes", commands.OwnerIntent.YES),
        ("help", commands.OwnerIntent.HELP),
        ("my projects", commands.OwnerIntent.PROJECTS),
        ("what needs my approval?", commands.OwnerIntent.APPROVALS),
        ("15 million", commands.OwnerIntent.ANSWER),
    ],
)
def test_owner_commands(text: str, intent: commands.OwnerIntent) -> None:
    assert commands.parse_owner(text).intent is intent


def test_owner_command_details() -> None:
    hire = commands.parse_owner("سارا رو گرفتم")
    assert commands.parse_owner("علی رو استخدام کن").slots == {"name": "علی"}
    assert hire.slots == {"name": "سارا"}
    assert hire.effectful
    assert commands.parse_owner("/start j_AB12").slots == {"payload": "j_AB12"}
    assert commands.parse_owner("/unknown").intent is commands.OwnerIntent.ANSWER
    assert commands.parse_owner("وضعیت", in_intake=True).intent is commands.OwnerIntent.ANSWER
    assert (
        commands.parse_owner("یه آشپز می‌خوام", in_intake=True).intent is commands.OwnerIntent.ANSWER
    )
    assert not commands.parse_owner("درسته").effectful
    assert commands.parse_owner("i hired sara").slots == {"name": "Sara"}
    assert commands.parse_owner("We went with Ali R.").slots == {"name": "Ali R."}
    assert commands.parse_owner("hire mina").slots == {"name": "Mina"}
    assert commands.parse_owner("continue", in_intake=True).intent is commands.OwnerIntent.ANSWER


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("انسان", commands.CandidateIntent.HUMAN),
        ("می‌خوام با صاحب کار حرف بزنم", commands.CandidateIntent.HUMAN),
        ("وضعیت", commands.CandidateIntent.STATUS),
        ("انصراف", commands.CandidateIntent.WITHDRAW),
        ("اطلاعاتم را پاک کن", commands.CandidateIntent.ERASE),
        ("/stop", commands.CandidateIntent.STOP),
        ("پیام نده", commands.CandidateIntent.STOP),
        ("بازبینی", commands.CandidateIntent.REVIEW),
        ("۳ سال سابقه دارم", commands.CandidateIntent.MESSAGE),
        ("Human", commands.CandidateIntent.HUMAN),
        ("I want to talk to the owner", commands.CandidateIntent.HUMAN),
        ("status", commands.CandidateIntent.STATUS),
        ("I want to withdraw", commands.CandidateIntent.WITHDRAW),
        ("please delete my data", commands.CandidateIntent.ERASE),
        ("STOP", commands.CandidateIntent.STOP),
        ("I'd like a human review", commands.CandidateIntent.REVIEW),
        ("I have 3 years of experience", commands.CandidateIntent.MESSAGE),
    ],
)
def test_candidate_commands(text: str, intent: commands.CandidateIntent) -> None:
    assert commands.parse_candidate(text) is intent
