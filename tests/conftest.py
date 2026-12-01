import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ADMIN_USER", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin")
    return tmp_path


class FakeClient:
    """Cliente WhatsApp falso para testar o worker."""
    instances = []

    def __init__(self, results=None, auth=True):
        self.results = list(results or [])
        self.auth = auth
        self.sent = []
        self.closed = False
        FakeClient.instances.append(self)

    def start(self):
        pass

    def wait_authenticated(self, timeout, on_qr=None):
        return self.auth

    def send_to(self, phone, message):
        self.sent.append((phone, message))
        if self.results:
            return self.results.pop(0)
        return {"status": "sent", "reason": "ok"}

    def close(self):
        self.closed = True
