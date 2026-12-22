"""Remote mode for the Telegram transport: streamable HTTP with a one-owner OAuth server.

`python -m powerchannel.telegram serve --profile P --http --public-url https://host`
serves the same five tools at `<public-url>/mcp`, so a hosted client such as a
claude.ai custom connector can use them. Every request needs a bearer token:

- OAuth 2.1 (what claude.ai uses): the client registers itself, then sends the
  owner to `/login`, where the owner unlocks it with the server secret once.
  Access tokens last an hour and refresh tokens rotate.
- The server secret itself as a static bearer header, for clients that take a
  fixed header (Claude Code `--header`, request-header connectors).

The secret comes from POWERCHANNEL_HTTP_SECRET or a 0600 file made by
`http-secret`. Only hashes of issued tokens are written to disk.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    RefreshToken,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

ACCESS_TTL = 3600
REFRESH_TTL = 30 * 86400
CODE_TTL = 300
LOGIN_TTL = 600
MAX_FAILURES = 5
LOCKOUT = 900
MIN_SECRET = 24
STATIC_CLIENT = "static-secret"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def secret_path(root: Path) -> Path:
    return root / "http.secret"


def load_secret(root: Path) -> str:
    secret = os.environ.get("POWERCHANNEL_HTTP_SECRET", "").strip()
    path = secret_path(root)
    if not secret and path.exists():
        secret = path.read_text(encoding="utf-8").strip()
    if not secret:
        raise ValueError("No HTTP secret. Run http-secret or set POWERCHANNEL_HTTP_SECRET.")
    if len(secret) < MIN_SECRET:
        raise ValueError(f"The HTTP secret must be at least {MIN_SECRET} characters.")
    return secret


def create_secret(root: Path) -> tuple[str, bool]:
    """Return the stored secret, creating it (mode 0600) when there is none."""
    path = secret_path(root)
    if path.exists():
        return path.read_text(encoding="utf-8").strip(), False
    path.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_urlsafe(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(secret + "\n")
    return secret, True


class OwnerAuth:
    """OAuth authorization server with exactly one resource owner: whoever knows the secret."""

    def __init__(self, secret: str, state_path: Path, base_url: str):
        self.secret = secret
        self.state_path = state_path
        self.base_url = base_url.rstrip("/")
        self.lock = threading.Lock()
        self.pending: dict[str, tuple[str, AuthorizationParams, float]] = {}
        self.codes: dict[str, AuthorizationCode] = {}
        self.failures: list[float] = []
        self.clients: dict[str, dict] = {}
        self.access: dict[str, dict] = {}
        self.refresh: dict[str, dict] = {}
        if state_path.exists():
            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.clients = state.get("clients", {})
            self.access = state.get("access", {})
            self.refresh = state.get("refresh", {})

    # persistence -------------------------------------------------------
    def _save(self):
        now = time.time()
        self.access = {k: v for k, v in self.access.items() if v["expires_at"] > now}
        self.refresh = {k: v for k, v in self.refresh.items() if v["expires_at"] > now}
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump({"clients": self.clients, "access": self.access, "refresh": self.refresh}, out)
        os.replace(tmp, self.state_path)

    # owner login ---------------------------------------------------------
    def locked_out(self) -> bool:
        now = time.time()
        self.failures = [t for t in self.failures if now - t < LOCKOUT]
        return len(self.failures) >= MAX_FAILURES

    def check_secret(self, attempt: str) -> bool:
        with self.lock:
            if self.locked_out():
                return False
            ok = hmac.compare_digest(attempt.strip().encode(), self.secret.encode())
            if not ok:
                self.failures.append(time.time())
            return ok

    def pending_request(self, req: str):
        with self.lock:
            now = time.time()
            self.pending = {k: v for k, v in self.pending.items() if v[2] > now}
            return self.pending.get(req)

    def approve(self, req: str) -> str:
        """Turn an unlocked login into a redirect carrying a one-time code."""
        with self.lock:
            # Kept until it expires: if the browser loses the redirect, Allow can be
            # pressed again. Each press issues a fresh single-use code.
            client_id, params, expires = self.pending[req]
            if expires < time.time():
                del self.pending[req]
                raise KeyError(req)
            code = secrets.token_urlsafe(32)
            self.codes[code] = AuthorizationCode(
                code=code, scopes=params.scopes or [], expires_at=time.time() + CODE_TTL,
                client_id=client_id, code_challenge=params.code_challenge,
                redirect_uri=params.redirect_uri,
                redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
                resource=params.resource, subject="owner")
            return construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state)

    # OAuthAuthorizationServerProvider ------------------------------------
    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        data = self.clients.get(client_id)
        return OAuthClientInformationFull.model_validate(data) if data else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        with self.lock:
            self.clients[client_info.client_id] = client_info.model_dump(mode="json", exclude_none=True)
            self._save()

    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        req = secrets.token_urlsafe(24)
        with self.lock:
            self.pending[req] = (client.client_id, params, time.time() + LOGIN_TTL)
        return f"{self.base_url}/login?req={req}"

    async def load_authorization_code(self, client, authorization_code: str):
        code = self.codes.get(authorization_code)
        if code and code.client_id == client.client_id and code.expires_at > time.time():
            return code
        return None

    def _issue(self, client_id: str, scopes: list[str], resource: str | None) -> OAuthToken:
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = time.time()
        record = {"client_id": client_id, "scopes": scopes, "resource": resource}
        self.access[_hash(access)] = {**record, "expires_at": int(now + ACCESS_TTL)}
        self.refresh[_hash(refresh)] = {**record, "expires_at": int(now + REFRESH_TTL)}
        self._save()
        return OAuthToken(access_token=access, token_type="Bearer", expires_in=ACCESS_TTL,
                          refresh_token=refresh, scope=" ".join(scopes) or None)

    async def exchange_authorization_code(self, client, authorization_code: AuthorizationCode) -> OAuthToken:
        with self.lock:
            if self.codes.pop(authorization_code.code, None) is None:
                raise TokenError("invalid_grant", "authorization code already used")
            return self._issue(client.client_id, authorization_code.scopes, getattr(authorization_code, "resource", None))

    async def load_refresh_token(self, client, refresh_token: str) -> RefreshToken | None:
        data = self.refresh.get(_hash(refresh_token))
        if not data or data["client_id"] != client.client_id or data["expires_at"] <= time.time():
            return None
        return RefreshToken(token=refresh_token, client_id=data["client_id"], scopes=data["scopes"],
                            expires_at=data["expires_at"], resource=data.get("resource"), subject="owner")

    async def exchange_refresh_token(self, client, refresh_token: RefreshToken, scopes: list[str]) -> OAuthToken:
        with self.lock:
            if self.refresh.pop(_hash(refresh_token.token), None) is None:
                raise TokenError("invalid_grant", "refresh token already used")
            return self._issue(client.client_id, scopes or refresh_token.scopes, getattr(refresh_token, "resource", None))

    async def load_access_token(self, token: str) -> AccessToken | None:
        if hmac.compare_digest(token.encode(), self.secret.encode()):
            return AccessToken(token=token, client_id=STATIC_CLIENT, scopes=[], subject="owner")
        data = self.access.get(_hash(token))
        if not data or data["expires_at"] <= time.time():
            return None
        return AccessToken(token=token, client_id=data["client_id"], scopes=data["scopes"],
                           expires_at=data["expires_at"], resource=data.get("resource"), subject="owner")

    async def revoke_token(self, token) -> None:
        with self.lock:
            self.access.pop(_hash(token.token), None)
            self.refresh.pop(_hash(token.token), None)
            self._save()


_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>PowerChannel Online</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{{font:16px system-ui,sans-serif;background:#EEF1F0;color:#14181A;display:grid;place-items:center;min-height:100vh;margin:0}}
main{{background:#fff;border:1px solid #C3CBC9;padding:28px;max-width:380px}}h1{{font-size:18px;margin:0 0 8px}}
p{{margin:0 0 16px;color:#3a4245}}input{{width:100%;box-sizing:border-box;padding:8px;font:inherit;border:1px solid #C3CBC9}}
button{{margin-top:12px;padding:8px 16px;font:inherit;background:#14181A;color:#fff;border:0;cursor:pointer}}
.err{{color:#B4552D}}</style></head><body><main><h1>PowerChannel Online</h1>{body}</main></body></html>"""


def login_routes(auth: OwnerAuth, mcp):
    from starlette.requests import Request
    from starlette.responses import HTMLResponse, RedirectResponse

    def page(body, status=200, redirect_uri=None):
        # Chrome applies form-action to the redirect that answers the form POST
        # too, so the client's callback origin must be allowed alongside 'self'.
        targets = "'self'"
        if redirect_uri:
            u = urlparse(str(redirect_uri))
            if u.scheme in ("https", "http") and re.fullmatch(r"[A-Za-z0-9.\-:\[\]]+", u.netloc):
                targets += f" {u.scheme}://{u.netloc}"
        return HTMLResponse(_PAGE.format(body=body), status_code=status,
                            headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY",
                                     "Content-Security-Policy": f"default-src 'none'; style-src 'unsafe-inline'; form-action {targets}"})

    def form(req, client, error=""):
        name = html.escape(client.get("client_name") or "An MCP client")
        err = f'<p class="err">{html.escape(error)}</p>' if error else ""
        return (f"<p><b>{name}</b> asks to use this channel's tools: read, post and acknowledge messages "
                f"as this bot.</p>{err}<form method=post><input type=hidden name=req value=\"{html.escape(req)}\">"
                f"<input type=password name=secret autocomplete=current-password placeholder=\"Server secret\" autofocus>"
                f"<button type=submit>Allow</button></form>")

    @mcp.custom_route("/login", methods=["GET", "POST"])
    async def login(request: Request):
        if request.method == "GET":
            req = request.query_params.get("req", "")
            secret = None
        else:
            data = await request.form()
            req, secret = str(data.get("req", "")), str(data.get("secret", ""))
        pending = auth.pending_request(req)
        if not pending:
            return page("<p>This sign-in link has expired. Start again from the app.</p>", 400)
        client = auth.clients.get(pending[0], {})
        redirect_uri = pending[1].redirect_uri
        if secret is None:
            return page(form(req, client), redirect_uri=redirect_uri)
        if auth.locked_out():
            return page("<p class=err>Too many wrong attempts. Try again in 15 minutes.</p>", 429)
        if not auth.check_secret(secret):
            return page(form(req, client, "That is not the server secret."), 401, redirect_uri)
        return RedirectResponse(auth.approve(req), status_code=302)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request):
        return HTMLResponse("ok")


def http_settings(public_url: str, host: str, port: int) -> dict:
    """FastMCP keyword arguments for remote mode."""
    from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
    from mcp.server.transport_security import TransportSecuritySettings

    base = public_url.rstrip("/")
    parsed = urlparse(base)
    local = parsed.hostname in ("localhost", "127.0.0.1")
    if parsed.scheme != "https" and not local:
        raise ValueError("--public-url must be https (http only for localhost).")
    if parsed.path not in ("", "/"):
        raise ValueError("--public-url must be the bare origin, like https://example.com.")
    return dict(
        host=host, port=port,
        auth=AuthSettings(
            issuer_url=base, resource_server_url=f"{base}/mcp", validate_token_resource=False,
            client_registration_options=ClientRegistrationOptions(enabled=True),
            revocation_options=RevocationOptions(enabled=True)),
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[parsed.netloc, f"127.0.0.1:{port}", f"localhost:{port}"],
            allowed_origins=[base]),
    )
