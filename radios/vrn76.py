"""
VGC / Vero VR-N76 format handler.

The VR-N76 organises memory into 6 groups × 32 channels = 192 total.
Each group is a separate CSV file with a header row followed by up to 32 data rows.
Empty channel slots are blank lines (no commas).

Sub-audio encoding (confirmed from real hardware examples):
  0            = off
  CTCSS tones  = Hz × 100 as integer  (e.g. 88.5 Hz → 8850, 123.0 Hz → 12300)
  DCS codes    = raw code number       (e.g. DCS023 → 23)
  Disambiguation: CTCSS × 100 min = 6700 (67.0 Hz); DCS codes never exceed ~754
  → values ≥ 6700 are CTCSS, values 1-6699 are DCS.

Two header variants are handled transparently (columns parsed by name):
  15-col (examples / real hardware): no bclo column
  16-col (n76.csv / some SW versions): includes bclo between tx_dis and mute
"""

from __future__ import annotations
import csv
import re
from typing import Dict, List, Optional, Tuple

from radios import register
from radios.base import (
    FieldDef, CanonicalChannel, RadioFormat,
    clamp_bandwidth,
    POWER_FTM_TO_STD, POWER_STD_TO_FTM,
)

CHANNELS_PER_GROUP = 32
NUM_GROUPS = 6

# Canonical output header — matches real hardware (15-col, no bclo)
_HEADER_OUT = (
    "title,tx_freq,rx_freq,"
    "tx_sub_audio(CTCSS=freq/DCS=number),rx_sub_audio(CTCSS=freq/DCS=number),"
    "tx_power(H/M/L),bandwidth(12500/25000),scan(0=OFF/1=ON),"
    "talk around(0=OFF/1=ON),pre_de_emph_bypass(0=OFF/1=ON),sign(0=OFF/1=ON),"
    "tx_dis(0=OFF/1=ON),mute(0=OFF/1=ON),"
    "rx_modulation(0=FM/1=AM),tx_modulation(0=FM/1=AM)"
)

# Aliases: normalised header name → internal field key
_COL_ALIASES: Dict[str, str] = {
    "pre_de_emph_bypass": "pre_de_emph",
    "talk_around":        "talk_around",   # already matches
}


def _normalise_col(s: str) -> str:
    """'talk around(0=OFF/1=ON)' → 'talk_around'"""
    s = re.sub(r"\([^)]*\)", "", s)   # strip (...)
    s = s.strip().lower().replace(" ", "_")
    return _COL_ALIASES.get(s, s)


def _build_col_map(header_row: List[str]) -> Dict[str, int]:
    """Return {internal_field_name: column_index} from the parsed header row."""
    return {_normalise_col(h): i for i, h in enumerate(header_row)}


def _decode_sub_audio(raw: str) -> Tuple[float, int]:
    """
    N76 sub-audio integer → (ctcss_hz, dcs_code).
    CTCSS is stored as Hz × 100 (8850 = 88.5 Hz).
    Values ≥ 6700 are CTCSS; values 1-6699 are DCS code numbers.
    """
    try:
        v = int(float(raw.strip()))
    except (ValueError, TypeError):
        return 0.0, 0
    if v == 0:
        return 0.0, 0
    if v >= 6700:            # min valid CTCSS: 67.0 Hz × 100 = 6700
        return v / 100.0, 0
    return 0.0, v            # DCS code (max ~754)


def _encode_sub_audio(ctcss_hz: float, dcs_code: int) -> str:
    if ctcss_hz > 0:
        return str(int(round(ctcss_hz * 100)))   # 88.5 → "8850"
    if dcs_code > 0:
        return str(dcs_code)
    return "0"


@register
class VRN76Format(RadioFormat):
    FORMAT_ID = "vrn76"
    FORMAT_NAME = "VGC / Vero VR-N76"
    MAX_CHANNELS = NUM_GROUPS * CHANNELS_PER_GROUP   # 192 across all groups
    CHANNELS_PER_FILE = CHANNELS_PER_GROUP
    NAME_MAX_LEN = 16
    MULTI_FILE = True

    FIELDS: List[FieldDef] = [
        FieldDef("title",        "Channel name",                          "name",         ""),
        FieldDef("tx_freq",      "TX frequency (Hz)",                     "tx_freq_hz",   "0"),
        FieldDef("rx_freq",      "RX frequency (Hz)",                     "rx_freq_hz",   "0"),
        FieldDef("tx_sub_audio", "TX subtone (CTCSS: Hz×100; DCS: code)", "ctcss_tx_hz",  "0"),
        FieldDef("rx_sub_audio", "RX subtone (CTCSS: Hz×100; DCS: code)", "ctcss_rx_hz",  "0"),
        FieldDef("tx_power",     "TX power (H/M/L)",                      "power",        "H",
                 choices=["H", "M", "L"]),
        FieldDef("bandwidth",    "Bandwidth (12500 or 25000 Hz)",         "bandwidth_hz", "25000",
                 choices=["12500", "25000"]),
        FieldDef("scan",         "Scan enable (0=off, 1=on)",             "scan",         "1",
                 choices=["0", "1"]),
        FieldDef("talk_around",  "Talk-around / reverse (0/1)",           "reverse",      "0",
                 choices=["0", "1"]),
        FieldDef("pre_de_emph",  "Pre/de-emphasis bypass (0=applied/1=bypassed)", "extras.pre_de_emph", "0",
                 choices=["0", "1"]),
        FieldDef("sign",         "Sign / scrambler (0/1)",                "extras.sign",  "0",
                 choices=["0", "1"]),
        FieldDef("tx_dis",       "TX disable (0=enabled, 1=off)",         "extras.tx_dis", "0",
                 choices=["0", "1"]),
        FieldDef("bclo",         "Busy channel lockout (0/1) [optional]", "bclo",         "0",
                 choices=["0", "1"]),
        FieldDef("mute",         "Mute (0/1)",                            "extras.mute",  "0",
                 choices=["0", "1"]),
        FieldDef("rx_modulation","RX modulation (0=FM, 1=AM)",            "mode",         "0",
                 choices=["0", "1"]),
        FieldDef("tx_modulation","TX modulation (0=FM, 1=AM)",            "extras.tx_mod", "0",
                 choices=["0", "1"]),
    ]

    # ── Parsing ───────────────────────────────────────────────────────────────

    @classmethod
    def parse(cls, filepath: str) -> List[Dict]:
        """
        Parse a single VR-N76 group CSV file.
        Header columns are mapped by name — handles both 15-col and 16-col variants.
        """
        channels: List[Dict] = []
        with open(filepath, newline="", encoding="utf-8-sig") as fh:
            reader = csv.reader(fh)
            col_map: Optional[Dict[str, int]] = None
            ch_idx = 1

            for row in reader:
                if col_map is None:
                    col_map = _build_col_map(row)
                    continue

                is_empty = (not row) or all(v.strip() == "" for v in row)
                if is_empty:
                    channels.append({"_empty": True, "_index": ch_idx})
                    ch_idx += 1
                    continue

                def get(name: str, default: str = "") -> str:
                    i = col_map.get(name)
                    if i is not None and i < len(row):
                        v = row[i].strip()
                        return v if v != "" else default
                    return default

                channels.append({
                    "_empty":        False,
                    "_index":        ch_idx,
                    "title":         get("title"),
                    "tx_freq":       get("tx_freq",       "0"),
                    "rx_freq":       get("rx_freq",       "0"),
                    "tx_sub_audio":  get("tx_sub_audio",  "0"),
                    "rx_sub_audio":  get("rx_sub_audio",  "0"),
                    "tx_power":      get("tx_power",      "H"),
                    "bandwidth":     get("bandwidth",     "25000"),
                    "scan":          get("scan",          "1"),
                    "talk_around":   get("talk_around",   "0"),
                    "pre_de_emph":   get("pre_de_emph",   "0"),
                    "sign":          get("sign",          "0"),
                    "tx_dis":        get("tx_dis",        "0"),
                    "bclo":          get("bclo",          "0"),  # absent in 15-col → "0"
                    "mute":          get("mute",          "0"),
                    "rx_modulation": get("rx_modulation", "0"),
                    "tx_modulation": get("tx_modulation", "0"),
                })
                ch_idx += 1

        return channels

    @classmethod
    def parse_groups(cls, filepaths: List[str]) -> List[Dict]:
        all_channels: List[Dict] = []
        for gidx, fp in enumerate(filepaths):
            for ch in cls.parse(fp):
                ch["_group"] = gidx + 1
                all_channels.append(ch)
        return all_channels

    # ── Canonical conversion ──────────────────────────────────────────────────

    @classmethod
    def to_canonical(cls, row: Dict) -> CanonicalChannel:
        if row.get("_empty"):
            return CanonicalChannel(index=row["_index"], is_empty=True)

        try:
            rx_hz = int(row.get("rx_freq", "0").strip() or "0")
        except ValueError:
            rx_hz = 0
        try:
            tx_hz = int(row.get("tx_freq", "0").strip() or "0")
        except ValueError:
            tx_hz = 0

        ctcss_tx, dcs_tx = _decode_sub_audio(row.get("tx_sub_audio", "0"))
        ctcss_rx, dcs_rx = _decode_sub_audio(row.get("rx_sub_audio", "0"))

        if ctcss_tx > 0 and ctcss_rx > 0:
            tone_mode = "TSQL"
        elif ctcss_tx > 0:
            tone_mode = "TONE"
        elif dcs_tx > 0:
            tone_mode = "DCS"
        else:
            tone_mode = "OFF"

        power = row.get("tx_power", "H").upper()
        if power not in ("H", "M", "L"):
            power = "H"

        try:
            bw = int(row.get("bandwidth", "25000").strip() or "25000")
        except ValueError:
            bw = 25000
        bw = clamp_bandwidth(bw)

        scan    = row.get("scan",        "1").strip() == "1"
        reverse = row.get("talk_around", "0").strip() == "1"
        bclo    = row.get("bclo",        "0").strip() == "1"
        mode    = "AM" if row.get("rx_modulation", "0").strip() == "1" else "FM"

        return CanonicalChannel(
            index=row["_index"],
            is_empty=False,
            rx_freq_hz=rx_hz,
            tx_freq_hz=tx_hz,
            name=row.get("title", ""),
            mode=mode,
            power=power,
            bandwidth_hz=bw,
            tone_mode=tone_mode,
            ctcss_tx_hz=ctcss_tx,
            ctcss_rx_hz=ctcss_rx,
            dcs_tx=dcs_tx,
            dcs_rx=dcs_rx,
            scan=scan,
            reverse=reverse,
            bclo=bclo,
            extras={
                "pre_de_emph":   row.get("pre_de_emph",   "0"),
                "sign":          row.get("sign",          "0"),
                "tx_dis":        row.get("tx_dis",        "0"),
                "mute":          row.get("mute",          "0"),
                "tx_modulation": row.get("tx_modulation", "0"),
            },
        )

    @classmethod
    def from_canonical(cls, ch: CanonicalChannel, idx: int,
                       overrides: Dict[str, str]) -> Dict:
        if ch.is_empty:
            return cls.empty_channel(idx)

        def ov(field: str, computed: str) -> str:
            return overrides.get(field, computed)

        tx_sub = _encode_sub_audio(ch.ctcss_tx_hz, ch.dcs_tx)
        rx_sub = _encode_sub_audio(ch.ctcss_rx_hz, ch.dcs_rx)

        power      = ch.power if ch.power in ("H", "M", "L") else "H"
        bw         = str(clamp_bandwidth(ch.bandwidth_hz))
        scan       = "1" if ch.scan else "0"
        talk_around = "1" if ch.reverse else "0"
        bclo       = "1" if ch.bclo else "0"
        rx_mod     = "1" if ch.mode == "AM" else "0"
        tx_mod     = ch.extras.get("tx_modulation", rx_mod)

        return {
            "_empty":        False,
            "_index":        idx,
            "title":         ov("title",         ch.name[:cls.NAME_MAX_LEN]),
            "tx_freq":       ov("tx_freq",        str(ch.tx_freq_hz)),
            "rx_freq":       ov("rx_freq",        str(ch.rx_freq_hz)),
            "tx_sub_audio":  ov("tx_sub_audio",   tx_sub),
            "rx_sub_audio":  ov("rx_sub_audio",   rx_sub),
            "tx_power":      ov("tx_power",       power),
            "bandwidth":     ov("bandwidth",      bw),
            "scan":          ov("scan",           scan),
            "talk_around":   ov("talk_around",    talk_around),
            "pre_de_emph":   ov("pre_de_emph",    ch.extras.get("pre_de_emph", "0")),
            "sign":          ov("sign",           ch.extras.get("sign",        "0")),
            "tx_dis":        ov("tx_dis",         ch.extras.get("tx_dis",      "0")),
            "bclo":          ov("bclo",           bclo),
            "mute":          ov("mute",           ch.extras.get("mute",        "0")),
            "rx_modulation": ov("rx_modulation",  rx_mod),
            "tx_modulation": ov("tx_modulation",  tx_mod),
        }

    @classmethod
    def empty_channel(cls, idx: int) -> Dict:
        return {"_empty": True, "_index": idx}

    # ── Serialization ─────────────────────────────────────────────────────────

    @classmethod
    def _write_csv(cls, channels: List[Dict], fh) -> None:
        """Write channel rows to an open file handle (header must be written first)."""
        for ch in channels:
            if ch.get("_empty"):
                fh.write("\n")
            else:
                fh.write(",".join([
                    ch.get("title",        ""),
                    ch.get("tx_freq",      "0"),
                    ch.get("rx_freq",      "0"),
                    ch.get("tx_sub_audio", "0"),
                    ch.get("rx_sub_audio", "0"),
                    ch.get("tx_power",     "H"),
                    ch.get("bandwidth",    "25000"),
                    ch.get("scan",         "1"),
                    ch.get("talk_around",  "0"),
                    ch.get("pre_de_emph",  "0"),
                    ch.get("sign",         "0"),
                    ch.get("tx_dis",       "0"),
                    ch.get("mute",         "0"),   # no bclo in 15-col output
                    ch.get("rx_modulation","0"),
                    ch.get("tx_modulation","0"),
                ]) + "\n")

    @classmethod
    def serialize(cls, channels: List[Dict], filepath: str) -> None:
        """Write a single group CSV (padded/trimmed to CHANNELS_PER_GROUP rows)."""
        result = list(channels[:CHANNELS_PER_GROUP])
        while len(result) < CHANNELS_PER_GROUP:
            result.append(cls.empty_channel(len(result) + 1))
        with open(filepath, "w", newline="", encoding="utf-8") as fh:
            fh.write(_HEADER_OUT + "\n")
            cls._write_csv(result, fh)

    @classmethod
    def serialize_merged(cls, channels: List[Dict], filepath: str) -> None:
        """Write all channels to a single flat CSV (no group limit).
        Slots that are pinned APRS copies in groups 2-6 are replaced with empty,
        since they're navigation duplicates that don't belong in a flat backup."""
        result = list(channels)
        ch1 = result[0] if result and not result[0].get("_empty") else None
        if ch1 is not None:
            for g in range(1, NUM_GROUPS):
                slot = g * CHANNELS_PER_GROUP
                if slot < len(result) and not result[slot].get("_empty"):
                    s = result[slot]
                    if (s.get("rx_freq") == ch1.get("rx_freq") and
                            s.get("title") == ch1.get("title")):
                        result[slot] = cls.empty_channel(slot + 1)
        with open(filepath, "w", newline="", encoding="utf-8") as fh:
            fh.write(_HEADER_OUT + "\n")
            cls._write_csv(result, fh)

    @classmethod
    def serialize_groups(cls, channels: List[Dict], path_pattern: str) -> List[str]:
        written: List[str] = []
        ch1 = channels[0] if channels else None
        # Channel 1 is always APRS: bypass pre/de-emph (flat audio), mute on, no scan
        if ch1 is not None and not ch1.get("_empty"):
            ch1 = {**ch1, "pre_de_emph": "1", "mute": "1", "scan": "0", "bclo": "1"}
        for g in range(NUM_GROUPS):
            group = list(channels[g * CHANNELS_PER_GROUP: (g + 1) * CHANNELS_PER_GROUP])
            if ch1 is not None and not ch1.get("_empty"):
                if g == 0:
                    group[0] = ch1
                elif any(not c.get("_empty") for c in group[1:]):
                    # Pin ch1 to slot 0 of groups 2-6 so APRS is reachable everywhere
                    group[0] = ch1
            if all(c.get("_empty") for c in group):
                continue
            fp = path_pattern.format(g + 1)
            cls.serialize(group, fp)
            written.append(fp)
        return written
