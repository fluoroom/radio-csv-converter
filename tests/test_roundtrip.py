"""
Round-trip tests: FTM-150 ↔ VR-N76 conversion must reproduce the original data.

Fixtures are restricted to the lossless intersection of both formats:
  - No favgroup / narrow_fm / comment  (FTM-only, silently dropped on N76 side)
  - step is FTM-only (tuning knob granularity) and is not preserved through N76
  - clock_shift / talk_around must be OFF/0  (FTM.from_canonical reads
    extras["clock_shift"] rather than canonical.reverse, so the value is lost
    when the canonical originates from VR-N76)
  - N76 sign / pre_de_emph / tx_dis / mute must be "0"  (no FTM equivalent)
  - N76 channel names must be ≤ 8 chars  (FTM NAME_MAX_LEN = 8)
  - tx_modulation must equal rx_modulation  (tx_mod defaults to rx_mod after
    FTM canonical, which has no tx_modulation concept)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from radios.ftm150 import FTM150Format
from radios.vrn76 import VRN76Format
from convert import convert_channels

# ── Fixtures ──────────────────────────────────────────────────────────────────

# FTM-150 CSV rows (no header, Latin-1).  Only fields that survive FTM→N76→FTM
# are used here; see module docstring for constraints.
_FTM_FIXTURE = """\
1,145.50000,145.50000,0.00000,OFF,FM,TEST1,OFF,88.5 Hz,023,1500 Hz,HIGH,OFF,YES,25.0KHz,OFF,OFF,,0
2,434.90000,439.90000,5.00000,+RPT,FM,RPTR2,TONE,123.0 Hz,023,1500 Hz,LOW,OFF,YES,12.5KHz,OFF,OFF,,0
3,146.80500,146.20500,0.60000,-RPT,FM,TSQL3,TSQL,94.8 Hz,023,94.8 Hz,MID,OFF,YES,25.0KHz,OFF,OFF,,0
4,438.00000,438.00000,0.00000,OFF,FM,DCS4,DCS,88.5 Hz,023,1500 Hz,HIGH,OFF,NO,25.0KHz,OFF,OFF,,0
"""

# VR-N76 CSV (15-col real-hardware format, no bclo column).  Only fields that
# survive N76→FTM→N76 are used; names are ≤ 8 chars.
_N76_FIXTURE = (
    "title,tx_freq,rx_freq,"
    "tx_sub_audio(CTCSS=freq/DCS=number),rx_sub_audio(CTCSS=freq/DCS=number),"
    "tx_power(H/M/L),bandwidth(12500/25000),scan(0=OFF/1=ON),"
    "talk around(0=OFF/1=ON),pre_de_emph_bypass(0=OFF/1=ON),sign(0=OFF/1=ON),"
    "tx_dis(0=OFF/1=ON),mute(0=OFF/1=ON),"
    "rx_modulation(0=FM/1=AM),tx_modulation(0=FM/1=AM)\n"
    "TEST1,145500000,145500000,0,0,H,25000,1,0,0,0,0,0,0,0\n"
    "RPTR2,439900000,434900000,12300,0,L,12500,1,0,0,0,0,0,0,0\n"
    "TSQL3,146205000,146805000,9480,9480,M,25000,1,0,0,0,0,0,0,0\n"
    "DCS4,438000000,438000000,23,23,H,25000,0,0,0,0,0,0,0,0\n"
)

# Fields compared after FTM→N76→FTM.  "step" is FTM-only (tuning knob
# granularity) and cannot survive a cross-format round-trip through N76.
_FTM_CMP_FIELDS = [
    "ch_num", "rx_freq", "tx_freq", "offset", "duplex", "mode", "name",
    "tone_mode", "ctcss_tx", "dcs_code", "ctcss_rx", "power", "favgroup",
    "scan", "narrow_fm", "clock_shift", "comment", "bank",
]

# Fields compared after N76→FTM→N76 (15-col output, bclo absent → "0" in both).
_N76_CMP_FIELDS = [
    "title", "tx_freq", "rx_freq", "tx_sub_audio", "rx_sub_audio",
    "tx_power", "bandwidth", "scan", "talk_around", "pre_de_emph",
    "sign", "tx_dis", "mute", "rx_modulation", "tx_modulation",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _active(channels):
    return [c for c in channels if not c.get("_empty")]


def _assert_channels_equal(original, result, fields, label):
    assert len(original) == len(result), (
        f"{label}: expected {len(original)} active channels, got {len(result)}"
    )
    for i, (orig, res) in enumerate(zip(original, result), start=1):
        for field in fields:
            assert orig.get(field) == res.get(field), (
                f"{label} ch#{i}: field {field!r}: "
                f"expected {orig.get(field)!r}, got {res.get(field)!r}"
            )


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_ftm_to_n76_and_back(tmp_path):
    """FTM-150 → VR-N76 group file → FTM-150 reproduces the original channels."""
    ftm_in  = tmp_path / "ftm_in.csv"
    n76_grp = tmp_path / "n76_group.csv"
    ftm_out = tmp_path / "ftm_out.csv"

    ftm_in.write_text(_FTM_FIXTURE, encoding="latin-1")

    # Parse original FTM
    original = FTM150Format.parse(str(ftm_in))

    # FTM → N76
    n76_channels = convert_channels(original, FTM150Format, VRN76Format, {}, {})
    VRN76Format.serialize(n76_channels, str(n76_grp))

    # N76 → FTM
    n76_parsed = VRN76Format.parse(str(n76_grp))
    ftm_channels = convert_channels(n76_parsed, VRN76Format, FTM150Format, {}, {})
    FTM150Format.serialize(ftm_channels, str(ftm_out))

    # Compare active channels
    result = FTM150Format.parse(str(ftm_out))
    _assert_channels_equal(
        _active(original), _active(result), _FTM_CMP_FIELDS, "FTM→N76→FTM"
    )


def test_n76_to_ftm_and_back(tmp_path):
    """VR-N76 group file → FTM-150 → VR-N76 group file reproduces the original channels."""
    n76_in  = tmp_path / "n76_in.csv"
    ftm_mid = tmp_path / "ftm_mid.csv"
    n76_out = tmp_path / "n76_out.csv"

    n76_in.write_text(_N76_FIXTURE, encoding="utf-8")

    # Parse original N76
    original = VRN76Format.parse(str(n76_in))

    # N76 → FTM
    ftm_channels = convert_channels(original, VRN76Format, FTM150Format, {}, {})
    FTM150Format.serialize(ftm_channels, str(ftm_mid))

    # FTM → N76
    ftm_parsed = FTM150Format.parse(str(ftm_mid))
    n76_channels = convert_channels(ftm_parsed, FTM150Format, VRN76Format, {}, {})
    VRN76Format.serialize(n76_channels, str(n76_out))

    # Compare active channels
    result = VRN76Format.parse(str(n76_out))
    _assert_channels_equal(
        _active(original), _active(result), _N76_CMP_FIELDS, "N76→FTM→N76"
    )


def test_ftm_to_n76_channel_count(tmp_path):
    """Active channel count is preserved across FTM→N76 conversion."""
    ftm_in  = tmp_path / "ftm_in.csv"
    n76_grp = tmp_path / "n76_group.csv"

    ftm_in.write_text(_FTM_FIXTURE, encoding="latin-1")
    original = FTM150Format.parse(str(ftm_in))

    n76_channels = convert_channels(original, FTM150Format, VRN76Format, {}, {})
    VRN76Format.serialize(n76_channels, str(n76_grp))
    n76_parsed = VRN76Format.parse(str(n76_grp))

    assert len(_active(original)) == len(_active(n76_parsed))


def test_n76_to_ftm_channel_count(tmp_path):
    """Active channel count is preserved across N76→FTM conversion."""
    n76_in  = tmp_path / "n76_in.csv"
    ftm_out = tmp_path / "ftm_out.csv"

    n76_in.write_text(_N76_FIXTURE, encoding="utf-8")
    original = VRN76Format.parse(str(n76_in))

    ftm_channels = convert_channels(original, VRN76Format, FTM150Format, {}, {})
    FTM150Format.serialize(ftm_channels, str(ftm_out))
    ftm_parsed = FTM150Format.parse(str(ftm_out))

    assert len(_active(original)) == len(_active(ftm_parsed))


def test_ftm_serialize_always_999_rows(tmp_path):
    """FTM serialize always pads output to exactly MAX_CHANNELS (999) rows."""
    ftm_in  = tmp_path / "ftm_in.csv"
    ftm_out = tmp_path / "ftm_out.csv"

    ftm_in.write_text(_FTM_FIXTURE, encoding="latin-1")
    channels = FTM150Format.parse(str(ftm_in))
    FTM150Format.serialize(channels, str(ftm_out))

    result = FTM150Format.parse(str(ftm_out))
    assert len(result) == FTM150Format.MAX_CHANNELS


def test_n76_serialize_always_32_rows(tmp_path):
    """N76 serialize always pads output to exactly CHANNELS_PER_GROUP (32) rows."""
    n76_in  = tmp_path / "n76_in.csv"
    n76_out = tmp_path / "n76_out.csv"

    n76_in.write_text(_N76_FIXTURE, encoding="utf-8")
    channels = VRN76Format.parse(str(n76_in))
    VRN76Format.serialize(channels, str(n76_out))

    result = VRN76Format.parse(str(n76_out))
    assert len(result) == VRN76Format.CHANNELS_PER_FILE


def test_serialize_groups_pins_ch1_to_every_group(tmp_path):
    """Channel 1 (APRS/data) is copied to slot 0 of every group that has content."""
    from radios.vrn76 import CHANNELS_PER_GROUP, NUM_GROUPS

    # Build 3 groups worth of channels: ch1 active in group 1, one channel each in
    # groups 2 and 3, groups 4-6 completely empty.
    total = NUM_GROUPS * CHANNELS_PER_GROUP
    channels = [VRN76Format.empty_channel(i + 1) for i in range(total)]

    def _active_ch(idx, title, freq):
        return {
            "_empty": False, "_index": idx,
            "title": title,
            "tx_freq": str(freq), "rx_freq": str(freq),
            "tx_sub_audio": "0", "rx_sub_audio": "0",
            "tx_power": "H", "bandwidth": "25000",
            "scan": "1", "talk_around": "0",
            "pre_de_emph": "0", "sign": "0",
            "tx_dis": "0", "bclo": "0", "mute": "0",
            "rx_modulation": "0", "tx_modulation": "0",
        }

    channels[0]  = _active_ch(1,  "APRS",  144390000)   # ch1  — to be pinned
    channels[33] = _active_ch(34, "RELAY", 434900000)   # group 2, slot 1
    channels[65] = _active_ch(66, "LOCAL", 146805000)   # group 3, slot 1

    pattern = str(tmp_path / "group_{}.csv")
    written = VRN76Format.serialize_groups(channels, pattern)

    # Groups 4-6 are empty → only 3 files written
    assert len(written) == 3

    # ch1 must appear in slot 0 of groups 2 and 3
    for g in (2, 3):
        fp = str(tmp_path / f"group_{g}.csv")
        parsed = VRN76Format.parse(fp)
        first = parsed[0]
        assert not first.get("_empty"), f"group {g} slot 0 is empty"
        assert first["title"] == "APRS", (
            f"group {g} slot 0 title: expected 'APRS', got {first['title']!r}"
        )

    # Group 1 slot 0 is the original ch1 (unchanged)
    g1 = VRN76Format.parse(str(tmp_path / "group_1.csv"))
    assert g1[0]["title"] == "APRS"


def test_serialize_groups_skips_empty_groups_even_with_ch1(tmp_path):
    """Groups with no content in slots 1-31 are not written even if ch1 is active."""
    from radios.vrn76 import CHANNELS_PER_GROUP, NUM_GROUPS

    total = NUM_GROUPS * CHANNELS_PER_GROUP
    channels = [VRN76Format.empty_channel(i + 1) for i in range(total)]

    # Only ch1 active — all other slots empty
    channels[0] = {
        "_empty": False, "_index": 1,
        "title": "APRS", "tx_freq": "144390000", "rx_freq": "144390000",
        "tx_sub_audio": "0", "rx_sub_audio": "0",
        "tx_power": "H", "bandwidth": "25000",
        "scan": "1", "talk_around": "0",
        "pre_de_emph": "0", "sign": "0",
        "tx_dis": "0", "bclo": "0", "mute": "0",
        "rx_modulation": "0", "tx_modulation": "0",
    }

    pattern = str(tmp_path / "group_{}.csv")
    written = VRN76Format.serialize_groups(channels, pattern)

    # Only group 1 should be written; groups 2-6 have no real content
    assert written == [str(tmp_path / "group_1.csv")]
