from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class ConfigLoader:
    REQUIRED_KEYS = {
        "project_name",
        "energyplus_exe",
        "base_epjson",
        "epw_file",
        "output_root",
        "sqlite_db",
        "max_workers",
        "baseline",
        "single_variable_sensitivity",
        "operation_scenarios",
        "weather_period_scenarios",
    }

    def load(self, path: str | Path) -> dict[str, Any]:
        path = Path(path)
        with path.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        missing = sorted(self.REQUIRED_KEYS - set(config))
        if missing:
            raise ValueError(f"Missing required config keys: {', '.join(missing)}")
        config["_config_path"] = str(path.resolve())
        self._normalize_paths(config, path.parent)
        return config

    def _normalize_paths(self, config: dict[str, Any], base_dir: Path) -> None:
        for key in ("base_epjson", "epw_file", "output_root", "sqlite_db"):
            value = Path(config[key])
            if not value.is_absolute():
                value = (base_dir / value).resolve()
            config[key] = str(value)
