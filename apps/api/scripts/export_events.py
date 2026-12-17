import json
import sys
from pathlib import Path

from niroo_common.contracts import PUBLIC, schema


def main() -> None:
    target = (
        Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[3] / "contracts/events"
    )
    target.mkdir(parents=True, exist_ok=True)
    for event_type in sorted(PUBLIC):
        text = json.dumps(schema(event_type), ensure_ascii=False, indent=2, sort_keys=True)
        (target / f"{event_type}.json").write_text(text + "\n")


main()
