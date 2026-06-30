"""Core data structures and utilities for the radio CSV converter."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Any, List, Dict, Sequence
import re

# Standard EIA CTCSS tones (Hz)
CTCSS_TONES: List[float] = [
    67.0, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5, 94.8,
    97.4, 100.0, 103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3, 131.8,
    136.5, 141.3, 146.2, 151.4, 156.7, 162.2, 167.9, 173.8, 179.9, 186.2,
    192.8, 203.5, 210.7, 218.1, 225.7, 233.6, 241.8, 250.3, 254.1,
]


def nearest_ctcss(freq: float) -> float:
    """Return the nearest valid CTCSS tone to freq."""
    if not CTCSS_TONES:
        return freq
    return min(CTCSS_TONES, key=lambda t: abs(t - freq))


def is_valid_ctcss(freq: float) -> bool:
    return any(abs(freq - t) < 0.15 for t in CTCSS_TONES)


@dataclass
class FieldDef:
    """Describes one field/column in a radio format's CSV."""
    name: str                          # field key in the row dict
    description: str                   # human-readable label
    canonical: Optional[str] = None    # maps to this CanonicalChannel attribute
    default: Any = ""                  # value for new/empty channels
    choices: Optional[List[str]] = None
    internal: bool = False             # True = auto-managed, hidden from UI


@dataclass
class CanonicalChannel:
    """
    Format-agnostic channel representation.
    All formats translate through this to ensure consistent conversion.
    Frequencies are always stored in Hz (int) for precision.
    """
    index: int = 0
    is_empty: bool = True

    # Frequencies
    rx_freq_hz: int = 0
    tx_freq_hz: int = 0

    # Identity
    name: str = ""

    # RF
    mode: str = "FM"         # FM, AM
    power: str = "H"         # H, M, L
    bandwidth_hz: int = 25000  # 12500 or 25000

    # Tone/squelch
    tone_mode: str = "OFF"   # OFF, TONE, TSQL, DCS
    ctcss_tx_hz: float = 0.0
    ctcss_rx_hz: float = 0.0
    dcs_tx: int = 0
    dcs_rx: int = 0

    # Channel behavior
    scan: bool = True
    reverse: bool = False
    bclo: bool = False
    skip: bool = False

    # Format-specific extras (preserved for round-trip fidelity)
    extras: Dict[str, Any] = field(default_factory=dict)


class RadioFormat:
    """
    Base class for all radio format handlers.
    Subclasses register themselves via @register in radios/__init__.py.

    To add a new radio:
      1. Create radios/yourformat.py
      2. Subclass RadioFormat, set FORMAT_ID, FORMAT_NAME, MAX_CHANNELS, FIELDS
      3. Implement parse(), serialize(), to_canonical(), from_canonical(), empty_channel()
      4. Decorate the class with @register
    """
    FORMAT_ID: str = ""
    FORMAT_NAME: str = ""
    MAX_CHANNELS: Optional[int] = None   # None = no fixed limit
    CHANNELS_PER_FILE: Optional[int] = None  # for multi-file formats
    NAME_MAX_LEN: int = 16
    MULTI_FILE: bool = False             # True if format uses multiple CSV files
    FIELDS: List[FieldDef] = []

    @classmethod
    def parse(cls, filepath: str) -> List[Dict]:
        """Read CSV file(s) and return list of raw row dicts. Empty slots included."""
        raise NotImplementedError

    @classmethod
    def serialize(cls, channels: List[Dict], filepath: str) -> None:
        """Write channel list to CSV file. Handles padding to MAX_CHANNELS."""
        raise NotImplementedError

    @classmethod
    def to_canonical(cls, row: Dict) -> CanonicalChannel:
        """Convert a raw format row dict to a CanonicalChannel."""
        raise NotImplementedError

    @classmethod
    def from_canonical(cls, ch: CanonicalChannel, idx: int,
                       overrides: Dict[str, str]) -> Dict:
        """
        Convert a CanonicalChannel back to a raw format row dict.
        overrides: {dst_field_name: literal_value} for forced/default overrides.
        """
        raise NotImplementedError

    @classmethod
    def empty_channel(cls, idx: int) -> Dict:
        """Return an empty/unused channel row dict for position idx."""
        raise NotImplementedError

    @classmethod
    def user_fields(cls) -> List[FieldDef]:
        """Return only the user-visible fields (non-internal)."""
        return [f for f in cls.FIELDS if not f.internal]


# ── Shared frequency / tone conversion helpers ────────────────────────────────

def parse_freq_mhz(s: str) -> int:
    """'434.90000' MHz → 434900000 Hz"""
    try:
        return round(float(str(s).strip()) * 1_000_000)
    except (ValueError, TypeError):
        return 0


def format_freq_mhz(hz: int, decimals: int = 5) -> str:
    """434900000 Hz → '434.90000'"""
    return f"{hz / 1_000_000:.{decimals}f}"


def parse_ctcss_ftm(s: str) -> float:
    """'100.0 Hz' → 100.0  (returns 0.0 if unparseable)"""
    m = re.match(r"(\d+\.?\d*)\s*Hz", str(s).strip())
    return float(m.group(1)) if m else 0.0


def format_ctcss_ftm(hz: float) -> str:
    """100.0 → '100.0 Hz'"""
    return f"{hz:.1f} Hz"


def parse_bandwidth_ftm(s: str) -> int:
    """'25.0KHz' → 25000"""
    m = re.match(r"(\d+\.?\d*)KHz", str(s).strip(), re.IGNORECASE)
    return round(float(m.group(1)) * 1000) if m else 25000


def format_bandwidth_ftm(hz: int) -> str:
    """25000 → '25.0KHz'"""
    return f"{hz / 1000:.1f}KHz"


def clamp_bandwidth(hz: int) -> int:
    """Clamp to the two supported values: 12500 or 25000."""
    return 12500 if hz <= 12500 else 25000


POWER_FTM_TO_STD = {"HIGH": "H", "MID": "M", "LOW": "L"}
POWER_STD_TO_FTM = {v: k for k, v in POWER_FTM_TO_STD.items()}
