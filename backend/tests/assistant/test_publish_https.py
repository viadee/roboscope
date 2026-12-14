"""Publishing over real HTTPS with a hosting token (#118), against a git host on 127.0.0.1.

The host is `git http-backend` behind a TLS server in this process, with a
self-signed certificate git is told to trust (GIT_SSL_CAINFO), so TLS stays
verified; pushing needs basic auth with the token, as GitHub's does. The pull
request API answers from recorded responses (`hosting`), as in `test_publish`:
the real hosting API is not verified here. Skipped without git's http-backend.
"""

import base64
import datetime
import ipaddress
import ssl
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from git import Repo

from tests.assistant.test_publish import (  # noqa: F401
    LOGIN,
    STORED,
    hosting,
    make_repo,
    no_executor,
    remote_branches,
    set_token,
    workspace_dir,
    write_and_publish,
)

EXEC = subprocess.run(["git", "--exec-path"], capture_output=True, text=True).stdout.strip()
pytestmark = [
    pytest.mark.slow,  # a real git push over TLS
    pytest.mark.skipif(not Path(EXEC, "git-http-backend").is_file(), reason="no git http-backend"),
]


def certificate(folder: Path) -> tuple[Path, Path]:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    pem, key_pem = folder / "cert.pem", folder / "key.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_pem.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return pem, key_pem


@pytest.fixture
def https_host(tmp_path, monkeypatch):
    """https://127.0.0.1:<port>/acme/remote.git serves `tmp_path/remote.git`; a push
    needs `x-access-token:<STORED>`. Yields the address and the requests' auth headers."""
    seen: list[str] = []
    want = "Basic " + base64.b64encode(f"x-access-token:{STORED}".encode()).decode()

    class Git(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.serve()

        def do_POST(self):
            self.serve()

        def serve(self):
            url = urlsplit(self.path)
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen.append(self.headers.get("Authorization", ""))
            pushing = "git-receive-pack" in url.path + url.query
            if pushing and self.headers.get("Authorization") != want:
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="host"')
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            env = {
                "GIT_PROJECT_ROOT": str(tmp_path),
                "GIT_HTTP_EXPORT_ALL": "1",
                "PATH_INFO": url.path.removeprefix("/acme"),
                "QUERY_STRING": url.query,
                "REQUEST_METHOD": self.command,
                "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                "CONTENT_LENGTH": str(len(body)),
                "REMOTE_USER": "x-access-token",
            }
            out = subprocess.run(
                [str(Path(EXEC, "git-http-backend"))], input=body, env=env, capture_output=True
            ).stdout
            head, _, data = out.partition(b"\r\n\r\n")
            status, headers = 200, []
            for line in head.decode().split("\r\n"):
                k, _, v = line.partition(": ")
                if k.lower() == "status":
                    status = int(v.split()[0])
                elif k:
                    headers.append((k, v))
            self.send_response(status)
            for k, v in headers:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    cert, key = certificate(tmp_path)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Git)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GIT_SSL_CAINFO", str(cert))  # verified TLS against this host
    try:
        yield f"https://127.0.0.1:{server.server_address[1]}/acme/remote.git", seen
    finally:
        server.shutdown()
        server.server_close()


def https_repo(client, admin_user, db_session, tmp_path, url, token):
    repo = make_repo(db_session, admin_user, tmp_path, url)
    Repo(repo.local_path).remotes.origin.set_url(url)
    assert set_token(client, admin_user, repo, token, hosting_kind="github").status_code == 200
    return repo


def test_a_push_over_https_with_the_token_and_the_pull_request(
    client, standin, admin_user, db_session, tmp_path, hosting, https_host
):
    url, seen = https_host
    repo = https_repo(client, admin_user, db_session, tmp_path, url, STORED)
    hosting.answer("GET", "/api/v3/repos/acme/remote/pulls", 200, [])
    hosting.answer("POST", "/api/v3/repos/acme/remote/pulls", 201, {"number": 3})

    _, _, done = write_and_publish(client, standin, admin_user, repo)

    assert done["state"] == "executed", done
    assert done["link"] == f"{url.removesuffix('.git')}/pull/3"
    assert [b for b in remote_branches(tmp_path) if b.startswith("roboscope/assistant-c")]
    assert hosting.requests[1].headers["authorization"] == f"Bearer {STORED}"
    # The token went as a header only: not into the remote's address or git's config.
    config = (Path(repo.local_path) / ".git" / "config").read_text()
    assert STORED not in config and url in config
    assert any(s.startswith("Basic ") for s in seen)


def test_a_wrong_token_is_refused_cleanly_and_named_as_the_reason(
    client, standin, admin_user, db_session, tmp_path, hosting, https_host
):
    url, _ = https_host
    wrong = "ghp_wrongHostingToken98765"
    repo = https_repo(client, admin_user, db_session, tmp_path, url, wrong)

    _, _, done = write_and_publish(client, standin, admin_user, repo)

    assert done["state"] == "failed" and done["status_code"] == 409, done
    # Found in the real-path trial: git's own words ("could not read Username ...
    # terminal prompts disabled") read as if no token had been sent.
    assert "The host refused the hosting token" in done["outcome"], done["outcome"]
    assert wrong not in done["outcome"]
    assert base64.b64encode(f"x-access-token:{wrong}".encode()).decode() not in done["outcome"]
    assert set(remote_branches(tmp_path)) == {"main"}
    assert not hosting.requests  # no pull request without the branch
