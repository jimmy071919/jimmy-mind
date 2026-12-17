#!/usr/bin/env python3
"""
JimmyFlow MCP Server (Model Context Protocol over stdio).
Zero external dependencies — uses Python standard library + flow_core.py.
All diagrams and exports remain strictly contained inside this folder.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import copy
import json
import traceback
from typing import Any

import flow_core as fc

SERVER_NAME = "jimmy-flow"
SERVER_VERSION = "1.0.0"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

SERVER_INSTRUCTIONS = (
    "JimmyFlow is a local, folder-contained flowchart editor storing diagrams in ./diagrams/*.json "
    "and exports in ./exports/. Use create_diagram (with nodes + edges and auto_layout='TB' or 'LR') "
    "or import_mermaid to build complete flowcharts in one call, or use add_nodes/update_nodes/"
    "add_edges/update_edges/auto_layout for incremental editing. Available node types: terminator, "
    "process, rounded, decision, io, document, database, subprocess, preparation, delay, connector, "
    "group, note, text. Themes: light, dark, paper, blueprint. Edge types: orthogonal, bezier, straight. "
    "Changes are saved immediately and auto-sync to any open JimmyFlow browser window."
)


# ---------------------------------------------------------------------------
# Tool Definitions (JSON Schema)
# ---------------------------------------------------------------------------

NODE_STYLE_SCHEMA = {
    "type": "object",
    "description": "Optional visual style overrides for a node.",
    "properties": {
        "fill": {"type": "string", "description": "Fill CSS color (e.g. '#dbeafe', 'transparent')."},
        "stroke": {"type": "string", "description": "Border CSS color (e.g. '#2563eb')."},
        "textColor": {"type": "string", "description": "Text CSS color (e.g. '#1e3a8a')."},
        "strokeWidth": {"type": "number", "description": "Border width in px (default 1.8)."},
        "strokeDash": {"type": "string", "enum": ["solid", "dashed", "dotted"]},
        "fontSize": {"type": "number", "description": "Font size in px (default 14)."},
        "bold": {"type": "boolean"},
        "italic": {"type": "boolean"},
    },
}

EDGE_STYLE_SCHEMA = {
    "type": "object",
    "description": "Optional visual style overrides for an edge.",
    "properties": {
        "stroke": {"type": "string", "description": "Line CSS color (e.g. '#16a34a', '#dc2626')."},
        "textColor": {"type": "string", "description": "Edge label text CSS color."},
        "strokeWidth": {"type": "number", "description": "Line width in px (default 2)."},
        "dashed": {"type": "boolean", "description": "Whether the edge line is dashed."},
    },
}

NODE_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "description": "Optional unique node ID (auto-generated if omitted)."},
        "type": {
            "type": "string",
            "enum": [s["key"] for s in fc.SHAPES],
            "description": "Flowchart shape type (default 'process').",
        },
        "text": {"type": "string", "description": "Display label inside the node (use '\\n' for line breaks)."},
        "x": {"type": "number", "description": "Left X coordinate in canvas pixels."},
        "y": {"type": "number", "description": "Top Y coordinate in canvas pixels."},
        "w": {"type": "number", "description": "Width in px (defaults to shape default)."},
        "h": {"type": "number", "description": "Height in px (defaults to shape default)."},
        "note": {"type": "string", "description": "Optional annotation/note metadata."},
        "style": NODE_STYLE_SCHEMA,
        "zIndex": {"type": "integer", "description": "Layer stacking order (groups default to 0)."},
    },
}

EDGE_INPUT_SCHEMA = {
    "type": "object",
    "required": ["from", "to"],
    "properties": {
        "id": {"type": "string", "description": "Optional unique edge ID (auto-generated if omitted)."},
        "from": {"type": "string", "description": "Source node ID."},
        "to": {"type": "string", "description": "Target node ID."},
        "fromPort": {"type": "string", "enum": list(fc.VALID_PORTS), "description": "Source port (default 'auto')."},
        "toPort": {"type": "string", "enum": list(fc.VALID_PORTS), "description": "Target port (default 'auto')."},
        "label": {"type": "string", "description": "Branch label (e.g. '是', '否', '通過', '退回')."},
        "type": {"type": "string", "enum": list(fc.VALID_EDGE_TYPES), "description": "Routing style."},
        "arrowStart": {"type": "string", "enum": ["none", "arrow"]},
        "arrowEnd": {"type": "string", "enum": ["none", "arrow"]},
        "style": EDGE_STYLE_SCHEMA,
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_diagrams",
        "description": "List all saved JimmyFlow diagrams in ./diagrams/ with metadata (id, title, theme, nodeCount, edgeCount, updatedAt).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "get_diagram",
        "description": "Read a diagram by diagram_id in full JSON, compact summary, or Mermaid syntax.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id"],
            "properties": {
                "diagram_id": {"type": "string", "description": "Diagram ID (filename stem without .json)."},
                "format": {
                    "type": "string",
                    "enum": ["full", "summary", "mermaid"],
                    "default": "full",
                    "description": "'full' returns complete diagram JSON; 'summary' returns compact nodes/edges overview; 'mermaid' returns Mermaid flowchart syntax.",
                },
            },
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "list_shapes_and_themes",
        "description": "List all 14 supported flowchart node shapes (with default sizes and colors), 4 themes, edge types, ports, and built-in templates.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "search_nodes",
        "description": "Search nodes by text, note, or shape type within a specific diagram or across all diagrams.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Case-insensitive substring to match in node text or note."},
                "diagram_id": {"type": "string", "description": "Optional diagram ID to restrict search to."},
                "node_type": {
                    "type": "string",
                    "enum": [s["key"] for s in fc.SHAPES],
                    "description": "Optional shape type filter.",
                },
            },
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "create_diagram",
        "description": (
            "Create a new flowchart diagram in ./diagrams/. Can start from a built-in template OR directly populate "
            "custom nodes & edges in one shot with automatic hierarchical layout."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Diagram title."},
                "diagram_id": {"type": "string", "description": "Optional custom ID (auto-generated if omitted)."},
                "template": {
                    "type": "string",
                    "enum": ["empty", "basic", "approval", "sdlc", "order", "swimlane"],
                    "default": "empty",
                    "description": "Starter template (ignored if 'nodes' is provided).",
                },
                "theme": {"type": "string", "enum": list(fc.THEMES.keys()), "default": "light"},
                "bgPattern": {"type": "string", "enum": list(fc.VALID_BG_PATTERNS), "default": "grid"},
                "defaultEdgeType": {"type": "string", "enum": list(fc.VALID_EDGE_TYPES), "default": "orthogonal"},
                "nodes": {
                    "type": "array",
                    "items": NODE_INPUT_SCHEMA,
                    "description": "Optional initial nodes. If x/y are omitted, auto_layout places them automatically.",
                },
                "edges": {
                    "type": "array",
                    "items": EDGE_INPUT_SCHEMA,
                    "description": "Optional initial edges connecting node IDs.",
                },
                "auto_layout": {
                    "type": "string",
                    "enum": ["auto", "TB", "LR", "none"],
                    "default": "auto",
                    "description": "'TB' (top-to-bottom), 'LR' (left-to-right), 'none', or 'auto' (runs TB if custom nodes lack explicit coordinates).",
                },
                "overwrite": {
                    "type": "boolean",
                    "default": False,
                    "description": "Allow overwriting if diagram_id already exists.",
                },
            },
        },
    },
    {
        "name": "import_mermaid",
        "description": "Create or overwrite a JimmyFlow diagram by parsing Mermaid flowchart syntax (flowchart TD / LR) with automatic hierarchical layout.",
        "inputSchema": {
            "type": "object",
            "required": ["mermaid"],
            "properties": {
                "mermaid": {"type": "string", "description": "Mermaid flowchart source code."},
                "title": {"type": "string", "description": "Diagram title (default '匯入的 Mermaid 流程圖')."},
                "diagram_id": {"type": "string", "description": "Optional custom diagram ID."},
                "theme": {"type": "string", "enum": list(fc.THEMES.keys())},
                "overwrite": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "update_diagram_meta",
        "description": "Update metadata settings of an existing diagram (title, theme, bgPattern, snapToGrid, defaultEdgeType).",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id"],
            "properties": {
                "diagram_id": {"type": "string"},
                "title": {"type": "string"},
                "theme": {"type": "string", "enum": list(fc.THEMES.keys())},
                "bgPattern": {"type": "string", "enum": list(fc.VALID_BG_PATTERNS)},
                "snapToGrid": {"type": "boolean"},
                "defaultEdgeType": {"type": "string", "enum": list(fc.VALID_EDGE_TYPES)},
            },
        },
    },
    {
        "name": "duplicate_diagram",
        "description": "Duplicate an existing diagram to a new diagram ID and title.",
        "inputSchema": {
            "type": "object",
            "required": ["source_diagram_id"],
            "properties": {
                "source_diagram_id": {"type": "string"},
                "new_diagram_id": {"type": "string", "description": "Optional new ID (auto-generated if omitted)."},
                "new_title": {"type": "string", "description": "Optional new title (defaults to '<title> (複本)')."},
            },
        },
    },
    {
        "name": "delete_diagram",
        "description": "Delete a diagram JSON file from ./diagrams/.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id"],
            "properties": {"diagram_id": {"type": "string"}},
        },
        "annotations": {"destructiveHint": True},
    },
    {
        "name": "replace_diagram_content",
        "description": "Atomically replace all nodes and edges of an existing diagram, optionally running auto_layout.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "nodes", "edges"],
            "properties": {
                "diagram_id": {"type": "string"},
                "nodes": {"type": "array", "items": NODE_INPUT_SCHEMA},
                "edges": {"type": "array", "items": EDGE_INPUT_SCHEMA},
                "auto_layout": {
                    "type": "string",
                    "enum": ["auto", "TB", "LR", "none"],
                    "default": "auto",
                },
            },
        },
    },
    {
        "name": "add_nodes",
        "description": "Add one or more nodes to an existing diagram.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "nodes"],
            "properties": {
                "diagram_id": {"type": "string"},
                "nodes": {"type": "array", "items": NODE_INPUT_SCHEMA, "minItems": 1},
                "auto_layout": {
                    "type": "string",
                    "enum": ["none", "TB", "LR"],
                    "default": "none",
                    "description": "Optionally re-layout the diagram after adding nodes.",
                },
            },
        },
    },
    {
        "name": "update_nodes",
        "description": "Batch update properties (text, type, x, y, w, h, note, style, zIndex) of existing nodes by ID.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "updates"],
            "properties": {
                "diagram_id": {"type": "string"},
                "updates": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "required": ["id"],
                        "properties": {
                            "id": {"type": "string", "description": "Existing node ID to update."},
                            "type": {"type": "string", "enum": [s["key"] for s in fc.SHAPES]},
                            "text": {"type": "string"},
                            "x": {"type": "number"},
                            "y": {"type": "number"},
                            "w": {"type": "number"},
                            "h": {"type": "number"},
                            "note": {"type": "string"},
                            "zIndex": {"type": "integer"},
                            "style": NODE_STYLE_SCHEMA,
                            "reset_style": {
                                "type": "boolean",
                                "description": "If true, clears existing node style before applying any new style fields.",
                            },
                        },
                    },
                },
            },
        },
    },
    {
        "name": "delete_nodes",
        "description": "Delete one or more nodes from a diagram by ID (connected edges are automatically removed).",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "node_ids"],
            "properties": {
                "diagram_id": {"type": "string"},
                "node_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1},
            },
        },
        "annotations": {"destructiveHint": True},
    },
    {
        "name": "add_edges",
        "description": "Add one or more edges connecting existing nodes in a diagram.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "edges"],
            "properties": {
                "diagram_id": {"type": "string"},
                "edges": {"type": "array", "items": EDGE_INPUT_SCHEMA, "minItems": 1},
                "auto_layout": {"type": "string", "enum": ["none", "TB", "LR"], "default": "none"},
            },
        },
    },
    {
        "name": "update_edges",
        "description": "Batch update existing edges by ID (from, to, fromPort, toPort, label, type, arrowStart, arrowEnd, style, or reverse direction).",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "updates"],
            "properties": {
                "diagram_id": {"type": "string"},
                "updates": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "required": ["id"],
                        "properties": {
                            "id": {"type": "string"},
                            "from": {"type": "string"},
                            "to": {"type": "string"},
                            "fromPort": {"type": "string", "enum": list(fc.VALID_PORTS)},
                            "toPort": {"type": "string", "enum": list(fc.VALID_PORTS)},
                            "label": {"type": "string"},
                            "type": {"type": "string", "enum": list(fc.VALID_EDGE_TYPES)},
                            "arrowStart": {"type": "string", "enum": ["none", "arrow"]},
                            "arrowEnd": {"type": "string", "enum": ["none", "arrow"]},
                            "style": EDGE_STYLE_SCHEMA,
                            "reverse": {"type": "boolean", "description": "If true, swaps from/to and fromPort/toPort."},
                        },
                    },
                },
            },
        },
    },
    {
        "name": "delete_edges",
        "description": "Delete one or more edges from a diagram by edge ID.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "edge_ids"],
            "properties": {
                "diagram_id": {"type": "string"},
                "edge_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1},
            },
        },
        "annotations": {"destructiveHint": True},
    },
    {
        "name": "auto_layout",
        "description": "Automatically arrange all flowchart nodes using hierarchical layered layout ('TB' top-to-bottom or 'LR' left-to-right) and assign clean ports.",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id"],
            "properties": {
                "diagram_id": {"type": "string"},
                "direction": {"type": "string", "enum": ["TB", "LR"], "default": "TB"},
            },
        },
    },
    {
        "name": "align_and_distribute",
        "description": "Align nodes (left, centerH, right, top, centerV, bottom), distribute them evenly (distribute_h, distribute_v), or adjust zIndex (bring_to_front, send_to_back).",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "node_ids", "operation"],
            "properties": {
                "diagram_id": {"type": "string"},
                "node_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                "operation": {
                    "type": "string",
                    "enum": [
                        "left",
                        "centerH",
                        "right",
                        "top",
                        "centerV",
                        "bottom",
                        "distribute_h",
                        "distribute_v",
                        "bring_to_front",
                        "send_to_back",
                    ],
                },
            },
        },
    },
    {
        "name": "export_diagram",
        "description": "Export a diagram into ./exports/ as standalone SVG ('svg'), Mermaid ('mmd'), or JSON ('json').",
        "inputSchema": {
            "type": "object",
            "required": ["diagram_id", "format"],
            "properties": {
                "diagram_id": {"type": "string"},
                "format": {"type": "string", "enum": ["svg", "mmd", "json"]},
                "filename": {"type": "string", "description": "Optional output filename stem (defaults to diagram title)."},
                "include_content": {
                    "type": "boolean",
                    "default": False,
                    "description": "If true, also returns the exported text content (useful for mmd/json/svg).",
                },
            },
        },
    },
]


# ---------------------------------------------------------------------------
# Tool Handlers
# ---------------------------------------------------------------------------

def _needs_auto_layout(raw_nodes: list[dict[str, Any]]) -> bool:
    if not raw_nodes:
        return False
    return not any("x" in n or "y" in n for n in raw_nodes if isinstance(n, dict))


def _next_z_index(nodes: list[dict[str, Any]], is_container: bool) -> int:
    if not nodes:
        return 0 if is_container else 1
    if is_container:
        min_z = min(n.get("zIndex", 0) for n in nodes)
        return min(0, min_z - 1)
    max_z = max(n.get("zIndex", 0) for n in nodes)
    return max_z + 1


def handle_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "list_diagrams":
        diagrams = fc.list_diagrams()
        return {
            "baseDir": str(fc.BASE_DIR),
            "diagramsDir": "./diagrams",
            "count": len(diagrams),
            "diagrams": diagrams,
        }

    if name == "get_diagram":
        diagram = fc.load_diagram(args["diagram_id"])
        fmt = args.get("format", "full")
        if fmt == "mermaid":
            return {"id": diagram["id"], "title": diagram["title"], "mermaid": fc.to_mermaid(diagram)}
        if fmt == "summary":
            return fc.summarize_diagram(diagram)
        return diagram

    if name == "list_shapes_and_themes":
        return {
            "shapes": fc.SHAPES,
            "themes": {k: {"name": v["name"], "isDark": v["isDark"], "bg": v["bg"]} for k, v in fc.THEMES.items()},
            "edgeTypes": list(fc.VALID_EDGE_TYPES),
            "ports": list(fc.VALID_PORTS),
            "bgPatterns": list(fc.VALID_BG_PATTERNS),
            "templates": ["empty", "basic", "approval", "sdlc", "order", "swimlane"],
        }

    if name == "search_nodes":
        query = (args.get("query") or "").strip().lower()
        node_type = args.get("node_type")
        target_id = args.get("diagram_id")
        diag_ids = [target_id] if target_id else [d["id"] for d in fc.list_diagrams()]
        hits = []
        for did in diag_ids:
            try:
                d = fc.load_diagram(did)
            except FileNotFoundError:
                if target_id:
                    raise
                continue
            for n in d.get("nodes", []):
                if node_type and n.get("type") != node_type:
                    continue
                if query:
                    hay = f"{n.get('text', '')} {n.get('note', '')} {n.get('id', '')}".lower()
                    if query not in hay:
                        continue
                hits.append(
                    {
                        "diagram_id": d["id"],
                        "diagram_title": d["title"],
                        "node": n,
                    }
                )
        return {"count": len(hits), "matches": hits}

    if name == "create_diagram":
        custom_id = args.get("diagram_id")
        overwrite = bool(args.get("overwrite", False))
        if custom_id:
            target = fc.diagram_path(custom_id)
            if target.exists() and not overwrite:
                raise ValueError(f"Diagram '{target.stem}' already exists. Pass overwrite=true or choose another diagram_id.")

        raw_nodes = args.get("nodes")
        raw_edges = args.get("edges")
        title = args.get("title") or ""
        template = args.get("template", "empty")

        if raw_nodes is not None:
            diagram = fc.create_template_diagram("empty", custom_title=title or "未命名流程圖", diagram_id=custom_id)
            diagram["nodes"] = raw_nodes
            diagram["edges"] = raw_edges or []
        else:
            diagram = fc.create_template_diagram(template, custom_title=title, diagram_id=custom_id)

        if args.get("theme") in fc.THEMES:
            diagram["theme"] = args["theme"]
        if args.get("bgPattern") in fc.VALID_BG_PATTERNS:
            diagram["bgPattern"] = args["bgPattern"]
        if args.get("defaultEdgeType") in fc.VALID_EDGE_TYPES:
            diagram["defaultEdgeType"] = args["defaultEdgeType"]

        diagram = fc.normalize_diagram(diagram, diagram_id=diagram["id"])

        layout_mode = args.get("auto_layout", "auto")
        if layout_mode in ("TB", "LR"):
            fc.auto_layout(diagram, layout_mode)
        elif layout_mode == "auto" and raw_nodes is not None and _needs_auto_layout(raw_nodes):
            fc.auto_layout(diagram, "TB")

        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {
            "ok": True,
            "path": f"./diagrams/{saved['id']}.json",
            "diagram": fc.summarize_diagram(saved),
        }

    if name == "import_mermaid":
        custom_id = args.get("diagram_id")
        overwrite = bool(args.get("overwrite", False))
        if custom_id:
            target = fc.diagram_path(custom_id)
            if target.exists() and not overwrite:
                raise ValueError(f"Diagram '{target.stem}' already exists. Pass overwrite=true or choose another diagram_id.")

        diagram = fc.from_mermaid(
            args["mermaid"],
            title=args.get("title") or "匯入的 Mermaid 流程圖",
            diagram_id=custom_id,
        )
        if not diagram["nodes"]:
            raise ValueError("No flowchart nodes could be parsed from the Mermaid input.")
        if args.get("theme") in fc.THEMES:
            diagram["theme"] = args["theme"]
        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {
            "ok": True,
            "path": f"./diagrams/{saved['id']}.json",
            "diagram": fc.summarize_diagram(saved),
        }

    if name == "update_diagram_meta":
        diagram = fc.load_diagram(args["diagram_id"])
        for key in ("title", "theme", "bgPattern", "snapToGrid", "defaultEdgeType"):
            if key in args and args[key] is not None:
                diagram[key] = args[key]
        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {
            "ok": True,
            "id": saved["id"],
            "title": saved["title"],
            "theme": saved["theme"],
            "bgPattern": saved["bgPattern"],
            "snapToGrid": saved["snapToGrid"],
            "defaultEdgeType": saved["defaultEdgeType"],
            "updatedAt": saved["updatedAt"],
        }

    if name == "duplicate_diagram":
        src = fc.load_diagram(args["source_diagram_id"])
        dup = copy.deepcopy(src)
        new_id = args.get("new_diagram_id")
        if new_id:
            target = fc.diagram_path(new_id)
            if target.exists():
                raise ValueError(f"Target diagram '{target.stem}' already exists.")
            dup["id"] = target.stem
        else:
            dup["id"] = fc.uid("flow")
        dup["title"] = args.get("new_title") or f"{src.get('title') or src['id']} (複本)"
        dup["createdAt"] = fc.now_iso()
        saved = fc.save_diagram(dup, diagram_id=dup["id"])
        return {
            "ok": True,
            "path": f"./diagrams/{saved['id']}.json",
            "diagram": fc.summarize_diagram(saved),
        }

    if name == "delete_diagram":
        diag_id = fc.sanitize_id(args["diagram_id"])
        deleted = fc.delete_diagram(diag_id)
        if not deleted:
            raise FileNotFoundError(f"Diagram not found: {diag_id}")
        return {"ok": True, "deleted": diag_id}

    if name == "replace_diagram_content":
        diagram = fc.load_diagram(args["diagram_id"])
        raw_nodes = args["nodes"]
        diagram["nodes"] = raw_nodes
        diagram["edges"] = args["edges"]
        diagram = fc.normalize_diagram(diagram, diagram_id=diagram["id"])

        layout_mode = args.get("auto_layout", "auto")
        if layout_mode in ("TB", "LR"):
            fc.auto_layout(diagram, layout_mode)
        elif layout_mode == "auto" and _needs_auto_layout(raw_nodes):
            fc.auto_layout(diagram, "TB")

        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {"ok": True, "diagram": fc.summarize_diagram(saved)}

    if name == "add_nodes":
        diagram = fc.load_diagram(args["diagram_id"])
        existing_ids = {n["id"] for n in diagram["nodes"]}
        added = []
        # Default placement cascade if x/y not specified
        base_x = 120
        base_y = max((n["y"] + n["h"] for n in diagram["nodes"]), default=40) + 60
        for idx, raw in enumerate(args["nodes"]):
            if not isinstance(raw, dict):
                continue
            nid = str(raw.get("id") or "").strip() or fc.uid("n")
            if nid in existing_ids:
                raise ValueError(f"Node ID '{nid}' already exists in diagram '{diagram['id']}'.")
            shape = fc.get_shape(raw.get("type"))
            w = raw.get("w") or shape["defaultW"]
            h = raw.get("h") or shape["defaultH"]
            x = raw["x"] if "x" in raw else base_x + (idx % 4) * (w + 40)
            y = raw["y"] if "y" in raw else base_y + (idx // 4) * (h + 40)
            node = {
                "id": nid,
                "type": shape["key"],
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "text": raw["text"] if "text" in raw else shape["defaultText"],
                "note": raw.get("note", ""),
                "style": raw.get("style") if isinstance(raw.get("style"), dict) else {},
                "zIndex": raw["zIndex"] if "zIndex" in raw else _next_z_index(diagram["nodes"], shape["isContainer"]),
            }
            diagram["nodes"].append(node)
            existing_ids.add(nid)
            added.append(nid)

        layout_mode = args.get("auto_layout", "none")
        if layout_mode in ("TB", "LR"):
            fc.auto_layout(diagram, layout_mode)

        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        added_nodes = [n for n in saved["nodes"] if n["id"] in set(added)]
        return {"ok": True, "addedCount": len(added_nodes), "addedNodes": added_nodes}

    if name == "update_nodes":
        diagram = fc.load_diagram(args["diagram_id"])
        node_map = {n["id"]: n for n in diagram["nodes"]}
        updated = []
        not_found = []
        for patch in args["updates"]:
            nid = patch["id"]
            node = node_map.get(nid)
            if not node:
                not_found.append(nid)
                continue
            if patch.get("reset_style"):
                node["style"] = {}
            if isinstance(patch.get("style"), dict):
                merged = dict(node.get("style") or {})
                merged.update(patch["style"])
                node["style"] = merged
            for field in ("type", "text", "x", "y", "w", "h", "note", "zIndex"):
                if field in patch and patch[field] is not None:
                    node[field] = patch[field]
            updated.append(nid)

        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {
            "ok": True,
            "updatedIds": updated,
            "notFoundIds": not_found,
            "updatedAt": saved["updatedAt"],
        }

    if name == "delete_nodes":
        diagram = fc.load_diagram(args["diagram_id"])
        del_set = set(args["node_ids"])
        before_n = len(diagram["nodes"])
        before_e = len(diagram["edges"])
        diagram["nodes"] = [n for n in diagram["nodes"] if n["id"] not in del_set]
        diagram["edges"] = [e for e in diagram["edges"] if e["from"] not in del_set and e["to"] not in del_set]
        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {
            "ok": True,
            "removedNodes": before_n - len(saved["nodes"]),
            "removedEdges": before_e - len(saved["edges"]),
            "remainingNodes": len(saved["nodes"]),
            "remainingEdges": len(saved["edges"]),
        }

    if name == "add_edges":
        diagram = fc.load_diagram(args["diagram_id"])
        node_ids = {n["id"] for n in diagram["nodes"]}
        edge_ids = {e["id"] for e in diagram["edges"]}
        added = []
        for raw in args["edges"]:
            frm = raw["from"]
            to = raw["to"]
            if frm not in node_ids:
                raise ValueError(f"Source node '{frm}' not found in diagram '{diagram['id']}'.")
            if to not in node_ids:
                raise ValueError(f"Target node '{to}' not found in diagram '{diagram['id']}'.")
            if frm == to:
                raise ValueError(f"Self-loop edge on node '{frm}' is not supported.")
            eid = str(raw.get("id") or "").strip() or fc.uid("e")
            if eid in edge_ids:
                raise ValueError(f"Edge ID '{eid}' already exists in diagram '{diagram['id']}'.")
            edge = {
                "id": eid,
                "from": frm,
                "fromPort": raw.get("fromPort") or "auto",
                "to": to,
                "toPort": raw.get("toPort") or "auto",
                "label": raw.get("label", ""),
                "type": raw.get("type") or diagram.get("defaultEdgeType", "orthogonal"),
                "arrowStart": raw.get("arrowStart") or "none",
                "arrowEnd": raw.get("arrowEnd") or "arrow",
                "style": raw.get("style") if isinstance(raw.get("style"), dict) else {},
            }
            diagram["edges"].append(edge)
            edge_ids.add(eid)
            added.append(eid)

        layout_mode = args.get("auto_layout", "none")
        if layout_mode in ("TB", "LR"):
            fc.auto_layout(diagram, layout_mode)

        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        added_edges = [e for e in saved["edges"] if e["id"] in set(added)]
        return {"ok": True, "addedCount": len(added_edges), "addedEdges": added_edges}

    if name == "update_edges":
        diagram = fc.load_diagram(args["diagram_id"])
        node_ids = {n["id"] for n in diagram["nodes"]}
        edge_map = {e["id"]: e for e in diagram["edges"]}
        updated = []
        not_found = []
        for patch in args["updates"]:
            eid = patch["id"]
            edge = edge_map.get(eid)
            if not edge:
                not_found.append(eid)
                continue
            if patch.get("reverse"):
                edge["from"], edge["to"] = edge["to"], edge["from"]
                edge["fromPort"], edge["toPort"] = edge["toPort"], edge["fromPort"]
            if "from" in patch and patch["from"] is not None:
                if patch["from"] not in node_ids:
                    raise ValueError(f"Source node '{patch['from']}' not found.")
                edge["from"] = patch["from"]
            if "to" in patch and patch["to"] is not None:
                if patch["to"] not in node_ids:
                    raise ValueError(f"Target node '{patch['to']}' not found.")
                edge["to"] = patch["to"]
            if isinstance(patch.get("style"), dict):
                merged = dict(edge.get("style") or {})
                merged.update(patch["style"])
                edge["style"] = merged
            for field in ("fromPort", "toPort", "label", "type", "arrowStart", "arrowEnd"):
                if field in patch and patch[field] is not None:
                    edge[field] = patch[field]
            updated.append(eid)

        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {"ok": True, "updatedIds": updated, "notFoundIds": not_found, "updatedAt": saved["updatedAt"]}

    if name == "delete_edges":
        diagram = fc.load_diagram(args["diagram_id"])
        del_set = set(args["edge_ids"])
        before = len(diagram["edges"])
        diagram["edges"] = [e for e in diagram["edges"] if e["id"] not in del_set]
        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {
            "ok": True,
            "removedEdges": before - len(saved["edges"]),
            "remainingEdges": len(saved["edges"]),
        }

    if name == "auto_layout":
        diagram = fc.load_diagram(args["diagram_id"])
        direction = args.get("direction", "TB")
        fc.auto_layout(diagram, direction)
        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {"ok": True, "direction": direction, "diagram": fc.summarize_diagram(saved)}

    if name == "align_and_distribute":
        diagram = fc.load_diagram(args["diagram_id"])
        node_ids = args["node_ids"]
        op = args["operation"]
        if op in ("left", "centerH", "right", "top", "centerV", "bottom"):
            affected = fc.align_nodes(diagram, node_ids, op)
        elif op == "distribute_h":
            affected = fc.distribute_nodes(diagram, node_ids, "h")
        elif op == "distribute_v":
            affected = fc.distribute_nodes(diagram, node_ids, "v")
        elif op in ("bring_to_front", "send_to_back"):
            affected = fc.set_layer_order(diagram, node_ids, op)
        else:
            raise ValueError(f"Unsupported operation: {op}")
        saved = fc.save_diagram(diagram, diagram_id=diagram["id"])
        return {"ok": True, "operation": op, "affectedNodes": affected, "updatedAt": saved["updatedAt"]}

    if name == "export_diagram":
        diagram = fc.load_diagram(args["diagram_id"])
        fmt = args["format"]
        res = fc.export_diagram_to_file(diagram, fmt, filename=args.get("filename"))
        if args.get("include_content"):
            res["content"] = fc.EXPORTS_DIR.joinpath(res["filename"]).read_text(encoding="utf-8")
        return res

    raise ValueError(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# MCP Resources
# ---------------------------------------------------------------------------

def list_resources() -> list[dict[str, Any]]:
    resources: list[dict[str, Any]] = [
        {
            "uri": "jimmyflow://schema",
            "name": "JimmyFlow Schema (Shapes & Themes)",
            "description": "Reference of all supported shapes, themes, ports, edge types, and templates.",
            "mimeType": "application/json",
        }
    ]
    for item in fc.list_diagrams():
        resources.append(
            {
                "uri": f"jimmyflow://diagrams/{item['id']}",
                "name": item["title"],
                "description": f"Flowchart ({item['nodeCount']} nodes, {item['edgeCount']} edges, updated {item['updatedAt']})",
                "mimeType": "application/json",
            }
        )
    return resources


def read_resource(uri: str) -> dict[str, Any]:
    if uri == "jimmyflow://schema":
        payload = handle_tool("list_shapes_and_themes", {})
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, ensure_ascii=False, indent=2),
                }
            ]
        }
    prefix = "jimmyflow://diagrams/"
    if uri.startswith(prefix):
        diag_id = uri[len(prefix):]
        diagram = fc.load_diagram(diag_id)
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(diagram, ensure_ascii=False, indent=2),
                }
            ]
        }
    raise FileNotFoundError(f"Unknown resource URI: {uri}")


# ---------------------------------------------------------------------------
# JSON-RPC 2.0 / MCP Stdio Transport Loop
# ---------------------------------------------------------------------------

def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def dispatch_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return _jsonrpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request")

    method = msg.get("method")
    params = msg.get("params") or {}
    has_id = "id" in msg
    req_id = msg.get("id")

    # Notifications (no id) never receive a response
    if not has_id:
        return None

    if not isinstance(method, str):
        return _jsonrpc_error(req_id, -32600, "Invalid Request: missing method")

    try:
        if method == "initialize":
            client_version = params.get("protocolVersion") if isinstance(params, dict) else None
            negotiated = (
                client_version
                if client_version in SUPPORTED_PROTOCOL_VERSIONS
                else SUPPORTED_PROTOCOL_VERSIONS[0]
            )
            return _jsonrpc_result(
                req_id,
                {
                    "protocolVersion": negotiated,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "instructions": SERVER_INSTRUCTIONS,
                },
            )

        if method == "ping":
            return _jsonrpc_result(req_id, {})

        if method == "tools/list":
            return _jsonrpc_result(req_id, {"tools": TOOLS})

        if method == "tools/call":
            if not isinstance(params, dict) or not isinstance(params.get("name"), str):
                return _jsonrpc_error(req_id, -32602, "Invalid params: expected tool 'name'")
            tool_name = params["name"]
            tool_args = params.get("arguments") or {}
            if not isinstance(tool_args, dict):
                return _jsonrpc_error(req_id, -32602, "Invalid params: 'arguments' must be an object")
            try:
                result = handle_tool(tool_name, tool_args)
                return _jsonrpc_result(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(result, ensure_ascii=False, indent=2),
                            }
                        ],
                        "isError": False,
                    },
                )
            except Exception as exc:
                return _jsonrpc_result(
                    req_id,
                    {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    },
                )

        if method == "resources/list":
            return _jsonrpc_result(req_id, {"resources": list_resources()})

        if method == "resources/templates/list":
            return _jsonrpc_result(
                req_id,
                {
                    "resourceTemplates": [
                        {
                            "uriTemplate": "jimmyflow://diagrams/{diagram_id}",
                            "name": "JimmyFlow Diagram JSON",
                            "description": "Full JSON representation of a saved JimmyFlow diagram.",
                            "mimeType": "application/json",
                        }
                    ]
                },
            )

        if method == "resources/read":
            if not isinstance(params, dict) or not isinstance(params.get("uri"), str):
                return _jsonrpc_error(req_id, -32602, "Invalid params: expected 'uri'")
            return _jsonrpc_result(req_id, read_resource(params["uri"]))

        if method == "prompts/list":
            return _jsonrpc_result(req_id, {"prompts": []})

        return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")

    except FileNotFoundError as exc:
        return _jsonrpc_error(req_id, -32002, str(exc))
    except ValueError as exc:
        return _jsonrpc_error(req_id, -32602, str(exc))
    except Exception as exc:
        sys.stderr.write(f"[jimmy-flow-mcp] Internal error: {exc}\n{traceback.format_exc()}\n")
        sys.stderr.flush()
        return _jsonrpc_error(req_id, -32603, f"Internal error: {exc}")


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        if isinstance(payload, list):
            responses = []
            for item in payload:
                r = dispatch_message(item)
                if r is not None:
                    responses.append(r)
            if responses:
                sys.stdout.write(json.dumps(responses, ensure_ascii=False) + "\n")
                sys.stdout.flush()
        else:
            r = dispatch_message(payload)
            if r is not None:
                sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
