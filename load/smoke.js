import { check, group } from "k6";
import http from "k6/http";

const BASE = __ENV.BASE_URL || "http://localhost:8080";
const CODE = __ENV.JOB_CODE;

export const options = {
  scenarios: {
    visitors: {
      executor: "constant-arrival-rate",
      rate: Number(__ENV.RATE || 50),
      timeUnit: "1s",
      duration: __ENV.DURATION || "2m",
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.001"],
    "http_req_duration{page:job}": ["p(95)<2000"],
    "http_req_duration{api:job}": ["p(95)<300"],
    "http_req_duration{api:captcha}": ["p(95)<200"],
  },
};

export function setup() {
  if (!CODE) throw new Error("Set JOB_CODE to the code of a published job, e.g. JOB_CODE=AB12CD");
}

export default function () {
  group("job page", () => {
    const page = http.get(`${BASE}/j/${CODE}`, { tags: { page: "job" } });
    check(page, { "job page renders": (r) => r.status === 200 && r.body.includes("Apply") });
    const job = http.get(`${BASE}/api/v1/public/jobs/${CODE}`, { tags: { api: "job" } });
    check(job, { "job facts load": (r) => r.status === 200 && r.json("open") !== undefined });
  });
  group("captcha", () => {
    const captcha = http.get(`${BASE}/api/v1/public/captcha`, { tags: { api: "captcha" } });
    check(captcha, { "captcha issued": (r) => r.status === 200 && Boolean(r.json("challenge")) });
  });
}
