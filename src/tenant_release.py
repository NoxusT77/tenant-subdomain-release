"""Provision a tenant hostname and prepare its release asset."""
from dataclasses import dataclass
import os
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode
import urllib.request
import urllib.error


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.status = code, detail, status


class InfraiClient:
    def __init__(self, base_url: str, key: str):
        self.base_url = base_url.rstrip("/")
        self.key = key

    def request(self, method: str, path: str, *, query: Optional[Dict[str, str]] = None,
                body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        payload = None if body is None else __import__("json").dumps(body).encode()
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            req = urllib.request.Request(url, data=payload, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=20) as response:
                    status, raw, retry_after = response.status, response.read(), None
            except urllib.error.HTTPError as exc:
                status, raw, retry_after = exc.code, exc.read(), exc.headers.get("Retry-After")
            except urllib.error.URLError as exc:
                raise RuntimeError(f"transport error: {exc.reason}") from exc
            env = __import__("json").loads(raw.decode() or "{}")
            if not env.get("ok"):
                if status == 429 and attempt < 3:
                    delay = float(retry_after) if retry_after else 2 ** attempt
                    time.sleep(delay)
                    continue
                error = env.get("error") or {"code": "REQUEST_FAILED"}
                raise InfraiError(error.get("code", "REQUEST_FAILED"), error, status)
            return env
        raise RuntimeError("request retries exhausted")

    def domain_get(self, domain: str) -> Dict[str, Any]:
        return self.request("GET", "/v1/dns/domain/get", query={"domain": domain})

    def domain_add(self, domain: str) -> Dict[str, Any]:
        return self.request("POST", "/v1/dns/domain/add", body={"domain": domain})

    def record_upsert(self, zone_id: str, name: str, content: str) -> Dict[str, Any]:
        return self.request("PUT", "/v1/dns/record/upsert", body={
            "zone_id": zone_id, "record_type": "CNAME", "name": name,
            "content": content, "ttl": 300, "metadata": {"tenant": name},
        })

    def asset_url(self, bucket: str, key: str) -> str:
        result = self.request("POST", f"/v1/storage/object/presign/{bucket}/{key}",
                              body={"op": "get", "expires_seconds": 900,
                                    "response_disposition": "inline"})
        return result["data"]["url"]


@dataclass(frozen=True)
class TenantRelease:
    tenant: str
    hostname: str
    zone_id: str
    asset_url: str


def provision(tenant: str, root_domain: str, target: str, bucket: str, asset_key: str) -> TenantRelease:
    client = InfraiClient(os.environ["INFRAI_BASE_URL"], os.environ["INFRAI_API_KEY"])
    hostname = f"{tenant}.{root_domain}"
    try:
        domain = client.domain_get(root_domain)
    except InfraiError as exc:
        if exc.status != 404:
            raise
        domain = client.domain_add(root_domain)
    data = domain.get("data") or {}
    zone_id = data.get("zone_id") or data.get("id")
    if not zone_id:
        raise ValueError("domain response did not include zone_id")
    client.record_upsert(zone_id, tenant, target)
    return TenantRelease(tenant, hostname, zone_id, client.asset_url(bucket, asset_key))


if __name__ == "__main__":
    # The documented base URL is the same one used for DNS and storage.
    base_url="https://api.infrai.cc/v1"
    release = provision(os.environ["TENANT"], os.environ["ROOT_DOMAIN"],
                        os.environ.get("RELEASE_TARGET", "edge.infrai.cc"),
                        os.environ["ASSET_BUCKET"], os.environ["ASSET_KEY"])
    print(release)
