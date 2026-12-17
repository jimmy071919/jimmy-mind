#!/usr/bin/env python3
"""
JimmyFlow Server — Multi-user, zero-dependency flowchart server.
Supports account authentication (PBKDF2 + HttpOnly sessions), per-user isolated
workspaces, team collaboration (view/edit), public read-only share links,
optimistic concurrency control, and admin management.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import collections
import http.cookies
import json
import mimetypes
import os
import signal
import socket
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from auth_db import (
    ConflictError,
    JimmyFlowDB,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

BASE_DIR = Path(__file__).resolve().parent
LEGACY_DIAGRAMS_DIR = BASE_DIR / "diagrams"

STATIC_ALLOWED_EXTS = {".html", ".css", ".js", ".svg", ".png", ".ico"}
SESSION_COOKIE_NAME = "jf_session"


def _env_truthy(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def is_within_base(path: Path) -> bool:
    try:
        path.resolve().relative_to(BASE_DIR)
        return True
    except ValueError:
        return False


class RateLimiter:
    """Lightweight sliding-window IP rate limiter for auth endpoints."""

    def __init__(self, max_requests: int = 25, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, collections.deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits.setdefault(key, collections.deque())
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            if len(self._hits) > 2000:
                stale = [k for k, v in self._hits.items() if not v or v[-1] < cutoff]
                for k in stale:
                    del self._hits[k]
            return True


class JimmyFlowServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address,
        RequestHandlerClass,
        db: JimmyFlowDB,
        allow_shutdown: bool = False,
        cookie_secure: bool = False,
    ):
        super().__init__(server_address, RequestHandlerClass)
        self.db = db
        self.allow_shutdown = allow_shutdown
        self.cookie_secure = cookie_secure
        self.rate_limiter = RateLimiter(max_requests=25, window_seconds=60)


class JimmyFlowHandler(BaseHTTPRequestHandler):
    server_version = "JimmyFlowServer/2.0"

    def log_message(self, format, *args):
        # Quiet static logs; keep server stdout clean
        pass

    @property
    def db(self) -> JimmyFlowDB:
        return self.server.db  # type: ignore[attr-defined]

    def client_ip(self) -> str:
        xff = self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        if xff:
            return xff
        return self.client_address[0] if self.client_address else "unknown"

    def is_https(self) -> bool:
        if getattr(self.server, "cookie_secure", False):
            return True
        proto = self.headers.get("X-Forwarded-Proto", "").split(",")[0].strip().lower()
        return proto == "https"

    def get_session_token(self) -> str | None:
        raw_cookie = self.headers.get("Cookie")
        if not raw_cookie:
            return None
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(raw_cookie)
        except Exception:
            return None
        morsel = jar.get(SESSION_COOKIE_NAME)
        return morsel.value if morsel else None

    def current_user(self) -> dict | None:
        return self.db.get_user_by_session(self.get_session_token())

    def _build_session_cookie(self, token: str, max_age: int) -> str:
        parts = [
            f"{SESSION_COOKIE_NAME}={token}",
            "Path=/",
            "HttpOnly",
            "SameSite=Lax",
            f"Max-Age={max_age}",
        ]
        if self.is_https():
            parts.append("Secure")
        return "; ".join(parts)

    def _build_clear_cookie(self) -> str:
        parts = [
            f"{SESSION_COOKIE_NAME}=",
            "Path=/",
            "HttpOnly",
            "SameSite=Lax",
            "Max-Age=0",
        ]
        if self.is_https():
            parts.append("Secure")
        return "; ".join(parts)

    def _add_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")

    def send_json(self, payload, status: int = 200, extra_headers: list[tuple[str, str]] | None = None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._add_security_headers()
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValidationError("無效的請求內容長度")
        if length == 0:
            return {}
        if length < 0 or length > 50 * 1024 * 1024:
            raise ValidationError("請求內容過大")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            raise ValidationError("無效的 JSON 請求內容")

    def check_csrf(self) -> bool:
        """Guard state-changing API routes against cross-site request forgery."""
        origin = self.headers.get("Origin")
        if origin:
            parsed_origin = urllib.parse.urlparse(origin)
            expected_host = (
                self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or ""
            ).split(",")[0].strip().lower()
            if expected_host and parsed_origin.netloc.lower() != expected_host:
                return False
        return True

    def require_auth(self) -> dict | None:
        user = self.current_user()
        if not user:
            self.send_json({"error": "請先登入帳號", "authRequired": True}, 401)
            return None
        return user

    def require_admin(self) -> dict | None:
        user = self.require_auth()
        if not user:
            return None
        if user["role"] != "admin":
            self.send_json({"error": "僅系統管理員可執行此操作"}, 403)
            return None
        return user

    def handle_error(self, exc: Exception) -> None:
        if isinstance(exc, ValidationError):
            self.send_json({"error": str(exc)}, 400)
        elif isinstance(exc, PermissionDeniedError):
            self.send_json({"error": str(exc)}, 403)
        elif isinstance(exc, NotFoundError):
            self.send_json({"error": str(exc)}, 404)
        elif isinstance(exc, ConflictError):
            self.send_json(
                {
                    "error": str(exc),
                    "conflict": True,
                    "currentVersion": exc.current_version,
                    "updatedByName": exc.updated_by_name,
                    "updatedAt": exc.updated_at,
                },
                409,
            )
        else:
            self.send_json({"error": f"伺服器內部錯誤: {exc}"}, 500)

    # ------------------------------------------------------------------
    # GET
    # ------------------------------------------------------------------

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        try:
            # Friendly share URL redirect: /share/<token> -> /?share=<token>
            if path.startswith("/share/") and len(path) > len("/share/"):
                token = path[len("/share/"):].strip("/")
                self.send_response(302)
                self.send_header("Location", f"/?share={urllib.parse.quote(token)}")
                self._add_security_headers()
                self.end_headers()
                return

            if path == "/api/health":
                return self.send_json(
                    {
                        "ok": True,
                        "app": "JimmyFlow Server",
                        "version": "2.0.0",
                        "mode": "multi-user",
                        "allowShutdown": getattr(self.server, "allow_shutdown", False),
                        "allowRegistration": self.db.get_allow_registration(),
                        "hasUsers": self.db.has_users(),
                    }
                )

            if path == "/api/auth/me":
                user = self.current_user()
                return self.send_json(
                    {
                        "authenticated": user is not None,
                        "user": user,
                        "allowRegistration": self.db.get_allow_registration(),
                        "hasUsers": self.db.has_users(),
                    }
                )

            if path.startswith("/api/share/"):
                token = path[len("/api/share/"):].strip("/")
                data = self.db.get_diagram_by_share_token(token)
                return self.send_json(data)

            if path == "/api/diagrams":
                user = self.require_auth()
                if not user:
                    return
                return self.send_json(self.db.list_diagrams_for_user(user))

            if path == "/api/watch":
                user = self.require_auth()
                if not user:
                    return
                return self.send_json({"files": self.db.watch_for_user(user)})

            if path.startswith("/api/diagrams/"):
                user = self.require_auth()
                if not user:
                    return
                diag_id = path[len("/api/diagrams/"):].strip("/")
                data = self.db.get_diagram(user, diag_id)
                return self.send_json(data)

            if path == "/api/settings":
                user = self.require_auth()
                if not user:
                    return
                return self.send_json(self.db.get_user_settings(user["id"]))

            if path == "/api/admin/users":
                admin = self.require_admin()
                if not admin:
                    return
                return self.send_json(
                    {
                        "users": self.db.list_users(),
                        "allowRegistration": self.db.get_allow_registration(),
                    }
                )

            if path.startswith("/api/"):
                return self.send_json({"error": "找不到 API 路徑"}, 404)

            # Static file serving (strictly sandboxed to web frontend assets)
            self._serve_static(path)
        except Exception as exc:
            self.handle_error(exc)

    def _serve_static(self, path: str) -> None:
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        # Only allow index.html, css/*, js/*
        allowed_static = rel == "index.html" or rel.startswith("css/") or rel.startswith("js/")
        if not allowed_static:
            self.send_error(403, "Forbidden")
            return
        target = (BASE_DIR / rel).resolve()
        if not is_within_base(target) or not target.is_file():
            self.send_error(404, "Not Found")
            return
        if target.suffix.lower() not in STATIC_ALLOWED_EXTS:
            self.send_error(403, "Forbidden file type")
            return

        mime, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            mime = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            mime = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            mime = "text/html; charset=utf-8"
        elif not mime:
            mime = "application/octet-stream"

        content = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self._add_security_headers()
        self.end_headers()
        self.wfile.write(content)

    # ------------------------------------------------------------------
    # POST
    # ------------------------------------------------------------------

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if not self.check_csrf():
            return self.send_json({"error": "跨站來源被拒絕"}, 403)

        try:
            if path == "/api/auth/register":
                if not self.server.rate_limiter.allow(f"reg:{self.client_ip()}"):  # type: ignore[attr-defined]
                    return self.send_json({"error": "嘗試次數過多，請稍後再試"}, 429)
                body = self.read_json_body()
                user = self.db.register_user(
                    username=body.get("username", ""),
                    password=body.get("password", ""),
                    display_name=body.get("displayName", ""),
                )
                token, max_age = self.db.create_session(user["id"], self.headers.get("User-Agent", ""))
                return self.send_json(
                    {"ok": True, "user": user},
                    status=201,
                    extra_headers=[("Set-Cookie", self._build_session_cookie(token, max_age))],
                )

            if path == "/api/auth/login":
                if not self.server.rate_limiter.allow(f"login:{self.client_ip()}"):  # type: ignore[attr-defined]
                    return self.send_json({"error": "登入嘗試次數過多，請 1 分鐘後再試"}, 429)
                body = self.read_json_body()
                try:
                    user = self.db.authenticate(
                        username=body.get("username", ""),
                        password=body.get("password", ""),
                    )
                except PermissionDeniedError as e:
                    return self.send_json({"error": str(e)}, 401)
                token, max_age = self.db.create_session(user["id"], self.headers.get("User-Agent", ""))
                return self.send_json(
                    {"ok": True, "user": user},
                    extra_headers=[("Set-Cookie", self._build_session_cookie(token, max_age))],
                )

            if path == "/api/auth/logout":
                self.db.delete_session(self.get_session_token())
                return self.send_json(
                    {"ok": True},
                    extra_headers=[("Set-Cookie", self._build_clear_cookie())],
                )

            if path == "/api/auth/password":
                user = self.require_auth()
                if not user:
                    return
                body = self.read_json_body()
                self.db.change_password(
                    user_id=user["id"],
                    current_password=body.get("currentPassword", ""),
                    new_password=body.get("newPassword", ""),
                )
                return self.send_json({"ok": True})

            if path == "/api/diagrams":
                user = self.require_auth()
                if not user:
                    return
                body = self.read_json_body()
                diag_id = body.get("id") or f"flow_{int(time.time())}"
                vis = body.get("visibility") or "private"
                result = self.db.save_diagram(
                    user=user,
                    diag_id=diag_id,
                    data=body,
                    visibility=vis,
                    force_overwrite=True,
                )
                return self.send_json(result, 201)

            if path.startswith("/api/diagrams/") and path.endswith("/duplicate"):
                user = self.require_auth()
                if not user:
                    return
                diag_id = path[len("/api/diagrams/") : -len("/duplicate")].strip("/")
                body = self.read_json_body()
                res = self.db.duplicate_diagram(user, diag_id, new_title=body.get("title"))
                return self.send_json(res, 201)

            if path.startswith("/api/share/") and path.endswith("/clone"):
                user = self.require_auth()
                if not user:
                    return
                token = path[len("/api/share/") : -len("/clone")].strip("/")
                res = self.db.duplicate_from_share_token(user, token)
                return self.send_json(res, 201)

            if path == "/api/admin/users":
                admin = self.require_admin()
                if not admin:
                    return
                body = self.read_json_body()
                created = self.db.create_user(
                    username=body.get("username", ""),
                    password=body.get("password", ""),
                    display_name=body.get("displayName", ""),
                    role=body.get("role", "user"),
                )
                return self.send_json({"ok": True, "user": created}, 201)

            if path == "/api/shutdown":
                if not getattr(self.server, "allow_shutdown", False):
                    return self.send_json({"error": "多用戶伺服器模式已停用網頁關閉功能"}, 403)
                admin = self.require_admin()
                if not admin:
                    return
                self.send_json({"ok": True, "message": "Shutting down JimmyFlow server"})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            return self.send_json({"error": "找不到 API 路徑"}, 404)
        except Exception as exc:
            self.handle_error(exc)

    # ------------------------------------------------------------------
    # PUT
    # ------------------------------------------------------------------

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if not self.check_csrf():
            return self.send_json({"error": "跨站來源被拒絕"}, 403)

        try:
            if path.startswith("/api/diagrams/"):
                user = self.require_auth()
                if not user:
                    return
                diag_id = path[len("/api/diagrams/"):].strip("/")
                body = self.read_json_body()
                expected_version = body.get("_expectedVersion")
                force_overwrite = bool(body.get("_forceOverwrite", False))
                result = self.db.save_diagram(
                    user=user,
                    diag_id=diag_id,
                    data=body,
                    expected_version=expected_version,
                    force_overwrite=force_overwrite,
                )
                return self.send_json(result)

            if path == "/api/settings":
                user = self.require_auth()
                if not user:
                    return
                body = self.read_json_body()
                self.db.save_user_settings(user["id"], body)
                return self.send_json({"ok": True})

            if path == "/api/auth/profile":
                user = self.require_auth()
                if not user:
                    return
                body = self.read_json_body()
                updated = self.db.update_profile(user["id"], body.get("displayName", ""))
                return self.send_json({"ok": True, "user": updated})

            if path == "/api/admin/config":
                admin = self.require_admin()
                if not admin:
                    return
                body = self.read_json_body()
                if "allowRegistration" in body:
                    val = self.db.set_allow_registration(bool(body["allowRegistration"]))
                    return self.send_json({"ok": True, "allowRegistration": val})
                return self.send_json({"ok": True, "allowRegistration": self.db.get_allow_registration()})

            return self.send_json({"error": "找不到 API 路徑"}, 404)
        except Exception as exc:
            self.handle_error(exc)

    # ------------------------------------------------------------------
    # PATCH
    # ------------------------------------------------------------------

    def do_PATCH(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if not self.check_csrf():
            return self.send_json({"error": "跨站來源被拒絕"}, 403)

        try:
            if path.startswith("/api/diagrams/") and path.endswith("/sharing"):
                user = self.require_auth()
                if not user:
                    return
                diag_id = path[len("/api/diagrams/") : -len("/sharing")].strip("/")
                body = self.read_json_body()
                res = self.db.update_sharing(
                    user=user,
                    diag_id=diag_id,
                    visibility=body.get("visibility"),
                    enable_share_link=body.get("enableShareLink"),
                    regenerate_share_link=bool(body.get("regenerateShareLink", False)),
                )
                return self.send_json(res)

            if path.startswith("/api/admin/users/"):
                admin = self.require_admin()
                if not admin:
                    return
                raw_uid = path[len("/api/admin/users/"):].strip("/")
                try:
                    target_uid = int(raw_uid)
                except ValueError:
                    raise ValidationError("無效的使用者 ID")
                body = self.read_json_body()
                updated = self.db.admin_update_user(
                    actor=admin,
                    target_user_id=target_uid,
                    display_name=body.get("displayName"),
                    role=body.get("role"),
                    is_active=body.get("isActive"),
                    new_password=body.get("password"),
                )
                return self.send_json({"ok": True, "user": updated})

            return self.send_json({"error": "找不到 API 路徑"}, 404)
        except Exception as exc:
            self.handle_error(exc)

    # ------------------------------------------------------------------
    # DELETE
    # ------------------------------------------------------------------

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if not self.check_csrf():
            return self.send_json({"error": "跨站來源被拒絕"}, 403)

        try:
            if path.startswith("/api/diagrams/"):
                user = self.require_auth()
                if not user:
                    return
                diag_id = path[len("/api/diagrams/"):].strip("/")
                self.db.delete_diagram(user, diag_id)
                return self.send_json({"ok": True})

            if path.startswith("/api/admin/users/"):
                admin = self.require_admin()
                if not admin:
                    return
                raw_uid = path[len("/api/admin/users/"):].strip("/")
                try:
                    target_uid = int(raw_uid)
                except ValueError:
                    raise ValidationError("無效的使用者 ID")
                self.db.admin_delete_user(admin, target_uid)
                return self.send_json({"ok": True})

            return self.send_json({"error": "找不到 API 路徑"}, 404)
        except Exception as exc:
            self.handle_error(exc)


def pick_port(host: str = "0.0.0.0", preferred: int = 18420) -> int:
    for port in range(preferred, preferred + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def main():
    open_browser = "--open-browser" in sys.argv or _env_truthy("OPEN_BROWSER", False)
    allow_shutdown = "--allow-shutdown" in sys.argv or _env_truthy("ALLOW_SHUTDOWN", False)
    cookie_secure = "--cookie-secure" in sys.argv or _env_truthy("COOKIE_SECURE", False)
    default_allow_reg = _env_truthy("ALLOW_REGISTRATION", True)
    session_ttl_days = int(os.environ.get("SESSION_TTL_DAYS", "7") or "7")

    host = os.environ.get("HOST", "0.0.0.0")
    port_arg = int(os.environ["PORT"]) if os.environ.get("PORT") else 18420
    data_dir = Path(os.environ.get("DATA_DIR") or (BASE_DIR / "data")).resolve()

    for i, arg in enumerate(sys.argv):
        if arg == "--host" and i + 1 < len(sys.argv):
            host = sys.argv[i + 1]
        elif arg == "--port" and i + 1 < len(sys.argv):
            port_arg = int(sys.argv[i + 1])
        elif arg == "--data-dir" and i + 1 < len(sys.argv):
            data_dir = Path(sys.argv[i + 1]).resolve()
        elif arg == "--no-browser":
            open_browser = False

    db = JimmyFlowDB(
        data_dir=data_dir,
        legacy_diagrams_dir=LEGACY_DIAGRAMS_DIR,
        default_allow_registration=default_allow_reg,
        session_ttl_days=session_ttl_days,
    )

    seeded = db.bootstrap_admin_from_env(
        username=os.environ.get("ADMIN_USERNAME"),
        password=os.environ.get("ADMIN_PASSWORD"),
        display_name=os.environ.get("ADMIN_DISPLAY_NAME"),
    )

    port = port_arg
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{display_host}:{port}"

    server = JimmyFlowServer(
        (host, port),
        JimmyFlowHandler,
        db=db,
        allow_shutdown=allow_shutdown,
        cookie_secure=cookie_secure,
    )

    def _handle_sigterm(signum, frame):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _handle_sigterm)

    print("================================================", flush=True)
    print("  JimmyFlow Server 多用戶流程圖伺服器已啟動", flush=True)
    print(f"  監聽位址: http://{host}:{port}  (本機開啟: {url})", flush=True)
    print(f"  資料目錄: {data_dir}", flush=True)
    print(f"  公開註冊: {'開啟' if db.get_allow_registration() else '關閉（僅管理員開帳）'}", flush=True)
    if seeded:
        print(f"  已依環境變數建立預設管理員帳號: {os.environ.get('ADMIN_USERNAME')}", flush=True)
    elif not db.has_users():
        print("  首次啟動：第一位註冊的帳號將自動成為系統管理員", flush=True)
    print("================================================", flush=True)

    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nJimmyFlow Server 已安全關閉。", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
