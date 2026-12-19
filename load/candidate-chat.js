import { check, sleep } from "k6";
import crypto from "k6/crypto";
import http from "k6/http";
import { Trend } from "k6/metrics";

const BASE = __ENV.BASE_URL || "http://localhost:8080";
const API = `${BASE}/api/v1/public`;
const CODE = __ENV.JOB_CODE;
const reply = new Trend("niroo_candidate_reply", true);

export const options = {
  scenarios: {
    candidates: {
      executor: "ramping-vus",
      startVUs: 1,
      stages: [
        { duration: "30s", target: Number(__ENV.VUS || 10) },
        { duration: __ENV.DURATION || "2m", target: Number(__ENV.VUS || 10) },
        { duration: "15s", target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    niroo_candidate_reply: ["p(95)<4000"],
    checks: ["rate>0.99"],
  },
};

function zeroBits(hex) {
  let bits = 0;
  for (let i = 0; i < hex.length; i += 1) {
    const nibble = parseInt(hex[i], 16);
    if (nibble === 0) {
      bits += 4;
      continue;
    }
    return bits + Math.clz32(nibble) - 28;
  }
  return bits;
}

function proof() {
  const issued = http.get(`${API}/captcha`).json();
  for (let nonce = 0; ; nonce += 1) {
    const digest = crypto.sha256(`${issued.challenge}:${nonce}`, "hex");
    if (zeroBits(digest) >= issued.difficulty)
      return { challenge: issued.challenge, nonce: String(nonce) };
  }
}

function phone() {
  return `0912${String(Math.floor(Math.random() * 10_000_000)).padStart(7, "0")}`;
}

function say(token, text, action) {
  const started = Date.now();
  const response = http.post(
    `${API}/candidates/${token}/messages`,
    JSON.stringify({ text, action: action || null }),
    { headers: { "Content-Type": "application/json" }, tags: { api: "message" } },
  );
  reply.add(Date.now() - started);
  check(response, { "Niroo replied": (r) => r.status === 202 });
  return response.status === 202 ? response.json("messages") : [];
}

function answerFor(question) {
  if (/pay|toman/i.test(question)) return "16 million toman";
  if (/years|experience/i.test(question)) return "3 years";
  if (/name/i.test(question)) return "Load Test";
  return "Yes";
}

export function setup() {
  if (!CODE) throw new Error("Set JOB_CODE to the code of a published job, e.g. JOB_CODE=AB12CD");
}

export default function () {
  const applied = http.post(
    `${API}/apply/${CODE}`,
    JSON.stringify({ name: "Load Test", phone: phone(), captcha: proof() }),
    { headers: { "Content-Type": "application/json" }, tags: { api: "apply" } },
  );
  if (!check(applied, { applied: (r) => r.status === 201 })) return;
  const token = applied.json("candidate_token");
  let messages = say(token, "", "start");
  messages = say(token, "I agree", "consent:yes");
  for (let turn = 0; turn < 10 && messages.length; turn += 1) {
    const last = messages[messages.length - 1];
    if (/Your answers have (reached|been recorded)/.test(messages.map((m) => m.text).join("\n")))
      break;
    const options = (last.buttons || []).flat().filter((b) => (b.data || "").startsWith("ans:"));
    sleep(1 + Math.random() * 2);
    messages = options.length
      ? say(token, options[0].text, options[0].data)
      : say(token, answerFor(last.text));
  }
}
