import pytest

from niroo_domain import intake
from niroo_domain.catalog import Industry, find_city, find_role

STORY = "I need an experienced barista for the evening shift in Shiraz, Zand Street"
STORY_FA = "یه باریستای باتجربه برای شیفت عصر می‌خوام، شیراز، خیابان زند"


def test_spec_example_understanding() -> None:
    state, understanding = intake.start(STORY)
    assert understanding.understood() == {
        "role_title": "Barista",
        "shift": "evening",
        "city": "Shiraz",
        "area": "Zand Street",
        "experienced": True,
    }
    assert state.current == "hours"
    assert intake.QUESTIONS[state.current].text == "Which days, and from what time to what time?"
    assert state.questions_left == 3
    assert state.needs.industry == Industry.CAFE_RESTAURANT
    assert state.needs.skill_key == "espresso"
    assert state.needs.skill_question == "Have you worked with an espresso machine?"


def test_persian_requests_are_still_understood_and_answered_in_english() -> None:
    state, understanding = intake.start(STORY_FA)
    understood = understanding.understood()
    assert understood["role_title"] == "Barista"
    assert understood["city"] == "Shiraz"
    assert understood["shift"] == "evening"
    assert state.current == "hours"
    assert intake.answer(state, "شنبه تا چهارشنبه ۴ تا ۱۰ شب").accepted
    assert state.needs.schedule.label() == "Saturday to Wednesday, 16:00–22:00"


def test_full_story_needs_at_most_five_questions() -> None:
    state, _ = intake.start(STORY)
    answers = {
        "hours": "Saturday to Wednesday, 4 to 10 pm",
        "salary": "15 to 18 million toman with insurance",
        "experience": "at least 2 years",
    }
    while state.current:
        outcome = intake.answer(state, answers[state.current])
        assert outcome.accepted
    assert state.done
    assert len(state.asked) <= intake.MAX_QUESTIONS
    needs = state.needs
    assert needs.schedule.days == [0, 1, 2, 3, 4]
    assert (needs.schedule.start, needs.schedule.end) == ("16:00", "22:00")
    assert needs.salary.min_rial == 150_000_000
    assert needs.salary.max_rial == 180_000_000
    assert needs.salary.insurance is True
    assert needs.experience_min_years == 2
    assert needs.start == intake.ASAP
    rows = dict(intake.summary(needs))
    assert rows["Pay"] == "15–18M toman, with insurance"
    assert rows["Experience"] == "At least 2 years of experience"
    assert rows["Location"] == "Shiraz, Zand Street"


def test_round_trip_state() -> None:
    state, _ = intake.start(STORY)
    state.remember("owner", STORY)
    state.remember("niroo", "Which days?", "warning")
    state.remember("niroo", "   ")
    clone = intake.IntakeState.from_dict(state.to_dict())
    assert clone.to_dict() == state.to_dict()
    assert [line["author"] for line in clone.log] == ["owner", "niroo"]
    assert clone.log[1]["tone"] == "warning"
    assert intake.HireNeeds.from_dict({}).headcount == 1


def test_discriminatory_request_is_refused_and_not_stored() -> None:
    state, understanding = intake.start(
        "I need a sales associate for my shop in Tehran, female only, under 25 years old"
    )
    attributes = {f.attribute.value for f in understanding.flags}
    assert attributes == {"gender", "age"}
    assert state.refused
    assert not any("female" in r.lower() for r in state.needs.must_have)
    assert state.needs.role_title == "Sales associate"
    assert state.needs.city == "Tehran"


def test_ambiguous_answer_gets_one_follow_up_then_moves_on() -> None:
    state, _ = intake.start(STORY)
    first = intake.answer(state, "I don't know")
    assert not first.accepted
    assert first.follow_up == intake.FOLLOW_UPS["hours"]
    assert state.current == "hours"
    second = intake.answer(state, "still not sure")
    assert second.accepted
    assert state.current == "salary"
    assert state.needs.schedule.days


def test_answer_can_fill_other_fields() -> None:
    state, _ = intake.start("I need a cashier for my shop in Karaj")
    assert state.current == "hours"
    intake.answer(state, "every day 9 to 5, salary 12 million, asap")
    assert state.needs.salary.min_rial == 120_000_000
    assert state.needs.start == intake.ASAP
    assert state.current == "experience"


def test_unknown_role_asks_role_first() -> None:
    state, _ = intake.start("Hi, I need some help at work")
    assert state.current == "role"
    outcome = intake.answer(state, "a cook")
    assert outcome.accepted
    assert state.needs.role_title == "Cook"


def test_generic_role_is_kept_verbatim() -> None:
    english = find_role("We are looking for a swimming coach for the summer")
    assert english is not None
    assert english.role is None
    assert english.title == "Swimming coach"
    persian = find_role("یه مربی شنا می‌خوام")
    assert persian is not None
    assert persian.title == "مربی شنا"


def test_headcount_and_employment_type() -> None:
    _, understanding = intake.start("I need two waiters for a restaurant in Tehran, part-time")
    assert understanding.needs.headcount == 2
    assert understanding.needs.schedule.employment_type == "part_time"
    assert understanding.understood()["headcount"] == 2
    _, three = intake.start("We need 3 people as general workers for the workshop")
    assert three.needs.headcount == 3
    _, persian = intake.start("دو تا گارسون برای رستوران تهران لازم دارم")
    assert persian.needs.headcount == 2


def test_salary_parsing_variants() -> None:
    negotiable = intake.parse_salary("salary is negotiable, no insurance")
    assert negotiable is not None
    assert negotiable.negotiable
    assert negotiable.insurance is False
    assert intake.salary_label(negotiable) == "Negotiable, no insurance"
    assert intake.parse_salary("from 2 to 6") is None
    single = intake.parse_salary("20 million", require_context=False)
    assert single is not None
    assert single.max_rial is None
    assert intake.salary_label(single) == "20M toman"
    short = intake.parse_salary("pay is 20m a month, insured")
    assert short is not None
    assert short.min_rial == 200_000_000
    assert short.insurance is True
    assert intake.salary_label(intake.SalaryNeed()) == "Not stated"
    persian = intake.parse_salary("حقوق توافقی، بیمه نداره")
    assert persian is not None
    assert persian.negotiable
    assert persian.insurance is False


def test_experience_parsing() -> None:
    assert intake.parse_experience("6 months of experience", answer=True) == (0.5, False)
    assert intake.parse_experience("no experience needed", answer=True)[0] == 0.0
    assert intake.parse_experience("entry level is fine")[0] == 0.0
    assert intake.parse_experience("three", answer=True)[0] == 3
    assert intake.parse_experience("an experienced cook with 4 years of experience") == (4, True)
    assert intake.parse_experience("hello")[0] is None
    assert intake.parse_experience("۶ ماه سابقه", answer=True) == (0.5, False)
    assert intake.experience_label(0.5) == "At least 6 months of experience"
    assert intake.experience_label(1) == "At least 1 year of experience"
    assert intake.experience_label(None) == "No experience needed"


def test_area_parsing() -> None:
    assert intake.parse_area("We are on Valiasr Street") == "Valiasr Street"
    assert intake.parse_area("near Tajrish bazaar, for weekends") == "Tajrish Bazaar"
    assert intake.parse_area("close to Azadi Tower") == "near Azadi Tower"
    assert intake.parse_area("Zand", answer=True) == "Zand"
    assert intake.parse_area("in Shiraz, Maali Abad", answer=True) == "Maali Abad"
    assert intake.parse_area("محله‌ی ستارخان کار می‌کنیم") is not None
    assert intake.parse_area("hello") is None


def test_area_answer_updates_city() -> None:
    state, _ = intake.start(
        "I need a receptionist for a clinic, 9 to 1, Saturday to Wednesday, salary 10 million, no experience needed"
    )
    assert state.current == "area"
    intake.answer(state, "Isfahan, Chaharbagh Street")
    assert state.needs.city == "Isfahan"
    assert state.needs.area == "Chaharbagh Street"


def test_schedule_labels() -> None:
    schedule = intake.parse_schedule("Saturday, Monday and Wednesday 8 to 12 in the morning")
    assert schedule.label() == "Saturday, Monday and Wednesday, 08:00–12:00"
    assert schedule.shift == "morning"
    night = intake.parse_schedule("night shift")
    assert night.label() == "night shift"
    assert not night.complete
    assert intake.days_label([0, 1, 2]) == "Saturday to Monday"
    assert intake.days_label([0, 2]) == "Saturday and Monday"
    assert intake.days_label([3]) == "Tuesday"


def test_startup_template_asks_start_date() -> None:
    state, _ = intake.start("We need a frontend developer for our startup in Tehran")
    plan = intake.plan(state)
    assert "start" in plan
    assert state.needs.industry == Industry.STARTUP


def test_city_lookup() -> None:
    city = find_city("Bandar Abbas")
    assert city is not None
    assert city.province == "Hormozgan"
    persian = find_city("بندر عباس")
    assert persian is not None
    assert persian.name == "Bandar Abbas"
    assert find_city("Nowhere") is None


def test_raw_acceptance_paths() -> None:
    needs = intake.HireNeeds()
    for question in ("role", "start", "area", "experience", "salary", "hours"):
        intake._accept_raw(needs, question, "something")
    assert needs.role_title == "something"
    assert needs.salary.negotiable
    assert needs.schedule.days


def test_role_answer_rejects_nonsense() -> None:
    state, _ = intake.start("I need some help")
    outcome = intake.answer(state, "??")
    assert not outcome.accepted


def test_start_answer() -> None:
    state, _ = intake.start(
        "I need a developer in Tehran, remote, 10 to 18 Saturday to Wednesday, salary 40 million, 2 years of experience, Valiasr Street"
    )
    assert state.current == "start"
    intake.answer(state, "from the first of November")
    assert state.needs.start == "from the first of November"
    assert state.done


def extraction(**fields: object) -> dict[str, object]:
    base: dict[str, object] = {
        "role_title": None,
        "headcount": None,
        "city": None,
        "area": None,
        "days": [],
        "start_time": None,
        "end_time": None,
        "shift": None,
        "employment": None,
        "salary_min_toman": None,
        "salary_max_toman": None,
        "salary_negotiable": None,
        "accepts_suggestion": False,
        "insurance": None,
        "experience_min_years": None,
        "start": None,
        "must_have": [],
        "nice_to_have": [],
        "sensitive_requests": [],
        "language": "en",
    }
    base.update(fields)
    return base


def test_ai_extraction_fills_gaps_rules_miss() -> None:
    state, understanding = intake.start(
        "Looking for folks to pull shots at our place, evenings, around 15-18 mil, insured",
        business_city="Shiraz",
        industry="cafe_restaurant",
        extraction=extraction(
            role_title="Barista",
            headcount=2,
            city="Shiraz",
            area="Zand street",
            days=[0, 1, 2, 3, 4],
            start_time="16:00",
            end_time="22:00",
            shift="evening",
            salary_min_toman=18_000_000,
            salary_max_toman=15_000_000,
            insurance=True,
            must_have=["espresso machine experience"],
        ),
    )
    needs = state.needs
    assert needs.role_title == "Barista"
    assert needs.headcount == 2
    assert needs.schedule.start == "16:00"
    assert needs.salary.min_rial == 150_000_000
    assert needs.salary.max_rial == 180_000_000
    assert needs.salary.insurance is True
    assert needs.must_have == ["espresso machine experience"]
    assert state.current == "experience"
    assert understanding.understood()["role_title"] == "Barista"


def test_ai_extraction_is_validated_and_never_overrides_the_owner() -> None:
    state, _ = intake.start("I need a barista for the evening shift in Shiraz")
    intake.apply_extraction(
        state,
        extraction(
            role_title="Sales associate",
            days=[9, -1],
            start_time="25:00",
            end_time="xx",
            salary_min_toman=-5,
            experience_min_years=120,
            must_have=["male only", "Espresso machine experience"],
            sensitive_requests=[
                {"attribute": "gender", "span": "male only"},
                {"attribute": "height", "span": "tall"},
            ],
        ),
    )
    assert state.needs.role_title == "Barista"
    assert state.needs.schedule.days == []
    assert state.needs.schedule.start is None
    assert not state.needs.salary.known
    assert state.needs.experience_min_years is None
    assert state.needs.must_have == ["Espresso machine experience"]
    assert [r["attribute"] for r in state.refused] == ["gender"]
    assert state.refused[0]["alternative"].startswith("Able to lift")


def test_ai_extraction_accepts_answers_rules_cannot_parse() -> None:
    state, _ = intake.start(STORY)
    assert state.current == "hours"
    outcome = intake.answer(
        state,
        "the usual cafe hours on working days",
        extraction=extraction(days=[0, 1, 2, 3, 4], start_time="16:00", end_time="22:00"),
    )
    assert outcome.accepted
    assert state.needs.schedule.end == "22:00"
    assert state.current == "salary"


def test_hours_with_exclusions_noon_and_number_words() -> None:
    schedule = intake.parse_schedule("from noon to eight pm, every day except Friday")
    assert schedule.days == [0, 1, 2, 3, 4, 5]
    assert (schedule.start, schedule.end, schedule.shift) == ("12:00", "20:00", "evening")
    morning = intake.parse_schedule("Saturday to Thursday except Monday, 8 am to noon")
    assert morning.days == [0, 1, 3, 4, 5]
    assert (morning.start, morning.end, morning.shift) == ("08:00", "12:00", "morning")
    nights = intake.parse_schedule("every day but Fridays, from 4 to 10 pm")
    assert nights.days == [0, 1, 2, 3, 4, 5]
    assert (nights.start, nights.end) == ("16:00", "22:00")
    afternoon = intake.parse_schedule("afternoons 2 to 5")
    assert (afternoon.start, afternoon.end) == ("14:00", "17:00")
    persian = intake.parse_schedule("از ظهر تا ساعت هشت شب، همه‌ی روزها جز جمعه")
    assert persian.days == [0, 1, 2, 3, 4, 5]
    assert (persian.start, persian.end) == ("12:00", "20:00")
    assert intake.parse_schedule("night shift").shift == "night"


def test_vague_answers_are_followed_up_once_then_kept_as_said() -> None:
    state, _ = intake.start("We need a florist")
    assert state.needs.role_title == "Florist"
    first = intake.answer(state, "whenever")
    assert not first.accepted
    assert first.follow_up == intake.FOLLOW_UPS["hours"]
    for question, reply in (
        ("hours", "whenever"),
        ("salary", "we'll talk"),
        ("salary", "we'll talk"),
    ):
        assert state.current == question
        intake.answer(state, reply)
    assert state.needs.schedule.days == [0, 1, 2, 3, 4, 5]
    assert state.needs.salary.negotiable


def test_role_survives_inside_a_refused_phrase() -> None:
    persian, _ = intake.start("یه فروشنده خانم زیر ۲۵ سال برای مغازه‌ی لباس می‌خوام")
    assert persian.needs.role_title == "Sales associate"
    english, _ = intake.start("I need two female sales assistants under 30")
    assert english.needs.role_title == "Sales associate"
    assert english.needs.headcount == 2
    assert {r["span"] for r in english.refused} == {"female", "under 30"}


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("Friday and Thursday 6 pm to midnight", "18:00", "00:00"),
        ("Sunday to Thursday 10 pm to 6 am", "22:00", "06:00"),
    ],
)
def test_late_and_overnight_shifts(text: str, start: str, end: str) -> None:
    schedule = intake.parse_schedule(text)
    assert (schedule.start, schedule.end) == (start, end)


def test_clock_times_and_articles_are_never_pay() -> None:
    salary = intake.parse_salary("a cook Saturday to Wednesday 8 am to 4 pm, with insurance")
    assert salary is not None
    assert salary.insurance is True
    assert salary.min_rial is None
    persian = intake.parse_salary("یه آشپز برای شنبه تا چهارشنبه ۸ صبح تا ۴ عصر با بیمه")
    assert persian is not None
    assert persian.min_rial is None
    assert intake.parse_experience("a cook, 20 million, at least 3 years") == (3.0, False)


def test_an_english_area_from_the_model_replaces_a_persian_one() -> None:
    state, _ = intake.start(STORY_FA, extraction={"area": "Zand Street"})
    assert state.needs.area == "Zand Street"
    kept, _ = intake.start(STORY, extraction={"area": "خیابان زند"})
    assert kept.needs.area == "Zand Street"
