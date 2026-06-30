#!/usr/bin/env python3
"""
Web UI for the radio CSV converter.

Launches a local HTTP server, opens your browser, and lets you configure
field mapping, forced values, and channel range interactively before converting.

Usage:
  python3 webui.py ftm150 vrn76 -i CLNFTM15000.csv -o output.csv
  python3 webui.py vrn76  ftm150 -i group1.csv -o ftm_out.csv
  python3 webui.py vrn76  ftm150 -i g1.csv g2.csv -o ftm_out.csv
  python3 webui.py ftm150 vrn76 -i in.csv -o out.csv --no-browser --port 8080
"""

from __future__ import annotations
import sys
import json
import argparse
import threading
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent))
import radios
from radios.base import RadioFormat

# ── Global state (set during startup) ────────────────────────────────────────

SRC_FMT:      type[RadioFormat] = None
DST_FMT:      type[RadioFormat] = None
INPUT_FILES:  List[str] = []
OUTPUT_FILE:  str = ""
SRC_CHANNELS: List[Dict] = []
SRC_SAMPLE:   Dict = {}    # first active channel row (raw values)


# ── API logic ─────────────────────────────────────────────────────────────────

def get_info() -> Dict:
    active = sum(1 for c in SRC_CHANNELS if not c.get("_empty"))
    return {
        "src_id":     SRC_FMT.FORMAT_ID,
        "src_name":   SRC_FMT.FORMAT_NAME,
        "dst_id":     DST_FMT.FORMAT_ID,
        "dst_name":   DST_FMT.FORMAT_NAME,
        "src_total":  len(SRC_CHANNELS),
        "src_active": active,
        "input":      ", ".join(INPUT_FILES),
        "output":     OUTPUT_FILE,
        "src_fields": [
            {"name": f.name, "description": f.description,
             "default": str(f.default), "choices": f.choices or []}
            for f in SRC_FMT.user_fields()
        ],
        "dst_fields": [
            {"name": f.name, "description": f.description,
             "default": str(f.default), "choices": f.choices or []}
            for f in DST_FMT.user_fields()
        ],
        "src_sample": SRC_SAMPLE,
    }


def api_preview(data: Dict) -> Dict:
    from convert import convert_channels, parse_range
    forces      = {k: v for k, v in data.get("forces", {}).items() if v != ""}
    field_remap = data.get("field_remap", {})
    limit       = int(data.get("limit", 8))
    range_str   = data.get("range", "").strip()

    ch_range: Optional[set] = None
    if range_str:
        ch_range = parse_range(range_str, len(SRC_CHANNELS))

    dst = convert_channels(SRC_CHANNELS, SRC_FMT, DST_FMT,
                           forces, field_remap, ch_range)
    active = [c for c in dst if not c.get("_empty")][:limit]
    dst_field_names = [f.name for f in DST_FMT.user_fields()]
    rows = [{f: c.get(f, "") for f in dst_field_names} for c in active]
    return {"ok": True, "rows": rows, "fields": dst_field_names}


def api_convert(data: Dict) -> Dict:
    from convert import convert_channels, parse_range
    forces      = {k: v for k, v in data.get("forces", {}).items() if v != ""}
    field_remap = data.get("field_remap", {})
    range_str   = data.get("range", "").strip()
    split_dir   = data.get("split_groups_dir", "").strip()
    save_prof   = data.get("save_profile", "").strip()

    ch_range: Optional[set] = None
    if range_str:
        ch_range = parse_range(range_str, len(SRC_CHANNELS))

    dst_channels = convert_channels(SRC_CHANNELS, SRC_FMT, DST_FMT,
                                    forces, field_remap, ch_range)
    active = sum(1 for c in dst_channels if not c.get("_empty"))

    if save_prof:
        with open(save_prof, "w") as fh:
            json.dump({"forces": forces, "field_remap": field_remap}, fh, indent=2)

    if split_dir and DST_FMT.MULTI_FILE:
        out_dir = Path(split_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        pattern = str(out_dir / "group_{}.csv")
        written = DST_FMT.serialize_groups(dst_channels, pattern)
        return {"ok": True, "active": active, "files": written,
                "message": f"Written {len(written)} group file(s) to {split_dir}"}

    DST_FMT.serialize(dst_channels, OUTPUT_FILE)
    return {"ok": True, "active": active, "files": [OUTPUT_FILE],
            "message": f"Wrote {active} active channels → {OUTPUT_FILE}"}


# ── HTTP server ───────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass   # suppress access log noise

    # helpers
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

    # routing
    def do_GET(self):
        if self.path == "/":
            self._send_html(render_page())
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            body = self._read_json()
            if self.path == "/api/preview":
                self._send_json(api_preview(body))
            elif self.path == "/api/convert":
                self._send_json(api_convert(body))
            else:
                self.send_error(404)
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, 500)

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()


# ── Page renderer ─────────────────────────────────────────────────────────────

def render_page() -> str:
    info_json = json.dumps(get_info(), default=str)
    return HTML_PAGE.replace("__INFO_JSON__", info_json)


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    global SRC_FMT, DST_FMT, INPUT_FILES, OUTPUT_FILE, SRC_CHANNELS, SRC_SAMPLE

    p = argparse.ArgumentParser(description="Radio CSV converter — Web UI")
    p.add_argument("from_fmt", metavar="FROM")
    p.add_argument("to_fmt",   metavar="TO")
    p.add_argument("-i", "--input",  nargs="+", metavar="FILE", required=True)
    p.add_argument("-o", "--output", metavar="FILE", default="output.csv")
    p.add_argument("--port", type=int, default=7373)
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()

    if args.from_fmt not in radios.REGISTRY:
        print(f"Unknown format: {args.from_fmt!r}", file=sys.stderr); return 1
    if args.to_fmt not in radios.REGISTRY:
        print(f"Unknown format: {args.to_fmt!r}", file=sys.stderr); return 1

    SRC_FMT     = radios.REGISTRY[args.from_fmt]
    DST_FMT     = radios.REGISTRY[args.to_fmt]
    INPUT_FILES = args.input
    OUTPUT_FILE = args.output

    if SRC_FMT.MULTI_FILE and len(INPUT_FILES) > 1:
        SRC_CHANNELS = SRC_FMT.parse_groups(INPUT_FILES)
    else:
        SRC_CHANNELS = SRC_FMT.parse(INPUT_FILES[0])

    for ch in SRC_CHANNELS:
        if not ch.get("_empty"):
            SRC_SAMPLE = {k: v for k, v in ch.items() if not k.startswith("_")}
            break

    active = sum(1 for c in SRC_CHANNELS if not c.get("_empty"))
    print(f"Loaded  {len(SRC_CHANNELS)} slots ({active} active)")
    print(f"Convert {SRC_FMT.FORMAT_NAME} → {DST_FMT.FORMAT_NAME}")

    port   = args.port
    server = HTTPServer(("127.0.0.1", port), Handler)
    url    = f"http://127.0.0.1:{port}"
    print(f"Web UI  → {url}  (Ctrl+C to stop)\n")

    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


# ── HTML template (edit freely — it's just a string) ─────────────────────────
# __INFO_JSON__ is replaced at runtime with the JSON info object.
# Must be defined before main() is called, so keep it above __main__.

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
  --text:    #1a1d23;
  --muted:   #6b7280;
  --mono:    "JetBrains Mono","Fira Code","Consolas",monospace;
  --radius:  9px;
}

body { font-family: system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); font-size:14px; }

/* Header */
header {
  background:var(--surface); border-bottom:1px solid var(--border);
  padding:0 24px; display:flex; align-items:center; gap:10px;
  height:52px; position:sticky; top:0; z-index:200;
  box-shadow:0 1px 8px rgba(0,0,0,.07);
}
header h1 { font-size:16px; font-weight:700; letter-spacing:-.3px; flex-shrink:0; }
.spacer { flex:1; }

.badge {
  display:inline-flex; align-items:center;
  padding:3px 10px; border-radius:20px; font-size:12px; font-weight:500;
  white-space:nowrap; flex-shrink:0;
}
.b-blue  { background:#dbeafe; color:#1d4ed8; }
.b-green { background:#dcfce7; color:#166534; }
.b-gray  { background:#f3f4f6; color:#4b5563; font-family:var(--mono); }
.b-sm    { padding:2px 7px; font-size:11px; }

.btn {
  padding:7px 16px; border-radius:7px; border:none;
  font-size:13px; font-weight:500; cursor:pointer;
  display:inline-flex; align-items:center; gap:6px;
  transition:filter .15s, transform .1s; white-space:nowrap; flex-shrink:0;
}
.btn:hover   { filter:brightness(.9); }
.btn:active  { transform:scale(.97); }
.btn:disabled { opacity:.5; cursor:not-allowed; }
.btn-primary { background:var(--accent); color:#fff; }
.btn-success { background:var(--green);  color:#fff; }
.btn-outline {
  background:transparent; border:1.5px solid var(--border); color:var(--text);
}
.btn-outline:hover { background:var(--bg); }

/* Main grid */
main {
  max-width:1440px; margin:0 auto; padding:18px 22px;
  display:grid; grid-template-columns:260px 1fr; gap:14px;
}

/* Card */
.card { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); overflow:hidden; }
.card-head {
  padding:9px 15px; background:#f9fafb; border-bottom:1px solid var(--border);
  font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.5px;
  color:var(--muted); display:flex; align-items:center; justify-content:space-between; gap:8px;
}

/* Options bar */
.opt-bar {
  grid-column:1/-1;
  background:var(--surface); border:1px solid var(--border); border-radius:var(--radius);
  padding:12px 18px; display:flex; align-items:flex-end; gap:18px; flex-wrap:wrap;
}
.opt-grp { display:flex; flex-direction:column; gap:4px; }
.opt-lbl { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.4px; color:var(--muted); }
.opt-inp {
  padding:5px 10px; border:1.5px solid var(--border); border-radius:6px;
  font-size:13px; font-family:var(--mono); background:var(--surface); color:var(--text); height:32px;
}
.opt-inp:focus { outline:none; border-color:var(--accent); }

/* Source panel */
#src-panel { align-self:start; position:sticky; top:66px; max-height:calc(100vh - 80px); overflow-y:auto; }
.sf {
  padding:7px 13px; border-bottom:1px solid var(--border);
  display:grid; grid-template-columns:1fr auto; grid-template-rows:auto auto;
  gap:2px 8px; align-items:center;
}
.sf:last-child { border-bottom:none; }
.sf-n { font-family:var(--mono); font-size:12px; font-weight:700; color:var(--accent); }
.sf-d { font-size:11px; color:var(--muted); grid-column:1; }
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
.td-desc { font-size:12px; color:var(--muted); min-width:150px; max-width:210px; }
.td-vals { font-family:var(--mono); font-size:11px; color:var(--muted); white-space:nowrap; }

/* Mode tabs */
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
  min-width:110px; flex:1; max-width:220px;
}
.inp:focus, .sel:focus { outline:none; border-color:var(--accent); }
.hidden { display:none !important; }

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

/* Spinner */
.spin { display:inline-block; width:13px; height:13px; border:2px solid rgba(255,255,255,.4); border-top-color:#fff; border-radius:50%; animation:sp .55s linear infinite; }
@keyframes sp { to { transform:rotate(360deg); } }
</style>
</head>
<body>

<header>
  <h1>📻 Radio CSV Converter</h1>
  <span id="hdr-src"  class="badge b-blue"></span>
  <span style="color:var(--muted);font-size:22px;font-weight:200;line-height:1">→</span>
  <span id="hdr-dst"  class="badge b-green"></span>
  <span id="hdr-info" class="badge b-gray" style="font-size:11px"></span>
  <div class="spacer"></div>
  <button class="btn btn-outline" onclick="doPreview()" style="margin-right:6px">🔍 Preview</button>
  <button class="btn btn-success" id="btn-conv" onclick="doConvert()">▶ Convert &amp; Save</button>
</header>

<main>

<!-- Options bar -->
<div class="opt-bar">
  <div class="opt-grp">
    <span class="opt-lbl">Channel range</span>
    <input class="opt-inp" id="o-range" placeholder="e.g. 1-50 or 1,5,10-20" style="width:220px">
  </div>
  <div class="opt-grp">
    <span class="opt-lbl">Preview rows</span>
    <input class="opt-inp" id="o-limit" type="number" value="8" min="1" max="200" style="width:72px">
  </div>
  <div class="opt-grp" id="split-opt" style="display:none">
    <span class="opt-lbl">Split into groups dir</span>
    <input class="opt-inp" id="o-split" placeholder="./output/" style="width:170px">
  </div>
  <div class="opt-grp">
    <span class="opt-lbl">Save profile (.json)</span>
    <input class="opt-inp" id="o-profile" placeholder="preset.json" style="width:160px">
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
      <span class="dot auto" style="vertical-align:middle"></span> auto &nbsp;
      <span class="dot force" style="vertical-align:middle"></span> forced &nbsp;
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
const INFO = __INFO_JSON__;

let srcF = INFO.src_fields;
let dstF = INFO.dst_fields;
let state = {};  // { [name]: { mode:'auto'|'force'|'mapfrom', force:str, mapfrom:str } }

/* ── Init ── */
function init() {
  document.getElementById("hdr-src").textContent  = INFO.src_name;
  document.getElementById("hdr-dst").textContent  = INFO.dst_name;
  document.getElementById("hdr-info").textContent =
    `${INFO.input.split(/[\\/]/).pop()}  →  ${INFO.output.split(/[\\/]/).pop()}  ·  ${INFO.src_active} active / ${INFO.src_total} slots`;

  if (INFO.dst_id === "vrn76")
    document.getElementById("split-opt").style.display = "flex";

  buildSourcePanel();
  buildMappingTable();
  doPreview();
}

/* ── Source panel ── */
function buildSourcePanel() {
  document.getElementById("src-badge").textContent = srcF.length + " fields";
  const s = INFO.src_sample;
  document.getElementById("src-list").innerHTML = srcF.map(f => {
    const v = s[f.name];
    const empty = v === undefined || v === "" || v === null;
    return `<div class="sf">
      <span class="sf-n">${f.name}</span>
      <span class="sf-d">${f.description}</span>
      <span class="sf-v${empty ? " em" : ""}" title="${esc(String(v ?? ""))}">${empty ? "—" : esc(String(v))}</span>
    </div>`;
  }).join("");
}

/* ── Mapping table ── */
function buildMappingTable() {
  const srcOpts = srcF.map(sf =>
    `<option value="${sf.name}">${sf.name} — ${sf.description}</option>`
  ).join("");

  dstF.forEach(f => {
    state[f.name] = { mode: "auto", force: String(f.default), mapfrom: srcF[0]?.name || "" };
  });

  document.getElementById("mt-body").innerHTML = dstF.map(f => {
    const choices = f.choices.length ? f.choices.join(", ") : "—";
    return `<tr id="tr-${f.name}">
      <td class="dot-cell"><span class="dot auto" id="dot-${f.name}"></span></td>
      <td class="td-name">${f.name}</td>
      <td class="td-desc">${f.description}</td>
      <td><div class="ctrl">
        <div class="tabs">
          <button class="tab on" id="t-${f.name}-auto"    onclick="setMode('${f.name}','auto')">Auto</button>
          <button class="tab force"  id="t-${f.name}-force"   onclick="setMode('${f.name}','force')">= Force</button>
          <button class="tab mapfrom" id="t-${f.name}-mapfrom" onclick="setMode('${f.name}','mapfrom')">↔ Map from</button>
        </div>
        <input  class="inp hidden" id="fi-${f.name}" type="text"
                value="${esc(String(f.default))}" placeholder="${esc(choices)}"
                oninput="state['${f.name}'].force=this.value">
        <select class="sel hidden" id="ms-${f.name}"
                onchange="state['${f.name}'].mapfrom=this.value">
          ${srcOpts}
        </select>
      </div></td>
      <td class="td-vals">${esc(choices)}</td>
    </tr>`;
  }).join("");
}

function setMode(name, mode) {
  state[name].mode = mode;
  ["auto","force","mapfrom"].forEach(m => {
    const t = document.getElementById(`t-${name}-${m}`);
    t.classList.toggle("on", m === mode);
  });
  document.getElementById(`fi-${name}`).classList.toggle("hidden", mode !== "force");
  document.getElementById(`ms-${name}`).classList.toggle("hidden", mode !== "mapfrom");
  const d = document.getElementById(`dot-${name}`);
  d.className = "dot " + (mode === "force" ? "force" : mode === "mapfrom" ? "mapfrom" : "auto");
}

function resetAll() {
  dstF.forEach(f => {
    state[f.name] = { mode:"auto", force:String(f.default), mapfrom:srcF[0]?.name||"" };
    setMode(f.name, "auto");
    document.getElementById(`fi-${f.name}`).value = f.default;
  });
}

/* ── Collect ── */
function collect() {
  const forces = {}, remap = {};
  for (const [name, st] of Object.entries(state)) {
    if (st.mode === "force"   && st.force)   forces[name] = st.force;
    if (st.mode === "mapfrom" && st.mapfrom) remap[name]  = st.mapfrom;
  }
  return {
    forces, field_remap: remap,
    range:            (document.getElementById("o-range").value   || "").trim(),
    limit:            parseInt(document.getElementById("o-limit").value) || 8,
    split_groups_dir: (document.getElementById("o-split")?.value  || "").trim(),
    save_profile:     (document.getElementById("o-profile").value || "").trim(),
  };
}

/* ── Preview ── */
async function doPreview() {
  clearStatus();
  const res = await post("/api/preview", collect());
  if (!res.ok) { showStatus("Preview error: " + res.error, "error"); return; }
  renderPreview(res.fields, res.rows, collect().forces, collect().field_remap);
  document.getElementById("prev-badge").textContent = res.rows.length + " channels";
}

function renderPreview(fields, rows, forces, remap) {
  document.getElementById("pt-head").innerHTML =
    "<tr>" + fields.map(f => `<th>${f}</th>`).join("") + "</tr>";
  document.getElementById("pt-body").innerHTML = rows.map(row =>
    "<tr>" + fields.map(f => {
      const v = row[f];
      const empty = v === "" || v === undefined || v === null;
      const cls   = empty ? "em" : forces[f] !== undefined ? "frc" : remap[f] !== undefined ? "map" : "";
      return `<td class="${cls}">${empty ? "—" : esc(String(v))}</td>`;
    }).join("") + "</tr>"
  ).join("");
}

/* ── Convert ── */
async function doConvert() {
  const btn = document.getElementById("btn-conv");
  btn.innerHTML = `<span class="spin"></span> Writing…`;
  btn.disabled = true;
  clearStatus();
  try {
    const res = await post("/api/convert", collect());
    if (res.ok) { showStatus("✔ " + res.message, "ok"); doPreview(); }
    else        { showStatus("✖ " + res.error,   "error"); }
  } finally {
    btn.innerHTML = "▶ Convert &amp; Save";
    btn.disabled = false;
  }
}

/* ── Helpers ── */
async function post(url, body) {
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body),
    });
    return await r.json();
  } catch(e) { return { ok: false, error: String(e) }; }
}

function showStatus(msg, cls) {
  const el = document.getElementById("status");
  el.textContent = msg;
  el.className = cls;
}
function clearStatus() {
  const el = document.getElementById("status");
  el.textContent = "";
  el.className = "";
}
function esc(s) {
  return String(s)
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;");
}

init();
</script>
</body>
</html>"""


if __name__ == "__main__":
    sys.exit(main())
