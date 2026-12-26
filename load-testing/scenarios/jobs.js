import http from "k6/http";
import { check } from "k6";

export const options = {
  vus: 15,
  duration: "45s",
};

const base = __ENV.API_URL || "http://127.0.0.1:30080";

export default function () {
  const res = http.post(
    `${base}/v1/jobs`,
    JSON.stringify({
      document_name: "jobs.txt",
      content: "increased job submission ".repeat(20),
    }),
    { headers: { "Content-Type": "application/json" } },
  );
  check(res, { accepted: (r) => r.status === 202 });
}
