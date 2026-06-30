#!/usr/bin/env python3
"""
Radio memory CSV cross-converter.

Converts channel memory CSV files between radio formats.
Currently supports:
  ftm150  Yaesu FTM-150 (CLNFTM15000 software, 1000 channels, single file)
  vrn76   VGC / Vero VR-N76 (6 groups × 32 channels, one CSV per group)

Usage:
  convert.py ftm150 vrn76 -i CLNFTM15000.csv -o group1.csv
  convert.py ftm150 vrn76 -i CLNFTM15000.csv --n76-split-groups output/
  convert.py vrn76 ftm150 -i group1.csv -o out.csv
  convert.py vrn76 ftm150 -i group1.csv group2.csv -o out.csv
  convert.py --list-formats
  convert.py --list-fields ftm150
  convert.py ftm150 vrn76 -i in.csv -o out.csv --interactive
  convert.py ftm150 vrn76 -i in.csv -o out.csv --force tx_power=L --force scan=0
  convert.py ftm150 vrn76 -i in.csv -o out.csv --profile my_mapping.json
"""

from __future__ import annotations
import sys
import os
import json
import argparse
import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Type

# Ensure we can import the local 'radios' package regardless of cwd
sys.path.insert(0, str(Path(__file__).parent))
import radios
from radios.base import CanonicalChannel, RadioFormat


# ── CLI ───────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="convert.py",
        description="Radio memory CSV cross-converter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Field overrides (--force / --map):
              --force FIELD=VALUE   Force a destination field to a constant value for all rows
              --map   SRC=DST       Map a source field name to a destination field name
                                    (use when auto-mapping doesn't cover a field)

            VR-N76 multi-group output:
              --n76-split-groups DIR   Split output into up to 6 group files in DIR/
              --n76-group-pattern PAT  Filename pattern, e.g. 'group_{}.csv' (default)

            Examples:
              %(prog)s ftm150 vrn76  -i CLNFTM15000.csv -o group1.csv
              %(prog)s ftm150 vrn76  -i CLNFTM15000.csv --n76-split-groups ./out/
              %(prog)s vrn76  ftm150 -i group1.csv group2.csv -o new_ftm.csv
              %(prog)s ftm150 vrn76  -i in.csv -o out.csv --force tx_power=L
              %(prog)s ftm150 vrn76  -i in.csv -o out.csv --profile my.json --save-profile my.json
        """),
    )

    p.add_argument("from_fmt", nargs="?", metavar="FROM",
                   help="Source format ID (see --list-formats)")
    p.add_argument("to_fmt",   nargs="?", metavar="TO",
                   help="Destination format ID")

    p.add_argument("-i", "--input", nargs="+", metavar="FILE",
                   help="Input file(s). For vrn76 source: multiple group files accepted.")
    p.add_argument("-o", "--output", metavar="FILE",
                   help="Output file (single-file formats or first group for vrn76)")

    p.add_argument("--n76-split-groups", metavar="DIR",
                   help="(vrn76 output) Write one group file per group into DIR/")
    p.add_argument("--n76-group-pattern", metavar="PAT", default="group_{}.csv",
                   help="Filename pattern for group files (default: group_{}.csv)")
    p.add_argument("--n76-group-start", type=int, default=1, metavar="N",
                   help="When writing a single vrn76 output, start at group N (1-6)")

    p.add_argument("--range", metavar="RANGE",
                   help="Only convert channels in this range, e.g. '1-50' or '1,5,10-20'")

    p.add_argument("--force", "-f", action="append", default=[], metavar="FIELD=VALUE",
                   help="Force destination field to constant value (repeatable)")
    p.add_argument("--map", "-m", action="append", default=[], metavar="SRC=DST",
                   help="Map source field name to destination field name (repeatable)")

    p.add_argument("--profile", metavar="FILE",
                   help="Load field overrides from JSON profile")
    p.add_argument("--save-profile", metavar="FILE",
                   help="Save resolved overrides to JSON profile")

    p.add_argument("--interactive", "-I", action="store_true",
                   help="Interactively review and configure field mapping before converting")

    p.add_argument("--dry-run", "-n", action="store_true",
                   help="Preview conversion without writing any files")

    p.add_argument("--list-formats", action="store_true",
                   help="List all available radio formats and exit")
    p.add_argument("--list-fields", metavar="FORMAT",
                   help="List all fields for a format and exit")

    return p


# ── Helpers ───────────────────────────────────────────────────────────────────

def parse_range(spec: str, total: int) -> set:
    """Parse '1-50', '1,5,10', '1-10,20-30' into a set of 1-based indices."""
    indices: set = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            lo, hi = part.split("-", 1)
            indices.update(range(int(lo), int(hi) + 1))
        elif part:
            indices.add(int(part))
    return indices


def build_overrides(args) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Build forces dict {dst_field: literal_value} and
    field_remap dict {src_field: dst_field} from CLI args and profile.
    """
    forces: Dict[str, str] = {}
    field_remap: Dict[str, str] = {}

    if args.profile:
        with open(args.profile) as fh:
            profile = json.load(fh)
        forces.update(profile.get("forces", {}))
        field_remap.update(profile.get("field_remap", {}))

    for spec in args.force:
        if "=" not in spec:
            die(f"--force requires FIELD=VALUE, got: {spec!r}")
        k, v = spec.split("=", 1)
        forces[k.strip()] = v.strip()

    for spec in args.map:
        if "=" not in spec:
            die(f"--map requires SRC=DST, got: {spec!r}")
        src, dst = spec.split("=", 1)
        field_remap[src.strip()] = dst.strip()

    return forces, field_remap


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


# ── Interactive UI ────────────────────────────────────────────────────────────

def interactive_session(
    src_fmt: Type[RadioFormat],
    dst_fmt: Type[RadioFormat],
    forces: Dict[str, str],
    field_remap: Dict[str, str],
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Walk the user through each destination field, letting them choose:
      - auto  (keep computed value from canonical conversion)
      - =VAL  (force a constant value)
      - N     (remap from source field number N)
    """
    src_fields = src_fmt.user_fields()
    dst_fields = dst_fmt.user_fields()

    print()
    print("=" * 64)
    print(f"  Field mapping: {src_fmt.FORMAT_NAME}")
    print(f"            →  {dst_fmt.FORMAT_NAME}")
    print("=" * 64)
    print("For each destination field choose one of:")
    print("  <Enter>  keep auto-converted value")
    print("  =VALUE   force a constant (e.g. =H  =25000  =1)")
    print("  N        remap from source field N (listed below)")
    print("=" * 64)
    print()

    for i, sf in enumerate(src_fields, 1):
        print(f"  {i:2d}. [{sf.name}] {sf.description}")
    print()

    new_forces = dict(forces)
    new_remap  = dict(field_remap)

    for df in dst_fields:
        cur_force  = new_forces.get(df.name, "")
        cur_remap  = new_remap.get(df.name, "")
        cur_status = f"forced={cur_force!r}" if cur_force else (
                     f"remapped from [{cur_remap}]" if cur_remap else "auto")

        print(f"DST [{df.name}] — {df.description}")
        print(f"  default={df.default!r}  current={cur_status}")
        if df.choices:
            print(f"  valid values: {', '.join(df.choices)}")

        try:
            choice = input("  > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAborted.")
            sys.exit(0)

        if not choice:
            pass  # keep current
        elif choice.startswith("="):
            new_forces[df.name] = choice[1:]
            new_remap.pop(df.name, None)
        elif choice.isdigit():
            n = int(choice) - 1
            if 0 <= n < len(src_fields):
                new_remap[df.name] = src_fields[n].name
                new_forces.pop(df.name, None)
            else:
                print(f"  (out of range, keeping current)")
        else:
            print(f"  (unrecognised input, keeping current)")
        print()

    return new_forces, new_remap


# ── Core conversion logic ─────────────────────────────────────────────────────

def apply_field_remap(
    src_row: Dict,
    dst_row: Dict,
    field_remap: Dict[str, str],
    src_fmt: Type[RadioFormat],
    dst_fmt: Type[RadioFormat],
) -> Dict:
    """
    Apply field_remap overrides: for each dst_field mapped to a src_field,
    copy the raw source value into the destination row.
    This runs AFTER canonical conversion, so it can override specific fields.
    """
    src_field_names = {f.name for f in src_fmt.FIELDS}
    for dst_field, src_field in field_remap.items():
        if src_field in src_field_names and src_field in src_row:
            dst_row[dst_field] = src_row[src_field]
    return dst_row


def convert_channels(
    src_channels: List[Dict],
    src_fmt: Type[RadioFormat],
    dst_fmt: Type[RadioFormat],
    forces: Dict[str, str],
    field_remap: Dict[str, str],
    channel_range: Optional[set] = None,
) -> List[Dict]:
    dst_channels: List[Dict] = []

    for src_row in src_channels:
        idx = src_row.get("_index", len(dst_channels) + 1)

        # Apply --range filter: skip active channels outside range (keep empties)
        if channel_range and not src_row.get("_empty"):
            if idx not in channel_range:
                dst_channels.append(dst_fmt.empty_channel(len(dst_channels) + 1))
                continue

        if src_row.get("_empty"):
            dst_channels.append(dst_fmt.empty_channel(len(dst_channels) + 1))
            continue

        canonical: CanonicalChannel = src_fmt.to_canonical(src_row)
        dst_row = dst_fmt.from_canonical(canonical, len(dst_channels) + 1, forces)

        # Apply raw field remaps on top
        if field_remap:
            dst_row = apply_field_remap(src_row, dst_row, field_remap, src_fmt, dst_fmt)

        dst_channels.append(dst_row)

    return dst_channels


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    # ── Info-only modes ───────────────────────────────────────────────────────
    if args.list_formats:
        print("Available formats:\n")
        for fmt_id, fmt_cls in sorted(radios.REGISTRY.items()):
            max_ch = fmt_cls.MAX_CHANNELS or "unlimited"
            multi  = " (multi-file)" if fmt_cls.MULTI_FILE else ""
            print(f"  {fmt_id:10}  {fmt_cls.FORMAT_NAME}  [{max_ch} channels{multi}]")
        return 0

    if args.list_fields:
        fmt_id = args.list_fields
        if fmt_id not in radios.REGISTRY:
            die(f"Unknown format: {fmt_id!r}. Use --list-formats.")
        fmt = radios.REGISTRY[fmt_id]
        print(f"\nFields for {fmt.FORMAT_NAME}:\n")
        for fd in fmt.user_fields():
            choices_str = f"  [{', '.join(fd.choices)}]" if fd.choices else ""
            print(f"  {fd.name:20}  {fd.description}")
            if fd.choices:
                print(f"  {'':20}  values : {', '.join(fd.choices)}")
            print(f"  {'':20}  default: {fd.default!r}")
            print()
        return 0

    # ── Validate mandatory args ───────────────────────────────────────────────
    if not args.from_fmt:
        parser.print_help()
        return 0

    if not args.to_fmt:
        die("Destination format (TO) is required.")

    if args.from_fmt not in radios.REGISTRY:
        die(f"Unknown source format: {args.from_fmt!r}. Use --list-formats.")
    if args.to_fmt not in radios.REGISTRY:
        die(f"Unknown destination format: {args.to_fmt!r}. Use --list-formats.")

    src_fmt = radios.REGISTRY[args.from_fmt]
    dst_fmt = radios.REGISTRY[args.to_fmt]

    if not args.input:
        die("Input file(s) required (-i / --input).")
    if not args.dry_run and not args.output and not args.n76_split_groups:
        die("Output file required (-o) unless using --dry-run or --n76-split-groups.")

    # ── Build overrides ───────────────────────────────────────────────────────
    forces, field_remap = build_overrides(args)

    # ── Interactive configuration ─────────────────────────────────────────────
    if args.interactive:
        forces, field_remap = interactive_session(src_fmt, dst_fmt, forces, field_remap)

    # ── Save profile ──────────────────────────────────────────────────────────
    if args.save_profile:
        profile = {"forces": forces, "field_remap": field_remap}
        with open(args.save_profile, "w") as fh:
            json.dump(profile, fh, indent=2)
        print(f"Profile saved → {args.save_profile}")

    # ── Parse input ───────────────────────────────────────────────────────────
    src_channels: List[Dict] = []
    if src_fmt.MULTI_FILE or len(args.input) > 1:
        # vrn76 input: one or more group files
        src_channels = radios.REGISTRY[args.from_fmt].parse_groups(args.input) \
            if hasattr(src_fmt, "parse_groups") \
            else _parse_multi(src_fmt, args.input)
    else:
        src_channels = src_fmt.parse(args.input[0])

    active_count = sum(1 for c in src_channels if not c.get("_empty"))
    print(f"Read {len(src_channels)} channel slots ({active_count} active) "
          f"from {', '.join(args.input)}")

    # ── Apply range filter ────────────────────────────────────────────────────
    channel_range: Optional[set] = None
    if args.range:
        channel_range = parse_range(args.range, len(src_channels))
        print(f"Range filter: {len(channel_range)} indices selected")

    # ── Convert ───────────────────────────────────────────────────────────────
    dst_channels = convert_channels(
        src_channels, src_fmt, dst_fmt,
        forces, field_remap, channel_range,
    )

    dst_active = sum(1 for c in dst_channels if not c.get("_empty"))
    print(f"Converted: {dst_active} active channels → {dst_fmt.FORMAT_NAME}")

    # ── Dry run ───────────────────────────────────────────────────────────────
    if args.dry_run:
        print("\n[Dry run — first 5 active channels]\n")
        shown = 0
        for ch in dst_channels:
            if ch.get("_empty"):
                continue
            _print_channel(ch, dst_fmt)
            shown += 1
            if shown >= 5:
                break
        print("\nNo files written (dry run).")
        return 0

    # ── Write output ──────────────────────────────────────────────────────────
    if args.n76_split_groups and dst_fmt.MULTI_FILE:
        out_dir = Path(args.n76_split_groups)
        out_dir.mkdir(parents=True, exist_ok=True)
        pattern = str(out_dir / args.n76_group_pattern)
        written = dst_fmt.serialize_groups(dst_channels, pattern)
        for fp in written:
            n_active = sum(1 for c in _read_written_group(fp, dst_fmt) if not c.get("_empty"))
            print(f"  Wrote {fp}  ({n_active} active channels)")
        print(f"Done — {len(written)} group file(s) written.")

    elif dst_fmt.MULTI_FILE and args.output:
        # Single group output: take channels that fit in one group, offset by --n76-group-start
        g0 = (args.n76_group_start - 1) * radios.REGISTRY[args.to_fmt].CHANNELS_PER_FILE
        group_slice = dst_channels[g0: g0 + dst_fmt.CHANNELS_PER_FILE]
        dst_fmt.serialize(group_slice, args.output)
        n_active = sum(1 for c in group_slice if not c.get("_empty"))
        print(f"Wrote {args.output}  ({n_active} active / {len(group_slice)} slots)")

    else:
        dst_fmt.serialize(dst_channels, args.output)
        print(f"Wrote {args.output}  ({dst_active} active / {len(dst_channels)} slots)")

    return 0


# ── Utilities ─────────────────────────────────────────────────────────────────

def _parse_multi(fmt: Type[RadioFormat], filepaths: List[str]) -> List[Dict]:
    all_ch: List[Dict] = []
    for fp in filepaths:
        all_ch.extend(fmt.parse(fp))
    return all_ch


def _print_channel(ch: Dict, fmt: Type[RadioFormat]) -> None:
    """Pretty-print one channel's fields."""
    parts = []
    for fd in fmt.user_fields():
        val = ch.get(fd.name, "")
        if val:
            parts.append(f"{fd.name}={val!r}")
    print("  " + "  ".join(parts))


def _read_written_group(fp: str, fmt: Type[RadioFormat]) -> List[Dict]:
    try:
        return fmt.parse(fp)
    except Exception:
        return []


if __name__ == "__main__":
    sys.exit(main())
