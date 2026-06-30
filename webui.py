#!/usr/bin/env python3
"""
Web UI for the radio CSV converter.

Usage:
  python3 webui.py [--port 7373] [--no-browser]

Files are uploaded from the browser; output is downloaded directly.
"""
from __future__ import annotations
import sys
import os
import json
import base64
import tempfile
import argparse
import threading
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent))
import radios
from radios.base import RadioFormat

# ── Global state ──────────────────────────────────────────────────────────────

_state: Dict = {
    # source / conversion
    "src_fmt":       None,
    "dst_fmt":       None,
    "src_filenames": [],
    "src_channels":  [],
    "src_sample":    {},
    "loaded":        False,
    # defaults (optional reference file for N76-exclusive field fill-in)
    "def_channels":  [],
    "def_filename":  "",
    "def_fmt_id":    "",
    "def_loaded":    False,
}

# Fields NOT overridden from the defaults file (come from the primary source)
_DEFAULTS_SKIP = frozenset({
    "title", "rx_freq", "tx_freq",
    "tx_sub_audio", "rx_sub_audio", "tx_power",
})


# ── Helpers ───────────────────────────────────────────────────────────────────

def _b64e(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _fmt_info(cls) -> Dict:
    return {
        "id":         cls.FORMAT_ID,
        "name":       cls.FORMAT_NAME,
        "multi_file": bool(cls.MULTI_FILE),
        "fields": [
            {"name": f.name, "description": f.description,
             "default": str(f.default), "choices": f.choices or []}
            for f in cls.user_fields()
        ],
    }


def _parse_uploaded(fmt_cls, files: List[Dict]) -> List[Dict]:
    """Write base64-encoded uploaded files to a temp dir, parse, clean up."""
    with tempfile.TemporaryDirectory() as tmpdir:
        paths = []
        for f in files:
            fp = os.path.join(tmpdir, f["name"])
            with open(fp, "wb") as fh:
                fh.write(base64.b64decode(f["content_b64"]))
            paths.append(fp)
        if fmt_cls.MULTI_FILE and len(paths) > 1:
            return fmt_cls.parse_groups(paths)
        return fmt_cls.parse(paths[0])


def apply_defaults(dst_channels: List[Dict], def_channels: List[Dict]) -> List[Dict]:
    """
    For each destination channel, look up a matching defaults channel by
    (title, rx_freq). When found, copy all fields except core identity/freq
    fields — filling in format-exclusive options (pre_de_emph, mute, bclo, etc.).
    """
    lookup: Dict = {}
    for ch in def_channels:
        if not ch.get("_empty"):
            key = (ch.get("title", "").strip().lower(),
                   ch.get("rx_freq", "").strip())
            lookup[key] = ch

    result = []
    for ch in dst_channels:
        if not ch.get("_empty"):
            key = (ch.get("title", "").strip().lower(),
                   ch.get("rx_freq", "").strip())
            if key in lookup:
                ch = dict(ch)
                for field, val in lookup[key].items():
                    if field not in _DEFAULTS_SKIP and not field.startswith("_"):
                        ch[field] = val
        result.append(ch)
    return result


# ── API ───────────────────────────────────────────────────────────────────────

def get_formats() -> List[Dict]:
    return [
        {"id": fid, "name": cls.FORMAT_NAME, "multi_file": bool(cls.MULTI_FILE)}
        for fid, cls in sorted(radios.REGISTRY.items())
    ]


def get_info() -> Dict:
    if not _state["loaded"]:
        return {"loaded": False}
    active = sum(1 for c in _state["src_channels"] if not c.get("_empty"))
    return {
        "loaded":        True,
        "src":           _fmt_info(_state["src_fmt"]),
        "dst":           _fmt_info(_state["dst_fmt"]),
        "src_total":     len(_state["src_channels"]),
        "src_active":    active,
        "src_filenames": _state["src_filenames"],
        "src_sample":    _state["src_sample"],
        "def_loaded":    _state["def_loaded"],
        "def_filename":  _state["def_filename"],
    }


def api_load(data: Dict) -> Dict:
    src_id = data.get("src_id", "").strip()
    dst_id = data.get("dst_id", "").strip()
    files  = data.get("files", [])

    if src_id not in radios.REGISTRY:
        return {"ok": False, "error": f"Unknown source format: {src_id!r}"}
    if dst_id not in radios.REGISTRY:
        return {"ok": False, "error": f"Unknown destination format: {dst_id!r}"}
    if not files:
        return {"ok": False, "error": "No files provided."}

    src_fmt = radios.REGISTRY[src_id]
    dst_fmt = radios.REGISTRY[dst_id]

    try:
        channels = _parse_uploaded(src_fmt, files)
    except Exception as e:
        return {"ok": False, "error": f"Parse error: {e}"}

    sample: Dict = {}
    for ch in channels:
        if not ch.get("_empty"):
            sample = {k: v for k, v in ch.items() if not k.startswith("_")}
            break

    _state.update({
        "src_fmt":       src_fmt,
        "dst_fmt":       dst_fmt,
        "src_filenames": [f["name"] for f in files],
        "src_channels":  channels,
        "src_sample":    sample,
        "loaded":        True,
        # clear any previously loaded defaults when source changes
        "def_channels":  [],
        "def_filename":  "",
        "def_fmt_id":    "",
        "def_loaded":    False,
    })
    return {"ok": True, **get_info()}


def api_load_defaults(data: Dict) -> Dict:
    """
    Load a reference file (same format as destination) used to fill in
    format-exclusive fields for channels matched by name + frequency.
    """
    if not _state["loaded"]:
        return {"ok": False, "error": "Load source file first."}
    files = data.get("files", [])
    if not files:
        return {"ok": False, "error": "No file provided."}

    dst_fmt = _state["dst_fmt"]
    try:
        channels = _parse_uploaded(dst_fmt, [files[0]])
    except Exception as e:
        return {"ok": False, "error": f"Parse error: {e}"}

    active = sum(1 for c in channels if not c.get("_empty"))
    _state.update({
        "def_channels": channels,
        "def_filename": files[0]["name"],
        "def_fmt_id":   dst_fmt.FORMAT_ID,
        "def_loaded":   True,
    })
    return {"ok": True, "active": active, "filename": files[0]["name"]}


def api_preview(data: Dict) -> Dict:
    if not _state["loaded"]:
        return {"ok": False, "error": "No file loaded."}
    from convert import convert_channels, parse_range
    forces      = {k: v for k, v in data.get("forces", {}).items() if v != ""}
    field_remap = data.get("field_remap", {})
    limit       = int(data.get("limit", 8))
    range_str   = data.get("range", "").strip()

    ch_range: Optional[set] = None
    if range_str:
        ch_range = parse_range(range_str, len(_state["src_channels"]))

    src_fmt = _state["src_fmt"]
    dst_fmt = _state["dst_fmt"]
    dst = convert_channels(_state["src_channels"], src_fmt, dst_fmt,
                           forces, field_remap, ch_range)
    active = [c for c in dst if not c.get("_empty")][:limit]
    dst_fields = [f.name for f in dst_fmt.user_fields()]
    rows = [{f: c.get(f, "") for f in dst_fields} for c in active]
    return {"ok": True, "rows": rows, "fields": dst_fields}


def api_convert(data: Dict) -> Dict:
    """
    Convert and return file content as base64 for browser download.
    For MULTI_FILE destinations (vrn76), returns both grouped files
    and a single merged file.
    Response: { ok, active, files: [{name, content_b64}], merged?: {name, content_b64} }
    """
    if not _state["loaded"]:
        return {"ok": False, "error": "No file loaded."}
    from convert import convert_channels, parse_range
    forces      = {k: v for k, v in data.get("forces", {}).items() if v != ""}
    field_remap = data.get("field_remap", {})
    range_str   = data.get("range", "").strip()

    ch_range: Optional[set] = None
    if range_str:
        ch_range = parse_range(range_str, len(_state["src_channels"]))

    src_fmt = _state["src_fmt"]
    dst_fmt = _state["dst_fmt"]
    dst_channels = convert_channels(_state["src_channels"], src_fmt, dst_fmt,
                                    forces, field_remap, ch_range)

    # Apply defaults if loaded and format matches
    if (_state["def_loaded"] and
            _state["def_fmt_id"] == dst_fmt.FORMAT_ID and
            _state["def_channels"]):
        dst_channels = apply_defaults(dst_channels, _state["def_channels"])

    active   = sum(1 for c in dst_channels if not c.get("_empty"))
    src_stem = Path(_state["src_filenames"][0]).stem if _state["src_filenames"] else "output"
    dst_id   = dst_fmt.FORMAT_ID

    out_files: List[Dict] = []
    out_merged: Optional[Dict] = None

    with tempfile.TemporaryDirectory() as tmpdir:
        if dst_fmt.MULTI_FILE:
            pattern = os.path.join(tmpdir, "group_{}.csv")
            written = dst_fmt.serialize_groups(dst_channels, pattern)
            for fp in written:
                with open(fp, "rb") as f:
                    out_files.append({
                        "name": os.path.basename(fp),
                        "content_b64": _b64e(f.read()),
                    })
            # Also produce a single merged file
            merged_name = f"{src_stem}_{dst_id}_merged.csv"
            merged_fp   = os.path.join(tmpdir, merged_name)
            dst_fmt.serialize_merged(dst_channels, merged_fp)
            with open(merged_fp, "rb") as f:
                out_merged = {"name": merged_name, "content_b64": _b64e(f.read())}
        else:
            fp = os.path.join(tmpdir, f"{src_stem}_{dst_id}.csv")
            dst_fmt.serialize(dst_channels, fp)
            with open(fp, "rb") as f:
                out_files.append({
                    "name": os.path.basename(fp),
                    "content_b64": _b64e(f.read()),
                })

    result: Dict = {"ok": True, "active": active, "files": out_files}
    if out_merged:
        result["merged"] = out_merged
    return result


# ── HTTP server ───────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str):
        body = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict:
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n)) if n else {}

    def do_GET(self):
        if self.path == "/":
            self._send_html(HTML_PAGE)
        elif self.path == "/api/formats":
            self._send_json(get_formats())
        elif self.path == "/api/info":
            self._send_json(get_info())
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            body = self._read_json()
            if   self.path == "/api/load":          self._send_json(api_load(body))
            elif self.path == "/api/load-defaults": self._send_json(api_load_defaults(body))
            elif self.path == "/api/preview":       self._send_json(api_preview(body))
            elif self.path == "/api/convert":       self._send_json(api_convert(body))
            else: self.send_error(404)
        except Exception as e:
            import traceback
            self._send_json({"ok": False, "error": str(e),
                             "trace": traceback.format_exc()}, 500)

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Radio CSV converter — Web UI")
    p.add_argument("--port",       type=int, default=7373)
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()

    port   = args.port
    server = HTTPServer(("127.0.0.1", port), Handler)
    url    = f"http://127.0.0.1:{port}"
    print(f"Web UI  → {url}  (Ctrl+C to stop)")

    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


# ── HTML page ─────────────────────────────────────────────────────────────────

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radio CSV Converter</title>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg:      #f4f5f9;
  --surface: #ffffff;
  --border:  #dde1ea;
  --accent:  #3b72f6;
  --green:   #16a34a;
  --warn:    #d97706;
  --purple:  #7c3aed;
  --red:     #dc2626;
  --text:    #1a1d23;
  --muted:   #6b7280;
  --mono:    "JetBrains Mono","Fira Code","Consolas",monospace;
  --radius:  9px;
}

body { font-family: system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); font-size:14px; }

header {
  background:var(--surface); border-bottom:1px solid var(--border);
  padding:0 24px; display:flex; align-items:center; gap:10px;
  height:52px; position:sticky; top:0; z-index:200;
  box-shadow:0 1px 8px rgba(0,0,0,.07);
}
header h1 { font-size:16px; font-weight:700; letter-spacing:-.3px; flex-shrink:0; }
.spacer { flex:1; }

.badge {
  display:inline-flex; align-items:center; padding:3px 10px; border-radius:20px;
  font-size:12px; font-weight:500; white-space:nowrap; flex-shrink:0;
}
.b-blue  { background:#dbeafe; color:#1d4ed8; }
.b-green { background:#dcfce7; color:#166534; }
.b-gray  { background:#f3f4f6; color:#4b5563; font-family:var(--mono); }
.b-sm    { padding:2px 7px; font-size:11px; }

.btn {
  padding:7px 16px; border-radius:7px; border:none; font-size:13px; font-weight:500;
  cursor:pointer; display:inline-flex; align-items:center; gap:6px;
  transition:filter .15s, transform .1s; white-space:nowrap; flex-shrink:0;
}
.btn:hover  { filter:brightness(.9); }
.btn:active { transform:scale(.97); }
.btn:disabled { opacity:.5; cursor:not-allowed; }
.btn-primary { background:var(--accent); color:#fff; }
.btn-success { background:var(--green);  color:#fff; }
.btn-outline { background:transparent; border:1.5px solid var(--border); color:var(--text); }
.btn-outline:hover { background:var(--bg); }
.btn-sm { padding:4px 10px; font-size:12px; }

/* ── Setup ── */
#setup-section {
  min-height:calc(100vh - 52px); display:flex;
  align-items:center; justify-content:center; padding:32px 16px;
}
.setup-card {
  background:var(--surface); border:1px solid var(--border);
  border-radius:12px; padding:32px 36px; width:100%; max-width:560px;
  box-shadow:0 4px 24px rgba(0,0,0,.07);
}
.setup-card h2 { font-size:17px; font-weight:700; margin-bottom:24px; }
.setup-formats {
  display:grid; grid-template-columns:1fr 32px 1fr; align-items:end;
  gap:10px; margin-bottom:22px;
}
.setup-arrow { text-align:center; font-size:22px; color:var(--muted); padding-bottom:6px; }
.s-grp { display:flex; flex-direction:column; gap:5px; }
.s-lbl { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.45px; color:var(--muted); }
.s-sel, .s-inp {
  padding:7px 10px; border:1.5px solid var(--border); border-radius:7px;
  font-size:13px; font-family:inherit; background:var(--surface); color:var(--text); width:100%;
}
.s-sel:focus, .s-inp:focus { outline:none; border-color:var(--accent); }
.s-field { margin-bottom:18px; }
.s-hint  { font-size:11px; color:var(--muted); margin-top:4px; min-height:14px; }

.dropzone {
  border:2px dashed var(--border); border-radius:8px; padding:20px 16px;
  text-align:center; cursor:pointer; transition:border-color .15s, background .15s;
  position:relative;
}
.dropzone:hover, .dropzone.drag { border-color:var(--accent); background:#f0f5ff; }
.dropzone input[type=file] {
  position:absolute; inset:0; opacity:0; cursor:pointer; width:100%; height:100%;
}
.dz-icon  { font-size:28px; margin-bottom:6px; }
.dz-label { font-size:13px; color:var(--muted); }
.dz-label strong { color:var(--accent); }
.dz-files { margin-top:10px; font-size:12px; font-family:var(--mono); color:var(--text); }
.dz-file  { display:inline-block; background:#eff6ff; color:#1d4ed8; border-radius:4px; padding:2px 7px; margin:2px; }

.s-err { background:#fee2e2; color:#991b1b; border-radius:7px; padding:9px 14px; font-size:13px; margin-bottom:16px; }
.hidden { display:none !important; }

/* ── Main grid ── */
main {
  max-width:1440px; margin:0 auto; padding:18px 22px;
  display:grid; grid-template-columns:260px 1fr; gap:14px;
}
.card { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); overflow:hidden; }
.card-head {
  padding:9px 15px; background:#f9fafb; border-bottom:1px solid var(--border);
  font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.5px;
  color:var(--muted); display:flex; align-items:center; justify-content:space-between; gap:8px;
}

/* Options bar */
.opt-bar {
  grid-column:1/-1; background:var(--surface); border:1px solid var(--border);
  border-radius:var(--radius); padding:12px 18px;
  display:flex; align-items:flex-end; gap:18px; flex-wrap:wrap;
}
.opt-grp { display:flex; flex-direction:column; gap:4px; }
.opt-lbl { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.4px; color:var(--muted); }
.opt-inp {
  padding:5px 10px; border:1.5px solid var(--border); border-radius:6px;
  font-size:13px; font-family:var(--mono); background:var(--surface); color:var(--text); height:32px;
}
.opt-inp:focus { outline:none; border-color:var(--accent); }

/* Defaults file picker */
.def-pick {
  display:inline-flex; align-items:center; gap:8px;
}
.def-pick label {
  display:inline-flex; align-items:center; gap:5px;
  padding:4px 10px; border-radius:6px; border:1.5px solid var(--border);
  font-size:12px; font-weight:500; cursor:pointer; color:var(--text);
  background:var(--surface);
}
.def-pick label:hover { background:var(--bg); }
.def-pick input[type=file] { display:none; }
#def-status { font-size:12px; color:var(--muted); }

/* Download bar */
#dl-bar {
  grid-column:1/-1; background:var(--surface); border:1px solid var(--border);
  border-radius:var(--radius); padding:12px 18px;
  display:flex; align-items:center; gap:12px; flex-wrap:wrap;
}
#dl-bar .dl-label { font-size:12px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.4px; flex-shrink:0; }

/* Source panel */
#src-panel { align-self:start; position:sticky; top:66px; max-height:calc(100vh - 80px); overflow-y:auto; }
.sf {
  padding:7px 13px; border-bottom:1px solid var(--border);
  display:grid; grid-template-columns:1fr auto; grid-template-rows:auto auto;
  gap:2px 8px; align-items:center;
}
.sf:last-child { border-bottom:none; }
.sf-n { font-family:var(--mono); font-size:12px; font-weight:700; color:var(--accent); }
.sf-d { font-size:11px; color:var(--muted); }
.sf-v {
  font-family:var(--mono); font-size:11px;
  background:#eff6ff; color:#1d4ed8; padding:1px 5px; border-radius:3px;
  grid-column:2; grid-row:1/3; max-width:110px;
  overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
}
.sf-v.em { background:none; color:var(--muted); font-style:italic; }

/* Mapping table */
.mt-wrap { overflow-x:auto; }
table.mt { width:100%; border-collapse:collapse; }
.mt th {
  padding:8px 13px; text-align:left; font-size:11px; font-weight:700;
  color:var(--muted); text-transform:uppercase; letter-spacing:.4px;
  border-bottom:1px solid var(--border); background:#fafafa;
  white-space:nowrap; position:sticky; top:0; z-index:1;
}
.mt td { padding:7px 11px; border-bottom:1px solid var(--border); vertical-align:middle; }
.mt tr:last-child td { border-bottom:none; }
.mt tr:hover td { background:#f8faff; }

.dot-cell { width:18px; }
.dot { width:8px; height:8px; border-radius:50%; display:inline-block; background:#d1d5db; }
.dot.auto    { background:#9ca3af; }
.dot.force   { background:var(--warn); }
.dot.mapfrom { background:var(--purple); }

.td-name { font-family:var(--mono); font-size:12px; font-weight:700; white-space:nowrap; }
.td-desc { font-size:12px; color:var(--muted); min-width:160px; max-width:240px; }
.td-vals { font-family:var(--mono); font-size:11px; color:var(--muted); white-space:nowrap; }

.tabs { display:inline-flex; border:1.5px solid var(--border); border-radius:6px; overflow:hidden; flex-shrink:0; }
.tab {
  padding:4px 10px; border:none; background:transparent;
  color:var(--muted); font-size:12px; font-weight:600; cursor:pointer;
  transition:background .1s,color .1s; white-space:nowrap;
}
.tab:not(:last-child) { border-right:1.5px solid var(--border); }
.tab.on         { background:#e5e7eb; color:var(--text); }
.tab.on.force   { background:var(--warn);   color:#fff; }
.tab.on.mapfrom { background:var(--purple); color:#fff; }

.ctrl { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.inp, .sel {
  padding:4px 8px; border:1.5px solid var(--border); border-radius:5px;
  font-size:12px; font-family:var(--mono); background:var(--surface); color:var(--text);
  min-width:90px; flex:1; max-width:200px;
}
.inp:focus, .sel:focus { outline:none; border-color:var(--accent); }

/* Status */
#status { grid-column:1/-1; padding:10px 15px; border-radius:7px; font-size:13px; font-weight:500; display:none; }
#status.ok    { background:#dcfce7; color:#166534; display:block; }
#status.error { background:#fee2e2; color:#991b1b; display:block; }

/* Preview */
#prev-section { grid-column:1/-1; }
.prev-wrap { overflow-x:auto; max-height:330px; overflow-y:auto; }
table.pt { width:100%; border-collapse:collapse; font-size:12px; font-family:var(--mono); }
.pt th {
  padding:7px 12px; text-align:left; font-size:11px; color:var(--muted);
  text-transform:uppercase; letter-spacing:.3px; border-bottom:2px solid var(--border);
  white-space:nowrap; position:sticky; top:0; background:var(--surface); z-index:1;
}
.pt td { padding:5px 12px; border-bottom:1px solid var(--border); white-space:nowrap; max-width:190px; overflow:hidden; text-overflow:ellipsis; }
.pt tr:last-child td { border-bottom:none; }
.pt tr:hover td { background:#f8faff; }
.pt td.em  { color:var(--muted); font-style:italic; font-family:system-ui,sans-serif; }
.pt td.frc { color:var(--warn); }
.pt td.map { color:var(--purple); }

.spin { display:inline-block; width:13px; height:13px; border:2px solid rgba(255,255,255,.4); border-top-color:#fff; border-radius:50%; animation:sp .55s linear infinite; }
@keyframes sp { to { transform:rotate(360deg); } }
</style>
</head>
<body>

<header>
  <h1>📻 Radio CSV Converter</h1>
  <span id="hdr-src"  class="badge b-blue  hidden"></span>
  <span id="hdr-arr"  class="hidden" style="color:var(--muted);font-size:22px;font-weight:200;line-height:1">→</span>
  <span id="hdr-dst"  class="badge b-green hidden"></span>
  <span id="hdr-info" class="badge b-gray  hidden" style="font-size:11px"></span>
  <div class="spacer"></div>
  <button id="hdr-change"  class="btn btn-outline hidden" style="font-size:12px" onclick="enterSetupMode()">← Change</button>
  <button id="hdr-preview" class="btn btn-outline hidden" style="margin-right:6px" onclick="doPreview()">🔍 Preview</button>
  <button id="hdr-convert" class="btn btn-success hidden" onclick="doConvert()">⬇ Convert</button>
</header>

<!-- ── Setup ── -->
<div id="setup-section">
  <div class="setup-card">
    <h2>Set up a conversion</h2>

    <div class="setup-formats">
      <div class="s-grp">
        <span class="s-lbl">Source format</span>
        <select id="setup-src" class="s-sel" onchange="onSrcChange()"></select>
      </div>
      <div class="setup-arrow">→</div>
      <div class="s-grp">
        <span class="s-lbl">Destination format</span>
        <select id="setup-dst" class="s-sel"></select>
      </div>
    </div>

    <div class="s-field">
      <div class="s-lbl" style="margin-bottom:8px">Input file(s)</div>
      <div class="dropzone" id="dropzone"
           ondragover="event.preventDefault();this.classList.add('drag')"
           ondragleave="this.classList.remove('drag')"
           ondrop="handleDrop(event)">
        <input type="file" id="file-input" multiple accept=".csv"
               onchange="handleFileSelect(this.files)">
        <div class="dz-icon">📂</div>
        <div class="dz-label"><strong>Click to browse</strong> or drag &amp; drop CSV file(s)</div>
        <div id="dz-files" class="dz-files"></div>
      </div>
      <div id="input-hint" class="s-hint"></div>
    </div>

    <div id="setup-err" class="s-err hidden"></div>

    <button id="load-btn" class="btn btn-primary" onclick="doLoad()" disabled>
      Load &amp; Configure →
    </button>
  </div>
</div>

<!-- ── Conversion view ── -->
<main id="main-section" style="display:none">

  <!-- Options bar -->
  <div class="opt-bar">
    <div class="opt-grp">
      <span class="opt-lbl">Channel range</span>
      <input class="opt-inp" id="o-range" placeholder="e.g. 1-50 or 1,5,10-20" style="width:210px">
    </div>
    <div class="opt-grp">
      <span class="opt-lbl">Preview rows</span>
      <input class="opt-inp" id="o-limit" type="number" value="8" min="1" max="200" style="width:70px">
    </div>
    <!-- Defaults file picker: shown when dst is multi_file (vrn76) -->
    <div class="opt-grp" id="def-opt" style="display:none">
      <span class="opt-lbl">Defaults file <span style="font-weight:400;text-transform:none;letter-spacing:0">(optional — fills N76-exclusive fields by name+freq match)</span></span>
      <div class="def-pick">
        <label>
          📎 Pick defaults file
          <input type="file" accept=".csv" onchange="loadDefaults(this.files[0])">
        </label>
        <span id="def-status">none loaded</span>
      </div>
    </div>
    <button class="btn btn-outline" style="height:32px;align-self:flex-end;font-size:12px" onclick="resetAll()">↺ Reset mapping</button>
  </div>

  <!-- Source sidebar -->
  <div id="src-panel" class="card">
    <div class="card-head">
      Source fields
      <span id="src-badge" class="badge b-gray b-sm"></span>
    </div>
    <div id="src-list"></div>
  </div>

  <!-- Mapping table -->
  <div class="card">
    <div class="card-head">
      Destination field mapping
      <span style="color:var(--muted);font-size:11px;font-weight:400">
        <span class="dot auto"    style="vertical-align:middle"></span> auto &nbsp;
        <span class="dot force"   style="vertical-align:middle"></span> forced &nbsp;
        <span class="dot mapfrom" style="vertical-align:middle"></span> mapped from source
      </span>
    </div>
    <div class="mt-wrap">
      <table class="mt">
        <thead><tr>
          <th class="dot-cell"></th>
          <th>Field</th>
          <th>Description</th>
          <th>Mapping / Value</th>
          <th>Valid values</th>
        </tr></thead>
        <tbody id="mt-body"></tbody>
      </table>
    </div>
  </div>

  <!-- Status -->
  <div id="status"></div>

  <!-- Download bar (appears after successful conversion) -->
  <div id="dl-bar" class="hidden">
    <!-- populated by JS -->
  </div>

  <!-- Preview -->
  <div id="prev-section" class="card">
    <div class="card-head">
      Preview
      <span id="prev-badge" class="badge b-gray b-sm">— click Preview</span>
    </div>
    <div class="prev-wrap">
      <table class="pt">
        <thead id="pt-head"><tr><th>—</th></tr></thead>
        <tbody id="pt-body"></tbody>
      </table>
    </div>
  </div>

</main>

<script>
// ── State ─────────────────────────────────────────────────────────────────
let FORMATS          = [];
let INFO             = null;
let srcF             = [], dstF = [];
let fstate           = {};
let loadedFiles      = [];
let lastConvertResult = null;

// ── Boot ──────────────────────────────────────────────────────────────────
async function boot() {
  FORMATS = await get('/api/formats');
  populateFormatSelects();
}

// ── Format selects ────────────────────────────────────────────────────────
function populateFormatSelects() {
  const opts = FORMATS.map(f => `<option value="${f.id}">${f.name}</option>`).join('');
  document.getElementById('setup-src').innerHTML = opts;
  document.getElementById('setup-dst').innerHTML = opts;
  if (FORMATS.length >= 2) document.getElementById('setup-dst').selectedIndex = 1;
  onSrcChange();
}

function onSrcChange() {
  const id  = document.getElementById('setup-src').value;
  const fmt = FORMATS.find(f => f.id === id);
  document.getElementById('input-hint').textContent = fmt?.multi_file
    ? 'Multi-file format — select all group files at once (or one merged file).'
    : '';
  clearFiles();
}

// ── File picker / drag-drop ───────────────────────────────────────────────
function handleDrop(ev) {
  ev.preventDefault();
  document.getElementById('dropzone').classList.remove('drag');
  handleFileSelect(ev.dataTransfer.files);
}

function handleFileSelect(files) {
  loadedFiles = Array.from(files).filter(f => f.name.endsWith('.csv'));
  renderFileList();
}

function clearFiles() {
  loadedFiles = [];
  const fi = document.getElementById('file-input');
  if (fi) fi.value = '';
  renderFileList();
}

function renderFileList() {
  const el  = document.getElementById('dz-files');
  const btn = document.getElementById('load-btn');
  if (!loadedFiles.length) { el.innerHTML = ''; btn.disabled = true; return; }
  el.innerHTML = loadedFiles.map(f => `<span class="dz-file">${esc(f.name)}</span>`).join('');
  btn.disabled = false;
}

// ── Load ──────────────────────────────────────────────────────────────────
async function doLoad() {
  if (!loadedFiles.length) { setSetupErr('Please select at least one CSV file.'); return; }
  setSetupErr('');
  const btn = document.getElementById('load-btn');
  btn.disabled = true; btn.textContent = 'Loading…';
  try {
    const filesData = await Promise.all(loadedFiles.map(async f => ({
      name: f.name, content_b64: arrayBufToB64(await f.arrayBuffer()),
    })));
    const src_id = document.getElementById('setup-src').value;
    const dst_id = document.getElementById('setup-dst').value;
    const res    = await post('/api/load', { src_id, dst_id, files: filesData });
    if (!res.ok) { setSetupErr(res.error); return; }
    enterConversionMode(res);
  } finally {
    btn.disabled = false; btn.textContent = 'Load & Configure →';
  }
}

function setSetupErr(msg) {
  const el = document.getElementById('setup-err');
  el.textContent = msg;
  el.classList.toggle('hidden', !msg);
}

function enterSetupMode() {
  document.getElementById('setup-section').style.display = 'flex';
  document.getElementById('main-section').style.display  = 'none';
  ['hdr-src','hdr-arr','hdr-dst','hdr-info','hdr-change','hdr-preview','hdr-convert']
    .forEach(id => document.getElementById(id).classList.add('hidden'));
  setSetupErr('');
  hideDlBar();
}

// ── Conversion view ───────────────────────────────────────────────────────
function enterConversionMode(info) {
  INFO = info;
  srcF = info.src.fields;
  dstF = info.dst.fields;

  document.getElementById('hdr-src').textContent  = info.src.name;
  document.getElementById('hdr-dst').textContent  = info.dst.name;
  const fname = info.src_filenames[0] || '';
  document.getElementById('hdr-info').textContent =
    `${fname}  ·  ${info.src_active} active / ${info.src_total} slots`;
  ['hdr-src','hdr-arr','hdr-dst','hdr-info','hdr-change','hdr-preview','hdr-convert']
    .forEach(id => document.getElementById(id).classList.remove('hidden'));

  // Show defaults picker only for multi-file destinations
  document.getElementById('def-opt').style.display = info.dst.multi_file ? 'flex' : 'none';
  document.getElementById('def-status').textContent = 'none loaded';
  document.getElementById('def-status').style.color = 'var(--muted)';

  buildSourcePanel();
  buildMappingTable();
  hideDlBar();

  document.getElementById('setup-section').style.display = 'none';
  document.getElementById('main-section').style.display  = 'grid';

  doPreview();
}

// ── Defaults file ─────────────────────────────────────────────────────────
async function loadDefaults(file) {
  if (!file) return;
  const el = document.getElementById('def-status');
  el.textContent = 'Loading…'; el.style.color = 'var(--muted)';
  const content_b64 = arrayBufToB64(await file.arrayBuffer());
  const res = await post('/api/load-defaults', {
    files: [{ name: file.name, content_b64 }],
  });
  if (res.ok) {
    el.textContent = `✔ ${res.active} channels from ${esc(res.filename)}`;
    el.style.color = 'var(--green)';
  } else {
    el.textContent = `✖ ${res.error}`;
    el.style.color = 'var(--red)';
  }
}

// ── Source sidebar ────────────────────────────────────────────────────────
function buildSourcePanel() {
  document.getElementById('src-badge').textContent = srcF.length + ' fields';
  const s = INFO.src_sample;
  document.getElementById('src-list').innerHTML = srcF.map(f => {
    const v = s[f.name]; const empty = v === undefined || v === '' || v === null;
    return `<div class="sf">
      <span class="sf-n">${esc(f.name)}</span>
      <span class="sf-d">${esc(f.description)}</span>
      <span class="sf-v${empty?' em':''}" title="${esc(String(v??''))}">${empty?'—':esc(String(v))}</span>
    </div>`;
  }).join('');
}

// ── Mapping table ─────────────────────────────────────────────────────────
function buildMappingTable() {
  fstate = {};
  const srcOpts = srcF.map(sf =>
    `<option value="${sf.name}">${sf.name} — ${esc(sf.description)}</option>`
  ).join('');

  dstF.forEach(f => {
    fstate[f.name] = { mode:'auto', force:String(f.default), mapfrom:srcF[0]?.name||'' };
  });

  document.getElementById('mt-body').innerHTML = dstF.map(f => {
    const hasChoices = f.choices && f.choices.length > 0;
    const choicesStr = hasChoices ? f.choices.join(', ') : '—';
    const defVal     = String(f.default);

    const forceCtrl = hasChoices
      ? `<select class="sel hidden" id="fc-${f.name}"
                 onchange="fstate['${f.name}'].force=this.value">
           ${f.choices.map(c =>
               `<option value="${c}"${c===defVal?' selected':''}>${c}</option>`
             ).join('')}
         </select>`
      : `<input class="inp hidden" id="fi-${f.name}" type="text"
               value="${esc(defVal)}" placeholder="${esc(choicesStr)}"
               oninput="fstate['${f.name}'].force=this.value">`;

    return `<tr id="tr-${f.name}">
      <td class="dot-cell"><span class="dot auto" id="dot-${f.name}"></span></td>
      <td class="td-name">${esc(f.name)}</td>
      <td class="td-desc" title="${esc(f.description)}">${esc(f.description)}</td>
      <td><div class="ctrl">
        <div class="tabs">
          <button class="tab on"      id="t-${f.name}-auto"    onclick="setMode('${f.name}','auto')">Auto</button>
          <button class="tab force"   id="t-${f.name}-force"   onclick="setMode('${f.name}','force')">=&nbsp;Force</button>
          <button class="tab mapfrom" id="t-${f.name}-mapfrom" onclick="setMode('${f.name}','mapfrom')">↔&nbsp;Map</button>
        </div>
        ${forceCtrl}
        <select class="sel hidden" id="ms-${f.name}"
                onchange="fstate['${f.name}'].mapfrom=this.value">
          ${srcOpts}
        </select>
      </div></td>
      <td class="td-vals">${esc(choicesStr)}</td>
    </tr>`;
  }).join('');
}

function setMode(name, mode) {
  const f = dstF.find(x => x.name === name);
  const hasChoices = f && f.choices && f.choices.length > 0;
  fstate[name].mode = mode;
  ['auto','force','mapfrom'].forEach(m =>
    document.getElementById(`t-${name}-${m}`)?.classList.toggle('on', m === mode)
  );
  const fi = document.getElementById(`fi-${name}`);
  const fc = document.getElementById(`fc-${name}`);
  const ms = document.getElementById(`ms-${name}`);
  if (fi) fi.classList.toggle('hidden', mode !== 'force' || hasChoices);
  if (fc) fc.classList.toggle('hidden', mode !== 'force' || !hasChoices);
  if (ms) ms.classList.toggle('hidden', mode !== 'mapfrom');
  const dot = document.getElementById(`dot-${name}`);
  dot.className = 'dot ' + (mode==='force' ? 'force' : mode==='mapfrom' ? 'mapfrom' : 'auto');
}

function resetAll() {
  dstF.forEach(f => {
    fstate[f.name] = { mode:'auto', force:String(f.default), mapfrom:srcF[0]?.name||'' };
    setMode(f.name, 'auto');
    const fi = document.getElementById(`fi-${f.name}`);
    const fc = document.getElementById(`fc-${f.name}`);
    if (fi) fi.value = f.default;
    if (fc) fc.value = f.default;
  });
}

// ── Collect ───────────────────────────────────────────────────────────────
function collect() {
  const forces = {}, remap = {};
  for (const [name, st] of Object.entries(fstate)) {
    if (st.mode==='force'   && st.force)   forces[name] = st.force;
    if (st.mode==='mapfrom' && st.mapfrom) remap[name]  = st.mapfrom;
  }
  return {
    forces, field_remap: remap,
    range: document.getElementById('o-range').value.trim(),
    limit: parseInt(document.getElementById('o-limit').value) || 8,
  };
}

// ── Preview ───────────────────────────────────────────────────────────────
async function doPreview() {
  clearStatus();
  const res = await post('/api/preview', collect());
  if (!res.ok) { showStatus('Preview error: ' + res.error, 'error'); return; }
  const c = collect();
  renderPreview(res.fields, res.rows, c.forces, c.field_remap);
  document.getElementById('prev-badge').textContent = res.rows.length + ' channels';
}

function renderPreview(fields, rows, forces, remap) {
  document.getElementById('pt-head').innerHTML =
    '<tr>' + fields.map(f => `<th>${f}</th>`).join('') + '</tr>';
  document.getElementById('pt-body').innerHTML = rows.map(row =>
    '<tr>' + fields.map(f => {
      const v = row[f]; const emp = v==='' || v===undefined || v===null;
      const cls = emp ? 'em' : forces[f]!==undefined ? 'frc' : remap[f]!==undefined ? 'map' : '';
      return `<td class="${cls}">${emp ? '—' : esc(String(v))}</td>`;
    }).join('') + '</tr>'
  ).join('');
}

// ── Convert ───────────────────────────────────────────────────────────────
async function doConvert() {
  const btn = document.getElementById('hdr-convert');
  btn.innerHTML = `<span class="spin"></span> Converting…`;
  btn.disabled  = true;
  clearStatus(); hideDlBar();
  try {
    const res = await post('/api/convert', collect());
    if (!res.ok) { showStatus('✖ ' + res.error, 'error'); return; }
    lastConvertResult = res;
    showConvertResult(res);
    doPreview();
  } finally {
    btn.innerHTML = '⬇ Convert';
    btn.disabled  = false;
  }
}

function showConvertResult(res) {
  const isMulti = INFO.dst.multi_file && res.merged;

  if (!isMulti) {
    // Single file — auto-download immediately
    res.files.forEach((f, i) =>
      setTimeout(() => triggerDownload(f.name, f.content_b64), i * 250)
    );
    showStatus(`✔ ${res.active} active channels — downloading ${res.files[0].name}`, 'ok');
    return;
  }

  // Multi-file (vrn76): show download buttons
  showStatus(`✔ ${res.active} active channels converted.`, 'ok');

  const groupBtns = res.files.map(f =>
    `<button class="btn btn-outline btn-sm" onclick="dlGroup('${f.name}')">⬇ ${esc(f.name)}</button>`
  ).join('');

  const bar = document.getElementById('dl-bar');
  bar.innerHTML = `
    <span class="dl-label">Groups</span>
    <button class="btn btn-success btn-sm" onclick="dlAllGroups()">⬇ All groups (${res.files.length} files)</button>
    ${groupBtns}
    <span class="dl-label" style="margin-left:8px">Merged</span>
    <button class="btn btn-outline btn-sm" onclick="dlMerged()">⬇ ${esc(res.merged.name)}</button>
  `;
  bar.classList.remove('hidden');
}

function dlAllGroups() {
  if (!lastConvertResult?.files) return;
  lastConvertResult.files.forEach((f, i) =>
    setTimeout(() => triggerDownload(f.name, f.content_b64), i * 250)
  );
}

function dlGroup(name) {
  const f = lastConvertResult?.files?.find(x => x.name === name);
  if (f) triggerDownload(f.name, f.content_b64);
}

function dlMerged() {
  const m = lastConvertResult?.merged;
  if (m) triggerDownload(m.name, m.content_b64);
}

function hideDlBar() {
  const bar = document.getElementById('dl-bar');
  bar.classList.add('hidden');
  bar.innerHTML = '';
  lastConvertResult = null;
}

// ── Helpers ───────────────────────────────────────────────────────────────
function triggerDownload(name, content_b64) {
  const bytes = Uint8Array.from(atob(content_b64), c => c.charCodeAt(0));
  const blob  = new Blob([bytes], { type: 'text/csv;charset=utf-8' });
  const url   = URL.createObjectURL(blob);
  const a     = document.createElement('a');
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function arrayBufToB64(buf) {
  const bytes = new Uint8Array(buf);
  let s = '';
  for (let i = 0; i < bytes.length; i += 8192)
    s += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(s);
}

async function get(url) {
  try { return await (await fetch(url)).json(); } catch(e) { return {}; }
}
async function post(url, body) {
  try {
    return await (await fetch(url, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    })).json();
  } catch(e) { return { ok:false, error:String(e) }; }
}

function showStatus(msg, cls) {
  const el = document.getElementById('status');
  el.textContent = msg; el.className = cls; el.style.display = '';
}
function clearStatus() {
  const el = document.getElementById('status');
  el.textContent = ''; el.className = ''; el.style.display = 'none';
}
function esc(s) {
  return String(s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;');
}

boot();
</script>
</body>
</html>"""


if __name__ == "__main__":
    sys.exit(main())
