import http from "k6/http";
import { check } from "k6";

export const options = {
  stages: [
    { duration: "15s", target: 5 },
    { duration: "20s", target: 40 },
    { duration: "15s", target: 5 },
  ],
};

const base = __ENV.API_URL || "http://127.0.0.1:30080";

export default function () {
  const res = http.post(
    `${base}/v1/jobs`,
    JSON.stringify({ document_name: "spike.txt", content: `spike ${__VU}` }),
    { headers: { "Content-Type": "application/json" } },
  );
  check(res, { accepted: (r) => r.status === 202 });
}
