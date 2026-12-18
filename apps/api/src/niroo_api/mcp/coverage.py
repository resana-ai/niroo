"""Which tool does each action of the pages, or why none does; ``docs/agent-actions.md`` is
written from here and a test compares it with the API's routes."""

from niroo_api.mcp.catalog import ACTIONS
from niroo_api.mcp.tools import CLASSES, server

OTHER_TOOLS = {
    "GET /activity": "list_activity",
    "GET /approvals": "list_approvals",
    "GET /billing/plan": "get_plan",
    "GET /business": "get_business",
    "GET /hires": "list_hires",
    "GET /hires/{hire_id}": "get_hire",
    "GET /hires/{hire_id}/ad": "get_ad",
    "GET /hires/{hire_id}/candidate-questions": "list_candidate_questions",
    "GET /hires/{hire_id}/candidates": "list_candidates",
    "GET /hires/{hire_id}/shortlist": "get_shortlist",
    "GET /hires/{hire_id}/summary": "get_hire_summary",
    "GET /insights": "get_insights",
    "GET /interviews": "list_interviews",
    "GET /pool": "list_talent_pool",
    "POST /candidate-questions/{question_id}/answer": "answer_candidate_question",
    "POST /chat/messages": "ask_niroo",
    "POST /hires": "ask_niroo",
    "POST /hires/{hire_id}/forwards": "import_candidate",
    "POST /hires/{hire_id}/intake": "ask_niroo",
    "POST /hires/{hire_id}/pause": "pause_hire",
    "POST /hires/{hire_id}/publications": "publish_ad",
    "POST /hires/{hire_id}/resume": "resume_hire",
    "POST /shortlist-items/{item_id}/choice": "set_shortlist_choice",
}
FILE = "Raw file bytes: a tool never carries them."
DEVELOPER = "Developer settings with a secret."
CARD = "The card is the owner's own yes; list_approvals gives its address."
ACCOUNT = "It belongs to signing in or to the person's own account."
PAY = "Paying is the owner's own step on the billing page."
WORDING = "The page's own wording helper; the assistant words things itself."
NO_TOOL = {
    "GET /workforce": "Use get_insights with staffing=true for counts. Wages and the named roster stay in the signed-in workspace.",
    "POST /hires/{hire_id}/budgets": "A project planner enters the pay, benefits and cost assumptions in the workspace.",
    "POST /workforce/{plan_id}/decision": "The business owner confirms the exact staffing budget on the review page.",
    "GET /approvals/{approval_id}": CARD,
    "POST /approvals/{approval_id}/confirm": CARD,
    "POST /approvals/{approval_id}/decision": CARD,
    "POST /hires/{hire_id}/ad/approve": CARD,
    "POST /ai/assist": WORDING,
    "POST /ai/classify": WORDING,
    "POST /billing/checkout": PAY,
    "POST /hires/{hire_id}/extend": PAY,
    "POST /exports": FILE,
    "GET /exports/{export_id}": FILE,
    "GET /candidates/{candidate_id}/files/{file_id}": FILE,
    "GET /hires/{hire_id}/poster": FILE,
    "GET /interviews/{interview_id}/ics": FILE,
    "GET /candidates/{candidate_id}/transcript": "The chat is the candidate's own words to Niroo; "
    "get_candidate gives the answers and their evidence.",
    "GET /channels/bots": "Names of Niroo's bots, shown while connecting a channel.",
    "GET /hires/{hire_id}/rejections/preview": "The confirm page of send_rejections; "
    "get_shortlist names the people.",
    "GET /hires/{hire_id}/export-to-kadr": "The review a person reads before moving a hire.",
    "POST /hires/{hire_id}/export-to-kadr": "The person confirms the exact review they read on "
    "the hire's page.",
    "GET /me": ACCOUNT,
    "POST /me/link-tokens": ACCOUNT,
    "POST /business": "Opening a new business account is the first step after signing in.",
    "PUT /business/resana-org": ACCOUNT,
    "POST /business/members/accept": ACCOUNT,
    "POST /business/members/invitation": ACCOUNT,
    "POST /chat/ticket": ACCOUNT,
    "GET /webhooks": DEVELOPER,
    "POST /webhooks": DEVELOPER,
    "DELETE /webhooks/{webhook_id}": DEVELOPER,
    "POST /webhooks/{webhook_id}/test": DEVELOPER,
    "GET /webhooks/{webhook_id}/deliveries": DEVELOPER,
}


def covered() -> dict[str, tuple[str, str]]:
    found = {route: (tool, str(CLASSES[tool])) for route, tool in OTHER_TOOLS.items()}
    for action in ACTIONS.values():
        for route in action.routes:
            found[route] = (action.name, action.kind)
    return found


def document() -> str:
    tools = {t.name: t for t in server._tool_manager.list_tools()}
    lines = [
        "# What an assistant can do in Niroo",
        "",
        "Written by `python apps/api/scripts/agent_actions.py` from `apps/api/src/niroo_api/mcp`. "
        "A test compares it with the API's routes, so a new action needs a tool or a reason.",
        "",
        "Classes: `read` looks. `write` changes something inside the business and can be undone. "
        "`outward` reaches another person or publishes, and waits for the owner's yes. "
        "`critical` changes nothing: the assistant prepares it and the person confirms it on the "
        "page it returns.",
        "",
        f"Tools: {len(tools)}.",
        "",
        "## Tools",
        "",
        "| Tool | Class | What it does |",
        "| --- | --- | --- |",
    ]
    for name in sorted(tools):
        first = (tools[name].description or "").split(". ")[0].rstrip(".").replace("|", "/")
        lines.append(f"| `{name}` | {CLASSES[name]} | {first}. |")
    lines += [
        "",
        "## Actions of the pages",
        "",
        "| Address | Tool | Class |",
        "| --- | --- | --- |",
    ]
    for route, (tool, kind) in sorted(covered().items(), key=lambda x: x[0].split(" ")[::-1]):
        lines.append(f"| `{route}` | `{tool}` | {kind} |")
    lines += ["", "## Without a tool", "", "| Address | Reason |", "| --- | --- |"]
    for route, reason in sorted(NO_TOOL.items(), key=lambda x: x[0].split(" ")[::-1]):
        lines.append(f"| `{route}` | {reason} |")
    return "\n".join(lines) + "\n"
