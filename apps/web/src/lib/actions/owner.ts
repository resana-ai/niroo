"use server";

import { revalidatePath } from "next/cache";
import { api } from "../api/client";
import { unwrap } from "../api/errors";
import type { components } from "../api/schema";
import type { Ad, IntakeOut, ProposeOut } from "../api/types";
import { attempt, type Result } from "./result";

function refresh(...paths: string[]) {
  for (const path of ["/", ...paths]) revalidatePath(path, "layout");
}

export async function decideApproval(
  id: string,
  decision: "approve" | "reject",
  version?: number,
): Promise<Result<{ status: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/approvals/{approval_id}/decision", {
        params: { path: { approval_id: id } },
        body: { decision },
        ...(version ? { headers: { "If-Match": `"${version}"` } } : {}),
      }),
    );
    refresh("/approvals");
    return { status: out.status };
  });
}

export async function confirmRequest(
  id: string,
): Promise<Result<{ status: string; link: string | null }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/approvals/{approval_id}/confirm", { params: { path: { approval_id: id } } }),
    );
    refresh("/approvals", "/hires", "/settings");
    return { status: out.status, link: out.link ?? null };
  });
}

export async function assignManager(
  hireId: string,
  version: number,
  memberId: string | null,
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).PATCH("/v1/hires/{hire_id}", {
        params: { path: { hire_id: hireId } },
        headers: { "If-Match": `"${version}"` },
        body: { manager_member_id: memberId },
      }),
    );
    refresh("/home", "/hires", `/hires/${hireId}`);
    return undefined;
  });
}

export async function startHire(text: string): Promise<Result<IntakeOut>> {
  return attempt(async () => {
    const out = unwrap(
      await (await api()).POST("/v1/hires", { body: { text, channel_origin: "web" } }),
    );
    refresh("/hires");
    return out;
  });
}

export async function answerIntake(hireId: string, answer: string): Promise<Result<IntakeOut>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/intake", {
        params: { path: { hire_id: hireId } },
        body: { answer },
      }),
    );
    refresh(`/hires/${hireId}`);
    return out;
  });
}

type HireVerb = "pause" | "resume" | "stop-collecting" | "cancel" | "duplicate";

export async function hireAction(hireId: string, verb: HireVerb): Promise<Result> {
  return attempt(async () => {
    const client = await api();
    const params = { params: { path: { hire_id: hireId } } };
    const result =
      verb === "pause"
        ? await client.POST("/v1/hires/{hire_id}/pause", params)
        : verb === "resume"
          ? await client.POST("/v1/hires/{hire_id}/resume", params)
          : verb === "stop-collecting"
            ? await client.POST("/v1/hires/{hire_id}/stop-collecting", params)
            : verb === "duplicate"
              ? await client.POST("/v1/hires/{hire_id}/duplicate", params)
              : await client.POST("/v1/hires/{hire_id}/cancel", params);
    unwrap(result);
    refresh("/hires", `/hires/${hireId}`);
    return undefined;
  });
}

export async function readBoardApplicants(publicationId: string, hireId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/publications/{publication_id}/sync", {
        params: { path: { publication_id: publicationId } },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function recordBoardPost(
  publicationId: string,
  hireId: string,
  url: string,
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/publications/{publication_id}/mark-posted", {
        params: { path: { publication_id: publicationId } },
        body: { url: url.trim() || null },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function removePublication(publicationId: string, hireId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).DELETE("/v1/publications/{publication_id}", {
        params: { path: { publication_id: publicationId } },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function setAlwaysOn(hireId: string, on: boolean, version: number): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).PATCH("/v1/hires/{hire_id}", {
        params: { path: { hire_id: hireId }, header: { "if-match": `"${version}"` } },
        body: { always_on: on },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function regenerateAd(hireId: string, instruction: string): Promise<Result<Ad>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/ad/regenerate", {
        params: { path: { hire_id: hireId } },
        body: { instruction },
      }),
    );
    refresh(`/hires/${hireId}`);
    return out;
  });
}

export async function approveAd(hireId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/ad/approve", { params: { path: { hire_id: hireId } } }),
    );
    refresh(`/hires/${hireId}`, "/approvals");
    return undefined;
  });
}

export async function chooseShortlist(
  itemId: string,
  choice: "interview" | "later" | "no",
  hireId: string,
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/shortlist-items/{item_id}/choice", {
        params: { path: { item_id: itemId } },
        body: { choice },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function refreshShortlist(hireId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/shortlist/refresh", { params: { path: { hire_id: hireId } } }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function addNote(candidateId: string, body: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/candidates/{candidate_id}/notes", {
        params: { path: { candidate_id: candidateId } },
        body: { body },
      }),
    );
    refresh(`/candidates/${candidateId}`);
    return undefined;
  });
}

export async function decide(
  candidateId: string,
  type: "hire" | "reject" | "advance",
  note?: string,
  startDate?: string,
): Promise<Result<{ id: string; status: string; next: { kind: string; count: number } | null }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/candidates/{candidate_id}/decisions", {
        params: { path: { candidate_id: candidateId } },
        body: { type, note: note || null, start_date: startDate || null },
      }),
    );
    refresh(`/candidates/${candidateId}`);
    return {
      id: out.decision_id,
      status: out.candidate_status,
      next: out.next ? { kind: out.next.kind, count: out.next.pending_count } : null,
    };
  });
}

export async function undoActivity(itemId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/activity/{item_id}/undo", { params: { path: { item_id: itemId } } }),
    );
    refresh("/activity");
    return undefined;
  });
}

export async function answerCandidateQuestion(
  questionId: string,
  answer: string,
  hireId: string,
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/candidate-questions/{question_id}/answer", {
        params: { path: { question_id: questionId } },
        body: { answer, add_to_fact_sheet: true },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function addCandidate(
  hireId: string,
  name: string,
  phone: string,
  sendLink: boolean,
): Promise<Result<{ id: string; pendingAction: string | null }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/candidates", {
        params: { path: { hire_id: hireId } },
        body: { name, phone, send_link: sendLink },
      }),
    );
    refresh(`/hires/${hireId}`, "/approvals");
    return { id: out.candidate.id, pendingAction: out.pending_action_id };
  });
}

export async function interviewOutcome(
  interviewId: string,
  attended: boolean,
  hireId: string,
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/interviews/{interview_id}/outcome", {
        params: { path: { interview_id: interviewId } },
        body: { attended },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function proposeSlots(
  hireId: string,
  kind: "video" | "phone" | "in_person",
  candidateIds: string[],
  place?: string,
  meetingUrl?: string,
): Promise<Result<ProposeOut>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/interview-slots/propose", {
        params: { path: { hire_id: hireId } },
        body: {
          kind,
          candidate_ids: candidateIds.length ? candidateIds : null,
          place: place || null,
          meeting_url: meetingUrl || null,
        },
      }),
    );
    refresh(`/hires/${hireId}`, "/approvals");
    return out;
  });
}

export async function confirmRejections(
  hireId: string,
  candidateIds: string[],
): Promise<Result<{ rejected: number }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/rejections/confirm", {
        params: { path: { hire_id: hireId } },
        body: { candidate_ids: candidateIds },
      }),
    );
    refresh(`/hires/${hireId}`);
    return { rejected: out.rejected };
  });
}

export async function rescheduleInterview(
  interviewId: string,
  version: number,
  patch: {
    starts_at?: string;
    status?: "cancelled";
    place?: string | null;
    meeting_url?: string | null;
  },
  hireId: string,
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).PATCH("/v1/interviews/{interview_id}", {
        params: { path: { interview_id: interviewId }, header: { "if-match": `"${version}"` } },
        body: patch,
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function messageCandidate(
  candidateId: string,
  text: string,
): Promise<Result<{ status: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/candidates/{candidate_id}/messages", {
        params: { path: { candidate_id: candidateId } },
        body: { text },
      }),
    );
    refresh(`/candidates/${candidateId}`);
    return { status: out.status };
  });
}

export async function undoDecision(decisionId: string, candidateId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/decisions/{decision_id}/undo", { params: { path: { decision_id: decisionId } } }),
    );
    refresh(`/candidates/${candidateId}`);
    return undefined;
  });
}

export async function deleteCandidate(candidateId: string, hireId: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).DELETE("/v1/candidates/{candidate_id}", {
        params: { path: { candidate_id: candidateId } },
      }),
    );
    refresh(`/hires/${hireId}`);
    return undefined;
  });
}

export async function checkout(
  product: "project" | "extension" | "plus",
  hireId?: string,
): Promise<Result<{ url: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/billing/checkout", { body: { product, hire_id: hireId ?? null } }),
    );
    return { url: out.checkout_url };
  });
}

export async function requestExport(
  kind: "candidates_csv" | "project_pdf",
  hireId: string,
): Promise<Result<{ url: string | null }>> {
  return attempt(async () => {
    const out = unwrap(
      await (await api()).POST("/v1/exports", { body: { kind, hire_id: hireId } }),
    );
    return { url: out.url ?? null };
  });
}

export async function cvLink(
  candidateId: string,
  fileId: string,
): Promise<Result<{ url: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).GET("/v1/candidates/{candidate_id}/files/{file_id}", {
        params: { path: { candidate_id: candidateId, file_id: fileId } },
      }),
    );
    return { url: out.url };
  });
}

export async function ownerTicket(): Promise<
  Result<{ ticket: string; ws_url: string; poll_url: string }>
> {
  return attempt(async () => {
    const out = unwrap(await (await api()).POST("/v1/chat/ticket"));
    return { ticket: out.ticket, ws_url: out.ws_url, poll_url: out.poll_url };
  });
}

export async function ownerSay(text: string, action?: string, hireId?: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).POST("/v1/chat/messages", {
        body: { text, action: action ?? null, hire_id: hireId ?? null },
      }),
    );
    refresh("/approvals", "/hires");
    return undefined;
  });
}

export async function checkSalary(hireId: string) {
  return attempt(async () =>
    unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/salary-suggestion", {
        params: { path: { hire_id: hireId } },
      }),
    ),
  );
}

export async function previewKadr(hireId: string) {
  return attempt(async () =>
    unwrap(
      await (
        await api()
      ).GET("/v1/hires/{hire_id}/export-to-kadr", {
        params: { path: { hire_id: hireId } },
      }),
    ),
  );
}

export async function createKadr(hireId: string, review: components["schemas"]["DraftReview"]) {
  return attempt(async () =>
    unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/export-to-kadr", {
        params: { path: { hire_id: hireId } },
        body: { review, confirm: true },
      }),
    ),
  );
}
