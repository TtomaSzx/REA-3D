"""CLI for authoring and checking reconstruction manifests."""
import argparse
import json
from pathlib import Path

CONFIDENCE = {"observed", "documented", "inferred", "hypothetical", "unknown"}
KINDS = {"photo", "video", "manual", "drawing", "measurement", "cad", "other"}

def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ["manifest must be an object"]
    if data.get("schema_version") != "1.0":
        errors.append("schema_version must be 1.0")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        errors.append("name is required")
    scale = data.get("scale")
    if scale not in ("relative", "calibrated"):
        errors.append("scale must be relative or calibrated")
    refs = {}
    for category in ("evidence", "components", "dimensions"):
        entries = data.get(category)
        if not isinstance(entries, list):
            errors.append(f"{category} must be an array")
            continue
        for i, item in enumerate(entries):
            loc = f"{category}[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{loc} must be an object")
                continue
            key = item.get("id")
            if not isinstance(key, str) or not key.strip() or key in refs:
                errors.append(f"{loc}: missing or duplicate id")
            else:
                refs[key] = (category, item)
            if category == "evidence":
                if item.get("kind") not in KINDS or not isinstance(item.get("source"), str) or not item["source"].strip():
                    errors.append(f"{loc}: valid kind and source required")
            else:
                if not isinstance(item.get("name"), str) or not item["name"].strip():
                    errors.append(f"{loc}: name required")
                if item.get("confidence") not in CONFIDENCE:
                    errors.append(f"{loc}: invalid confidence")
                if not isinstance(item.get("evidence_ids"), list):
                    errors.append(f"{loc}: evidence_ids must be an array")
                if category == "dimensions":
                    val = item.get("value")
                    unit = item.get("unit")
                    if val is not None and (type(val) not in (int, float) or not 0 < val < float("inf")):
                        errors.append(f"{loc}: value must be positive and finite or null")
                    if item.get("confidence") == "unknown" and val is not None:
                        errors.append(f"{loc}: unknown dimension requires null")
                    if val is not None and unit not in ("mm", "relative"):
                        errors.append(f"{loc}: numeric value requires mm or relative unit")
                    if scale == "relative" and unit == "mm" and val is not None:
                        errors.append(f"{loc}: relative project cannot assert mm dimensions")
    for key, (category, item) in refs.items():
        if category == "evidence":
            continue
        ids = item.get("evidence_ids")
        if not isinstance(ids, list):
            continue
        if any(not isinstance(i, str) or i not in refs or refs[i][0] != "evidence" for i in ids):
            errors.append(f"{key}: invalid evidence reference")
        if item.get("confidence") in ("observed", "documented") and not ids:
            errors.append(f"{key}: observed/documented item requires evidence")
        if category == "components" and item.get("parent_id") is not None:
            parent = item["parent_id"]
            if not isinstance(parent, str) or parent not in refs or refs[parent][0] != "components":
                errors.append(f"{key}: invalid parent")
            else:
                seen = {key}
                while isinstance(parent, str) and parent in refs and refs[parent][0] == "components":
                    if parent in seen:
                        errors.append(f"{key}: assembly cycle")
                        break
                    seen.add(parent)
                    parent = refs[parent][1].get("parent_id")
    if scale == "calibrated":
        if not any(c == "evidence" and e.get("kind") == "measurement" for c, e in refs.values()):
            errors.append("calibrated scale requires measurement evidence")
    return errors

def main(argv=None):
    parser = argparse.ArgumentParser(prog="rea3d")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("directory", type=Path)
    init.add_argument("--name", required=True)
    for cmd in ("validate", "report"):
        sub.add_parser(cmd).add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            args.directory.mkdir(parents=True, exist_ok=True)
            path = args.directory / "project.json"
            data = {"schema_version": "1.0", "name": args.name, "scale": "relative", "evidence": [], "components": [], "dimensions": []}
            if validate(data):
                raise ValueError("invalid project name")
            with path.open("x", encoding="utf-8") as out:
                json.dump(data, out, indent=2, ensure_ascii=False)
                out.write("\n")
            print(path)
            return 0
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        errors = validate(data)
        if errors:
            for error in errors:
                print(f"ERROR: {error}")
            return 1
        if args.command == "validate":
            print("Manifest valid (structural checks only).")
        else:
            print(f"{data['name']} | scale: {data['scale']}")
            for category in ("evidence", "components", "dimensions"):
                print(f"{category}: {len(data[category])}")
                if category != "evidence":
                    for confidence in sorted(CONFIDENCE):
                        print(f"  {confidence}: {sum(x['confidence'] == confidence for x in data[category])}")
            print("This report does not establish geometric or manufacturing accuracy.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
