"""Remote (streamable HTTP) mode: OAuth for one owner, static secret, tools over HTTP. No network."""
import base64
import hashlib
import json
import re

import pytest
from starlette.testclient import TestClient

from powerchannel.telegram import build_http_server
from powerchannel.telegram_http import MAX_FAILURES
from test_telegram import peers  # noqa: F401  (fixture)

BASE = "https://pc.example.com"
SECRET = "s" * 40
REDIRECT = "https://claude.ai/api/mcp/auth_callback"
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "test", "version": "0"}}}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture
def app(peers, tmp_path):  # noqa: F811
    hub, eng, product = peers
    mcp = build_http_server(eng, BASE, port=8765, secret=SECRET, state_path=tmp_path / "oauth.json")
    with TestClient(mcp.streamable_http_app(), base_url=BASE) as client:
        yield client, hub, eng, product, tmp_path / "oauth.json"


def rpc(client, token, body, session=None):
    headers = {**MCP_HEADERS, "Authorization": f"Bearer {token}"}
    if session:
        headers["mcp-session-id"] = session
    r = client.post("/mcp", json=body, headers=headers)
    payload = r.text
    if "text/event-stream" in r.headers.get("content-type", ""):
        payload = [line[5:] for line in r.text.splitlines() if line.startswith("data:")][-1]
    return r, json.loads(payload) if r.status_code == 200 and payload.strip() else None


def tool(client, token, name, args):
    r, init = rpc(client, token, INIT)
    session = r.headers["mcp-session-id"]
    client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                headers={**MCP_HEADERS, "Authorization": f"Bearer {token}", "mcp-session-id": session})
    _, out = rpc(client, token, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                 "params": {"name": name, "arguments": args}}, session)
    return out["result"]


def oauth_login(client, secret=SECRET):
    reg = client.post("/register", json={"redirect_uris": [REDIRECT], "client_name": "Claude",
                                         "token_endpoint_auth_method": "none",
                                         "grant_types": ["authorization_code", "refresh_token"],
                                         "response_types": ["code"]})
    assert reg.status_code == 201, reg.text
    client_id = reg.json()["client_id"]
    verifier = "v" * 64
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    r = client.get("/authorize", params={"response_type": "code", "client_id": client_id,
                                         "redirect_uri": REDIRECT, "code_challenge": challenge,
                                         "code_challenge_method": "S256", "state": "xyz",
                                         "resource": f"{BASE}/mcp"}, follow_redirects=False)
    assert r.status_code == 302
    login = r.headers["location"]
    assert login.startswith(f"{BASE}/login?req=")
    req = login.split("req=")[1]
    page = client.get(f"/login?req={req}")
    assert "Claude" in page.text and "password" in page.text
    r = client.post("/login", data={"req": req, "secret": secret}, follow_redirects=False)
    return client_id, verifier, req, r


def test_unauthenticated_gets_401_with_metadata(app):
    client, *_ = app
    r = client.post("/mcp", json=INIT, headers=MCP_HEADERS)
    assert r.status_code == 401
    assert "resource_metadata=" in r.headers["www-authenticate"]
    meta = client.get("/.well-known/oauth-protected-resource/mcp").json()
    assert meta["resource"] == f"{BASE}/mcp"
    assert meta["authorization_servers"][0].rstrip("/") == BASE
    asm = client.get("/.well-known/oauth-authorization-server").json()
    assert asm["registration_endpoint"] == f"{BASE}/register"
    assert "S256" in asm["code_challenge_methods_supported"]


def test_full_oauth_flow_and_tools(app):
    client, hub, eng, product, state = app
    client_id, verifier, _, r = oauth_login(client)
    assert r.status_code == 302
    loc = r.headers["location"]
    assert loc.startswith(REDIRECT) and "state=xyz" in loc
    code = re.search(r"code=([^&]+)", loc).group(1)
    tok = client.post("/token", data={"grant_type": "authorization_code", "code": code,
                                      "redirect_uri": REDIRECT, "client_id": client_id,
                                      "code_verifier": verifier})
    assert tok.status_code == 200, tok.text
    tokens = tok.json()
    # A code works once.
    again = client.post("/token", data={"grant_type": "authorization_code", "code": code,
                                        "redirect_uri": REDIRECT, "client_id": client_id,
                                        "code_verifier": verifier})
    assert again.status_code == 400

    product.post("product", "project", "Estimate RAD-1 please.", "engineering")
    out = tool(client, tokens["access_token"], "read", {"me": "engineering", "channel": "project"})
    assert not out["isError"] and "Estimate RAD-1" in json.dumps(out)
    out = tool(client, tokens["access_token"], "post",
               {"me": "engineering", "channel": "project", "message": "Two days.", "to": "product"})
    assert not out["isError"]
    assert "Two days." in json.dumps(product.read("product", "project"))

    # Refresh rotates; the old refresh token is dead.
    ref = client.post("/token", data={"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"],
                                      "client_id": client_id})
    assert ref.status_code == 200, ref.text
    old = client.post("/token", data={"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"],
                                      "client_id": client_id})
    assert old.status_code == 400
    assert tool(client, ref.json()["access_token"], "channels", {})["isError"] is False

    # Only hashes reach the disk.
    saved = state.read_text()
    for value in (tokens["access_token"], tokens["refresh_token"], ref.json()["access_token"], SECRET):
        assert value not in saved


def test_login_page_lets_the_form_redirect_to_the_client(app):
    # Chrome checks form-action against the 302 that answers the POST, so a bare
    # 'self' blocks the return to claude.ai and the next tap says "expired".
    client, *_ = app
    _, _, req, r = oauth_login(client)
    page = client.get(f"/login?req={req}")
    assert "form-action 'self' https://claude.ai;" in page.headers["content-security-policy"] + ";"
    # A lost redirect can be retried: Allow again issues a new, different code.
    again = client.post("/login", data={"req": req, "secret": SECRET}, follow_redirects=False)
    assert again.status_code == 302 and again.headers["location"] != r.headers["location"]


def test_wrong_secret_refused_then_locked(app):
    client, *_ = app
    _, _, req, r = oauth_login(client, "wrong" * 8)
    assert r.status_code == 401 and "not the server secret" in r.text
    for _ in range(MAX_FAILURES - 1):
        client.post("/login", data={"req": req, "secret": "nope"})
    r = client.post("/login", data={"req": req, "secret": SECRET}, follow_redirects=False)
    assert r.status_code == 429


def test_static_secret_bearer(app):
    client, *_ = app
    out = tool(client, SECRET, "channels", {})
    assert not out["isError"] and "engineering" in json.dumps(out)
    r, _ = rpc(client, "x" * 40, INIT)
    assert r.status_code == 401


def test_foreign_host_refused(app):
    client, *_ = app
    r = client.post("/mcp", json=INIT, headers={**MCP_HEADERS, "Authorization": f"Bearer {SECRET}",
                                                "Host": "evil.example.net"})
    assert r.status_code in (400, 421)


def test_public_url_must_be_https(peers, tmp_path):  # noqa: F811
    _, eng, _ = peers
    with pytest.raises(ValueError):
        build_http_server(eng, "http://pc.example.com", secret=SECRET, state_path=tmp_path / "o.json")
