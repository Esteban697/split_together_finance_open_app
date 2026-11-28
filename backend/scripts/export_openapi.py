"""Export or verify the committed OpenAPI contract.

Usage (from backend/, with settings env available):
    uv run python -m scripts.export_openapi
    uv run python -m scripts.export_openapi --check
"""

import argparse
import json
import sys
from pathlib import Path

from app.main import app

DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the SplitTogether OpenAPI contract.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Fail if the committed contract differs from the generated one.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output path (defaults to docs/openapi.json).",
    )
    args = parser.parse_args()

    rendered = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"

    if args.check:
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != rendered:
            print(f"OpenAPI contract is stale: {args.output}", file=sys.stderr)
            print("Run: uv run python -m scripts.export_openapi", file=sys.stderr)
            raise SystemExit(1)
        print("OpenAPI contract is up to date.")
        return

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
