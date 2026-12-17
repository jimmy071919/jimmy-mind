#!/usr/bin/env python3
"""
JimmyFlow Core Engine - Pure Python, zero-dependency flowchart data model,
storage, validation, templates, hierarchical auto-layout, edge routing,
Mermaid import/export, and standalone SVG export.

Strictly folder-contained: all diagrams and exports stay inside BASE_DIR.
"""
from __future__ import annotations

import copy
import json
import math
import random
import re
import string
import time
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DIAGRAMS_DIR = BASE_DIR / "diagrams"
EXPORTS_DIR = BASE_DIR / "exports"
SETTINGS_FILE = BASE_DIR / "settings.json"

DIAGRAMS_DIR.mkdir(exist_ok=True)
EXPORTS_DIR.mkdir(exist_ok=True)

FONT_FAMILY = '"Noto Sans TC", "PingFang TC", "Microsoft JhengHei", system-ui, -apple-system, sans-serif'

VALID_PORTS = ("auto", "top", "right", "bottom", "left")
VALID_EDGE_TYPES = ("orthogonal", "bezier", "straight")
VALID_BG_PATTERNS = ("grid", "dots", "none")

THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "name": "清爽簡約",
        "isDark": False,
        "bg": "#f8fafc",
        "gridColor": "#e2e8f0",
        "gridMajorColor": "#cbd5e1",
        "nodeBg": "#ffffff",
        "nodeBorder": "#64748b",
        "nodeText": "#0f172a",
        "edgeStroke": "#475569",
        "edgeLabelBg": "#ffffff",
        "edgeLabelText": "#334155",
        "shadow": "rgba(15, 23, 42, 0.08)",
    },
    "dark": {
        "name": "深夜專注",
        "isDark": True,
        "bg": "#0f172a",
        "gridColor": "#1e293b",
        "gridMajorColor": "#334155",
        "nodeBg": "#1e293b",
        "nodeBorder": "#64748b",
        "nodeText": "#f1f5f9",
        "edgeStroke": "#94a3b8",
        "edgeLabelBg": "#1e293b",
        "edgeLabelText": "#e2e8f0",
        "shadow": "rgba(0, 0, 0, 0.4)",
    },
    "paper": {
        "name": "溫暖紙張",
        "isDark": False,
        "bg": "#faf6ee",
        "gridColor": "#ece3d2",
        "gridMajorColor": "#d9cbb3",
        "nodeBg": "#fffdf8",
        "nodeBorder": "#78716c",
        "nodeText": "#292524",
        "edgeStroke": "#57534e",
        "edgeLabelBg": "#fffdf8",
        "edgeLabelText": "#44403c",
        "shadow": "rgba(68, 64, 60, 0.08)",
    },
    "blueprint": {
        "name": "工程藍圖",
        "isDark": True,
        "bg": "#0c2340",
        "gridColor": "#153459",
        "gridMajorColor": "#1f497a",
        "nodeBg": "#102d52",
        "nodeBorder": "#60a5fa",
        "nodeText": "#e0f2fe",
        "edgeStroke": "#93c5fd",
        "edgeLabelBg": "#0c2340",
        "edgeLabelText": "#bae6fd",
        "shadow": "rgba(0, 0, 0, 0.45)",
    },
}

SHAPES: list[dict[str, Any]] = [
    {
        "key": "terminator",
        "name": "開始 / 結束",
        "category": "basic",
        "defaultW": 160,
        "defaultH": 52,
        "defaultText": "開始",
        "isContainer": False,
        "defaultStyle": {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"},
    },
    {
        "key": "process",
        "name": "處理步驟",
        "category": "basic",
        "defaultW": 160,
        "defaultH": 60,
        "defaultText": "處理步驟",
        "isContainer": False,
        "defaultStyle": {},
    },
    {
        "key": "rounded",
        "name": "圓角步驟",
        "category": "basic",
        "defaultW": 160,
        "defaultH": 60,
        "defaultText": "執行動作",
        "isContainer": False,
        "defaultStyle": {},
    },
    {
        "key": "decision",
        "name": "條件判斷",
        "category": "basic",
        "defaultW": 170,
        "defaultH": 94,
        "defaultText": "條件判斷？",
        "isContainer": False,
        "defaultStyle": {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"},
    },
    {
        "key": "io",
        "name": "輸入 / 輸出",
        "category": "data",
        "defaultW": 170,
        "defaultH": 60,
        "defaultText": "資料輸入/輸出",
        "isContainer": False,
        "defaultStyle": {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"},
    },
    {
        "key": "document",
        "name": "文件",
        "category": "data",
        "defaultW": 160,
        "defaultH": 68,
        "defaultText": "文件報表",
        "isContainer": False,
        "defaultStyle": {"fill": "#ede9fe", "stroke": "#7c3aed", "textColor": "#5b21b6"},
    },
    {
        "key": "database",
        "name": "資料庫",
        "category": "data",
        "defaultW": 150,
        "defaultH": 74,
        "defaultText": "資料庫",
        "isContainer": False,
        "defaultStyle": {"fill": "#e0f2fe", "stroke": "#0284c7", "textColor": "#075985"},
    },
    {
        "key": "subprocess",
        "name": "子流程",
        "category": "basic",
        "defaultW": 164,
        "defaultH": 60,
        "defaultText": "子流程模組",
        "isContainer": False,
        "defaultStyle": {},
    },
    {
        "key": "preparation",
        "name": "準備 / 初始",
        "category": "basic",
        "defaultW": 164,
        "defaultH": 58,
        "defaultText": "前置準備",
        "isContainer": False,
        "defaultStyle": {},
    },
    {
        "key": "delay",
        "name": "延遲 / 等待",
        "category": "data",
        "defaultW": 156,
        "defaultH": 58,
        "defaultText": "等待回應",
        "isContainer": False,
        "defaultStyle": {},
    },
    {
        "key": "connector",
        "name": "連接點",
        "category": "basic",
        "defaultW": 56,
        "defaultH": 56,
        "defaultText": "A",
        "isContainer": False,
        "defaultStyle": {"fill": "#f1f5f9", "stroke": "#475569"},
    },
    {
        "key": "group",
        "name": "泳道 / 分組框",
        "category": "structure",
        "defaultW": 320,
        "defaultH": 240,
        "defaultText": "階段 / 部門泳道",
        "isContainer": True,
        "defaultStyle": {
            "fill": "rgba(241, 245, 249, 0.55)",
            "stroke": "#94a3b8",
            "strokeDash": "dashed",
            "textColor": "#334155",
        },
    },
    {
        "key": "note",
        "name": "備註便條",
        "category": "structure",
        "defaultW": 164,
        "defaultH": 76,
        "defaultText": "補充說明...",
        "isContainer": False,
        "defaultStyle": {"fill": "#fef9c3", "stroke": "#ca8a04", "textColor": "#713f12"},
    },
    {
        "key": "text",
        "name": "純文字標籤",
        "category": "structure",
        "defaultW": 140,
        "defaultH": 40,
        "defaultText": "說明文字",
        "isContainer": False,
        "defaultStyle": {"fill": "transparent", "stroke": "transparent", "strokeWidth": 0},
    },
]

SHAPE_MAP: dict[str, dict[str, Any]] = {s["key"]: s for s in SHAPES}


# ---------------------------------------------------------------------------
# Path & ID Utilities
# ---------------------------------------------------------------------------

def is_within_base(path: Path) -> bool:
    try:
        path.resolve().relative_to(BASE_DIR)
        return True
    except ValueError:
        return False


def sanitize_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+", "_", str(raw or "")).strip("_")
    return cleaned[:80] or f"flow_{int(time.time())}"


def sanitize_filename(raw: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", str(raw or "")).strip(" ._")
    return cleaned[:100] or f"export_{int(time.time())}"


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def uid(prefix: str = "n") -> str:
    chars = string.ascii_lowercase + string.digits
    rand_part = "".join(random.choices(chars, k=5))
    ts_part = _base36(int(time.time() * 1000))[-4:]
    return f"{prefix}_{rand_part}{ts_part}"


def _base36(num: int) -> str:
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    if num <= 0:
        return "0"
    out = []
    while num:
        num, rem = divmod(num, 36)
        out.append(alphabet[rem])
    return "".join(reversed(out))


def snap(val: float, grid: int = 10) -> int:
    return int(round(val / grid) * grid)


def get_shape(shape_type: str | None) -> dict[str, Any]:
    return SHAPE_MAP.get(shape_type or "process", SHAPE_MAP["process"])


def diagram_path(diagram_id: str) -> Path:
    diag_id = sanitize_id(diagram_id)
    target = (DIAGRAMS_DIR / f"{diag_id}.json").resolve()
    if not is_within_base(target) or target.parent != DIAGRAMS_DIR.resolve():
        raise ValueError(f"Invalid diagram id: {diagram_id}")
    return target


# ---------------------------------------------------------------------------
# Normalization & Storage
# ---------------------------------------------------------------------------

def normalize_diagram(d: dict[str, Any], diagram_id: str | None = None) -> dict[str, Any]:
    out = copy.deepcopy(d) if isinstance(d, dict) else {}
    now = now_iso()
    if diagram_id:
        out["id"] = sanitize_id(diagram_id)
    elif not out.get("id"):
        out["id"] = f"flow_{_base36(int(time.time() * 1000))}"
    else:
        out["id"] = sanitize_id(out["id"])

    if not out.get("title"):
        out["title"] = out["id"]
    if not out.get("createdAt"):
        out["createdAt"] = now
    if not out.get("updatedAt"):
        out["updatedAt"] = now
    if out.get("theme") not in THEMES:
        out["theme"] = "light"
    if out.get("bgPattern") not in VALID_BG_PATTERNS:
        out["bgPattern"] = "grid"
    if "snapToGrid" not in out:
        out["snapToGrid"] = True
    else:
        out["snapToGrid"] = bool(out["snapToGrid"])
    if out.get("defaultEdgeType") not in VALID_EDGE_TYPES:
        out["defaultEdgeType"] = "orthogonal"

    raw_nodes = out.get("nodes") if isinstance(out.get("nodes"), list) else []
    norm_nodes: list[dict[str, Any]] = []
    seen_node_ids: set[str] = set()
    for idx, n in enumerate(raw_nodes):
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id") or "").strip() or uid("n")
        while nid in seen_node_ids:
            nid = uid("n")
        seen_node_ids.add(nid)

        shape_key = n.get("type") if n.get("type") in SHAPE_MAP else "process"
        shape = SHAPE_MAP[shape_key]
        x = float(n.get("x", 0) or 0)
        y = float(n.get("y", 0) or 0)
        w = max(36.0, float(n.get("w") or shape["defaultW"]))
        h = max(30.0, float(n.get("h") or shape["defaultH"]))
        text = n.get("text")
        if text is None:
            text = ""
        elif not isinstance(text, str):
            text = str(text)
        note = n.get("note")
        if note is None:
            note = ""
        elif not isinstance(note, str):
            note = str(note)
        style = n.get("style") if isinstance(n.get("style"), dict) else {}
        z_index = n.get("zIndex")
        if z_index is None:
            z_index = 0 if shape["isContainer"] else idx + 1
        else:
            z_index = int(z_index)

        norm_nodes.append(
            {
                "id": nid,
                "type": shape_key,
                "x": int(x) if x.is_integer() else round(x, 1),
                "y": int(y) if y.is_integer() else round(y, 1),
                "w": int(w) if w.is_integer() else round(w, 1),
                "h": int(h) if h.is_integer() else round(h, 1),
                "text": text,
                "note": note,
                "style": style,
                "zIndex": z_index,
            }
        )
    out["nodes"] = norm_nodes

    raw_edges = out.get("edges") if isinstance(out.get("edges"), list) else []
    norm_edges: list[dict[str, Any]] = []
    seen_edge_ids: set[str] = set()
    for e in raw_edges:
        if not isinstance(e, dict):
            continue
        from_id = str(e.get("from") or "")
        to_id = str(e.get("to") or "")
        if from_id not in seen_node_ids or to_id not in seen_node_ids or from_id == to_id:
            continue
        eid = str(e.get("id") or "").strip() or uid("e")
        while eid in seen_edge_ids:
            eid = uid("e")
        seen_edge_ids.add(eid)

        from_port = e.get("fromPort") if e.get("fromPort") in VALID_PORTS else "auto"
        to_port = e.get("toPort") if e.get("toPort") in VALID_PORTS else "auto"
        etype = e.get("type") if e.get("type") in VALID_EDGE_TYPES else out["defaultEdgeType"]
        arrow_start = "arrow" if e.get("arrowStart") == "arrow" else "none"
        arrow_end = "none" if e.get("arrowEnd") == "none" else "arrow"
        label = e.get("label")
        label = "" if label is None else str(label)
        style = e.get("style") if isinstance(e.get("style"), dict) else {}

        norm_edges.append(
            {
                "id": eid,
                "from": from_id,
                "fromPort": from_port,
                "to": to_id,
                "toPort": to_port,
                "label": label,
                "type": etype,
                "arrowStart": arrow_start,
                "arrowEnd": arrow_end,
                "style": style,
            }
        )
    out["edges"] = norm_edges
    return out


def list_diagrams() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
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
                    "mtimeNs": stat.st_mtime_ns,
                    "nodeCount": len(nodes),
                    "edgeCount": len(edges),
                    "filename": f.name,
                }
            )
        except Exception:
            continue
    items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return items


def watch_snapshot() -> dict[str, Any]:
    """Fast stat-only snapshot of ./diagrams/*.json for live UI sync."""
    files: dict[str, int] = {}
    for f in DIAGRAMS_DIR.glob("*.json"):
        if not is_within_base(f):
            continue
        try:
            files[f.stem] = f.stat().st_mtime_ns
        except OSError:
            continue
    return {"files": files}


def load_diagram(diagram_id: str) -> dict[str, Any]:
    target = diagram_path(diagram_id)
    if not target.exists():
        raise FileNotFoundError(f"Diagram not found: {diagram_id}")
    data = json.loads(target.read_text(encoding="utf-8"))
    return normalize_diagram(data, diagram_id=target.stem)


def save_diagram(diagram: dict[str, Any], diagram_id: str | None = None) -> dict[str, Any]:
    diag_id = sanitize_id(diagram_id or diagram.get("id") or f"flow_{_base36(int(time.time() * 1000))}")
    target = diagram_path(diag_id)
    normalized = normalize_diagram(diagram, diagram_id=diag_id)
    normalized["updatedAt"] = now_iso()
    if not normalized.get("createdAt"):
        normalized["createdAt"] = normalized["updatedAt"]

    tmp = DIAGRAMS_DIR / f".{diag_id}.{time.time_ns()}.tmp"
    tmp.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)
    return normalized


def delete_diagram(diagram_id: str) -> bool:
    target = diagram_path(diagram_id)
    if not target.exists():
        return False
    target.unlink()
    return True


def summarize_diagram(diagram: dict[str, Any]) -> dict[str, Any]:
    node_map = {n["id"]: n for n in diagram.get("nodes", [])}
    nodes_brief = [
        {
            "id": n["id"],
            "type": n["type"],
            "text": n.get("text", ""),
            "pos": [n["x"], n["y"]],
            "size": [n["w"], n["h"]],
            **({"note": n["note"]} if n.get("note") else {}),
        }
        for n in diagram.get("nodes", [])
    ]
    edges_brief = [
        {
            "id": e["id"],
            "from": e["from"],
            "fromText": node_map.get(e["from"], {}).get("text", ""),
            "to": e["to"],
            "toText": node_map.get(e["to"], {}).get("text", ""),
            "label": e.get("label", ""),
            "ports": f"{e.get('fromPort', 'auto')}->{e.get('toPort', 'auto')}",
        }
        for e in diagram.get("edges", [])
    ]
    return {
        "id": diagram.get("id"),
        "title": diagram.get("title"),
        "theme": diagram.get("theme"),
        "bgPattern": diagram.get("bgPattern"),
        "defaultEdgeType": diagram.get("defaultEdgeType"),
        "updatedAt": diagram.get("updatedAt"),
        "nodeCount": len(nodes_brief),
        "edgeCount": len(edges_brief),
        "nodes": nodes_brief,
        "edges": edges_brief,
    }


# ---------------------------------------------------------------------------
# Templates (matching js/store.js)
# ---------------------------------------------------------------------------

def create_template_diagram(
    template_key: str = "empty",
    custom_title: str = "",
    diagram_id: str | None = None,
) -> dict[str, Any]:
    now = now_iso()
    did = sanitize_id(diagram_id) if diagram_id else f"flow_{_base36(int(time.time() * 1000))}"
    base: dict[str, Any] = {
        "id": did,
        "title": custom_title or "未命名流程圖",
        "createdAt": now,
        "updatedAt": now,
        "theme": "light",
        "bgPattern": "grid",
        "snapToGrid": True,
        "defaultEdgeType": "orthogonal",
        "nodes": [],
        "edges": [],
    }

    def mk_node(nid, ntype, x, y, w, h, text, style=None, z_index=1):
        return {
            "id": nid,
            "type": ntype,
            "x": x,
            "y": y,
            "w": w,
            "h": h,
            "text": text,
            "note": "",
            "style": style or {},
            "zIndex": z_index,
        }

    def mk_edge(frm, fport, to, tport, label="", style=None, etype="orthogonal"):
        return {
            "id": uid("e"),
            "from": frm,
            "fromPort": fport,
            "to": to,
            "toPort": tport,
            "label": label,
            "type": etype,
            "arrowStart": "none",
            "arrowEnd": "arrow",
            "style": style or {},
        }

    if template_key == "empty":
        return base

    if template_key == "approval":
        base["title"] = custom_title or "請假 / 報銷審批流程"
        base["nodes"] = [
            mk_node("a1", "terminator", 320, 40, 160, 52, "提交申請單", {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"}, 1),
            mk_node("a2", "process", 310, 140, 180, 60, "直屬主管初審", {}, 2),
            mk_node("a3", "decision", 315, 250, 170, 96, "主管是否核准？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 3),
            mk_node("a4", "process", 70, 268, 170, 60, "通知申請人補件/修改", {"fill": "#fee2e2", "stroke": "#dc2626", "textColor": "#991b1b"}, 4),
            mk_node("a5", "decision", 315, 400, 170, 96, "天數/金額\n超過門檻？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 5),
            mk_node("a6", "process", 560, 418, 170, 60, "部門總監複審", {"fill": "#ede9fe", "stroke": "#7c3aed", "textColor": "#5b21b6"}, 6),
            mk_node("a7", "database", 325, 550, 150, 72, "系統歸檔紀錄", {"fill": "#e0f2fe", "stroke": "#0284c7", "textColor": "#075985"}, 7),
            mk_node("a8", "terminator", 320, 670, 160, 52, "流程結束", {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"}, 8),
        ]
        base["edges"] = [
            mk_edge("a1", "bottom", "a2", "top"),
            mk_edge("a2", "bottom", "a3", "top"),
            mk_edge("a3", "left", "a4", "right", "退回", {"stroke": "#dc2626"}),
            mk_edge("a4", "top", "a1", "left", "重新送件", {"stroke": "#dc2626", "dashed": True}),
            mk_edge("a3", "bottom", "a5", "top", "核准", {"stroke": "#16a34a"}),
            mk_edge("a5", "right", "a6", "left", "是", {"stroke": "#7c3aed"}),
            mk_edge("a6", "bottom", "a7", "right", "通過", {"stroke": "#16a34a"}),
            mk_edge("a5", "bottom", "a7", "top", "否", {"stroke": "#16a34a"}),
            mk_edge("a7", "bottom", "a8", "top"),
        ]
    elif template_key == "sdlc":
        base["title"] = custom_title or "軟體開發與發布流程"
        base["nodes"] = [
            mk_node("s1", "terminator", 60, 180, 130, 52, "需求立案", {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"}, 1),
            mk_node("s2", "document", 240, 172, 150, 68, "PRD 規格設計", {"fill": "#ede9fe", "stroke": "#7c3aed", "textColor": "#5b21b6"}, 2),
            mk_node("s3", "subprocess", 440, 176, 150, 60, "功能開發實作", {}, 3),
            mk_node("s4", "process", 640, 176, 150, 60, "自動化 / QA 測試", {}, 4),
            mk_node("s5", "decision", 840, 158, 160, 96, "驗收是否通過？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 5),
            mk_node("s6", "process", 640, 320, 150, 58, "修復 Bug 與重測", {"fill": "#fee2e2", "stroke": "#dc2626", "textColor": "#991b1b"}, 6),
            mk_node("s7", "terminator", 1060, 180, 140, 52, "部署上線", {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"}, 7),
        ]
        base["edges"] = [
            mk_edge("s1", "right", "s2", "left"),
            mk_edge("s2", "right", "s3", "left"),
            mk_edge("s3", "right", "s4", "left"),
            mk_edge("s4", "right", "s5", "left"),
            mk_edge("s5", "right", "s7", "left", "通過", {"stroke": "#16a34a"}),
            mk_edge("s5", "bottom", "s6", "right", "發現問題", {"stroke": "#dc2626"}),
            mk_edge("s6", "left", "s3", "bottom", "回報修正", {"stroke": "#dc2626"}),
        ]
    elif template_key == "order":
        base["title"] = custom_title or "電商訂單處理流程"
        base["nodes"] = [
            mk_node("o1", "terminator", 320, 40, 160, 52, "客戶建立訂單", {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"}, 1),
            mk_node("o2", "io", 310, 140, 180, 60, "線上付款驗證", {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"}, 2),
            mk_node("o3", "decision", 315, 250, 170, 92, "付款成功？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 3),
            mk_node("o4", "terminator", 60, 270, 160, 52, "取消訂單", {"fill": "#fee2e2", "stroke": "#dc2626", "textColor": "#991b1b"}, 4),
            mk_node("o5", "database", 560, 260, 150, 72, "檢查倉儲庫存", {"fill": "#e0f2fe", "stroke": "#0284c7", "textColor": "#075985"}, 5),
            mk_node("o6", "decision", 550, 390, 170, 92, "庫存充足？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 6),
            mk_node("o7", "delay", 310, 408, 170, 58, "觸發採購補貨", {}, 7),
            mk_node("o8", "process", 550, 540, 170, 60, "揀貨包裝並出貨", {}, 8),
            mk_node("o9", "terminator", 555, 650, 160, 52, "訂單完成", {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"}, 9),
        ]
        base["edges"] = [
            mk_edge("o1", "bottom", "o2", "top"),
            mk_edge("o2", "bottom", "o3", "top"),
            mk_edge("o3", "left", "o4", "right", "失敗/逾時", {"stroke": "#dc2626"}),
            mk_edge("o3", "right", "o5", "left", "成功", {"stroke": "#16a34a"}),
            mk_edge("o5", "bottom", "o6", "top"),
            mk_edge("o6", "left", "o7", "right", "缺貨", {"stroke": "#d97706"}),
            mk_edge("o7", "top", "o5", "left", "到貨通知", {"stroke": "#d97706", "dashed": True}),
            mk_edge("o6", "bottom", "o8", "top", "有貨", {"stroke": "#16a34a"}),
            mk_edge("o8", "bottom", "o9", "top"),
        ]
    elif template_key == "swimlane":
        base["title"] = custom_title or "跨部門泳道協作流程"
        base["nodes"] = [
            mk_node("g1", "group", 40, 40, 260, 540, "客戶端", {"fill": "rgba(219, 234, 254, 0.35)", "stroke": "#60a5fa", "strokeDash": "dashed", "textColor": "#1d4ed8"}, 0),
            mk_node("g2", "group", 320, 40, 260, 540, "客服團隊", {"fill": "rgba(254, 243, 199, 0.35)", "stroke": "#f59e0b", "strokeDash": "dashed", "textColor": "#b45309"}, 0),
            mk_node("g3", "group", 600, 40, 260, 540, "工程技術部", {"fill": "rgba(237, 233, 254, 0.35)", "stroke": "#8b5cf6", "strokeDash": "dashed", "textColor": "#6d28d9"}, 0),
            mk_node("w1", "terminator", 90, 100, 160, 52, "回報問題工單", {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"}, 2),
            mk_node("w2", "process", 370, 100, 160, 56, "初步檢核與分類", {}, 3),
            mk_node("w3", "decision", 365, 210, 170, 92, "屬於技術異常？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 4),
            mk_node("w4", "process", 650, 228, 160, 56, "問題排查與修復", {"fill": "#ede9fe", "stroke": "#7c3aed", "textColor": "#5b21b6"}, 5),
            mk_node("w5", "process", 370, 360, 160, 56, "回覆處理結果", {}, 6),
            mk_node("w6", "terminator", 90, 470, 160, 52, "確認結案滿意度", {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"}, 7),
        ]
        base["edges"] = [
            mk_edge("w1", "right", "w2", "left"),
            mk_edge("w2", "bottom", "w3", "top"),
            mk_edge("w3", "right", "w4", "left", "是", {"stroke": "#7c3aed"}),
            mk_edge("w4", "bottom", "w5", "right", "修復完成"),
            mk_edge("w3", "bottom", "w5", "top", "否（一般諮詢）"),
            mk_edge("w5", "bottom", "w6", "right"),
        ]
    elif template_key in ("basic", "blank"):
        base["nodes"] = [
            mk_node("b1", "terminator", 320, 80, 160, 52, "開始", {"fill": "#dbeafe", "stroke": "#2563eb", "textColor": "#1e3a8a"}, 1),
            mk_node("b2", "process", 320, 200, 160, 60, "步驟 1", {}, 2),
            mk_node("b3", "decision", 315, 320, 170, 92, "條件判斷？", {"fill": "#fef3c7", "stroke": "#d97706", "textColor": "#92400e"}, 3),
            mk_node("b4", "terminator", 320, 480, 160, 52, "結束", {"fill": "#dcfce7", "stroke": "#16a34a", "textColor": "#166534"}, 4),
        ]
        base["edges"] = [
            mk_edge("b1", "bottom", "b2", "top"),
            mk_edge("b2", "bottom", "b3", "top"),
            mk_edge("b3", "bottom", "b4", "top", "是"),
        ]
    else:
        raise ValueError(f"Unknown template: {template_key}. Supported: empty, basic, blank, approval, sdlc, order, swimlane")

    return base


# ---------------------------------------------------------------------------
# Auto-Layout (matching js/router.js)
# ---------------------------------------------------------------------------

def _avg_parent_order(node_id: str, edges: list[dict[str, Any]], parent_pos: dict[str, float]) -> float:
    vals = [parent_pos[e["from"]] for e in edges if e["to"] == node_id and e["from"] in parent_pos]
    if not vals:
        return 0.0
    return sum(vals) / len(vals)


def auto_layout(diagram: dict[str, Any], direction: str = "TB") -> None:
    direction = "LR" if str(direction).upper() == "LR" else "TB"
    flow_nodes = [n for n in diagram.get("nodes", []) if not get_shape(n.get("type"))["isContainer"]]
    if not flow_nodes:
        return

    node_map = {n["id"]: n for n in flow_nodes}
    out_adj: dict[str, list[str]] = {n["id"]: [] for n in flow_nodes}
    in_deg: dict[str, int] = {n["id"]: 0 for n in flow_nodes}

    for e in diagram.get("edges", []):
        if e["from"] in node_map and e["to"] in node_map and e["from"] != e["to"]:
            out_adj[e["from"]].append(e["to"])
            in_deg[e["to"]] += 1

    roots = [n for n in flow_nodes if in_deg[n["id"]] == 0]
    roots.sort(key=lambda n: 0 if n.get("type") == "terminator" else 1)
    if not roots:
        roots = [flow_nodes[0]]

    layer: dict[str, int] = {}
    queue: list[str] = []
    for r in roots:
        layer[r["id"]] = 0
        queue.append(r["id"])

    visited_edges: set[str] = set()
    while queue:
        u = queue.pop(0)
        lu = layer[u]
        for v in out_adj.get(u, []):
            key = f"{u}->{v}"
            if key in visited_edges:
                continue
            visited_edges.add(key)
            if v not in layer:
                layer[v] = lu + 1
                queue.append(v)

    max_l = max(layer.values(), default=0)
    for n in flow_nodes:
        if n["id"] not in layer:
            max_l += 1
            layer[n["id"]] = max_l

    layers: list[list[dict[str, Any]]] = [[] for _ in range(max(layer.values(), default=0) + 1)]
    for n in flow_nodes:
        layers[layer[n["id"]]].append(n)
    layers = [row for row in layers if row]

    gap_main = 66 if direction == "TB" else 80
    gap_cross = 56 if direction == "TB" else 48
    parent_pos: dict[str, float] = {}
    main_cursor = 60.0

    if direction == "TB":
        layer_sizes = [
            (
                sum(n["w"] for n in row) + max(0, len(row) - 1) * gap_cross,
                max(n["h"] for n in row),
            )
            for row in layers
        ]
        widest = max((sz[0] for sz in layer_sizes), default=400)
        widest = max(widest, 400)
        center_axis = 60.0 + widest / 2.0

        for idx, row in enumerate(layers):
            if idx > 0:
                row.sort(key=lambda n: _avg_parent_order(n["id"], diagram["edges"], parent_pos))
            total_w, max_h = layer_sizes[idx]
            x_cursor = center_axis - total_w / 2.0
            for n in row:
                n["x"] = snap(x_cursor, 10)
                n["y"] = snap(main_cursor + (max_h - n["h"]) / 2.0, 10)
                parent_pos[n["id"]] = n["x"] + n["w"] / 2.0
                x_cursor += n["w"] + gap_cross
            main_cursor += max_h + gap_main

        for e in diagram.get("edges", []):
            fn = node_map.get(e["from"])
            tn = node_map.get(e["to"])
            if not fn or not tn:
                continue
            lf, lt = layer[fn["id"]], layer[tn["id"]]
            if lt > lf:
                e["fromPort"], e["toPort"] = "bottom", "top"
            elif lt == lf:
                if tn["x"] >= fn["x"]:
                    e["fromPort"], e["toPort"] = "right", "left"
                else:
                    e["fromPort"], e["toPort"] = "left", "right"
            else:
                side = "left" if fn["x"] <= tn["x"] else "right"
                e["fromPort"], e["toPort"] = side, side
    else:
        layer_sizes = [
            (
                sum(n["h"] for n in col) + max(0, len(col) - 1) * gap_cross,
                max(n["w"] for n in col),
            )
            for col in layers
        ]
        tallest = max((sz[0] for sz in layer_sizes), default=320)
        tallest = max(tallest, 320)
        center_axis = 60.0 + tallest / 2.0

        for idx, col in enumerate(layers):
            if idx > 0:
                col.sort(key=lambda n: _avg_parent_order(n["id"], diagram["edges"], parent_pos))
            total_h, max_w = layer_sizes[idx]
            y_cursor = center_axis - total_h / 2.0
            for n in col:
                n["x"] = snap(main_cursor + (max_w - n["w"]) / 2.0, 10)
                n["y"] = snap(y_cursor, 10)
                parent_pos[n["id"]] = n["y"] + n["h"] / 2.0
                y_cursor += n["h"] + gap_cross
            main_cursor += max_w + gap_main

        for e in diagram.get("edges", []):
            fn = node_map.get(e["from"])
            tn = node_map.get(e["to"])
            if not fn or not tn:
                continue
            lf, lt = layer[fn["id"]], layer[tn["id"]]
            if lt > lf:
                e["fromPort"], e["toPort"] = "right", "left"
            elif lt == lf:
                if tn["y"] >= fn["y"]:
                    e["fromPort"], e["toPort"] = "bottom", "top"
                else:
                    e["fromPort"], e["toPort"] = "top", "bottom"
            else:
                e["fromPort"], e["toPort"] = "bottom", "bottom"


# ---------------------------------------------------------------------------
# Alignment, Distribution, and Layer Order
# ---------------------------------------------------------------------------

def align_nodes(diagram: dict[str, Any], node_ids: list[str], mode: str) -> int:
    id_set = set(node_ids)
    nodes = [n for n in diagram.get("nodes", []) if n["id"] in id_set]
    if len(nodes) < 2:
        return 0
    min_x = min(n["x"] for n in nodes)
    max_x = max(n["x"] + n["w"] for n in nodes)
    mid_x = (min_x + max_x) / 2.0
    min_y = min(n["y"] for n in nodes)
    max_y = max(n["y"] + n["h"] for n in nodes)
    mid_y = (min_y + max_y) / 2.0

    for n in nodes:
        if mode == "left":
            n["x"] = min_x
        elif mode == "centerH":
            n["x"] = round(mid_x - n["w"] / 2.0)
        elif mode == "right":
            n["x"] = max_x - n["w"]
        elif mode == "top":
            n["y"] = min_y
        elif mode == "centerV":
            n["y"] = round(mid_y - n["h"] / 2.0)
        elif mode == "bottom":
            n["y"] = max_y - n["h"]
        else:
            raise ValueError(f"Unknown align mode: {mode}")
    return len(nodes)


def distribute_nodes(diagram: dict[str, Any], node_ids: list[str], axis: str) -> int:
    id_set = set(node_ids)
    nodes = [n for n in diagram.get("nodes", []) if n["id"] in id_set]
    if len(nodes) < 3:
        return 0
    if axis == "h":
        ordered = sorted(nodes, key=lambda n: n["x"])
        first, last = ordered[0], ordered[-1]
        total_span = (last["x"] + last["w"]) - first["x"]
        sum_w = sum(n["w"] for n in ordered)
        gap = (total_span - sum_w) / (len(ordered) - 1)
        cursor = float(first["x"])
        for n in ordered:
            n["x"] = round(cursor)
            cursor += n["w"] + gap
    elif axis == "v":
        ordered = sorted(nodes, key=lambda n: n["y"])
        first, last = ordered[0], ordered[-1]
        total_span = (last["y"] + last["h"]) - first["y"]
        sum_h = sum(n["h"] for n in ordered)
        gap = (total_span - sum_h) / (len(ordered) - 1)
        cursor = float(first["y"])
        for n in ordered:
            n["y"] = round(cursor)
            cursor += n["h"] + gap
    else:
        raise ValueError(f"Unknown distribute axis: {axis}")
    return len(nodes)


def set_layer_order(diagram: dict[str, Any], node_ids: list[str], action: str) -> int:
    all_nodes = diagram.get("nodes", [])
    node_map = {n["id"]: n for n in all_nodes}
    targets = [node_map[nid] for nid in node_ids if nid in node_map]
    if not targets:
        return 0
    if action == "bring_to_front":
        max_z = max([0] + [n.get("zIndex", 0) for n in all_nodes])
        for n in targets:
            max_z += 1
            n["zIndex"] = max_z
    elif action == "send_to_back":
        min_z = min([0] + [n.get("zIndex", 0) for n in all_nodes])
        for n in targets:
            min_z -= 1
            n["zIndex"] = min_z
    else:
        raise ValueError(f"Unknown layer action: {action}")
    return len(targets)


# ---------------------------------------------------------------------------
# Mermaid Conversion (matching js/exporter.js)
# ---------------------------------------------------------------------------

def to_mermaid(diagram: dict[str, Any]) -> str:
    lines = ["flowchart TD"]
    id_map: dict[str, str] = {}
    for idx, n in enumerate(diagram.get("nodes", []), start=1):
        id_map[n["id"]] = f"N{idx}"

    def esc_label(t: str) -> str:
        return str(t or "").replace('"', "'").replace("\n", "<br/>")

    for n in diagram.get("nodes", []):
        if get_shape(n.get("type"))["isContainer"]:
            continue
        mid = id_map[n["id"]]
        txt = esc_label(n.get("text") or n.get("type"))
        ntype = n.get("type", "process")
        if ntype == "terminator":
            decl = f'{mid}(["{txt}"])'
        elif ntype == "rounded":
            decl = f'{mid}("{txt}")'
        elif ntype == "decision":
            decl = f'{mid}{{"{txt}"}}'
        elif ntype == "io":
            decl = f'{mid}[/"{txt}"/]'
        elif ntype == "database":
            decl = f'{mid}[("{txt}")]'
        elif ntype == "subprocess":
            decl = f'{mid}[["{txt}"]]'
        elif ntype == "preparation":
            decl = f'{mid}{{{{"{txt}"}}}}'
        elif ntype == "connector":
            decl = f'{mid}(("{txt}"))'
        else:
            decl = f'{mid}["{txt}"]'
        lines.append("  " + decl)

    for e in diagram.get("edges", []):
        a = id_map.get(e["from"])
        b = id_map.get(e["to"])
        if not a or not b:
            continue
        is_dash = bool((e.get("style") or {}).get("dashed"))
        no_arrow = e.get("arrowEnd") == "none"
        if is_dash:
            arrow = "-.-" if no_arrow else "-.->"
        else:
            arrow = "---" if no_arrow else "-->"
        label = (e.get("label") or "").strip()
        if label:
            lbl = label.replace("|", "/")
            lines.append(f"  {a} {arrow}|{lbl}| {b}")
        else:
            lines.append(f"  {a} {arrow} {b}")

    return "\n".join(lines) + "\n"


def from_mermaid(raw_text: str, title: str = "匯入的 Mermaid 流程圖", diagram_id: str | None = None) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:mermaid)?\s*", "", str(raw_text or "").strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"```\s*$", "", cleaned)
    lines = re.split(r"\r?\n", cleaned)

    direction = "TB"
    node_map: dict[str, dict[str, Any]] = {}
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    token_patterns = [
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\(\[(.*?)\]\)$"), "terminator"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[\((.*?)\)\]$"), "database"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[\[(.*?)\]\]$"), "subprocess"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\{\{(.*?)\}\}$"), "preparation"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\(\((.*?)\)\)$"), "connector"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[/(.*?)/\]$"), "io"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\{(.*?)\}$"), "decision"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\((.*?)\)$"), "rounded"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[(.*?)\]$"), "process"),
        (re.compile(r"^([A-Za-z0-9_\-\u4e00-\u9fff]+)$"), None),
    ]

    def parse_node_token(token: str) -> dict[str, Any] | None:
        s = token.strip()
        if not s:
            return None
        for pat, ntype in token_patterns:
            m = pat.match(s)
            if m:
                raw_id = m.group(1)
                raw_txt = None
                if m.lastindex and m.lastindex >= 2:
                    raw_txt = re.sub(r'^["\']|["\']$', "", m.group(2))
                    raw_txt = re.sub(r"<br\s*/?>", "\n", raw_txt, flags=re.IGNORECASE)
                existing = node_map.get(raw_id)
                if not existing:
                    shape = get_shape(ntype or "process")
                    existing = {
                        "id": raw_id,
                        "type": ntype or "process",
                        "x": 0,
                        "y": 0,
                        "w": shape["defaultW"],
                        "h": shape["defaultH"],
                        "text": raw_txt if raw_txt is not None else raw_id,
                        "note": "",
                        "style": {},
                        "zIndex": len(nodes) + 1,
                    }
                    node_map[raw_id] = existing
                    nodes.append(existing)
                elif ntype:
                    shape = get_shape(ntype)
                    existing["type"] = ntype
                    existing["w"] = shape["defaultW"]
                    existing["h"] = shape["defaultH"]
                    if raw_txt is not None:
                        existing["text"] = raw_txt
                return existing
        return None

    edge_re = re.compile(r"^(.+?)\s*(-->|-.->|---|-\.-|==>|--\s+([^->]+?)\s+-->)\s*(?:\|([^|]*)\|)?\s*(.+)$")

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("%%") or line.startswith("style ") or line.startswith("classDef "):
            continue
        dir_match = re.match(r"^(?:flowchart|graph)\s+(TD|TB|LR|RL|BT)", line, flags=re.IGNORECASE)
        if dir_match:
            d = dir_match.group(1).upper()
            direction = "LR" if d in ("LR", "RL") else "TB"
            continue

        em = edge_re.match(line)
        if em:
            left_tok = em.group(1).strip()
            op = em.group(2).strip()
            inline_lbl = (em.group(3) or em.group(4) or "").strip()
            right_tok = em.group(5).strip()
            fn = parse_node_token(left_tok)
            tn = parse_node_token(right_tok)
            if fn and tn:
                dashed = "-." in op
                no_arrow = op in ("---", "-.-")
                edges.append(
                    {
                        "id": uid("e"),
                        "from": fn["id"],
                        "fromPort": "right" if direction == "LR" else "bottom",
                        "to": tn["id"],
                        "toPort": "left" if direction == "LR" else "top",
                        "label": inline_lbl,
                        "type": "orthogonal",
                        "arrowStart": "none",
                        "arrowEnd": "none" if no_arrow else "arrow",
                        "style": {"dashed": True} if dashed else {},
                    }
                )
            continue

        parse_node_token(line)

    now = now_iso()
    diagram = {
        "id": sanitize_id(diagram_id) if diagram_id else f"flow_{_base36(int(time.time() * 1000))}",
        "title": title,
        "createdAt": now,
        "updatedAt": now,
        "theme": "light",
        "bgPattern": "grid",
        "snapToGrid": True,
        "defaultEdgeType": "orthogonal",
        "nodes": nodes,
        "edges": edges,
    }
    if diagram["nodes"]:
        auto_layout(diagram, direction)
    return normalize_diagram(diagram, diagram_id=diagram["id"])


# ---------------------------------------------------------------------------
# Edge Routing & Standalone SVG Export (matching js/shapes.js, router.js, exporter.js)
# ---------------------------------------------------------------------------

def _escape_xml(s: Any) -> str:
    return (
        str(s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _approx_text_width(text: str, font_size: float) -> float:
    width = 0.0
    for ch in str(text or ""):
        if ord(ch) > 0x2E7F:
            width += font_size * 1.0
        elif ch.isupper():
            width += font_size * 0.65
        else:
            width += font_size * 0.56
    return width


def _wrap_text(text: str, max_width: float, font_size: float) -> list[str]:
    paragraphs = str(text or "").split("\n")
    lines: list[str] = []
    limit = max(24.0, max_width)
    for para in paragraphs:
        if para == "":
            lines.append("")
            continue
        current = ""
        for ch in para:
            test = current + ch
            if current and _approx_text_width(test, font_size) > limit:
                lines.append(current)
                current = ch
            else:
                current = test
        if current:
            lines.append(current)
    return lines or [""]


def _resolve_node_style(node: dict[str, Any], theme: dict[str, Any]) -> dict[str, Any]:
    shape = get_shape(node.get("type"))
    user_style = node.get("style") or {}
    st = dict(shape.get("defaultStyle") or {})
    st.update(user_style)

    fill = st.get("fill") if st.get("fill") not in (None, "") else theme["nodeBg"]
    stroke = st.get("stroke") if st.get("stroke") not in (None, "") else theme["nodeBorder"]
    text_color = st.get("textColor") if st.get("textColor") not in (None, "") else theme["nodeText"]

    ntype = node.get("type", "process")
    default_fill = (shape.get("defaultStyle") or {}).get("fill")
    if theme.get("isDark") and not user_style.get("fill") and default_fill and default_fill != "transparent":
        dark_overrides = {
            "group": ("rgba(30, 41, 59, 0.48)", stroke, text_color),
            "terminator": ("#1e3a5f", "#60a5fa", "#e0f2fe"),
            "decision": ("#451a03", "#f59e0b", "#fef3c7"),
            "io": ("#052e16", "#4ade80", "#dcfce7"),
            "document": ("#2e1065", "#a78bfa", "#ede9fe"),
            "database": ("#082f49", "#38bdf8", "#e0f2fe"),
            "note": ("#422006", "#eab308", "#fef9c3"),
            "connector": ("#1e293b", "#94a3b8", "#f1f5f9"),
        }
        if ntype in dark_overrides:
            fill, stroke, text_color = dark_overrides[ntype]

    stroke_width = float(st["strokeWidth"]) if "strokeWidth" in st and st["strokeWidth"] != "" else (0.0 if ntype == "text" else 1.8)
    stroke_dash = st.get("strokeDash") or "solid"
    dash_attr = ""
    if stroke_dash == "dashed":
        dash_attr = ' stroke-dasharray="6 4"'
    elif stroke_dash == "dotted":
        dash_attr = ' stroke-dasharray="2 3"'

    font_size = float(st.get("fontSize") or (13 if ntype == "group" else 14))
    font_weight = "700" if st.get("bold") else ("600" if ntype in ("terminator", "group") else "500")
    font_style = "italic" if st.get("italic") else "normal"

    return {
        "fill": fill,
        "stroke": stroke,
        "textColor": text_color,
        "strokeWidth": stroke_width,
        "strokeDash": stroke_dash,
        "dashAttr": dash_attr,
        "fontSize": font_size,
        "fontWeight": font_weight,
        "fontStyle": font_style,
    }


def _io_slant(w: float) -> float:
    return min(24.0, max(12.0, w * 0.14))


def _shape_svg_markup(ntype: str, w: float, h: float, s: dict[str, Any]) -> str:
    sw = s["strokeWidth"]
    da = s["dashAttr"]
    if ntype == "terminator":
        r = min(h / 2.0, 28.0)
        return f'<rect x="0" y="0" width="{w}" height="{h}" rx="{r}" ry="{r}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
    if ntype == "rounded":
        return f'<rect x="0" y="0" width="{w}" height="{h}" rx="14" ry="14" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
    if ntype == "decision":
        pts = f"{w / 2},0 {w},{h / 2} {w / 2},{h} 0,{h / 2}"
        return f'<polygon points="{pts}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}" stroke-linejoin="round"{da}/>'
    if ntype == "io":
        sl = _io_slant(w)
        pts = f"{sl},0 {w},0 {w - sl},{h} 0,{h}"
        return f'<polygon points="{pts}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}" stroke-linejoin="round"{da}/>'
    if ntype == "document":
        wave = min(14.0, h * 0.22)
        yb = h - wave * 0.6
        d = f"M 0,0 L {w},0 L {w},{yb} Q {w * 0.75},{h - wave * 1.6} {w * 0.5},{yb} T 0,{yb} Z"
        return f'<path d="{d}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}" stroke-linejoin="round"{da}/>'
    if ntype == "database":
        ry = min(13.0, h * 0.2)
        rx = w / 2.0
        body = f"M 0,{ry} L 0,{h - ry} A {rx},{ry} 0 0,0 {w},{h - ry} L {w},{ry} A {rx},{ry} 0 0,0 0,{ry} Z"
        top = f"M 0,{ry} A {rx},{ry} 0 0,0 {w},{ry}"
        return (
            f'<path d="{body}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
            f'<path d="{top}" fill="none" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
        )
    if ntype == "subprocess":
        inset = 14
        return (
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="3" ry="3" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
            f'<line x1="{inset}" y1="0" x2="{inset}" y2="{h}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
            f'<line x1="{w - inset}" y1="0" x2="{w - inset}" y2="{h}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
        )
    if ntype == "preparation":
        cut = min(22.0, w * 0.16)
        pts = f"{cut},0 {w - cut},0 {w},{h / 2} {w - cut},{h} {cut},{h} 0,{h / 2}"
        return f'<polygon points="{pts}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}" stroke-linejoin="round"{da}/>'
    if ntype == "delay":
        r = h / 2.0
        straight = max(10.0, w - r)
        d = f"M 0,0 L {straight},0 A {r},{r} 0 0,1 {straight},{h} L 0,{h} Z"
        return f'<path d="{d}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
    if ntype == "connector":
        return f'<ellipse cx="{w / 2}" cy="{h / 2}" rx="{w / 2}" ry="{h / 2}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
    if ntype == "group":
        return (
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="10" ry="10" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'
            f'<line x1="0" y1="32" x2="{w}" y2="32" stroke="{s["stroke"]}" stroke-width="1" stroke-opacity="0.6"/>'
        )
    if ntype == "note":
        fold = 16
        body = f"M 0,0 L {w - fold},0 L {w},{fold} L {w},{h} L 0,{h} Z"
        flap = f"M {w - fold},0 L {w - fold},{fold} L {w},{fold}"
        return (
            f'<path d="{body}" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}" stroke-linejoin="round"{da}/>'
            f'<path d="{flap}" fill="rgba(0,0,0,0.06)" stroke="{s["stroke"]}" stroke-width="{sw}" stroke-linejoin="round"/>'
        )
    if ntype == "text":
        stroke = s["stroke"] if s["stroke"] and s["stroke"] != "transparent" else "none"
        fill = s["fill"] if s["fill"] and s["fill"] != "transparent" else "transparent"
        return f'<rect x="0" y="0" width="{w}" height="{h}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>'
    return f'<rect x="0" y="0" width="{w}" height="{h}" rx="4" ry="4" fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{sw}"{da}/>'


def _text_bounds(ntype: str, w: float, h: float) -> dict[str, Any]:
    if ntype == "decision":
        return {"x": w * 0.2, "y": h * 0.2, "w": w * 0.6, "h": h * 0.6, "alignTop": False}
    if ntype == "io":
        sl = _io_slant(w)
        return {"x": sl + 6, "y": 6, "w": max(20, w - sl * 2 - 12), "h": h - 12, "alignTop": False}
    if ntype == "document":
        return {"x": 10, "y": 6, "w": w - 20, "h": h - 18, "alignTop": False}
    if ntype == "database":
        ry = min(13.0, h * 0.2)
        return {"x": 10, "y": ry * 1.9, "w": w - 20, "h": h - ry * 2.5, "alignTop": False}
    if ntype == "subprocess":
        return {"x": 18, "y": 6, "w": w - 36, "h": h - 12, "alignTop": False}
    if ntype == "preparation":
        cut = min(22.0, w * 0.16)
        return {"x": cut + 4, "y": 6, "w": w - cut * 2 - 8, "h": h - 12, "alignTop": False}
    if ntype == "delay":
        return {"x": 10, "y": 6, "w": w - h * 0.35 - 12, "h": h - 12, "alignTop": False}
    if ntype == "group":
        return {"x": 12, "y": 2, "w": w - 24, "h": 28, "alignTop": True}
    if ntype == "note":
        return {"x": 10, "y": 8, "w": w - 22, "h": h - 16, "alignTop": False}
    return {"x": 10, "y": 6, "w": w - 20, "h": h - 12, "alignTop": False}


def _get_port_pos(node: dict[str, Any], port: str) -> dict[str, float]:
    if node.get("type") == "io":
        sl = _io_slant(node["w"])
        if port == "left":
            return {"x": node["x"] + sl / 2.0, "y": node["y"] + node["h"] / 2.0, "nx": -1.0, "ny": 0.0}
        if port == "right":
            return {"x": node["x"] + node["w"] - sl / 2.0, "y": node["y"] + node["h"] / 2.0, "nx": 1.0, "ny": 0.0}
    if port == "top":
        return {"x": node["x"] + node["w"] / 2.0, "y": float(node["y"]), "nx": 0.0, "ny": -1.0}
    if port == "right":
        return {"x": float(node["x"] + node["w"]), "y": node["y"] + node["h"] / 2.0, "nx": 1.0, "ny": 0.0}
    if port == "bottom":
        return {"x": node["x"] + node["w"] / 2.0, "y": float(node["y"] + node["h"]), "nx": 0.0, "ny": 1.0}
    if port == "left":
        return {"x": float(node["x"]), "y": node["y"] + node["h"] / 2.0, "nx": -1.0, "ny": 0.0}
    return {"x": node["x"] + node["w"] / 2.0, "y": node["y"] + node["h"] / 2.0, "nx": 0.0, "ny": 1.0}


def _resolve_ports(fn: dict[str, Any], fp: str, tn: dict[str, Any], tp: str) -> tuple[str, str]:
    dx = (tn["x"] + tn["w"] / 2.0) - (fn["x"] + fn["w"] / 2.0)
    dy = (tn["y"] + tn["h"] / 2.0) - (fn["y"] + fn["h"] / 2.0)
    if not fp or fp == "auto":
        fp = ("bottom" if dy >= 0 else "top") if abs(dy) >= abs(dx) else ("right" if dx >= 0 else "left")
    if not tp or tp == "auto":
        tp = ("top" if dy >= 0 else "bottom") if abs(dy) >= abs(dx) else ("left" if dx >= 0 else "right")
    return fp, tp


def _simplify_orthogonal(pts: list[dict[str, float]]) -> list[dict[str, float]]:
    dedup: list[dict[str, float]] = []
    for p in pts:
        if not dedup or math.hypot(p["x"] - dedup[-1]["x"], p["y"] - dedup[-1]["y"]) > 0.5:
            dedup.append({"x": round(p["x"], 1), "y": round(p["y"], 1)})
    if len(dedup) <= 2:
        return dedup
    clean = [dedup[0]]
    for i in range(1, len(dedup) - 1):
        a, b, c = clean[-1], dedup[i], dedup[i + 1]
        same_x = abs(a["x"] - b["x"]) < 0.8 and abs(b["x"] - c["x"]) < 0.8
        same_y = abs(a["y"] - b["y"]) < 0.8 and abs(b["y"] - c["y"]) < 0.8
        if not same_x and not same_y:
            clean.append(b)
    clean.append(dedup[-1])
    return clean


def _compute_orthogonal_points(p1: dict[str, float], p2: dict[str, float], fn: dict[str, Any], tn: dict[str, Any]) -> list[dict[str, float]]:
    m = 24.0
    s = {"x": p1["x"] + p1["nx"] * m, "y": p1["y"] + p1["ny"] * m}
    e = {"x": p2["x"] + p2["nx"] * m, "y": p2["y"] + p2["ny"] * m}
    pts = [{"x": p1["x"], "y": p1["y"]}, s]
    f_horiz = p1["nx"] != 0
    t_horiz = p2["nx"] != 0
    eps = 4.0

    if f_horiz and t_horiz:
        if p1["nx"] == -p2["nx"]:
            forward = (p1["nx"] > 0 and e["x"] >= s["x"]) or (p1["nx"] < 0 and e["x"] <= s["x"])
            if forward:
                if abs(p1["y"] - p2["y"]) <= eps:
                    return [{"x": p1["x"], "y": p1["y"]}, {"x": p2["x"], "y": p2["y"]}]
                mid_x = (s["x"] + e["x"]) / 2.0
                pts.extend([{"x": mid_x, "y": s["y"]}, {"x": mid_x, "y": e["y"]}])
            else:
                gap_top = max(fn["y"], tn["y"])
                gap_bot = min(fn["y"] + fn["h"], tn["y"] + tn["h"])
                if gap_top - gap_bot >= m * 1.4:
                    mid_y = (gap_top + gap_bot) / 2.0
                else:
                    above = min(fn["y"], tn["y"]) - m
                    below = max(fn["y"] + fn["h"], tn["y"] + tn["h"]) + m
                    mid = (s["y"] + e["y"]) / 2.0
                    mid_y = above if abs(mid - above) < abs(mid - below) else below
                pts.extend([{"x": s["x"], "y": mid_y}, {"x": e["x"], "y": mid_y}])
        else:
            outer_x = max(s["x"], e["x"]) if p1["nx"] > 0 else min(s["x"], e["x"])
            pts.extend([{"x": outer_x, "y": s["y"]}, {"x": outer_x, "y": e["y"]}])
    elif not f_horiz and not t_horiz:
        if p1["ny"] == -p2["ny"]:
            forward = (p1["ny"] > 0 and e["y"] >= s["y"]) or (p1["ny"] < 0 and e["y"] <= s["y"])
            if forward:
                if abs(p1["x"] - p2["x"]) <= eps:
                    return [{"x": p1["x"], "y": p1["y"]}, {"x": p2["x"], "y": p2["y"]}]
                mid_y = (s["y"] + e["y"]) / 2.0
                pts.extend([{"x": s["x"], "y": mid_y}, {"x": e["x"], "y": mid_y}])
            else:
                gap_left = max(fn["x"], tn["x"])
                gap_right = min(fn["x"] + fn["w"], tn["x"] + tn["w"])
                if gap_left - gap_right >= m * 1.4:
                    mid_x = (gap_left + gap_right) / 2.0
                else:
                    left_side = min(fn["x"], tn["x"]) - m
                    right_side = max(fn["x"] + fn["w"], tn["x"] + tn["w"]) + m
                    mid = (s["x"] + e["x"]) / 2.0
                    mid_x = left_side if abs(mid - left_side) < abs(mid - right_side) else right_side
                pts.extend([{"x": mid_x, "y": s["y"]}, {"x": mid_x, "y": e["y"]}])
        else:
            outer_y = max(s["y"], e["y"]) if p1["ny"] > 0 else min(s["y"], e["y"])
            pts.extend([{"x": s["x"], "y": outer_y}, {"x": e["x"], "y": outer_y}])
    elif f_horiz and not t_horiz:
        s_toward_e = (p1["nx"] > 0 and e["x"] >= s["x"]) or (p1["nx"] < 0 and e["x"] <= s["x"])
        e_toward_s = (p2["ny"] > 0 and s["y"] >= e["y"]) or (p2["ny"] < 0 and s["y"] <= e["y"])
        if s_toward_e and e_toward_s:
            pts.append({"x": e["x"], "y": s["y"]})
        elif s_toward_e:
            mid_x = (s["x"] + e["x"]) / 2.0
            pts.extend([{"x": mid_x, "y": s["y"]}, {"x": mid_x, "y": e["y"]}])
        else:
            mid_y = s["y"] if e_toward_s else (max(e["y"], fn["y"] + fn["h"] + m) if p2["ny"] > 0 else min(e["y"], fn["y"] - m))
            pts.extend([{"x": s["x"], "y": mid_y}, {"x": e["x"], "y": mid_y}])
    else:
        s_toward_e = (p1["ny"] > 0 and e["y"] >= s["y"]) or (p1["ny"] < 0 and e["y"] <= s["y"])
        e_toward_s = (p2["nx"] > 0 and s["x"] >= e["x"]) or (p2["nx"] < 0 and s["x"] <= e["x"])
        if s_toward_e and e_toward_s:
            pts.append({"x": s["x"], "y": e["y"]})
        elif s_toward_e:
            mid_y = (s["y"] + e["y"]) / 2.0
            pts.extend([{"x": s["x"], "y": mid_y}, {"x": e["x"], "y": mid_y}])
        else:
            mid_x = s["x"] if e_toward_s else (max(e["x"], fn["x"] + fn["w"] + m) if p2["nx"] > 0 else min(e["x"], fn["x"] - m))
            pts.extend([{"x": mid_x, "y": s["y"]}, {"x": mid_x, "y": e["y"]}])

    pts.extend([e, {"x": p2["x"], "y": p2["y"]}])
    return _simplify_orthogonal(pts)


def _rounded_polyline_path(pts: list[dict[str, float]], radius: float = 8.0) -> str:
    if not pts:
        return ""
    if len(pts) == 1:
        return f'M {pts[0]["x"]} {pts[0]["y"]}'
    if len(pts) == 2:
        return f'M {pts[0]["x"]} {pts[0]["y"]} L {pts[1]["x"]} {pts[1]["y"]}'
    d = f'M {pts[0]["x"]} {pts[0]["y"]}'
    for i in range(1, len(pts) - 1):
        prev_p, curr, next_p = pts[i - 1], pts[i], pts[i + 1]
        v1x, v1y = prev_p["x"] - curr["x"], prev_p["y"] - curr["y"]
        v2x, v2y = next_p["x"] - curr["x"], next_p["y"] - curr["y"]
        len1, len2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
        r = min(radius, len1 / 2.0, len2 / 2.0)
        if r < 1.0 or len1 == 0 or len2 == 0:
            d += f' L {curr["x"]} {curr["y"]}'
        else:
            pax, pay = curr["x"] + (v1x / len1) * r, curr["y"] + (v1y / len1) * r
            pbx, pby = curr["x"] + (v2x / len2) * r, curr["y"] + (v2y / len2) * r
            d += f' L {pax:.1f} {pay:.1f} Q {curr["x"]} {curr["y"]} {pbx:.1f} {pby:.1f}'
    d += f' L {pts[-1]["x"]} {pts[-1]["y"]}'
    return d


def _polyline_midpoint(pts: list[dict[str, float]]) -> dict[str, float]:
    if len(pts) < 2:
        return pts[0] if pts else {"x": 0.0, "y": 0.0}
    segs = [math.hypot(pts[i + 1]["x"] - pts[i]["x"], pts[i + 1]["y"] - pts[i]["y"]) for i in range(len(pts) - 1)]
    total = sum(segs)
    half = total / 2.0
    acc = 0.0
    for i, seg in enumerate(segs):
        if acc + seg >= half and seg > 0:
            t = (half - acc) / seg
            return {
                "x": pts[i]["x"] + (pts[i + 1]["x"] - pts[i]["x"]) * t,
                "y": pts[i]["y"] + (pts[i + 1]["y"] - pts[i]["y"]) * t,
            }
        acc += seg
    return pts[len(pts) // 2]


def _route_edge(edge: dict[str, Any], fn: dict[str, Any], tn: dict[str, Any]) -> dict[str, Any]:
    fp, tp = _resolve_ports(fn, edge.get("fromPort", "auto"), tn, edge.get("toPort", "auto"))
    p1 = _get_port_pos(fn, fp)
    p2 = _get_port_pos(tn, tp)
    etype = edge.get("type") or "orthogonal"
    if etype == "straight":
        return {
            "d": f'M {p1["x"]} {p1["y"]} L {p2["x"]} {p2["y"]}',
            "labelPos": {"x": (p1["x"] + p2["x"]) / 2.0, "y": (p1["y"] + p2["y"]) / 2.0},
        }
    if etype == "bezier":
        dist = math.hypot(p2["x"] - p1["x"], p2["y"] - p1["y"])
        ctrl = max(44.0, min(180.0, dist * 0.42))
        c1x, c1y = p1["x"] + p1["nx"] * ctrl, p1["y"] + p1["ny"] * ctrl
        c2x, c2y = p2["x"] + p2["nx"] * ctrl, p2["y"] + p2["ny"] * ctrl
        lx = 0.125 * p1["x"] + 0.375 * c1x + 0.375 * c2x + 0.125 * p2["x"]
        ly = 0.125 * p1["y"] + 0.375 * c1y + 0.375 * c2y + 0.125 * p2["y"]
        return {
            "d": f'M {p1["x"]} {p1["y"]} C {c1x:.1f} {c1y:.1f}, {c2x:.1f} {c2y:.1f}, {p2["x"]} {p2["y"]}',
            "labelPos": {"x": lx, "y": ly},
        }
    pts = _compute_orthogonal_points(p1, p2, fn, tn)
    return {
        "d": _rounded_polyline_path(pts, 8.0),
        "labelPos": _polyline_midpoint(pts),
    }


def build_standalone_svg(diagram: dict[str, Any]) -> tuple[str, int, int]:
    theme = THEMES.get(diagram.get("theme", "light"), THEMES["light"])
    nodes = diagram.get("nodes", [])
    if not nodes:
        min_x, min_y, width_b, height_b = 0.0, 0.0, 600.0, 400.0
    else:
        min_x = min(n["x"] for n in nodes)
        min_y = min(n["y"] for n in nodes)
        max_x = max(n["x"] + n["w"] for n in nodes)
        max_y = max(n["y"] + n["h"] for n in nodes)
        width_b = max(100.0, max_x - min_x)
        height_b = max(100.0, max_y - min_y)

    pad = 48
    width = math.ceil(width_b + pad * 2)
    height = math.ceil(height_b + pad * 2)
    ox = -min_x + pad
    oy = -min_y + pad

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    ]

    colors: list[str] = [theme["edgeStroke"]]
    for e in diagram.get("edges", []):
        c = (e.get("style") or {}).get("stroke")
        if c and c not in colors:
            colors.append(c)

    marker_map: dict[str, tuple[str, str]] = {}
    parts.append("<defs>")
    for idx, color in enumerate(colors):
        end_id, start_id = f"arr-end-{idx}", f"arr-start-{idx}"
        marker_map[color] = (end_id, start_id)
        parts.append(
            f'<marker id="{end_id}" viewBox="0 0 10 10" refX="8.8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse" markerUnits="strokeWidth"><path d="M 0 1.2 L 9.5 5 L 0 8.8 z" fill="{color}"/></marker>'
        )
        parts.append(
            f'<marker id="{start_id}" viewBox="0 0 10 10" refX="1.2" refY="5" markerWidth="7" markerHeight="7" orient="auto" markerUnits="strokeWidth"><path d="M 10 1.2 L 0.5 5 L 10 8.8 z" fill="{color}"/></marker>'
        )
    parts.append("</defs>")

    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{theme["bg"]}"/>')
    parts.append(f'<g transform="translate({ox}, {oy})">')

    def node_to_svg(node: dict[str, Any]) -> str:
        ntype = node.get("type", "process")
        st = _resolve_node_style(node, theme)
        bounds = _text_bounds(ntype, node["w"], node["h"])
        lines = _wrap_text(node.get("text", ""), bounds["w"], st["fontSize"])
        line_h = round(st["fontSize"] * 1.38)
        total_h = len(lines) * line_h
        if bounds["alignTop"]:
            text_x = bounds["x"]
            anchor = "start"
            start_y = bounds["y"] + st["fontSize"] * 1.05
        else:
            text_x = bounds["x"] + bounds["w"] / 2.0
            anchor = "middle"
            start_y = bounds["y"] + (bounds["h"] - total_h) / 2.0 + st["fontSize"] * 0.85

        out = [f'<g transform="translate({node["x"]}, {node["y"]})">']
        out.append(_shape_svg_markup(ntype, node["w"], node["h"], st))
        out.append(
            f'<text x="{text_x}" y="{start_y:.1f}" text-anchor="{anchor}" fill="{st["textColor"]}" '
            f"font-family='{_escape_xml(FONT_FAMILY)}' font-size=\"{st['fontSize']}\" "
            f'font-weight="{st["fontWeight"]}" font-style="{st["fontStyle"]}">'
        )
        for i, line in enumerate(lines):
            dy = 0 if i == 0 else line_h
            out.append(f'<tspan x="{text_x}" dy="{dy}">{_escape_xml(line or " ")}</tspan>')
        out.append("</text></g>")
        return "\n".join(out)

    node_map = {n["id"]: n for n in nodes}
    sorted_nodes = sorted(nodes, key=lambda n: n.get("zIndex", 0))

    for n in sorted_nodes:
        if get_shape(n.get("type"))["isContainer"]:
            parts.append(node_to_svg(n))

    for edge in diagram.get("edges", []):
        fn = node_map.get(edge["from"])
        tn = node_map.get(edge["to"])
        if not fn or not tn:
            continue
        geom = _route_edge(edge, fn, tn)
        est = edge.get("style") or {}
        stroke = est.get("stroke") or theme["edgeStroke"]
        sw = float(est.get("strokeWidth") or 2)
        dash = ' stroke-dasharray="6 4"' if est.get("dashed") else ""
        markers = marker_map.get(stroke) or marker_map[theme["edgeStroke"]]
        m_end = f' marker-end="url(#{markers[0]})"' if edge.get("arrowEnd") != "none" else ""
        m_start = f' marker-start="url(#{markers[1]})"' if edge.get("arrowStart") == "arrow" else ""
        parts.append(
            f'<path d="{geom["d"]}" fill="none" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round"{dash}{m_start}{m_end}/>'
        )
        label = (edge.get("label") or "").strip()
        if label:
            font_size = 12
            text_w = _approx_text_width(label, font_size)
            box_w = max(24.0, text_w + 16.0)
            box_h = 22.0
            label_color = est.get("textColor") or theme["edgeLabelText"]
            lx, ly = geom["labelPos"]["x"], geom["labelPos"]["y"]
            parts.append(f'<g transform="translate({lx:.1f}, {ly:.1f})">')
            parts.append(
                f'<rect x="{-box_w / 2:.1f}" y="{-box_h / 2:.1f}" width="{box_w:.1f}" height="{box_h}" '
                f'rx="10" fill="{theme["edgeLabelBg"]}" stroke="{stroke}" stroke-width="1" stroke-opacity="0.55"/>'
            )
            parts.append(
                f'<text x="0" y="4" text-anchor="middle" fill="{label_color}" '
                f"font-family='{_escape_xml(FONT_FAMILY)}' font-size=\"{font_size}\" font-weight=\"600\">"
                f"{_escape_xml(label)}</text>"
            )
            parts.append("</g>")

    for n in sorted_nodes:
        if not get_shape(n.get("type"))["isContainer"]:
            parts.append(node_to_svg(n))

    parts.append("</g></svg>")
    return "\n".join(parts), width, height


def export_diagram_to_file(diagram: dict[str, Any], fmt: str, filename: str | None = None) -> dict[str, Any]:
    clean_fmt = str(fmt or "").lower().strip()
    if clean_fmt not in ("svg", "mmd", "json"):
        raise ValueError("Unsupported export format for MCP. Supported: svg, mmd, json (PNG is supported in Web UI).")

    stem = sanitize_filename(Path(filename).stem if filename else (diagram.get("title") or diagram.get("id") or "flowchart"))
    out_name = f"{stem}.{clean_fmt}"
    target = (EXPORTS_DIR / out_name).resolve()
    if not is_within_base(target) or target.parent != EXPORTS_DIR.resolve():
        raise ValueError("Invalid export path")

    if clean_fmt == "json":
        content = json.dumps(diagram, ensure_ascii=False, indent=2)
    elif clean_fmt == "mmd":
        content = to_mermaid(diagram)
    else:
        content, width, height = build_standalone_svg(diagram)

    target.write_text(content, encoding="utf-8")
    result: dict[str, Any] = {
        "ok": True,
        "format": clean_fmt,
        "filename": out_name,
        "path": f"./exports/{out_name}",
        "absolutePath": str(target),
        "bytes": target.stat().st_size,
    }
    if clean_fmt == "svg":
        result["width"] = width
        result["height"] = height
    return result
