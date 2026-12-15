import json
import os
from tenant_release import InfraiClient


def test_request_decodes_business_rejection_before_status(monkeypatch):
    class Response:
        status = 422
        def read(self):
            return json.dumps({"ok": False, "error": {"code": "bad request"}}).encode()
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: Response())
    client = InfraiClient("https://api.infrai.cc/v1", "test-key")
    try:
        client.request("POST", "/v1/dns/domain/add", body={"domain": "example.com"})
    except Exception as exc:
        assert getattr(exc, "status") == 422
        assert getattr(exc, "code") == "bad request"
    else:
        raise AssertionError("expected envelope error")
