from typing import Annotated, Any

from pydantic import Field

RowsFrom = Annotated[
    int,
    Field(ge=1, description="First row to show; the answer says how many there are"),
]


class Rows:
    """Long lists are cut for the assistant, and the answer says what is left and how to get it."""

    def __init__(self, first: int | None, most: int, asked: int = 0) -> None:
        self.first = first or 1
        self.most = most
        self.asked = asked
        self.seen: dict[str, str] = {}
        self.next = 0

    def cut(self, name: str, rows: list[Any], most: int = 0) -> list[Any]:
        most = most or self.most
        total = len(rows)
        # A short result may be a smaller, newer snapshot than the last page.
        # Keep nested details intact when only their parent list is being paged.
        if total <= most and "." in name:
            return rows
        capped = bool(self.asked and total == self.asked)
        if total <= most and self.first == 1 and not capped:
            return rows
        part = rows[self.first - 1 : self.first - 1 + most]
        last = self.first - 1 + len(part)
        of = f"{total} or more" if capped else str(total)
        self.seen[name] = f"{self.first} to {last} of {of}" if part else f"none of {of}"
        if last < total and part:
            # The same answer can have different limits for its lists. Starting
            # at the largest boundary would skip rows in the shorter window.
            self.next = min(self.next or last + 1, last + 1)
        return part

    def told(self) -> dict[str, Any]:
        said: dict[str, Any] = {"rows_shown": self.seen} if self.seen else {}
        if self.next:
            said["more"] = f"Call again with rows_from={self.next} for the next rows."
        return said
