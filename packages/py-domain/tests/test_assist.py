from niroo_domain import assist


def test_a_number_must_be_on_the_page() -> None:
    allowed = assist.allowed_numbers(
        {"applied": 24, "screened": 12, "share": 0.5, "names": ["Sara", "Ali", "Mina"]}, "Insights"
    )
    assert assist.supported("12 of 24 applicants were screened, which is 50%", allowed)
    assert assist.supported("Three people; the list has 3 names", allowed)
    assert not assist.supported("30 applicants were screened", allowed)
    assert assist.supported("۲۴ نفر درخواست دادند", allowed)


def test_a_model_answer_is_cut_to_the_contract() -> None:
    allowed = assist.allowed_numbers({"applied": 24, "screened": 12})
    out = assist.checked(
        {
            "headline": "Half of the 24 applicants were screened",
            "points": [
                {"text": "Risk: 12 people still wait", "tone": "risk"},
                {"text": "99 people were hired", "tone": "good"},
                {"text": "Screening keeps up", "tone": "sparkly"},
                *[{"text": f"another point {word}", "tone": "neutral"} for word in "abcdefg"],
            ],
            "label": {"value": "made_up", "confidence": 0.9, "rationale": "because"},
            "actions": [
                {"label": "Screen the rest", "prompt": "Screen the 12 people who wait"},
                {"label": "", "prompt": "no label"},
                {"label": "Invent", "prompt": "Invite 77 more people"},
            ],
            "draft": "ignored outside the draft task",
        },
        task="summarize",
        labels=[],
        allowed=allowed,
    )
    assert out is not None
    assert out["headline"] == "Half of the 24 applicants were screened"
    assert out["points"][0] == {"text": "12 people still wait", "tone": "risk"}
    assert out["points"][1] == {"text": "Screening keeps up", "tone": "neutral"}
    assert len(out["points"]) == assist.MAX_POINTS
    assert out["label"] is None
    assert out["actions"] == [
        {"label": "Screen the rest", "prompt": "Screen the 12 people who wait"}
    ]
    assert out["draft"] is None


def test_an_answer_with_an_invented_number_in_the_headline_is_refused() -> None:
    allowed = assist.allowed_numbers({"applied": 24})
    assert (
        assist.checked(
            {"headline": "40 people applied", "points": []},
            task="summarize",
            labels=[],
            allowed=allowed,
        )
        is None
    )
    assert (
        assist.checked({"headline": "", "points": []}, task="summarize", labels=[], allowed=allowed)
        is None
    )
    assert (
        assist.checked(
            {"headline": "A note", "draft": None}, task="draft", labels=[], allowed=allowed
        )
        is None
    )


def test_classify_keeps_only_a_given_label() -> None:
    out = assist.checked(
        {
            "headline": "Shortlist is ready",
            "label": {"value": "ready", "confidence": 3, "rationale": "Five strong people"},
        },
        task="classify",
        labels=["ready", "waiting"],
        allowed=assist.allowed_numbers({"strong": 5}),
    )
    assert out is not None
    assert out["label"] == {"value": "ready", "confidence": 1.0, "rationale": "Five strong people"}


def test_the_plain_answer_uses_the_pages_own_short_fields() -> None:
    out = assist.plain(
        title=None,
        surface="hire.shortlist",
        context={"strong": 5, "open": True, "city": "Shiraz", "notes": "x" * 200, "rows": [1, 2]},
    )
    assert out["headline"] == "Hire shortlist"
    assert out["points"] == [
        {"text": "Strong: 5", "tone": "neutral"},
        {"text": "Open: yes", "tone": "neutral"},
        {"text": "City: Shiraz", "tone": "neutral"},
    ]
    assert out["label"] is None
    assert out["actions"] == []
    assert out["draft"] is None


def test_every_item_comes_back_once_and_in_order() -> None:
    rows = assist.sorted_items(
        {
            "items": [
                {"n": 2, "label": "question", "confidence": 0.8, "rationale": "Asks about pay"},
                {"n": 1, "label": "made_up", "confidence": 0.9, "rationale": "nothing"},
                {"n": 2, "label": "other", "confidence": 0.1, "rationale": "a repeat"},
            ]
        },
        ids=["a", "b", "c"],
        labels=["question", "other"],
    )
    assert rows == [
        {"id": "a", "label": None, "confidence": 0.0, "rationale": ""},
        {"id": "b", "label": "question", "confidence": 0.8, "rationale": "Asks about pay"},
        {"id": "c", "label": None, "confidence": 0.0, "rationale": ""},
    ]
    assert assist.unsorted(["a"]) == [
        {"id": "a", "label": None, "confidence": 0.0, "rationale": ""}
    ]
