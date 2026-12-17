#!/usr/bin/env python3
"""
JimmyFlow Multi-User Storage & Auth Engine (Pure Python stdlib + SQLite).
Zero external dependencies. Manages users, PBKDF2 passwords, hashed sessions,
per-user isolated diagram storage, team sharing, public read-only links,
and optimistic concurrency control (version conflict detection).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

PBKDF2_ITERATIONS = 260_000
VALID_VISIBILITIES = ("private", "team_view", "team_edit")
VALID_ROLES = ("admin", "user")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.\-]{2,32}$")


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def localnow_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def sanitize_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+", "_", str(raw or "")).strip("_")
    return cleaned[:80] or f"flow_{int(time.time())}"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iter_s, salt_hex, hash_hex = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iters = int(iter_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_welcome_diagram(diag_id: str = "welcome_flowchart") -> dict[str, Any]:
    now = localnow_iso()
    return {
        "id": diag_id,
        "title": "歡迎使用 JimmyFlow 流程圖",
        "createdAt": now,
        "updatedAt": now,
        "theme": "light",
        "bgPattern": "grid",
        "snapToGrid": True,
        "defaultEdgeType": "orthogonal",
        "nodes": [
            {
                "id": "n_start",
                "type": "terminator",
                "x": 320,
                "y": 60,
                "w": 160,
                "h": 54,
                "text": "開始繪製流程圖",
                "note": "雙擊任何節點即可編輯文字；從左側元件庫拖曳或點擊即可新增圖形。",
                "style": {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"},
                "zIndex": 1,
            },
            {
                "id": "n_step1",
                "type": "process",
                "x": 300,
                "y": 170,
                "w": 200,
                "h": 64,
                "text": "從節點四邊圓點\n拖曳拉出連線箭頭",
                "note": "拖到空白處放開可直接建立下一個步驟節點！",
                "style": {},
                "zIndex": 2,
            },
            {
                "id": "n_dec",
                "type": "decision",
                "x": 310,
                "y": 290,
                "w": 180,
                "h": 96,
                "text": "需要與團隊協作？",
                "note": "點擊右上角「分享」按鈕可設為團隊檢視/協作，或產生唯讀公開連結。",
                "style": {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"},
                "zIndex": 3,
            },
            {
                "id": "n_yes",
                "type": "io",
                "x": 90,
                "y": 440,
                "w": 200,
                "h": 64,
                "text": "開啟團隊共用 / 分享連結",
                "style": {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"},
                "zIndex": 4,
            },
            {
                "id": "n_no",
                "type": "document",
                "x": 510,
                "y": 440,
                "w": 190,
                "h": 68,
                "text": "個人空間獨立保存",
                "style": {"fill": "#ede9fe", "stroke": "#7c3aed", "textColor": "#5b21b6"},
                "zIndex": 5,
            },
            {
                "id": "n_db",
                "type": "database",
                "x": 310,
                "y": 560,
                "w": 180,
                "h": 72,
                "text": "伺服器即時存檔\n與版本衝突保護",
                "note": "多人協作時自動偵測版本衝突，避免互相覆蓋。",
                "style": {"fill": "#e0f2fe", "stroke": "#0284c7", "textColor": "#075985"},
                "zIndex": 6,
            },
            {
                "id": "n_end",
                "type": "terminator",
                "x": 320,
                "y": 680,
                "w": 160,
                "h": 54,
                "text": "匯出 PNG / SVG / Mermaid",
                "style": {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#14532d"},
                "zIndex": 7,
            },
        ],
        "edges": [
            {
                "id": "e_1",
                "from": "n_start",
                "fromPort": "bottom",
                "to": "n_step1",
                "toPort": "top",
                "label": "",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {},
            },
            {
                "id": "e_2",
                "from": "n_step1",
                "fromPort": "bottom",
                "to": "n_dec",
                "toPort": "top",
                "label": "",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {},
            },
            {
                "id": "e_3",
                "from": "n_dec",
                "fromPort": "left",
                "to": "n_yes",
                "toPort": "top",
                "label": "是",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {"stroke": "#16a34a"},
            },
            {
                "id": "e_4",
                "from": "n_dec",
                "fromPort": "right",
                "to": "n_no",
                "toPort": "top",
                "label": "否",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {"stroke": "#7c3aed"},
            },
            {
                "id": "e_5",
                "from": "n_yes",
                "fromPort": "bottom",
                "to": "n_db",
                "toPort": "left",
                "label": "",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {},
            },
            {
                "id": "e_6",
                "from": "n_no",
                "fromPort": "bottom",
                "to": "n_db",
                "toPort": "right",
                "label": "",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {},
            },
            {
                "id": "e_7",
                "from": "n_db",
                "fromPort": "bottom",
                "to": "n_end",
                "toPort": "top",
                "label": "完成",
                "type": "orthogonal",
                "arrowStart": "none",
                "arrowEnd": "arrow",
                "style": {},
            },
        ],
    }


class ConflictError(Exception):
    def __init__(self, current_version: int, updated_by_name: str, updated_at: str):
        super().__init__("版本衝突：此流程圖已被其他成員更新")
        self.current_version = current_version
        self.updated_by_name = updated_by_name
        self.updated_at = updated_at


class PermissionDeniedError(Exception):
    pass


class NotFoundError(Exception):
    pass


class ValidationError(Exception):
    pass


class JimmyFlowDB:
    def __init__(
        self,
        data_dir: Path,
        legacy_diagrams_dir: Path | None = None,
        default_allow_registration: bool = True,
        session_ttl_days: int = 7,
    ):
        self.data_dir = Path(data_dir).resolve()
        self.diagrams_root = self.data_dir / "diagrams"
        self.db_path = self.data_dir / "jimmyflow.db"
        self.legacy_diagrams_dir = legacy_diagrams_dir.resolve() if legacy_diagrams_dir else None
        self.session_ttl_days = max(1, int(session_ttl_days))
        self._lock = threading.RLock()

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.diagrams_root.mkdir(parents=True, exist_ok=True)
        self._init_schema(default_allow_registration=default_allow_registration)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    def _init_schema(self, default_allow_registration: bool = True) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    last_login_at TEXT
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    user_agent TEXT,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
                CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);

                CREATE TABLE IF NOT EXISTS app_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS diagrams (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    theme TEXT NOT NULL DEFAULT 'light',
                    visibility TEXT NOT NULL DEFAULT 'private',
                    share_token TEXT UNIQUE,
                    version INTEGER NOT NULL DEFAULT 1,
                    node_count INTEGER NOT NULL DEFAULT 0,
                    edge_count INTEGER NOT NULL DEFAULT 0,
                    file_path TEXT NOT NULL,
                    updated_by INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    mtime_ns INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL
                );
                CREATE INDEX IF NOT EXISTS idx_diagrams_owner ON diagrams(owner_id);
                CREATE INDEX IF NOT EXISTS idx_diagrams_visibility ON diagrams(visibility);
                CREATE INDEX IF NOT EXISTS idx_diagrams_share ON diagrams(share_token);

                CREATE TABLE IF NOT EXISTS user_settings (
                    user_id INTEGER PRIMARY KEY,
                    settings_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                """
            )
            cur = conn.execute("SELECT value FROM app_config WHERE key = 'allow_registration'")
            if cur.fetchone() is None:
                conn.execute(
                    "INSERT INTO app_config (key, value) VALUES ('allow_registration', ?)",
                    ("1" if default_allow_registration else "0",),
                )

    def _safe_diagram_file(self, owner_id: int, diag_id: str) -> Path:
        owner_dir = (self.diagrams_root / str(int(owner_id))).resolve()
        owner_dir.mkdir(parents=True, exist_ok=True)
        target = (owner_dir / f"{sanitize_id(diag_id)}.json").resolve()
        target.relative_to(self.diagrams_root)
        return target

    def _resolve_stored_file(self, rel_path: str) -> Path:
        target = (self.data_dir / rel_path).resolve()
        target.relative_to(self.diagrams_root)
        return target

    # ------------------------------------------------------------------
    # App Config & Bootstrap
    # ------------------------------------------------------------------

    def get_allow_registration(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM app_config WHERE key = 'allow_registration'").fetchone()
            return bool(row and row["value"] == "1")

    def set_allow_registration(self, allow: bool) -> bool:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO app_config (key, value) VALUES ('allow_registration', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("1" if allow else "0",),
            )
        return bool(allow)

    def has_users(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            return row is not None

    def bootstrap_admin_from_env(self, username: str | None, password: str | None, display_name: str | None = None) -> bool:
        """Create initial admin if DB has no users and env credentials are supplied."""
        if not username or not password:
            return False
        with self._lock:
            if self.has_users():
                return False
            self.create_user(
                username=username,
                password=password,
                display_name=display_name or "系統管理員",
                role="admin",
                migrate_legacy=True,
            )
            return True

    # ------------------------------------------------------------------
    # Users & Auth
    # ------------------------------------------------------------------

    def _user_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "username": row["username"],
            "displayName": row["display_name"],
            "role": row["role"],
            "isActive": bool(row["is_active"]),
            "createdAt": row["created_at"],
            "lastLoginAt": row["last_login_at"],
        }

    def validate_username(self, raw: str) -> str:
        username = (raw or "").strip().lower()
        if not USERNAME_RE.match(username):
            raise ValidationError("帳號須為 2～32 字元，僅支援英數字、底線、連字號與點")
        return username

    def validate_password(self, password: str) -> str:
        if not isinstance(password, str) or len(password) < 6:
            raise ValidationError("密碼長度至少需 6 個字元")
        if len(password) > 128:
            raise ValidationError("密碼長度不可超過 128 個字元")
        return password

    def register_user(self, username: str, password: str, display_name: str = "") -> dict[str, Any]:
        with self._lock:
            first_user = not self.has_users()
            if not first_user and not self.get_allow_registration():
                raise PermissionDeniedError("目前未開放自行註冊，請聯繫管理員建立帳號")
            role = "admin" if first_user else "user"
            return self.create_user(
                username=username,
                password=password,
                display_name=display_name,
                role=role,
                migrate_legacy=first_user,
            )

    def create_user(
        self,
        username: str,
        password: str,
        display_name: str = "",
        role: str = "user",
        migrate_legacy: bool = False,
    ) -> dict[str, Any]:
        clean_username = self.validate_username(username)
        clean_password = self.validate_password(password)
        clean_display = (display_name or "").strip()[:40] or clean_username
        clean_role = role if role in VALID_ROLES else "user"
        pw_hash = hash_password(clean_password)
        now = localnow_iso()

        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT id FROM users WHERE username = ?", (clean_username,)).fetchone()
            if existing:
                raise ValidationError(f"帳號「{clean_username}」已被使用")
            cur = conn.execute(
                """
                INSERT INTO users (username, display_name, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (clean_username, clean_display, pw_hash, clean_role, now),
            )
            user_id = int(cur.lastrowid)
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            user = self._user_dict(row)

        # Populate initial diagrams for this user
        imported = 0
        if migrate_legacy:
            imported = self._migrate_legacy_diagrams(user)
        if imported == 0:
            self._create_welcome_for_user(user)
        return user

    def _migrate_legacy_diagrams(self, user: dict[str, Any]) -> int:
        if not self.legacy_diagrams_dir or not self.legacy_diagrams_dir.is_dir():
            return 0
        count = 0
        for f in sorted(self.legacy_diagrams_dir.glob("*.json")):
            try:
                raw = json.loads(f.read_text(encoding="utf-8"))
                if not isinstance(raw, dict) or not isinstance(raw.get("nodes"), list):
                    continue
                diag_id = self._unique_diagram_id(f.stem)
                raw["id"] = diag_id
                self.save_diagram(user=user, diag_id=diag_id, data=raw, force_overwrite=True)
                count += 1
            except Exception:
                continue
        return count

    def _create_welcome_for_user(self, user: dict[str, Any]) -> None:
        diag_id = self._unique_diagram_id(f"welcome_{user['username']}")
        welcome = build_welcome_diagram(diag_id=diag_id)
        self.save_diagram(user=user, diag_id=diag_id, data=welcome, force_overwrite=True)

    def _unique_diagram_id(self, preferred: str) -> str:
        base = sanitize_id(preferred)
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM diagrams WHERE id = ?", (base,)).fetchone()
            if row is None:
                return base
            for _ in range(12):
                candidate = sanitize_id(f"{base}_{secrets.token_hex(3)}")
                if conn.execute("SELECT 1 FROM diagrams WHERE id = ?", (candidate,)).fetchone() is None:
                    return candidate
        return f"flow_{secrets.token_hex(6)}"

    def authenticate(self, username: str, password: str) -> dict[str, Any]:
        clean_username = (username or "").strip().lower()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (clean_username,)).fetchone()
            if not row or not verify_password(password or "", row["password_hash"]):
                raise PermissionDeniedError("帳號或密碼錯誤")
            if not row["is_active"]:
                raise PermissionDeniedError("此帳號已被管理員停用")
            now = localnow_iso()
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
            return self._user_dict(updated)

    def create_session(self, user_id: int, user_agent: str = "") -> tuple[str, int]:
        token = secrets.token_urlsafe(32)
        token_h = hash_token(token)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=self.session_ttl_days)
        max_age = self.session_ttl_days * 86400

        with self._lock, self._connect() as conn:
            # Opportunistic cleanup of expired sessions
            conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(timespec="seconds"),))
            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, expires_at, created_at, user_agent)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    token_h,
                    int(user_id),
                    expires.isoformat(timespec="seconds"),
                    now.isoformat(timespec="seconds"),
                    (user_agent or "")[:200],
                ),
            )
        return token, max_age

    def get_user_by_session(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        token_h = hash_token(token)
        now_iso = utcnow_iso()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at > ? AND u.is_active = 1
                """,
                (token_h, now_iso),
            ).fetchone()
            if not row:
                return None
            return self._user_dict(row)

    def delete_session(self, token: str | None) -> None:
        if not token:
            return
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))

    def update_profile(self, user_id: int, display_name: str) -> dict[str, Any]:
        clean = (display_name or "").strip()[:40]
        if not clean:
            raise ValidationError("顯示名稱不可為空")
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE users SET display_name = ? WHERE id = ?", (clean, int(user_id)))
            row = conn.execute("SELECT * FROM users WHERE id = ?", (int(user_id),)).fetchone()
            if not row:
                raise NotFoundError("找不到使用者")
            return self._user_dict(row)

    def change_password(self, user_id: int, current_password: str, new_password: str) -> None:
        self.validate_password(new_password)
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (int(user_id),)).fetchone()
            if not row:
                raise NotFoundError("找不到使用者")
            if not verify_password(current_password or "", row["password_hash"]):
                raise PermissionDeniedError("目前密碼不正確")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (hash_password(new_password), int(user_id)),
            )

    # ------------------------------------------------------------------
    # Admin User Management
    # ------------------------------------------------------------------

    def list_users(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT u.*, (SELECT COUNT(*) FROM diagrams d WHERE d.owner_id = u.id) AS diagram_count
                FROM users u
                ORDER BY CASE WHEN u.role = 'admin' THEN 0 ELSE 1 END, u.id ASC
                """
            ).fetchall()
            out = []
            for r in rows:
                item = self._user_dict(r)
                item["diagramCount"] = int(r["diagram_count"])
                out.append(item)
            return out

    def _count_active_admins(self, conn: sqlite3.Connection) -> int:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin' AND is_active = 1"
        ).fetchone()
        return int(row["cnt"]) if row else 0

    def admin_update_user(
        self,
        actor: dict[str, Any],
        target_user_id: int,
        display_name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        new_password: str | None = None,
    ) -> dict[str, Any]:
        if actor["role"] != "admin":
            raise PermissionDeniedError("僅管理員可執行此操作")
        with self._lock, self._connect() as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (int(target_user_id),)).fetchone()
            if not target:
                raise NotFoundError("找不到該使用者")

            next_role = target["role"]
            next_active = int(target["is_active"])
            next_display = target["display_name"]

            if display_name is not None:
                clean_d = display_name.strip()[:40]
                if not clean_d:
                    raise ValidationError("顯示名稱不可為空")
                next_display = clean_d

            if role is not None:
                if role not in VALID_ROLES:
                    raise ValidationError("無效的角色類型")
                next_role = role

            if is_active is not None:
                next_active = 1 if is_active else 0

            # Protect last active admin
            was_active_admin = target["role"] == "admin" and int(target["is_active"]) == 1
            will_be_active_admin = next_role == "admin" and next_active == 1
            if was_active_admin and not will_be_active_admin:
                if self._count_active_admins(conn) <= 1:
                    raise ValidationError("系統至少必須保留一位啟用中的管理員")

            conn.execute(
                "UPDATE users SET display_name = ?, role = ?, is_active = ? WHERE id = ?",
                (next_display, next_role, next_active, int(target_user_id)),
            )

            if new_password is not None and new_password != "":
                self.validate_password(new_password)
                conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (hash_password(new_password), int(target_user_id)),
                )

            if next_active == 0:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (int(target_user_id),))

            updated = conn.execute("SELECT * FROM users WHERE id = ?", (int(target_user_id),)).fetchone()
            return self._user_dict(updated)

    def admin_delete_user(self, actor: dict[str, Any], target_user_id: int) -> None:
        if actor["role"] != "admin":
            raise PermissionDeniedError("僅管理員可執行此操作")
        if int(actor["id"]) == int(target_user_id):
            raise ValidationError("不可刪除目前登入中的自己帳號")
        with self._lock, self._connect() as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (int(target_user_id),)).fetchone()
            if not target:
                raise NotFoundError("找不到該使用者")
            if target["role"] == "admin" and int(target["is_active"]) == 1:
                if self._count_active_admins(conn) <= 1:
                    raise ValidationError("系統至少必須保留一位管理員")

            # Collect diagram files to remove from disk
            files = conn.execute(
                "SELECT file_path FROM diagrams WHERE owner_id = ?", (int(target_user_id),)
            ).fetchall()
            conn.execute("DELETE FROM users WHERE id = ?", (int(target_user_id),))

        for row in files:
            try:
                p = self._resolve_stored_file(row["file_path"])
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        owner_dir = self.diagrams_root / str(int(target_user_id))
        try:
            if owner_dir.is_dir() and not any(owner_dir.iterdir()):
                owner_dir.rmdir()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Diagram Permissions & Queries
    # ------------------------------------------------------------------

    def _permissions(self, row: sqlite3.Row, user: dict[str, Any]) -> tuple[bool, bool, bool]:
        is_owner = int(row["owner_id"]) == int(user["id"])
        is_admin = user["role"] == "admin"
        vis = row["visibility"]
        can_manage = is_owner or is_admin
        can_edit = can_manage or vis == "team_edit"
        can_read = can_edit or vis == "team_view"
        return can_read, can_edit, can_manage

    def _diagram_summary(self, row: sqlite3.Row, user: dict[str, Any]) -> dict[str, Any]:
        _, can_edit, can_manage = self._permissions(row, user)
        is_owner = int(row["owner_id"]) == int(user["id"])
        return {
            "id": row["id"],
            "title": row["title"],
            "theme": row["theme"],
            "visibility": row["visibility"],
            "version": int(row["version"]),
            "nodeCount": int(row["node_count"]),
            "edgeCount": int(row["edge_count"]),
            "ownerId": int(row["owner_id"]),
            "ownerUsername": row["owner_username"],
            "ownerName": row["owner_name"],
            "isOwner": is_owner,
            "updatedByName": row["updated_by_name"] or row["owner_name"],
            "updatedAt": row["updated_at"],
            "createdAt": row["created_at"],
            "hasShareLink": bool(row["share_token"]),
            "shareToken": row["share_token"] if can_manage else None,
            "canEdit": can_edit,
            "canManage": can_manage,
        }

    def list_diagrams_for_user(self, user: dict[str, Any]) -> dict[str, Any]:
        uid = int(user["id"])
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT d.*,
                       ou.username AS owner_username,
                       ou.display_name AS owner_name,
                       uu.display_name AS updated_by_name
                FROM diagrams d
                JOIN users ou ON ou.id = d.owner_id
                LEFT JOIN users uu ON uu.id = d.updated_by
                WHERE d.owner_id = ? OR d.visibility IN ('team_view', 'team_edit')
                ORDER BY d.updated_at DESC
                """,
                (uid,),
            ).fetchall()

        my_diagrams = []
        shared_diagrams = []
        all_diagrams = []
        for r in rows:
            item = self._diagram_summary(r, user)
            all_diagrams.append(item)
            if item["isOwner"]:
                my_diagrams.append(item)
            else:
                shared_diagrams.append(item)

        return {
            "myDiagrams": my_diagrams,
            "sharedDiagrams": shared_diagrams,
            "diagrams": all_diagrams,
        }

    def watch_for_user(self, user: dict[str, Any]) -> dict[str, Any]:
        uid = int(user["id"])
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT d.id, d.mtime_ns, d.version, d.updated_at, d.visibility,
                       COALESCE(uu.display_name, ou.display_name) AS updated_by_name
                FROM diagrams d
                JOIN users ou ON ou.id = d.owner_id
                LEFT JOIN users uu ON uu.id = d.updated_by
                WHERE d.owner_id = ? OR d.visibility IN ('team_view', 'team_edit')
                """,
                (uid,),
            ).fetchall()
        files = {}
        for r in rows:
            files[r["id"]] = {
                "mtimeNs": int(r["mtime_ns"]),
                "version": int(r["version"]),
                "updatedAt": r["updated_at"],
                "updatedByName": r["updated_by_name"],
                "visibility": r["visibility"],
            }
        return files

    def get_diagram(self, user: dict[str, Any], diag_id: str) -> dict[str, Any]:
        clean_id = sanitize_id(diag_id)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT d.*,
                       ou.username AS owner_username,
                       ou.display_name AS owner_name,
                       uu.display_name AS updated_by_name
                FROM diagrams d
                JOIN users ou ON ou.id = d.owner_id
                LEFT JOIN users uu ON uu.id = d.updated_by
                WHERE d.id = ?
                """,
                (clean_id,),
            ).fetchone()
            if not row:
                raise NotFoundError("找不到指定的流程圖")
            can_read, can_edit, can_manage = self._permissions(row, user)
            if not can_read:
                raise PermissionDeniedError("您沒有檢視此流程圖的權限")

        file_path = self._resolve_stored_file(row["file_path"])
        if not file_path.exists():
            raise NotFoundError("流程圖檔案遺失")

        data = json.loads(file_path.read_text(encoding="utf-8"))
        data["id"] = row["id"]
        data["_mtimeNs"] = int(row["mtime_ns"])
        data["_meta"] = {
            "id": row["id"],
            "version": int(row["version"]),
            "mtimeNs": int(row["mtime_ns"]),
            "visibility": row["visibility"],
            "hasShareLink": bool(row["share_token"]),
            "shareToken": row["share_token"] if can_manage else None,
            "ownerId": int(row["owner_id"]),
            "ownerUsername": row["owner_username"],
            "ownerName": row["owner_name"],
            "isOwner": int(row["owner_id"]) == int(user["id"]),
            "updatedByName": row["updated_by_name"] or row["owner_name"],
            "updatedAt": row["updated_at"],
            "canEdit": can_edit,
            "canManage": can_manage,
            "readOnly": not can_edit,
            "shareMode": False,
        }
        return data

    def get_diagram_by_share_token(self, token: str) -> dict[str, Any]:
        clean_tok = (token or "").strip()
        if not clean_tok:
            raise NotFoundError("無效的分享連結")
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT d.*,
                       ou.username AS owner_username,
                       ou.display_name AS owner_name,
                       uu.display_name AS updated_by_name
                FROM diagrams d
                JOIN users ou ON ou.id = d.owner_id
                LEFT JOIN users uu ON uu.id = d.updated_by
                WHERE d.share_token = ?
                """,
                (clean_tok,),
            ).fetchone()
            if not row:
                raise NotFoundError("分享連結不存在或已關閉")

        file_path = self._resolve_stored_file(row["file_path"])
        if not file_path.exists():
            raise NotFoundError("流程圖檔案遺失")

        data = json.loads(file_path.read_text(encoding="utf-8"))
        data["id"] = row["id"]
        data["_mtimeNs"] = int(row["mtime_ns"])
        data["_meta"] = {
            "id": row["id"],
            "version": int(row["version"]),
            "mtimeNs": int(row["mtime_ns"]),
            "visibility": row["visibility"],
            "ownerName": row["owner_name"],
            "updatedByName": row["updated_by_name"] or row["owner_name"],
            "updatedAt": row["updated_at"],
            "canEdit": False,
            "canManage": False,
            "readOnly": True,
            "shareMode": True,
        }
        return data

    def save_diagram(
        self,
        user: dict[str, Any],
        diag_id: str,
        data: dict[str, Any],
        expected_version: int | None = None,
        force_overwrite: bool = False,
        visibility: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
            raise ValidationError("無效的流程圖資料格式")

        clean_id = sanitize_id(diag_id)
        payload = {k: v for k, v in data.items() if not str(k).startswith("_")}
        now = localnow_iso()
        title = str(payload.get("title") or clean_id).strip()[:120] or clean_id
        theme = str(payload.get("theme") or "light")
        nodes = payload.get("nodes") if isinstance(payload.get("nodes"), list) else []
        edges = payload.get("edges") if isinstance(payload.get("edges"), list) else []

        with self._lock, self._connect() as conn:
            existing = conn.execute(
                """
                SELECT d.*, COALESCE(uu.display_name, ou.display_name) AS updated_by_name
                FROM diagrams d
                JOIN users ou ON ou.id = d.owner_id
                LEFT JOIN users uu ON uu.id = d.updated_by
                WHERE d.id = ?
                """,
                (clean_id,),
            ).fetchone()

            if existing is None:
                owner_id = int(user["id"])
                vis = visibility if visibility in VALID_VISIBILITIES else "private"
                new_version = 1
                created_at = str(payload.get("createdAt") or now)
                target = self._safe_diagram_file(owner_id, clean_id)
                rel_path = str(target.relative_to(self.data_dir))
            else:
                _, can_edit, _ = self._permissions(existing, user)
                if not can_edit:
                    raise PermissionDeniedError("此流程圖為唯讀，您沒有編輯權限")
                cur_version = int(existing["version"])
                if (
                    expected_version is not None
                    and not force_overwrite
                    and int(expected_version) != cur_version
                ):
                    raise ConflictError(
                        current_version=cur_version,
                        updated_by_name=existing["updated_by_name"] or "其他成員",
                        updated_at=existing["updated_at"],
                    )
                owner_id = int(existing["owner_id"])
                vis = existing["visibility"]
                new_version = cur_version + 1
                created_at = existing["created_at"]
                target = self._resolve_stored_file(existing["file_path"])
                target.parent.mkdir(parents=True, exist_ok=True)
                rel_path = existing["file_path"]

            payload["id"] = clean_id
            payload["title"] = title
            payload["createdAt"] = created_at
            payload["updatedAt"] = now

            tmp = target.parent / f".{clean_id}.{secrets.token_hex(4)}.tmp"
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(target)
            mtime_ns = target.stat().st_mtime_ns

            if existing is None:
                conn.execute(
                    """
                    INSERT INTO diagrams (
                        id, owner_id, title, theme, visibility, share_token,
                        version, node_count, edge_count, file_path,
                        updated_by, created_at, updated_at, mtime_ns
                    ) VALUES (?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_id,
                        owner_id,
                        title,
                        theme,
                        vis,
                        new_version,
                        len(nodes),
                        len(edges),
                        rel_path,
                        int(user["id"]),
                        created_at,
                        now,
                        mtime_ns,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE diagrams
                    SET title = ?, theme = ?, version = ?, node_count = ?, edge_count = ?,
                        updated_by = ?, updated_at = ?, mtime_ns = ?
                    WHERE id = ?
                    """,
                    (
                        title,
                        theme,
                        new_version,
                        len(nodes),
                        len(edges),
                        int(user["id"]),
                        now,
                        mtime_ns,
                        clean_id,
                    ),
                )

        return {
            "ok": True,
            "id": clean_id,
            "version": new_version,
            "updatedAt": now,
            "updatedByName": user["displayName"],
            "mtimeNs": mtime_ns,
        }

    def update_sharing(
        self,
        user: dict[str, Any],
        diag_id: str,
        visibility: str | None = None,
        enable_share_link: bool | None = None,
        regenerate_share_link: bool = False,
    ) -> dict[str, Any]:
        clean_id = sanitize_id(diag_id)
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM diagrams WHERE id = ?", (clean_id,)).fetchone()
            if not row:
                raise NotFoundError("找不到指定的流程圖")
            _, _, can_manage = self._permissions(row, user)
            if not can_manage:
                raise PermissionDeniedError("僅流程圖擁有者或管理員可調整分享權限")

            next_vis = row["visibility"]
            if visibility is not None:
                if visibility not in VALID_VISIBILITIES:
                    raise ValidationError("無效的可見度設定")
                next_vis = visibility

            next_token = row["share_token"]
            if enable_share_link is False:
                next_token = None
            elif regenerate_share_link:
                next_token = secrets.token_urlsafe(18)
            elif enable_share_link is True and not next_token:
                next_token = secrets.token_urlsafe(18)

            mtime_ns = time.time_ns()
            conn.execute(
                "UPDATE diagrams SET visibility = ?, share_token = ?, mtime_ns = ? WHERE id = ?",
                (next_vis, next_token, mtime_ns, clean_id),
            )

        return {
            "ok": True,
            "id": clean_id,
            "visibility": next_vis,
            "hasShareLink": bool(next_token),
            "shareToken": next_token,
        }

    def duplicate_diagram(self, user: dict[str, Any], source_id: str, new_title: str | None = None) -> dict[str, Any]:
        source = self.get_diagram(user, source_id)
        payload = {k: v for k, v in source.items() if not str(k).startswith("_")}
        new_id = self._unique_diagram_id(f"flow_{int(time.time())}_{secrets.token_hex(2)}")
        payload["id"] = new_id
        payload["title"] = (new_title or "").strip() or f"{payload.get('title') or '未命名流程圖'} (複本)"
        payload["createdAt"] = localnow_iso()
        return self.save_diagram(user=user, diag_id=new_id, data=payload, visibility="private", force_overwrite=True)

    def duplicate_from_share_token(self, user: dict[str, Any], token: str) -> dict[str, Any]:
        source = self.get_diagram_by_share_token(token)
        payload = {k: v for k, v in source.items() if not str(k).startswith("_")}
        new_id = self._unique_diagram_id(f"flow_{int(time.time())}_{secrets.token_hex(2)}")
        payload["id"] = new_id
        payload["title"] = f"{payload.get('title') or '分享流程圖'} (複本)"
        payload["createdAt"] = localnow_iso()
        return self.save_diagram(user=user, diag_id=new_id, data=payload, visibility="private", force_overwrite=True)

    def delete_diagram(self, user: dict[str, Any], diag_id: str) -> None:
        clean_id = sanitize_id(diag_id)
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM diagrams WHERE id = ?", (clean_id,)).fetchone()
            if not row:
                return
            _, _, can_manage = self._permissions(row, user)
            if not can_manage:
                raise PermissionDeniedError("僅流程圖擁有者或管理員可刪除此流程圖")
            file_path = self._resolve_stored_file(row["file_path"])
            conn.execute("DELETE FROM diagrams WHERE id = ?", (clean_id,))

        try:
            if file_path.exists():
                file_path.unlink()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Per-User Settings
    # ------------------------------------------------------------------

    def get_user_settings(self, user_id: int) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT settings_json FROM user_settings WHERE user_id = ?", (int(user_id),)
            ).fetchone()
            if not row:
                return {}
            try:
                val = json.loads(row["settings_json"])
                return val if isinstance(val, dict) else {}
            except Exception:
                return {}

    def save_user_settings(self, user_id: int, data: dict[str, Any]) -> None:
        if not isinstance(data, dict):
            raise ValidationError("設定格式無效")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_settings (user_id, settings_json) VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET settings_json = excluded.settings_json
                """,
                (int(user_id), json.dumps(data, ensure_ascii=False)),
            )
