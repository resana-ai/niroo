import json
import sys
from pathlib import Path

BLOCKING = frozenset({"error", "warning"})


def findings(folder: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(folder.glob("*.sarif")):
        for run in json.loads(path.read_text())["runs"]:
            rules = {r["id"]: r for r in run.get("tool", {}).get("driver", {}).get("rules", [])}
            for result in run.get("results", []):
                rule_id = result.get("ruleId", "")
                default = rules.get(rule_id, {}).get("defaultConfiguration", {})
                level = result.get("level") or default.get("level", "warning")
                if level not in BLOCKING:
                    continue
                where = result.get("locations", [{}])[0].get("physicalLocation", {})
                uri = where.get("artifactLocation", {}).get("uri", "?")
                line = where.get("region", {}).get("startLine", 0)
                found.append(f"{level} {rule_id} {uri}:{line} {result['message']['text']}")
    return found


def main() -> int:
    found = findings(Path(sys.argv[1]))
    print("\n".join(found) if found else "No error or warning findings")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
