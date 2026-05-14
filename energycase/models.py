from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CaseSpec:
    case_id: str
    case_type: str
    name: str
    keywords: list[str]
    options: dict[str, Any]
    changed_options: dict[str, Any]
    output_dir: Path | None = None
    input_epjson_path: Path | None = None
    skipped_patches: list[dict[str, Any]] = field(default_factory=list)
