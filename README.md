# Radio CSV Converter

Client-side web app for converting radio memory CSV files between formats. All processing happens in the browser — no server, no upload.

Supports:
- **CHIRP** — universal open-source radio programming tool format
- **Yaesu FTM-150** — CLNFTM15000 software format (1000 channels, latin-1 encoded)
- **VGC / Vero VR-N76** — 6 groups × 32 channels, one CSV per group

Features field-level mapping overrides, a channel range filter, live preview, and for VR-N76 output: group-split downloads plus a merged flat backup.

## Stack

Pure HTML/JS — no build step, no server, no dependencies. Single file.

## Run

Open `index.html` in any modern browser.

The Python files (`webui.py`, `convert.py`, `radios/`) are the original CLI and server-based implementation; the `index.html` is the fully client-side replacement.
