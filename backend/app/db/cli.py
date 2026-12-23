from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.core.config import Settings
from app.db.operations import (
    backup_database,
    generate_datasets,
    restore_database,
    seed_database,
    validate_database,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Company AI Phase 3 database operations")
    subparsers = parser.add_subparsers(dest="command", required=True)
    generate_parser = subparsers.add_parser("generate-datasets")
    generate_parser.add_argument("--overwrite", action="store_true")
    subparsers.add_parser("seed")
    subparsers.add_parser("validate")
    subparsers.add_parser("backup")
    restore_parser = subparsers.add_parser("restore")
    restore_parser.add_argument("backup", type=Path)
    restore_parser.add_argument("destination", type=Path)
    restore_parser.add_argument("--overwrite", action="store_true")
    arguments = parser.parse_args()
    settings = Settings()
    try:
        if arguments.command == "generate-datasets":
            result = generate_datasets(settings, arguments.overwrite)
        elif arguments.command == "seed":
            result = seed_database(settings)
        elif arguments.command == "validate":
            result = validate_database(settings)
        elif arguments.command == "backup":
            result = {"backup": str(backup_database(settings))}
        else:
            result = {
                "restored_to": str(
                    restore_database(arguments.backup, arguments.destination, arguments.overwrite)
                )
            }
    except (FileExistsError, FileNotFoundError, RuntimeError, ValueError) as error:
        print(f"Database operation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())