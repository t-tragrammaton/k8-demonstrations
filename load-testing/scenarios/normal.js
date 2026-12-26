import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  duration: "30s",
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<1000"],
  },
};

const base = __ENV.API_URL || "http://127.0.0.1:30080";

export default function () {
  const payload = JSON.stringify({
    document_name: "load.txt",
    content: `normal traffic ${__VU} ${__ITER}`,
  });
  const res = http.post(`${base}/v1/jobs`, payload, {
    headers: { "Content-Type": "application/json" },
  });
  check(res, { "accepted": (r) => r.status === 202 });
  sleep(0.2);
}
