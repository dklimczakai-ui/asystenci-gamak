"""Read-only test wszystkich połączeń Meta, bez publikacji."""

from __future__ import annotations

import json
import sys

from meta_client import MetaConfigError, MetaGraphClient


def main() -> int:
    try:
        client = MetaGraphClient.from_disk()
    except MetaConfigError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1

    try:
        results = [client.validate_profile(slug) for slug in sorted(client.profiles)]
    finally:
        client.close()

    ok = all(
        item["facebook"].get("ok")
        and (
            not item["instagram"].get("configured")
            or item["instagram"].get("ok")
        )
        for item in results
    )
    print(json.dumps({"ok": ok, "profiles": results}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

