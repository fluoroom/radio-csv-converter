"""
CHIRP generic CSV format handler.

CHIRP is a universal open-source radio programming tool that exports
a standardised CSV format readable by many tools and radios.

Column layout (21 fields, with header row):
  Location     Channel number (0-based integer)
  Name         Channel name (length is radio-dependent; commonly ≤8 chars)
  Frequency    RX frequency (MHz, 6 dp)
  Duplex       "" = simplex, "+" = pos offset, "-" = neg offset,
               "split" = Offset holds the TX frequency, "off" = TX disabled
  Offset       Offset magnitude (MHz) or TX frequency when Duplex="split"
  Tone         Tone mode: "" = none, "Tone" = TX CTCSS, "TSQL" = TX+RX CTCSS,
               "DTCS" = DCS, "Cross" = cross-mode (see CrossMode)
  rToneFreq    TX CTCSS tone (Hz) — always present, e.g. "88.5"
  cToneFreq    RX CTCSS tone (Hz) — always present
  DtcsCode     TX DCS code (3-digit zero-padded, e.g. "023")
  DtcsPolarity DCS polarity: "NN", "NR", "RN", "RR"
  RxDtcsCode   RX DCS code
  CrossMode    Cross-mode descriptor: "Tone->Tone", "DTCS->", "->Tone", etc.
  Mode         "FM", "NFM", "AM", "WFM", "DV"
  TStep        Tuning step (kHz float, e.g. "5.00", "12.5", "25.00")
  Skip         "" = scanned normally, "S" = skip in scan, "P" = priority
  Power        Free-text power level, e.g. "5W", "10W", "50W"
  Comment      Free text
  URCALL       D-STAR (preserved but otherwise ignored)
  RPT1CALL     D-STAR (preserved but otherwise ignored)
  RPT2CALL     D-STAR (preserved but otherwise ignored)
  DVCODE       D-STAR (preserved but otherwise ignored)
"""
from __future__ import annotations
import csv
from typing import Dict, List, Optional

from radios import register
from radios.base import FieldDef, CanonicalChannel, RadioFormat


def _watts_to_power(s: str) -> str:
    """'10W' / '50W' → 'H'/'M'/'L'. Heuristic: ≥25 W = H, ≥5 W = M, else L."""
    try:
        w = float(str(s).strip().upper().replace("W", "") or "0")
    except ValueError:
        return "H"
    return "H" if w >= 25 else ("M" if w >= 5 else "L")


_POWER_TO_WATTS = {"H": "50W", "M": "10W", "L": "5W"}

_CSV_HEADER = [
    "Location", "Name", "Frequency", "Duplex", "Offset", "Tone",
    "rToneFreq", "cToneFreq", "DtcsCode", "DtcsPolarity", "RxDtcsCode",
    "CrossMode", "Mode", "TStep", "Skip", "Power", "Comment",
    "URCALL", "RPT1CALL", "RPT2CALL", "DVCODE",
]


@register
class CHIRPFormat(RadioFormat):
    FORMAT_ID    = "chirp"
    FORMAT_NAME  = "CHIRP"
    MAX_CHANNELS = None   # no fixed limit; varies by radio
    NAME_MAX_LEN = 8      # common default; radio-dependent

    FIELDS: List[FieldDef] = [
        FieldDef("location",      "Channel number (0-based)",        internal=True),
        FieldDef("name",          "Channel name",                    "name",           ""),
        FieldDef("frequency",     "RX frequency (MHz)",              "rx_freq_hz",     "0.000000"),
        FieldDef("duplex",        "Duplex direction",                "extras.duplex",  "",
                 choices=["", "+", "-", "split", "off"]),
        FieldDef("offset",        "Offset / TX frequency (MHz)",     "tx_freq_hz",     "0.000000"),
        FieldDef("tone",          "Tone/squelch mode",               "tone_mode",      "",
                 choices=["", "Tone", "TSQL", "DTCS", "Cross"]),
        FieldDef("rtonefreq",     "TX CTCSS tone (Hz)",              "ctcss_tx_hz",    "88.5"),
        FieldDef("ctonefreq",     "RX CTCSS tone (Hz)",              "ctcss_rx_hz",    "88.5"),
        FieldDef("dtcscode",      "TX DCS code (3-digit)",           "dcs_tx",         "023"),
        FieldDef("dtcspolarity",  "DCS polarity",                    "extras.dtcspol", "NN",
                 choices=["NN", "NR", "RN", "RR"]),
        FieldDef("rxdtcscode",    "RX DCS code (3-digit)",           "dcs_rx",         "023"),
        FieldDef("crossmode",     "Cross-mode descriptor",           "extras.crossmode", "Tone->Tone"),
        FieldDef("mode",          "Modulation mode",                 "mode",           "FM",
                 choices=["FM", "NFM", "AM", "WFM", "DV"]),
        FieldDef("tstep",         "Tuning step (kHz)",               "extras.tstep",   "5.00"),
        FieldDef("skip",          "Scan behaviour",                  "scan",           "",
                 choices=["", "S", "P"]),
        FieldDef("power",         "TX power (free text, e.g. 10W)", "power",           "10W"),
        FieldDef("comment",       "Free-text comment",               "extras.comment", ""),
    ]

    # ── Parsing ───────────────────────────────────────────────────────────────

    @classmethod
    def parse(cls, filepath: str) -> List[Dict]:
        channels: List[Dict] = []

        with open(filepath, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                def g(k: str, d: str = "") -> str:
                    return (row.get(k) or "").strip() or d

                try:
                    loc = int(g("Location", "0"))
                except ValueError:
                    continue

                # Fill any gaps in Location numbers with empty placeholder channels
                while len(channels) < loc:
                    channels.append({"_empty": True, "_index": len(channels) + 1})

                is_empty = not g("Name") and not g("Frequency")
                channels.append({
                    "_empty":       is_empty,
                    "_index":       loc + 1,   # 1-based index to match other formats
                    "location":     str(loc),
                    "name":         g("Name"),
                    "frequency":    g("Frequency", "0.000000"),
                    "duplex":       g("Duplex"),
                    "offset":       g("Offset", "0.000000"),
                    "tone":         g("Tone"),
                    "rtonefreq":    g("rToneFreq", "88.5"),
                    "ctonefreq":    g("cToneFreq", "88.5"),
                    "dtcscode":     g("DtcsCode", "023"),
                    "dtcspolarity": g("DtcsPolarity", "NN"),
                    "rxdtcscode":   g("RxDtcsCode", "023"),
                    "crossmode":    g("CrossMode", "Tone->Tone"),
                    "mode":         g("Mode", "FM"),
                    "tstep":        g("TStep", "5.00"),
                    "skip":         g("Skip"),
                    "power":        g("Power", "10W"),
                    "comment":      g("Comment"),
                    "urcall":       g("URCALL"),
                    "rpt1call":     g("RPT1CALL"),
                    "rpt2call":     g("RPT2CALL"),
                    "dvcode":       g("DVCODE"),
                })

        return channels

    # ── Canonical conversion ──────────────────────────────────────────────────

    @classmethod
    def to_canonical(cls, row: Dict) -> CanonicalChannel:
        if row.get("_empty"):
            return CanonicalChannel(index=row["_index"], is_empty=True)

        try:
            rx_hz = round(float(row.get("frequency", "0") or "0") * 1_000_000)
        except ValueError:
            rx_hz = 0

        try:
            offset_mhz = float(row.get("offset", "0") or "0")
        except ValueError:
            offset_mhz = 0.0

        duplex = row.get("duplex", "").strip()
        if duplex == "+":
            tx_hz = rx_hz + round(offset_mhz * 1_000_000)
        elif duplex == "-":
            tx_hz = rx_hz - round(offset_mhz * 1_000_000)
        elif duplex == "split":
            tx_hz = round(offset_mhz * 1_000_000)
        else:
            tx_hz = rx_hz

        try:
            rt = float(row.get("rtonefreq", "88.5") or "88.5")
        except ValueError:
            rt = 88.5
        try:
            ct = float(row.get("ctonefreq", "88.5") or "88.5")
        except ValueError:
            ct = 88.5

        def _dcs(key: str) -> int:
            try:
                return int((row.get(key) or "023").lstrip("0") or "0")
            except ValueError:
                return 23

        dcs_tx = _dcs("dtcscode")
        dcs_rx = _dcs("rxdtcscode")

        tone = row.get("tone", "").strip().upper()
        if tone in ("", "OFF"):
            tone_mode = "OFF"
            ctcss_tx = ctcss_rx = 0.0
            dcs_tx = dcs_rx = 0
        elif tone == "TONE":
            tone_mode = "TONE"
            ctcss_tx = rt; ctcss_rx = 0.0
            dcs_tx = dcs_rx = 0
        elif tone == "TSQL":
            tone_mode = "TSQL"
            ctcss_tx = rt; ctcss_rx = ct
            dcs_tx = dcs_rx = 0
        elif tone == "DTCS":
            tone_mode = "DCS"
            ctcss_tx = ctcss_rx = 0.0
        else:
            # "Cross" or unknown — best-effort: use rToneFreq as TX CTCSS
            tone_mode = "TONE" if rt > 0 else "OFF"
            ctcss_tx = rt; ctcss_rx = 0.0
            dcs_tx = dcs_rx = 0

        mode_str = row.get("mode", "FM").strip().upper()
        bw = 12500 if mode_str == "NFM" else 25000
        canon_mode = "AM" if mode_str == "AM" else "FM"

        scan = row.get("skip", "").strip().upper() != "S"

        return CanonicalChannel(
            index=row["_index"],
            is_empty=False,
            rx_freq_hz=rx_hz,
            tx_freq_hz=tx_hz,
            name=row.get("name", "")[:cls.NAME_MAX_LEN],
            mode=canon_mode,
            power=_watts_to_power(row.get("power", "10W")),
            bandwidth_hz=bw,
            tone_mode=tone_mode,
            ctcss_tx_hz=ctcss_tx,
            ctcss_rx_hz=ctcss_rx,
            dcs_tx=dcs_tx,
            dcs_rx=dcs_rx,
            scan=scan,
            extras={
                "chirp_power":    row.get("power", "10W"),
                "chirp_duplex":   duplex,
                "chirp_offset":   row.get("offset", "0.000000"),
                "chirp_tstep":    row.get("tstep", "5.00"),
                "chirp_dtcspol":  row.get("dtcspolarity", "NN"),
                "chirp_crossmode": row.get("crossmode", "Tone->Tone"),
                "chirp_comment":  row.get("comment", ""),
                "chirp_urcall":   row.get("urcall", ""),
                "chirp_rpt1call": row.get("rpt1call", ""),
                "chirp_rpt2call": row.get("rpt2call", ""),
                "chirp_dvcode":   row.get("dvcode", ""),
            },
        )

    @classmethod
    def from_canonical(cls, ch: CanonicalChannel, idx: int,
                       overrides: Dict[str, str]) -> Dict:
        if ch.is_empty:
            return cls.empty_channel(idx)

        def ov(field: str, computed: str) -> str:
            return overrides.get(field, computed)

        rx_mhz = f"{ch.rx_freq_hz / 1_000_000:.6f}"
        diff    = ch.tx_freq_hz - ch.rx_freq_hz
        if diff == 0:
            duplex, offset = "", "0.000000"
        elif diff > 0:
            duplex, offset = "+", f"{diff / 1_000_000:.6f}"
        else:
            duplex, offset = "-", f"{-diff / 1_000_000:.6f}"

        tm = ch.tone_mode
        if tm == "TONE":
            tone  = "Tone"
            rtone = f"{ch.ctcss_tx_hz:.1f}"
            ctone = f"{ch.ctcss_rx_hz or ch.ctcss_tx_hz:.1f}"
            dcs_t = "023"; dcs_r = "023"
            cross = "Tone->Tone"
        elif tm == "TSQL":
            tone  = "TSQL"
            rtone = f"{ch.ctcss_tx_hz:.1f}"
            ctone = f"{ch.ctcss_rx_hz or ch.ctcss_tx_hz:.1f}"
            dcs_t = "023"; dcs_r = "023"
            cross = "Tone->Tone"
        elif tm == "DCS":
            tone  = "DTCS"
            rtone = "88.5"; ctone = "88.5"
            dcs_t = f"{ch.dcs_tx:03d}" if ch.dcs_tx else "023"
            dcs_r = f"{ch.dcs_rx:03d}" if ch.dcs_rx else "023"
            cross = "DTCS->"
        else:  # OFF
            tone  = ""
            rtone = f"{ch.ctcss_tx_hz or 88.5:.1f}"
            ctone = f"{ch.ctcss_rx_hz or 88.5:.1f}"
            dcs_t = "023"; dcs_r = "023"
            cross = "Tone->Tone"

        mode_out = "NFM" if ch.bandwidth_hz <= 12500 else "FM"
        if ch.mode == "AM":
            mode_out = "AM"

        power_out = ch.extras.get("chirp_power", _POWER_TO_WATTS.get(ch.power, "10W"))
        skip_out  = "" if ch.scan else "S"
        loc       = str(idx - 1)   # CHIRP Location is 0-based

        return {
            "_empty":       False,
            "_index":       idx,
            "location":     ov("location",     loc),
            "name":         ov("name",         ch.name[:cls.NAME_MAX_LEN]),
            "frequency":    ov("frequency",    rx_mhz),
            "duplex":       ov("duplex",       duplex),
            "offset":       ov("offset",       offset),
            "tone":         ov("tone",         tone),
            "rtonefreq":    ov("rtonefreq",    rtone),
            "ctonefreq":    ov("ctonefreq",    ctone),
            "dtcscode":     ov("dtcscode",     dcs_t),
            "dtcspolarity": ov("dtcspolarity", ch.extras.get("chirp_dtcspol", "NN")),
            "rxdtcscode":   ov("rxdtcscode",   dcs_r),
            "crossmode":    ov("crossmode",    ch.extras.get("chirp_crossmode", cross)),
            "mode":         ov("mode",         mode_out),
            "tstep":        ov("tstep",        ch.extras.get("chirp_tstep", "5.00")),
            "skip":         ov("skip",         skip_out),
            "power":        ov("power",        power_out),
            "comment":      ov("comment",      ch.extras.get("chirp_comment", "")),
            "urcall":       ch.extras.get("chirp_urcall",   ""),
            "rpt1call":     ch.extras.get("chirp_rpt1call", ""),
            "rpt2call":     ch.extras.get("chirp_rpt2call", ""),
            "dvcode":       ch.extras.get("chirp_dvcode",   ""),
        }

    @classmethod
    def empty_channel(cls, idx: int) -> Dict:
        return {"_empty": True, "_index": idx, "location": str(idx - 1)}

    # ── Serialization ─────────────────────────────────────────────────────────

    @classmethod
    def serialize(cls, channels: List[Dict], filepath: str) -> None:
        """Write CHIRP CSV. Empty channel slots are omitted; Location is
        renumbered sequentially from 0."""
        with open(filepath, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(_CSV_HEADER)
            loc = 0
            for ch in channels:
                if ch.get("_empty"):
                    continue
                writer.writerow([
                    str(loc),
                    ch.get("name",         ""),
                    ch.get("frequency",    ""),
                    ch.get("duplex",       ""),
                    ch.get("offset",       "0.000000"),
                    ch.get("tone",         ""),
                    ch.get("rtonefreq",    "88.5"),
                    ch.get("ctonefreq",    "88.5"),
                    ch.get("dtcscode",     "023"),
                    ch.get("dtcspolarity", "NN"),
                    ch.get("rxdtcscode",   "023"),
                    ch.get("crossmode",    "Tone->Tone"),
                    ch.get("mode",         "FM"),
                    ch.get("tstep",        "5.00"),
                    ch.get("skip",         ""),
                    ch.get("power",        "10W"),
                    ch.get("comment",      ""),
                    ch.get("urcall",       ""),
                    ch.get("rpt1call",     ""),
                    ch.get("rpt2call",     ""),
                    ch.get("dvcode",       ""),
                ])
                loc += 1
