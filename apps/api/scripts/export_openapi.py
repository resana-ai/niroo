import json
import sys
from pathlib import Path

from niroo_api.main import create_app
from niroo_api.settings import Settings


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1] / "openapi.json"
    spec = create_app(Settings()).openapi()
    target.write_text(json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


main()
