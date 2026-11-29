import os
import tempfile

os.environ.setdefault("DATABASE_PATH", tempfile.mktemp(suffix=".sqlite3"))
os.environ.setdefault("TRACCAR_URL", "http://traccar:8082")
os.environ.setdefault("TRACCAR_EMAIL", "admin@example.com")
os.environ.setdefault("TRACCAR_PASSWORD", "change-me")
os.environ.setdefault("TRACCAR_PUBLIC_URL", "https://traccar.example.com")
os.environ.setdefault("SHARE_MANAGER_PASSWORD", "")

from app.main import app  # noqa: E402


def test_health():
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"ok": True}
