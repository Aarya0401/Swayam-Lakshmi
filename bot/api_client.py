import time

import requests

from .config import API_BASE, API_KEY


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base=API_BASE, retries=3, timeout=(5, 30), backoff=0.5):
        self.base, self.retries, self.timeout, self.backoff = base.rstrip("/"), retries, timeout, backoff

    def _req(self, method, path, **kw):
        last = None
        for i in range(self.retries):
            try:
                headers = {"X-API-Key": API_KEY} if API_KEY else {}
                r = requests.request(method, self.base + path, timeout=self.timeout, headers=headers, **kw)
                if r.status_code >= 500:
                    raise ApiError(f"server {r.status_code}")
                if r.status_code >= 400:
                    raise ApiError(f"client {r.status_code}: {r.text[:200]}")
                return r.json()
            except (requests.RequestException, ValueError, ApiError) as e:
                last = e
                if isinstance(e, ApiError) and str(e).startswith("client"):
                    break  # retrying a bad request will not help
                time.sleep(self.backoff * (i + 1))
        raise ApiError(str(last))

    def post_record(self, payload):
        return self._req("POST", "/api/records", json=payload)

    def risk(self, business_id):
        return self._req("GET", "/api/risk-assessment", params={"business_id": business_id})

    def reset(self, business_id):
        """Delete this business's records on the server (used by /delete)."""
        return self._req("POST", "/api/reset", json={"business_id": business_id})
