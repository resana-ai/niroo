import asyncio
import json

from sqlalchemy import select

from niroo_api import schemas
from niroo_api.models import Candidate, CandidateQuestion, HireProject, JobAd, PendingAction
from niroo_api.services import approvals, hires, messaging, views
from niroo_api.services.context import Ctx, check_if_match, get_or_404
from niroo_common.integrations.llm import prompt
from niroo_common.problems import Problem
from niroo_common.telemetry import get_logger
from niroo_domain import ad as ad_rules
from niroo_domain import factsheet, screening
from niroo_domain.ad import AdOptions, Tone
from niroo_domain.autonomy import Power
from niroo_domain.intake import SalaryNeed, salary_label
from niroo_domain.states import HireState
from niroo_domain.text import similarity

log = get_logger("niroo.api.ads")


async def current(ctx: Ctx, hire: HireProject) -> JobAd:
    ad = await hires.latest_ad(ctx, hire.id)
    if ad is None:
        raise Problem(404, "not-found", "the ad is not drafted yet", state=hire.state)
    return ad


async def ad_out(ctx: Ctx, hire: HireProject, ad: JobAd) -> schemas.AdOut:
    sheet = factsheet.FactSheet.from_dict(ad.fact_sheet)
    variants = {
        k: ad_rules.Variant(ad_rules.Channel(k), v["title"], v["body"])
        for k, v in ad.variants.items()
    }
    check = ad_rules.check(sheet, variants)
    pa = await ctx.session.scalar(
        select(PendingAction).where(
            PendingAction.hire_id == hire.id,
            PendingAction.action == "publish",
            PendingAction.status == "pending",
        )
    )
    link = await hires.primary_link(ctx, hire)
    return schemas.AdOut(
        id=ad.id,
        hire_id=hire.id,
        version=ad.version,
        status=ad.status,
        fact_sheet=ad.fact_sheet,
        variants={
            k: schemas.Variant(title=v["title"], body=v["body"]) for k, v in ad.variants.items()
        },
        options=ad.options,
        screening_questions=[schemas.ScreeningQuestionIO(**q) for q in ad.screening_questions],
        approved_by=ad.approved_by,
        approved_at=ad.approved_at,
        created_at=ad.created_at,
        change_note=ad.change_note,
        checks=schemas.AdChecks(
            bias_flags=[
                schemas.BiasFlagOut(
                    attribute=f.attribute.value, span=f.span, alternative=f.alternative
                )
                for f in check.bias_flags
            ],
            abuse_risk=check.abuse.risk.value,
            abuse_reasons=[r.value for r in check.abuse.reasons],
        ),
        pending_action_id=pa.id if pa else None,
        public_url=hires.public_url(ctx, link.code),
    )


def _editable(hire: HireProject) -> None:
    if hire.state in {HireState.INTAKE, HireState.SALARY}:
        raise Problem(409, "invalid-state-transition", "finish intake first", state=hire.state)
    if hire.state in {HireState.COMPLETED, HireState.CANCELLED}:
        raise Problem(409, "hire-not-active", state=hire.state)


async def put(ctx: Ctx, hire: HireProject, body: schemas.AdPut, if_match: str | None) -> JobAd:
    ctx.require_power(Power.PROJECT)
    ad = await current(ctx, hire)
    check_if_match(if_match, ad.version)
    _editable(hire)
    sheet = None
    if body.fact_sheet:
        try:
            sheet = factsheet.FactSheet.from_dict({**ad.fact_sheet, **body.fact_sheet})
        except (TypeError, KeyError, ValueError) as exc:
            raise Problem(422, "validation-error", "fact_sheet fields are invalid") from exc
        low, high = sheet.salary_min_rial, sheet.salary_max_rial
        if low and high and low > high:
            raise Problem(422, "validation-error", "The lowest pay is more than the highest pay")
        paid = {"salary_min_rial", "salary_max_rial"} & set(body.fact_sheet)
        if paid and "salary_text" not in body.fact_sheet:
            # the ad, its answers and the approval card show the text, not the numbers
            sheet.salary_text = salary_label(
                SalaryNeed(low or high, high, sheet.salary_negotiable, sheet.insurance)
            )
    variants = (
        {k: {"title": v.title, "body": v.body} for k, v in body.variants.items()}
        if body.variants
        else None
    )
    new = await hires.draft_ad(
        ctx, hire, change_note=body.change_note or "Ad edited", sheet=sheet, variants=variants
    )
    await _reapprove(ctx, hire, new)
    return new


async def _reapprove(ctx: Ctx, hire: HireProject, ad: JobAd) -> None:
    if hire.state == HireState.AWAITING_PUBLISH_APPROVAL:
        hires.transition(hire, HireState.AD_DRAFT)
    await hires.request_publish(ctx, hire, ad)


async def regenerate(ctx: Ctx, hire: HireProject, instruction: str) -> JobAd:
    ctx.require_power(Power.PROJECT)
    ad = await current(ctx, hire)
    _editable(hire)
    current_options = AdOptions(
        tone=Tone(ad.options.get("tone", "friendly")),
        short=ad.options.get("short", False),
        show_salary=ad.options.get("show_salary", True),
    )
    request = ad_rules.parse_rewrite(instruction, current_options)
    if not request.understood:
        variants = await _ai_rewrite(ctx, ad, instruction)
        if variants is None:
            raise Problem(
                422,
                "validation-error",
                "I didn't understand that instruction; try something like “make it shorter” or “more formal”.",
            )
        new = await hires.draft_ad(
            ctx,
            hire,
            change_note=f"Rewrite: {instruction[:60]}",
            options=current_options,
            sheet=factsheet.FactSheet.from_dict(ad.fact_sheet),
            variants=variants,
        )
        await _reapprove(ctx, hire, new)
        return new
    sheet = factsheet.FactSheet.from_dict(ad.fact_sheet)
    sheet.show_salary = request.options.show_salary
    new = await hires.draft_ad(
        ctx, hire, change_note=f"Rewrite: {instruction[:60]}", options=request.options, sheet=sheet
    )
    await _reapprove(ctx, hire, new)
    return new


async def _ai_rewrite(ctx: Ctx, ad: JobAd, instruction: str) -> dict[str, dict[str, str]] | None:
    if not ctx.rt.ai.available or not ad.variants:
        return None
    sheet = factsheet.FactSheet.from_dict(ad.fact_sheet)
    writer = prompt("ad_writer")

    async def rewrite(key: str, variant: dict[str, str]) -> ad_rules.Variant | None:
        current_variant = ad_rules.Variant(ad_rules.Channel(key), variant["title"], variant["body"])
        problems: list[str] = []
        for _ in range(2):
            data = await ctx.rt.ai.json(
                writer,
                json.dumps(
                    {
                        "facts": sheet.to_dict(),
                        "channel": key,
                        "limit": ad_rules.LIMITS[current_variant.channel],
                        "title_limit": ad_rules.DIVAR_TITLE_LIMIT
                        if current_variant.channel is ad_rules.Channel.DIVAR
                        else 120,
                        "title": current_variant.title,
                        "body": current_variant.body,
                        "instruction": instruction,
                        "problems": problems,
                    },
                    ensure_ascii=False,
                ),
            )
            if data is None:
                return None
            title, body = str(data.get("title", "")), str(data.get("body", ""))
            problems = ad_rules.rewrite_problems(current_variant, title, body, sheet)
            if not problems:
                return ad_rules.Variant(current_variant.channel, title.strip(), body.strip())
        log.info("ad.rewrite_rejected", channel=key, problems=problems)
        return None

    keys = list(ad.variants)
    results = await asyncio.gather(*(rewrite(k, ad.variants[k]) for k in keys))
    if any(r is None for r in results):
        return None
    return {k: {"title": r.title, "body": r.body} for k, r in zip(keys, results, strict=True) if r}


async def approve(ctx: Ctx, hire: HireProject) -> PendingAction:
    if not ctx.actor.human:
        raise Problem(403, "requires-human", "Only the owner or an approver can publish the ad.")
    ctx.require_power(Power.PUBLISH)
    pa = await ctx.session.scalar(
        select(PendingAction).where(
            PendingAction.hire_id == hire.id,
            PendingAction.action == "publish",
            PendingAction.status == "pending",
        )
    )
    if pa is None:
        if hire.state not in {HireState.AD_DRAFT, HireState.AWAITING_PUBLISH_APPROVAL}:
            raise Problem(409, "invalid-state-transition", "nothing to approve", state=hire.state)
        pa = await hires.request_publish(ctx, hire, await current(ctx, hire))
    await approvals.decide(ctx, pa, "approve", None)
    return pa


async def versions(ctx: Ctx, hire: HireProject) -> list[schemas.AdVersionOut]:
    rows = (
        await ctx.session.scalars(
            select(JobAd).where(JobAd.hire_id == hire.id).order_by(JobAd.version.desc())
        )
    ).all()
    return [
        schemas.AdVersionOut(
            id=r.id,
            version=r.version,
            status=r.status,
            change_note=r.change_note,
            approved_at=r.approved_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def questions(ctx: Ctx, hire: HireProject) -> schemas.QuestionsOut:
    ad = await current(ctx, hire)
    return schemas.QuestionsOut(
        items=[schemas.ScreeningQuestionIO(**q) for q in ad.screening_questions],
        ad_version=ad.version,
        needs_approval=ad.status == "draft",
    )


async def put_questions(
    ctx: Ctx, hire: HireProject, items: list[schemas.ScreeningQuestionIO]
) -> schemas.QuestionsOut:
    ctx.require_power(Power.PROJECT)
    _editable(hire)
    specs = [
        screening.QuestionSpec.from_dict({**q.model_dump(), "order": i})
        for i, q in enumerate(items, start=1)
    ]
    problems = screening.validate(specs)
    if problems:
        code = (
            "discriminatory-request"
            if any(p.code == "discriminatory-request" for p in problems)
            else "validation-error"
        )
        raise Problem(
            422,
            code,
            "; ".join(p.detail for p in problems),
            problems=[{"code": p.code, "detail": p.detail} for p in problems],
        )
    ad = await current(ctx, hire)
    new = await hires.draft_ad(
        ctx,
        hire,
        change_note="Screening questions edited",
        sheet=factsheet.FactSheet.from_dict(ad.fact_sheet),
        questions=specs,
    )
    await _reapprove(ctx, hire, new)
    return await questions(ctx, hire)


async def candidate_questions(ctx: Ctx, hire: HireProject) -> list[schemas.CandidateQuestionOut]:
    rows = (
        await ctx.session.execute(
            select(CandidateQuestion, Candidate.display_name)
            .join(Candidate, Candidate.id == CandidateQuestion.candidate_id)
            .where(CandidateQuestion.hire_id == hire.id)
            .order_by(CandidateQuestion.created_at.desc())
        )
    ).all()
    return [question_out(q, name) for q, name in rows]


def question_out(q: CandidateQuestion, name: str) -> schemas.CandidateQuestionOut:
    return schemas.CandidateQuestionOut(
        id=q.id,
        candidate_id=q.candidate_id,
        display_name=name or views.DEFAULT_NAME,
        text=q.text,
        status=q.status,
        answer=q.answer,
        asked_count=q.asked_count,
        created_at=q.created_at,
    )


async def answer_question(
    ctx: Ctx, question: CandidateQuestion, body: schemas.CandidateQuestionAnswer
) -> CandidateQuestion:
    ctx.require_power(Power.PROJECT)
    hire = await hires.load(ctx, question.hire_id)
    question.status = "answered"
    question.answer = body.answer
    question.answered_at = ctx.now
    similar = (
        await ctx.session.scalars(
            select(CandidateQuestion).where(
                CandidateQuestion.hire_id == hire.id,
                CandidateQuestion.status == "pending_owner",
                CandidateQuestion.id != question.id,
            )
        )
    ).all()
    targets = [
        question,
        *[q for q in similar if similarity(q.text, question.text) >= factsheet.SIMILAR_QUESTION],
    ]
    for q in targets:
        q.status = "answered"
        q.answer = body.answer
        q.answered_at = ctx.now
        candidate = await ctx.session.get(Candidate, q.candidate_id)
        if candidate is not None:
            await messaging.to_candidate(
                ctx,
                candidate,
                kind="faq_answer",
                text=f"The employer's answer to your question “{q.text}”: {body.answer}",
            )
    if body.add_to_fact_sheet:
        ad = await current(ctx, hire)
        sheet = factsheet.FactSheet.from_dict(ad.fact_sheet).with_extra(question.text, body.answer)
        new = await hires.draft_ad(
            ctx, hire, change_note="Answer added to the fact sheet", sheet=sheet
        )
        question.added_to_fact_sheet = True
        await _reapprove(ctx, hire, new)
    await ctx.log(
        "question_answered",
        f"Candidate question answered: “{question.text[:40]}”",
        hire_id=hire.id,
    )
    return question


async def load_question(ctx: Ctx, question_id: str) -> CandidateQuestion:
    question = await get_or_404(ctx.session, CandidateQuestion, question_id, label="question")
    return question


async def propose_answer(
    ctx: Ctx, question: CandidateQuestion, body: schemas.CandidateQuestionAnswer
) -> PendingAction:
    if question.status != "pending_owner":
        raise Problem(409, "invalid-state-transition", "this question is already answered")
    hire = await hires.load(ctx, question.hire_id)
    return await approvals.open_action(
        ctx,
        action="answer_question",
        hire_id=hire.id,
        summary=f"Answer “{question.text[:120]}”: {body.answer[:200]}",
        payload={
            "question_id": question.id,
            "question": question.text,
            "answer": body.answer,
            "add_to_fact_sheet": body.add_to_fact_sheet,
        },
        supersede=False,
        exclusive=False,
    )


@approvals.executor("answer_question")
async def _answer_approved(ctx: Ctx, pa: PendingAction) -> None:
    question = await load_question(ctx, str(pa.payload["question_id"]))
    if question.status != "pending_owner":
        return
    await answer_question(
        ctx,
        question,
        schemas.CandidateQuestionAnswer(
            answer=str(pa.payload["answer"]),
            add_to_fact_sheet=bool(pa.payload.get("add_to_fact_sheet")),
        ),
    )
