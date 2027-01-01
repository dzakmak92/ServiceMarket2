"""Uploads are limited to what one Vercel request can carry.

Vercel refuses a function body over 4.5 MB before the app sees it, while the
screens promised 10-20 MB. The browser now shrinks photos to fit, and the
route refuses anything over storage.UPLOAD_BODY_LIMIT with a sentence that
says what to do — so a local server behaves like production.

Storage and the pro lookup are stubbed: this checks the route's own logic.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from auth import get_current_user  # noqa: E402
from routes import upload_routes  # noqa: E402
from services import storage  # noqa: E402

fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


stored = []


async def fake_upload(bucket, key, data, content_type="application/octet-stream", upsert=False):
    stored.append((bucket, len(data)))
    return f"{bucket}/{key}"


async def fake_signed(bucket, key, ttl=3600):
    return "https://example.invalid/signed"


async def fake_pro(user):
    return "00000000-0000-0000-0000-000000000001"

storage.is_configured = lambda: True
storage.upload = fake_upload
storage.signed_url = fake_signed
upload_routes.require_pro_id = fake_pro
upload_routes.user_uuid = fake_pro   # who uploads: another database read

app = FastAPI()
app.include_router(upload_routes.router, prefix="/api")
app.dependency_overrides[get_current_user] = lambda: {"id": "u", "_id": "u", "role": "tradesperson"}
client = TestClient(app)

print("── the limit fits inside Vercel's 4.5 MB body cap ──")
check(storage.UPLOAD_BODY_LIMIT <= 4.5 * 1000 * 1000 - 200_000,
      f"{storage.UPLOAD_BODY_LIMIT} bytes leaves room for the multipart envelope")

print("\n── over the limit: 413 with a reason, nothing stored ──")
big = b"%PDF-1.4\n" + b"0" * (storage.UPLOAD_BODY_LIMIT + 1)
r = client.post("/api/uploads", files={"file": ("scan.pdf", big, "application/pdf")},
                data={"kind": "document"})
check(r.status_code == 413, f"413 for {len(big)} bytes (got {r.status_code})")
check("4 MB" in r.json().get("detail", "") and "PDF" in r.json().get("detail", ""),
      "the detail names the limit and what to do")
check(not stored, "nothing reached storage")

print("\n── under the limit: stored as before ──")
ok = b"\xff\xd8\xff" + b"1" * (3 * 1024 * 1024)
r = client.post("/api/uploads", files={"file": ("photo.jpg", ok, "image/jpeg")},
                data={"kind": "job_photo"})
check(r.status_code == 201, f"201 for a 3 MB photo (got {r.status_code})")
check(stored == [(storage.BUCKET_JOB_PHOTOS, len(ok))], "it went to the job-photos bucket")

print("\n── the frontend uses the same figure ──")
js = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "utils" / "upload.js").read_text(encoding="utf-8")
check("MAX_UPLOAD_BYTES = 4 * 1024 * 1024" in js, "utils/upload.js: 4 MB")
srcs = Path(__file__).resolve().parents[2] / "frontend" / "src"
direct = [str(p.relative_to(srcs)) for p in srcs.rglob("*.js*")
          if "api.post('/api/uploads'" in p.read_text(encoding="utf-8")
          and p.name != "upload.js"]
check(not direct, f"no screen posts to /api/uploads around the helper ({direct or 'none'})")

print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
for f in fails:
    print("  ·", f)
sys.exit(1 if fails else 0)
