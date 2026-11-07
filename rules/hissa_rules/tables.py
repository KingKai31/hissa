"""Rule tables (data) loaded from rules/tables/*.yaml."""
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, ConfigDict

TABLE_DIR = Path(__file__).resolve().parent.parent / "tables"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    effective_from: date
    effective_to: Optional[date] = None
    citation: str
    text: str
    signed_off: bool
    params: dict[str, Any] = {}

    def in_force(self, on: date) -> bool:
        return self.effective_from <= on and (self.effective_to is None or on <= self.effective_to)


@lru_cache(maxsize=1)
def load_tables() -> dict[str, Rule]:
    rules: dict[str, Rule] = {}
    for f in sorted(TABLE_DIR.glob("*.yaml")):
        for row in yaml.safe_load(f.read_text(encoding="utf-8")):
            r = Rule(**row)
            if r.id in rules:
                raise ValueError(f"duplicate rule id {r.id}")
            rules[r.id] = r
    return rules
