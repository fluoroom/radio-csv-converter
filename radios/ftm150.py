"""
Yaesu FTM-150 format handler (CLNFTM15000 software CSV).

Column layout (19 fields, no header row):
  0  ch_num          Channel number (1-1000)
  1  rx_freq         Receive frequency (MHz, 5dp)
  2  tx_freq         Transmit frequency (MHz, 5dp)
  3  offset          Offset magnitude (MHz)
  4  duplex          OFF | +RPT | -RPT | -/+
  5  mode            FM | AM | WFM | NFM
  6  name            Channel name (max 8 chars, Yaesu charset)
  7  tone_mode       OFF | TONE | TSQL | DCS | D.COD | PAGER | PR FREQ
  8  ctcss_tx        TX CTCSS tone "100.0 Hz"
  9  dcs_code        DCS code "023"
 10  ctcss_rx        RX CTCSS squelch tone "100.0 Hz" ("1500 Hz" = unused)
 11  power           HIGH | MID | LOW
 12  favgroup        OFF | ON  (favorite group membership)
 13  scan            YES | NO
 14  step            5.0KHz | 10.0KHz | 12.5KHz | 25.0KHz | 50.0KHz | 100.0KHz
 15  narrow_fm       OFF | ON  (NFM flag)
 16  clock_shift     OFF | ON  (2nd clock birdie workaround)
 17  comment         Free text
 18  bank            Always 0

Empty channel rows: ch_num, 17 × empty, 0
Exact 1000 rows required by firmware.
"""

from __future__ import annotations
import csv
from typing import Dict, List, Optional

from radios import register
from radios.base import (
    FieldDef, CanonicalChannel, RadioFormat,
    parse_freq_mhz, format_freq_mhz,
    parse_ctcss_ftm, format_ctcss_ftm,
    format_bandwidth_ftm,
    POWER_FTM_TO_STD, POWER_STD_TO_FTM,
    nearest_ctcss,
)

_CTCSS_RX_UNUSED = "1500 Hz"   # sentinel meaning "RX CTCSS not active"
_CTCSS_RX_UNUSED_HZ = 1500.0


@register
class FTM150Format(RadioFormat):
    FORMAT_ID = "ftm150"
    FORMAT_NAME = "Yaesu FTM-150 (CLNFTM15000)"
    MAX_CHANNELS = 999
    NAME_MAX_LEN = 8

    FIELDS: List[FieldDef] = [
        FieldDef("ch_num",      "Channel number (1-1000)",          internal=True),
        FieldDef("rx_freq",     "Receive frequency (MHz)",          "rx_freq_hz",   ""),
        FieldDef("tx_freq",     "Transmit frequency (MHz)",         "tx_freq_hz",   ""),
        FieldDef("offset",      "Offset magnitude (MHz)",           internal=True),
        FieldDef("duplex",      "Offset direction",                 internal=True,
                 choices=["OFF", "+RPT", "-RPT", "-/+"]),
        FieldDef("mode",        "Operating mode",                   "mode",         "FM",
                 choices=["FM", "AM", "WFM", "NFM"]),
        FieldDef("name",        "Channel name (max 8 chars)",       "name",         ""),
        FieldDef("tone_mode",   "Tone/squelch mode",                "tone_mode",    "OFF",
                 choices=["OFF", "TONE", "TSQL", "DCS", "D.COD", "PAGER", "PR FREQ"]),
        FieldDef("ctcss_tx",    "TX CTCSS tone (e.g. '100.0 Hz')", "ctcss_tx_hz",  "88.5 Hz"),
        FieldDef("dcs_code",    "DCS code (e.g. '023')",           "dcs_tx",       "023"),
        FieldDef("ctcss_rx",    "RX CTCSS squelch tone",           "ctcss_rx_hz",  _CTCSS_RX_UNUSED),
        FieldDef("power",       "TX power level",                   "power",        "HIGH",
                 choices=["HIGH", "MID", "LOW"]),
        FieldDef("favgroup",    "Favourite group membership",       "extras.favgroup", "OFF",
                 choices=["OFF", "ON"]),
        FieldDef("scan",        "Add to scan list",                 "scan",         "YES",
                 choices=["YES", "NO"]),
        FieldDef("step",        "Frequency tuning step",            "extras.step",  "25.0KHz",
                 choices=["5.0KHz", "10.0KHz", "12.5KHz", "25.0KHz", "50.0KHz", "100.0KHz"]),
        FieldDef("narrow_fm",   "Narrow FM (NFM) flag",            "extras.narrow_fm", "OFF",
                 choices=["OFF", "ON"]),
        FieldDef("clock_shift", "Clock shift (birdie workaround)",  "extras.clock_shift", "OFF",
                 choices=["OFF", "ON"]),
        FieldDef("comment",     "Free-text comment",               "extras.comment", ""),
        FieldDef("bank",        "Bank / group flag (always 0)",     internal=True,  default="0"),
    ]

    # ── Parsing ───────────────────────────────────────────────────────────────

    @classmethod
    def parse(cls, filepath: str) -> List[Dict]:
        channels: List[Dict] = []
        # Yaesu CLNFTM uses Latin-1 (ISO-8859-1); channel names may contain
        # Yaesu-specific high bytes (e.g. 0x81) for display symbols.
        with open(filepath, newline="", encoding="latin-1") as fh:
            reader = csv.reader(fh)
            for line_no, row in enumerate(reader, start=1):
                if not row:
                    continue   # skip completely blank lines

                def col(n: int, default: str = "") -> str:
                    return row[n].strip() if n < len(row) else default

                is_empty = (
                    len(row) < 2
                    or all(v.strip() == "" for v in row[1:len(row) - 1])
                )

                channels.append({
                    "_empty":  is_empty,
                    "_index":  line_no,
                    "ch_num":      col(0, str(line_no)),
                    "rx_freq":     col(1),
                    "tx_freq":     col(2),
                    "offset":      col(3),
                    "duplex":      col(4, "OFF"),
                    "mode":        col(5, "FM"),
                    "name":        col(6),
                    "tone_mode":   col(7, "OFF"),
                    "ctcss_tx":    col(8, "88.5 Hz"),
                    "dcs_code":    col(9, "023"),
                    "ctcss_rx":    col(10, _CTCSS_RX_UNUSED),
                    "power":       col(11, "HIGH"),
                    "favgroup":    col(12, "OFF"),
                    "scan":        col(13, "YES"),
                    "step":        col(14, "25.0KHz"),
                    "narrow_fm":   col(15, "OFF"),
                    "clock_shift": col(16, "OFF"),
                    "comment":     col(17),
                    "bank":        col(18, "0"),
                })

        return channels

    # ── Canonical conversion ──────────────────────────────────────────────────

    @classmethod
    def to_canonical(cls, row: Dict) -> CanonicalChannel:
        if row.get("_empty"):
            return CanonicalChannel(index=row["_index"], is_empty=True)

        rx_hz = parse_freq_mhz(row["rx_freq"])
        tx_hz = parse_freq_mhz(row["tx_freq"])

        tone_mode = row.get("tone_mode", "OFF")
        ctcss_tx_val = parse_ctcss_ftm(row.get("ctcss_tx", "0"))
        ctcss_rx_raw = parse_ctcss_ftm(row.get("ctcss_rx", _CTCSS_RX_UNUSED))
        ctcss_rx_val = 0.0 if ctcss_rx_raw >= _CTCSS_RX_UNUSED_HZ else ctcss_rx_raw

        dcs_str = row.get("dcs_code", "023").strip().lstrip("0") or "0"
        dcs_val = int(dcs_str)

        if tone_mode in ("TONE", "PR FREQ", "PAGER", "D.COD"):
            ctcss_tx, ctcss_rx, dcs_tx, dcs_rx = ctcss_tx_val, 0.0, 0, 0
        elif tone_mode == "TSQL":
            ctcss_tx = ctcss_tx_val
            ctcss_rx = ctcss_rx_val if ctcss_rx_val > 0 else ctcss_tx_val
            dcs_tx, dcs_rx = 0, 0
        elif tone_mode == "DCS":
            ctcss_tx, ctcss_rx = 0.0, 0.0
            dcs_tx = dcs_rx = dcs_val
        else:
            ctcss_tx = ctcss_rx = 0.0
            dcs_tx = dcs_rx = 0

        narrow = (row.get("mode", "FM").upper() == "NFM"
                  or row.get("narrow_fm", "OFF").upper() == "ON")
        bw = 12500 if narrow else 25000

        power = POWER_FTM_TO_STD.get(row.get("power", "HIGH").upper(), "H")

        return CanonicalChannel(
            index=row["_index"],
            is_empty=False,
            rx_freq_hz=rx_hz,
            tx_freq_hz=tx_hz,
            name=row.get("name", "")[:cls.NAME_MAX_LEN],
            mode="AM" if row.get("mode", "FM").upper() == "AM" else "FM",
            power=power,
            bandwidth_hz=bw,
            tone_mode=tone_mode if tone_mode in ("OFF","TONE","TSQL","DCS") else "TONE",
            ctcss_tx_hz=ctcss_tx,
            ctcss_rx_hz=ctcss_rx,
            dcs_tx=dcs_tx,
            dcs_rx=dcs_rx,
            scan=row.get("scan", "YES").upper() == "YES",
            reverse=row.get("clock_shift", "OFF").upper() == "ON",
            extras={
                "favgroup":    row.get("favgroup", "OFF"),
                "narrow_fm":   row.get("narrow_fm", "OFF"),
                "clock_shift": row.get("clock_shift", "OFF"),
                "comment":     row.get("comment", ""),
                "step_raw":    row.get("step", "25.0KHz"),
                "dcs_code":    row.get("dcs_code", "023"),
                "ctcss_rx_raw": row.get("ctcss_rx", _CTCSS_RX_UNUSED),
            },
        )

    @classmethod
    def from_canonical(cls, ch: CanonicalChannel, idx: int,
                       overrides: Dict[str, str]) -> Dict:
        if ch.is_empty:
            return cls.empty_channel(idx)

        def ov(field: str, computed: str) -> str:
            return overrides.get(field, computed)

        rx_mhz = format_freq_mhz(ch.rx_freq_hz)
        tx_mhz = format_freq_mhz(ch.tx_freq_hz)

        diff = ch.tx_freq_hz - ch.rx_freq_hz
        if diff == 0:
            duplex, offset = "OFF", "0.00000"
        elif diff > 0:
            duplex, offset = "+RPT", format_freq_mhz(diff)
        else:
            duplex, offset = "-RPT", format_freq_mhz(-diff)

        name = ch.name[:cls.NAME_MAX_LEN]

        tone_mode_out = ch.tone_mode
        ctcss_tx_out = format_ctcss_ftm(ch.ctcss_tx_hz or 88.5)
        dcs_code_out = ch.extras.get("dcs_code", "023")
        if ch.dcs_tx:
            dcs_code_out = f"{ch.dcs_tx:03d}"

        if ch.ctcss_rx_hz > 0:
            ctcss_rx_out = format_ctcss_ftm(ch.ctcss_rx_hz)
        else:
            ctcss_rx_out = ch.extras.get("ctcss_rx_raw", _CTCSS_RX_UNUSED)

        power_out = POWER_STD_TO_FTM.get(ch.power, "HIGH")
        scan_out = "YES" if ch.scan else "NO"
        step_out = ch.extras.get("step_raw", format_bandwidth_ftm(ch.bandwidth_hz))
        narrow = (ch.bandwidth_hz or 25000) <= 12500
        narrow_fm_out = "ON" if narrow else ch.extras.get("narrow_fm", "OFF")
        mode_out = "AM" if ch.mode == "AM" else "FM"

        return {
            "_empty":       False,
            "_index":       idx,
            "ch_num":       ov("ch_num",      str(idx)),
            "rx_freq":      ov("rx_freq",     rx_mhz),
            "tx_freq":      ov("tx_freq",     tx_mhz),
            "offset":       offset,
            "duplex":       duplex,
            "mode":         ov("mode",        mode_out),
            "name":         ov("name",        name),
            "tone_mode":    ov("tone_mode",   tone_mode_out),
            "ctcss_tx":     ov("ctcss_tx",    ctcss_tx_out),
            "dcs_code":     ov("dcs_code",    dcs_code_out),
            "ctcss_rx":     ov("ctcss_rx",    ctcss_rx_out),
            "power":        ov("power",       power_out),
            "favgroup":     ov("favgroup",    ch.extras.get("favgroup", "OFF")),
            "scan":         ov("scan",        scan_out),
            "step":         ov("step",        step_out),
            "narrow_fm":    ov("narrow_fm",   narrow_fm_out),
            "clock_shift":  ov("clock_shift", ch.extras.get("clock_shift", "OFF")),
            "comment":      ov("comment",     ch.extras.get("comment", "")),
            "bank":         "0",
        }

    @classmethod
    def empty_channel(cls, idx: int) -> Dict:
        return {
            "_empty": True, "_index": idx,
            "ch_num": str(idx),
            "rx_freq": "",  "tx_freq": "",  "offset": "",
            "duplex": "",   "mode": "",     "name": "",
            "tone_mode": "", "ctcss_tx": "", "dcs_code": "",
            "ctcss_rx": "", "power": "",    "favgroup": "",
            "scan": "",     "step": "",     "narrow_fm": "",
            "clock_shift": "", "comment": "", "bank": "0",
        }

    # ── Serialization ─────────────────────────────────────────────────────────

    @classmethod
    def serialize(cls, channels: List[Dict], filepath: str) -> None:
        # Pad or trim to exactly MAX_CHANNELS rows
        result = list(channels)
        while len(result) < cls.MAX_CHANNELS:
            result.append(cls.empty_channel(len(result) + 1))
        if len(result) > cls.MAX_CHANNELS:
            result = result[:cls.MAX_CHANNELS]

        with open(filepath, "w", newline="", encoding="latin-1") as fh:
            writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL)
            for ch in result:
                writer.writerow([
                    ch["ch_num"],
                    ch["rx_freq"],
                    ch["tx_freq"],
                    ch["offset"],
                    ch["duplex"],
                    ch["mode"],
                    ch["name"],
                    ch["tone_mode"],
                    ch["ctcss_tx"],
                    ch["dcs_code"],
                    ch["ctcss_rx"],
                    ch["power"],
                    ch["favgroup"],
                    ch["scan"],
                    ch["step"],
                    ch["narrow_fm"],
                    ch["clock_shift"],
                    ch["comment"],
                    ch["bank"],
                ])
