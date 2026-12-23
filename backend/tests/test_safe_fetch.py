"""Website checks never reach our own network and keep TLS verified.

    python -m pytest -q backend/tests/test_safe_fetch.py
"""
import asyncio
import http.server
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import safe_fetch  # noqa: E402


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "10.1.2.3", "192.168.0.10", "172.16.5.5",
                                  "169.254.169.254", "::1", "[::1]", "0.0.0.0", "100.64.0.1",
                                  "::ffff:127.0.0.1", "metadata.google.internal", "printer.local"])
def test_private_hosts_are_refused(host):
    with pytest.raises(safe_fetch.BlockedAddress):
        asyncio.run(safe_fetch.check_host(host))


def test_public_ip_passes():
    asyncio.run(safe_fetch.check_host("93.184.215.14"))


def test_score_site_refuses_loopback_and_redirects_there():
    from routes import prospector_routes as pr

    class Redirect(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/secret")
            self.end_headers()

        def log_message(self, *a):
            pass

    async def run(url):
        async with safe_fetch.client(timeout=5, follow_redirects=True) as c:
            return await pr._score_site(c, url)

    label, score, checks, _ = asyncio.run(run("http://127.0.0.1:8125/api/health"))
    assert label == "unreachable" and checks.get("blocked_address")
    # A public-looking first hop that redirects inside is refused at the hop.
    srv = http.server.HTTPServer(("127.0.0.1", 0), Redirect)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    orig = safe_fetch.check_host

    async def allow_first(host):
        if host == "127.0.0.1" and not allow_first.used:
            allow_first.used = True
            return
        await orig(host)
    allow_first.used = False
    safe_fetch.check_host = allow_first
    try:
        label, _, checks, _ = asyncio.run(run(f"http://127.0.0.1:{srv.server_port}/"))
    finally:
        safe_fetch.check_host = orig
        srv.shutdown()
    assert label == "unreachable" and checks.get("blocked_address")


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl not installed")
def test_invalid_certificate_is_reported_not_ignored():
    from routes import prospector_routes as pr

    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-subj", "/CN=selfsigned.test", "-keyout", str(tmp / "k.pem"), "-out", str(tmp / "c.pem")],
                   check=True, capture_output=True)

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = b"<html><body>hello</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Page)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp / "c.pem", tmp / "k.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    orig = safe_fetch.check_host

    async def allow(host):
        return None
    safe_fetch.check_host = allow
    try:
        async def run():
            async with safe_fetch.client(timeout=5, follow_redirects=True, trust_env=False) as c:
                return await pr._score_site(c, f"https://127.0.0.1:{srv.server_port}/")
        label, score, checks, _ = asyncio.run(run())
    finally:
        safe_fetch.check_host = orig
        srv.shutdown()
    assert label == "bad" and checks.get("tls_invalid") and score is None
