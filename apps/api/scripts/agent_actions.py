"""Write docs/agent-actions.md and the tool list of deploy/resana/product.yaml."""

import re
from pathlib import Path

from niroo_api.mcp import CLASSES
from niroo_api.mcp.coverage import document

ROOT = Path(__file__).parents[3]


def main() -> None:
    (ROOT / "docs" / "agent-actions.md").write_text(document(), encoding="utf-8")
    product = ROOT / "deploy" / "resana" / "product.yaml"
    rows = "".join(f"  {name}: {kind}\n" for name, kind in CLASSES.items())
    text = product.read_text(encoding="utf-8")
    product.write_text(re.sub(r"(?m)^tools:\n(?:  .*\n)+", f"tools:\n{rows}", text), "utf-8")


if __name__ == "__main__":
    main()
