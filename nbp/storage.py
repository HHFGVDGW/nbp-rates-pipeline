import json
from pathlib import Path

from nbp.config import RAW_DIR


def write_raw(tables: list[dict], raw_dir: Path = RAW_DIR) -> int:
    changed = 0
    for table in tables:
        day = table["effectiveDate"]
        path = raw_dir / day[:4] / f"{day}.json"
        content = json.dumps(table, ensure_ascii=False, indent=1) + "\n"
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        changed += 1
    return changed


def read_raw(raw_dir: Path = RAW_DIR) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(raw_dir.glob("*/*.json"))]
