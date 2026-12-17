#!/usr/bin/env python3
"""
JimmyFlow - Lightweight, zero-dependency, folder-contained flowchart editor server.
All diagrams, settings, and exports stay strictly inside this directory.
"""
import sys
sys.dont_write_bytecode = True

import base64
import json
import mimetypes
import os
import re
import signal
import socket
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DIAGRAMS_DIR = BASE_DIR / "diagrams"
EXPORTS_DIR = BASE_DIR / "exports"
SETTINGS_FILE = BASE_DIR / "settings.json"

DIAGRAMS_DIR.mkdir(exist_ok=True)
EXPORTS_DIR.mkdir(exist_ok=True)

STATIC_ALLOWED_EXTS = {".html", ".css", ".js", ".svg", ".png", ".ico", ".json"}


def is_within_base(path: Path) -> bool:
    try:
        path.resolve().relative_to(BASE_DIR)
        return True
    except ValueError:
        return False


def sanitize_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+", "_", raw).strip("_")
    return cleaned[:80] or f"flow_{int(time.time())}"


def sanitize_filename(raw: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", raw).strip(" ._")
    return cleaned[:100] or f"export_{int(time.time())}"


def ensure_default_diagram():
    existing = list(DIAGRAMS_DIR.glob("*.json"))
    if existing:
        return
    now = datetime.now().isoformat(timespec="seconds")
    welcome = {
        "id": "welcome_flowchart",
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
                "text": "需要條件分支？",
                "note": "雙擊連線即可編輯分支標籤（例如：是 / 否）。",
                "style": {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"},
                "zIndex": 3,
            },
            {
                "id": "n_yes",
                "type": "io",
                "x": 100,
                "y": 440,
                "w": 190,
                "h": 64,
                "text": "建立多路徑與標籤",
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
                "text": "直接輸出文件或圖片",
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
                "text": "自動存於 ./diagrams/",
                "note": "所有資料與匯出檔 100% 封閉儲存在本資料夾內。",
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
    target = DIAGRAMS_DIR / "welcome_flowchart.json"
    target.write_text(json.dumps(welcome, ensure_ascii=False, indent=2), encoding="utf-8")


def list_diagrams():
    items = []
    for f in DIAGRAMS_DIR.glob("*.json"):
        if not is_within_base(f):
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            stat = f.stat()
            nodes = data.get("nodes") if isinstance(data.get("nodes"), list) else []
            edges = data.get("edges") if isinstance(data.get("edges"), list) else []
            items.append(
                {
                    "id": f.stem,
                    "title": data.get("title") or f.stem,
                    "theme": data.get("theme", "light"),
                    "updatedAt": data.get("updatedAt")
                    or datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                    "nodeCount": len(nodes),
                    "edgeCount": len(edges),
                    "filename": f.name,
                }
            )
        except Exception:
            continue
    items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return items


class JimmyFlowHandler(BaseHTTPRequestHandler):
    server_version = "JimmyFlow/1.0"

    def log_message(self, format, *args):
        pass

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 50 * 1024 * 1024:
            return None
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path == "/api/health":
            allow_shutdown = getattr(self.server, "allow_shutdown", True)
            return self.send_json(
                {
                    "ok": True,
                    "app": "JimmyFlow",
                    "mode": "local-folder",
                    "allowShutdown": allow_shutdown,
                    "baseDir": str(BASE_DIR),
                    "diagramsDir": "./diagrams",
                    "exportsDir": "./exports",
                }
            )

        if path == "/api/diagrams":
            return self.send_json({"diagrams": list_diagrams()})

        if path == "/api/watch":
            files = {}
            for f in DIAGRAMS_DIR.glob("*.json"):
                if is_within_base(f):
                    try:
                        files[f.stem] = f.stat().st_mtime_ns
                    except OSError:
                        continue
            return self.send_json({"files": files})

        if path.startswith("/api/diagrams/"):
            diag_id = sanitize_id(path[len("/api/diagrams/"):])
            target = (DIAGRAMS_DIR / f"{diag_id}.json").resolve()
            if not is_within_base(target) or target.parent != DIAGRAMS_DIR.resolve():
                return self.send_json({"error": "Invalid path"}, 400)
            if not target.exists():
                return self.send_json({"error": "Diagram not found"}, 404)
            try:
                data = json.loads(target.read_text(encoding="utf-8"))
                data["id"] = diag_id
                data["_mtimeNs"] = target.stat().st_mtime_ns
                return self.send_json(data)
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)

        if path == "/api/settings":
            if SETTINGS_FILE.exists():
                try:
                    return self.send_json(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
                except Exception:
                    pass
            return self.send_json({})

        if path == "/api/exports":
            files = []
            for f in sorted(EXPORTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if f.is_file() and is_within_base(f):
                    files.append(
                        {
                            "name": f.name,
                            "size": f.stat().st_size,
                            "updatedAt": datetime.fromtimestamp(f.stat().st_mtime).isoformat(
                                timespec="seconds"
                            ),
                        }
                    )
            return self.send_json({"exports": files})

        # Static file serving (strictly sandboxed inside BASE_DIR)
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if rel.startswith("diagrams/") or rel.startswith("exports/") or rel in ("server.py", "mcp_config.example.json", "settings.json"):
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
        self.end_headers()
        self.wfile.write(content)

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path.startswith("/api/diagrams/"):
            diag_id = sanitize_id(path[len("/api/diagrams/"):])
            target = (DIAGRAMS_DIR / f"{diag_id}.json").resolve()
            if not is_within_base(target) or target.parent != DIAGRAMS_DIR.resolve():
                return self.send_json({"error": "Invalid path"}, 400)
            try:
                data = self.read_json_body()
                if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
                    return self.send_json({"error": "Invalid diagram payload"}, 400)
                data["id"] = diag_id
                data["updatedAt"] = datetime.now().isoformat(timespec="seconds")
                if "createdAt" not in data:
                    data["createdAt"] = data["updatedAt"]
                tmp = DIAGRAMS_DIR / f".{diag_id}.tmp"
                tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                tmp.replace(target)
                return self.send_json(
                    {
                        "ok": True,
                        "id": diag_id,
                        "updatedAt": data["updatedAt"],
                        "mtimeNs": target.stat().st_mtime_ns,
                        "path": f"./diagrams/{diag_id}.json",
                    }
                )
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)

        if path == "/api/settings":
            try:
                data = self.read_json_body()
                if not isinstance(data, dict):
                    return self.send_json({"error": "Invalid settings"}, 400)
                SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                return self.send_json({"ok": True})
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)

        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path == "/api/export":
            try:
                payload = self.read_json_body()
                if not isinstance(payload, dict):
                    return self.send_json({"error": "Invalid payload"}, 400)
                raw_name = payload.get("filename", "flowchart.txt")
                ext = payload.get("ext", "")
                encoding = payload.get("encoding", "utf-8")
                content = payload.get("content", "")

                stem = sanitize_filename(Path(raw_name).stem)
                clean_ext = re.sub(r"[^a-zA-Z0-9]", "", ext or Path(raw_name).suffix.lstrip(".")).lower()
                if clean_ext not in {"png", "svg", "mmd", "md", "json"}:
                    return self.send_json({"error": "Unsupported export format"}, 400)

                filename = f"{stem}.{clean_ext}"
                target = (EXPORTS_DIR / filename).resolve()
                if not is_within_base(target) or target.parent != EXPORTS_DIR.resolve():
                    return self.send_json({"error": "Invalid export path"}, 400)

                if encoding == "base64":
                    if "," in content:
                        content = content.split(",", 1)[1]
                    target.write_bytes(base64.b64decode(content))
                else:
                    target.write_text(content, encoding="utf-8")

                return self.send_json(
                    {"ok": True, "filename": filename, "path": f"./exports/{filename}"}
                )
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)

        if path == "/api/shutdown":
            if not getattr(self.server, "allow_shutdown", True):
                return self.send_json({"error": "Shutdown is disabled in container mode"}, 403)
            self.send_json({"ok": True, "message": "Shutting down JimmyFlow server"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        self.send_error(404)

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path.startswith("/api/diagrams/"):
            diag_id = sanitize_id(path[len("/api/diagrams/"):])
            target = (DIAGRAMS_DIR / f"{diag_id}.json").resolve()
            if not is_within_base(target) or target.parent != DIAGRAMS_DIR.resolve():
                return self.send_json({"error": "Invalid path"}, 400)
            if target.exists():
                target.unlink()
            return self.send_json({"ok": True})

        self.send_error(404)


def pick_port(host="127.0.0.1", preferred=18420) -> int:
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


def _env_truthy(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def main():
    ensure_default_diagram()
    no_browser = "--no-browser" in sys.argv or _env_truthy("NO_BROWSER", False)
    disable_shutdown = "--disable-shutdown" in sys.argv or _env_truthy("DISABLE_SHUTDOWN", False)

    host = os.environ.get("HOST", "127.0.0.1")
    port_arg = int(os.environ["PORT"]) if os.environ.get("PORT") else None

    for i, arg in enumerate(sys.argv):
        if arg == "--host" and i + 1 < len(sys.argv):
            host = sys.argv[i + 1]
        elif arg == "--port" and i + 1 < len(sys.argv):
            port_arg = int(sys.argv[i + 1])

    port = port_arg if port_arg is not None else pick_port(host=host)
    display_host = "127.0.0.1" if host == "0.0.0.0" else host
    url = f"http://{display_host}:{port}"

    server = ThreadingHTTPServer((host, port), JimmyFlowHandler)
    server.allow_shutdown = not disable_shutdown

    def _handle_sigterm(signum, frame):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _handle_sigterm)

    print("================================================", flush=True)
    print("  JimmyFlow 流程圖工具已啟動", flush=True)
    print(f"  監聽位址: http://{host}:{port}  (瀏覽器開啟: {url})", flush=True)
    print(f"  資料夾: {BASE_DIR}", flush=True)
    print("  流程圖存於: ./diagrams/   匯出方式: 瀏覽器下載", flush=True)
    if server.allow_shutdown:
        print("  按 Ctrl+C 或點選介面右上角「關閉程式」即可結束", flush=True)
    else:
        print("  容器管理模式：請使用 docker compose down / stop 關閉服務", flush=True)
    print("================================================", flush=True)

    if not no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nJimmyFlow 已安全關閉。", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
