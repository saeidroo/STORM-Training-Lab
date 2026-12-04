"""Build a read-only Radar training dataset summary."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from training.dataset_builder import build_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Stage3 Radar dataset (read-only)")
    parser.add_argument("database", help="Path to storm_learning.sqlite3")
    parser.add_argument("--horizon", choices=("1h", "4h", "24h", "3d", "7d"), default="24h")
    parser.add_argument("--include-samples", action="store_true")
    parser.add_argument("--output", default="-", help="JSON output path, or - for stdout")
    args = parser.parse_args()
    result = build_dataset(args.database, args.horizon)
    if not args.include_samples:
        result = {k: v for k, v in result.items() if k != "rows"}
        result["sample_rows_omitted"] = True
    rendered = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    if args.output == "-":
        print(rendered)
    else:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered + "\n", encoding="utf-8")
        print(f"wrote {destination}")
    return 0 if result.get("status") == "ready" else 2


if __name__ == "__main__":
    raise SystemExit(main())
