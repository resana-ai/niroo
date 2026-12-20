import json
import re
from typing import Any

from niroo_agent.niroo import problem_detail
from niroo_agent.replies import Buttons, Out, TurnResult
from niroo_agent.runtime import Runtime
from niroo_agent.turns import TurnIn
from niroo_common.integrations.llm import prompt
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_domain import disclosures, factsheet, messages, screening
from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_domain.commands import CandidateIntent, parse_candidate
from niroo_domain.screening import QType, QuestionSpec
from niroo_domain.states import CANDIDATE_STATUS_TEXT
from niroo_domain.text import find_phone, loose

ASK_ANYTHING = "Feel free to ask anything about the job."
ASK_NAME = "What's your full name?"
WELCOME_BACK = "Welcome back! Let's pick up where we left off."
DONE = f"Your answers are all in. {ASK_ANYTHING}"
FACTS_ONLY = "No problem, I won't process any answers. Here are the job details:"
UNAVAILABLE = "Things are a little busy right now. Please message me again in a few minutes."
NO_FACT = "That isn't covered in the job details."
_NAME = re.compile(r"^[\w‌ '.-]{2,60}$")
_NAME_INTRO = re.compile(
    r"^(?:(?:hi|hello|hey)(?: there)?[\s,!.]+)?(?:(?:my name is|my name's|i am|i'm|this is|it's|it is)\s+)?",
    re.IGNORECASE,
)
_ID_DOCUMENT = re.compile(
    r"کارت ملی|مدرک شناسایی"
    r"|\b(?:national id|id card|identity card|identity document|id document|passport|photo id)s?\b"
)


class CandidateTurn:
    def __init__(self, rt: Runtime, turn: TurnIn) -> None:
        self.rt = rt
        self.turn = turn
        self.biz = turn.business_id or ""
        self.cid = turn.candidate_id or ""
        self.out: list[Out] = []
        self.data: dict[str, Any] = {}

    def add(self, text: str, buttons: Buttons | None = None) -> None:
        if text or buttons:
            self.out.append(Out(text, buttons or []))

    async def run(self) -> TurnResult:
        try:
            self.data = await self.rt.api.get(
                f"/candidates/{seg(self.cid)}/context", business=self.biz
            )
            if self.turn.text:
                await self.transcript("in", self.turn.text)
            if self.turn.action:
                await self.on_action(self.turn.action)
            else:
                await self.on_text(self.turn.text.strip())
            for message in self.out:
                await self.transcript("out", message.text)
        except PlatformUnavailable:
            self.out = [Out(UNAVAILABLE)]
        except PlatformError as exc:
            self.out = [Out(problem_detail(exc) or UNAVAILABLE)]
        return TurnResult(self.out, {})

    async def transcript(self, direction: str, text: str) -> None:
        if text:
            await self.rt.api.post(
                f"/candidates/{seg(self.cid)}/transcript",
                business=self.biz,
                json={
                    "direction": direction,
                    "text": text,
                    "from_voice": self.turn.from_voice and direction == "in",
                },
            )

    @property
    def step(self) -> str:
        return str(self.data["session"]["step"])

    @property
    def sheet(self) -> factsheet.FactSheet:
        return factsheet.FactSheet.from_dict(self.data.get("fact_sheet") or {})

    @property
    def specs(self) -> list[QuestionSpec]:
        return sorted(
            (QuestionSpec.from_dict(q) for q in self.data.get("questions") or []),
            key=lambda q: q.order,
        )

    def current_spec(self) -> QuestionSpec | None:
        index = int(self.data["session"]["current_index"])
        specs = self.specs
        return specs[index] if index < len(specs) else None

    async def on_action(self, action: str) -> None:
        kind, _, rest = action.partition(":")
        match kind:
            case "start":
                await self.greet()
            case "consent":
                await self.consent(rest == "yes")
            case "ans":
                await self.on_text(rest)
            case _:
                await self.greet()

    async def greet(self) -> None:
        step = self.step
        if step == "consent":
            self.disclose()
        elif step == "facts_only":
            self.add(self.sheet.text())
        elif step == "name":
            self.add(WELCOME_BACK)
            self.add(ASK_NAME)
        elif step == "questions":
            self.add(WELCOME_BACK)
            self.ask_current()
        else:
            self.add(DONE)

    def disclose(self) -> None:
        business = self.data["business"]
        self.add(
            messages.disclosure(
                business=business["name"],
                owner=business["owner_name"],
                privacy_url=self.data["privacy_url"],
            )
        )
        self.add(
            f"About the “{self.data['hire']['role_title']}” job:\n{messages.CONSENT}",
            [
                [
                    {"text": messages.CONSENT_YES, "data": "consent:yes"},
                    {"text": messages.CONSENT_NO, "data": "consent:no"},
                ]
            ],
        )

    async def consent(self, granted: bool) -> None:
        result = await self.rt.api.post(
            f"/candidates/{seg(self.cid)}/consent", business=self.biz, json={"granted": granted}
        )
        self.data["session"]["step"] = result["step"]
        if not granted:
            self.add(FACTS_ONLY)
            self.add(self.sheet.text())
            return
        await self.next_step()

    async def next_step(self) -> None:
        if self.step == "name":
            self.add(ASK_NAME)
        elif self.step == "questions":
            if self.current_spec() is None:
                await self.complete()
            else:
                self.ask_current()

    def ask_current(self) -> None:
        spec = self.current_spec()
        if spec is None:
            return
        total = len(self.specs)
        index = int(self.data["session"]["current_index"]) + 1
        prefix = f"({index} of {total}) "
        self.add(prefix + spec.text, question_buttons(spec))

    async def on_text(self, text: str) -> None:
        if not text:
            await self.greet()
            return
        intent = parse_candidate(text)
        if intent is not CandidateIntent.MESSAGE:
            await self.command(intent, text)
            return
        step = self.step
        if step == "consent":
            if factsheet.is_question(text):
                await self.faq(text, ask_owner=False)
            self.disclose()
        elif step == "facts_only":
            await self.faq(text, ask_owner=False)
        elif step == "name":
            await self.set_name(text)
        elif step == "questions":
            await self.answer(text)
        else:
            if factsheet.is_question(text):
                await self.faq_or_owner(text)
            else:
                status = str(self.data["candidate"]["status"])
                self.add(f"{status_text(status)}. {ASK_ANYTHING}")

    async def command(self, intent: CandidateIntent, text: str) -> None:
        match intent:
            case CandidateIntent.HUMAN | CandidateIntent.REVIEW:
                kind = "decision_review" if intent is CandidateIntent.REVIEW else "human_contact"
                await self.rt.api.post(
                    f"/candidates/{seg(self.cid)}/handoff",
                    business=self.biz,
                    json={"message": text, "kind": kind},
                )
                self.add(messages.HUMAN_HANDOFF)
            case CandidateIntent.STATUS:
                status = str(self.data["candidate"]["status"])
                self.add(f"{status_text(status)}.")
            case CandidateIntent.WITHDRAW:
                await self.rt.api.post(f"/candidates/{seg(self.cid)}/withdraw", business=self.biz)
                self.add(messages.WITHDRAW)
            case CandidateIntent.STOP:
                await self.rt.api.post(
                    f"/candidates/{seg(self.cid)}/unsubscribe", business=self.biz
                )
                self.add(messages.UNSUBSCRIBE)
            case CandidateIntent.ERASE:
                link = await self.rt.api.post(
                    f"/candidates/{seg(self.cid)}/token", business=self.biz
                )
                self.add(messages.ERASE, [[{"text": "My page", "url": link["status_url"]}]])
            case _:
                await self.on_text(text)

    async def set_name(self, text: str) -> None:
        phone = find_phone(text)
        name = text
        if phone:
            name = re.sub(r"[+\d۰-۹٠-٩ ()-]{10,}", " ", text)
        name = " ".join(_NAME_INTRO.sub("", name.strip(), count=1).strip(" ،,.!").split())
        if factsheet.is_question(text) or not _NAME.match(name) or len(name.split()) > 5:
            if factsheet.is_question(text):
                await self.faq_or_owner(text)
            self.add(ASK_NAME)
            return
        await self.rt.api.post(
            f"/candidates/{seg(self.cid)}/name",
            business=self.biz,
            json={"name": name, "phone": phone},
        )
        self.data["session"]["step"] = "questions"
        first = name.split()[0]
        self.add(f"Thanks, {first}! I have a few short questions; it takes less than 5 minutes.")
        await self.next_step()

    async def answer(self, text: str) -> None:
        spec = self.current_spec()
        if spec is None:
            await self.complete()
            return
        extraction = screening.extract(spec, text)
        if extraction.ambiguous:
            extraction = await self.understand(spec, text) or extraction
        looks_like_question = factsheet.is_question(text) and not extraction.confident
        if looks_like_question:
            await self.faq_or_owner(text)
            self.ask_current()
            return
        followed = spec.key in (self.data["session"].get("followed_up") or [])
        if extraction.ambiguous and not followed:
            await self.rt.api.post(
                f"/candidates/{seg(self.cid)}/answers",
                business=self.biz,
                json={
                    "question_id": spec.key,
                    "text": text,
                    "structured": None,
                    "from_voice": self.turn.from_voice,
                    "followed_up": True,
                    "advance": False,
                },
            )
            self.data["session"]["followed_up"] = [
                *(self.data["session"].get("followed_up") or []),
                spec.key,
            ]
            self.add(screening.follow_up(spec), question_buttons(spec))
            return
        result = await self.rt.api.post(
            f"/candidates/{seg(self.cid)}/answers",
            business=self.biz,
            json={
                "question_id": spec.key,
                "text": text,
                "structured": extraction.structured,
                "display": extraction.display,
                "from_voice": self.turn.from_voice,
                "followed_up": followed,
            },
        )
        self.data["session"]["current_index"] = result["current_index"]
        if self.current_spec() is None:
            await self.complete()
        else:
            self.ask_current()

    async def understand(self, spec: QuestionSpec, text: str) -> screening.Extraction | None:
        if not self.rt.ai.available:
            return None
        data = await self.rt.ai.json(
            prompt("screening_answer"),
            json.dumps(
                {
                    "question": {
                        "text": spec.text,
                        "type": spec.type.value,
                        "options": spec.options,
                        "criterion": spec.criterion,
                    },
                    "answer": disclosures.withhold(text),
                },
                ensure_ascii=False,
            ),
        )
        return screening.from_model(spec, data) if data else None

    async def complete(self) -> None:
        await self.rt.api.post(f"/candidates/{seg(self.cid)}/complete", business=self.biz)
        self.data["session"]["step"] = "done"

    async def faq(self, question: str, *, ask_owner: bool = True) -> bool:
        sheet = self.sheet
        result = factsheet.answer(sheet, question)
        if result.found:
            self.add(result.text)
            return True
        reply = await self.ask_model(sheet, question)
        if reply:
            self.add(reply)
            return True
        if not ask_owner:
            self.add(NO_FACT)
        return False

    async def ask_model(self, sheet: factsheet.FactSheet, question: str) -> str | None:
        if not self.rt.ai.available:
            return None
        data = await self.rt.ai.json(
            prompt("candidate_faq"),
            json.dumps(
                {
                    "business": sheet.business_name,
                    "role": sheet.role_title,
                    "facts": sheet.lines(),
                    "question": question,
                },
                ensure_ascii=False,
            ),
        )
        if not data or data.get("answerable") is not True:
            return None
        reply = str(data.get("answer") or "").strip()
        return reply if factsheet.grounded(sheet, reply) else None

    async def faq_or_owner(self, question: str) -> None:
        if _ID_DOCUMENT.search(loose(question)):
            self.add(ANTI_FRAUD_LINE)
            return
        if await self.faq(question):
            return
        await self.rt.api.post(
            f"/candidates/{seg(self.cid)}/questions", business=self.biz, json={"text": question}
        )
        self.add(factsheet.ASK_OWNER)


def question_buttons(spec: QuestionSpec) -> Buttons:
    match spec.type:
        case QType.YES_NO:
            return [[{"text": "Yes", "data": "ans:Yes"}, {"text": "No", "data": "ans:No"}]]
        case QType.CHOICE:
            return [[{"text": option, "data": f"ans:{option}"}] for option in spec.options]
        case _:
            return []


def status_text(status: str) -> str:
    return CANDIDATE_STATUS_TEXT.get(status, CANDIDATE_STATUS_TEXT["new"])
