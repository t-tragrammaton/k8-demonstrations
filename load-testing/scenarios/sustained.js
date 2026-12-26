import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 10,
  duration: "2m",
};

const base = __ENV.API_URL || "http://127.0.0.1:30080";

export default function () {
  const res = http.post(
    `${base}/v1/jobs`,
    JSON.stringify({ document_name: "sustained.txt", content: `sustained ${__ITER}` }),
    { headers: { "Content-Type": "application/json" } },
  );
  check(res, { accepted: (r) => r.status === 202 });
  sleep(0.1);
}
