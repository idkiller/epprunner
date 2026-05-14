from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any

from .models import CaseSpec
from .utils import ensure_dir


class EpjsonPatcher:
    SUPPORTED_OPTIONS = {
        "cooling_setpoint",
        "heating_setpoint",
        "chilled_water_supply_temp",
        "condenser_water_supply_temp",
        "ahu_cooling_supply_air_temp",
        "ahu_heating_supply_air_temp",
        "occupancy_ratio",
        "economizer_mode",
        "ahu_schedule_mode",
        "terminal_unit_schedule_mode",
        "hybrid_hvac_priority",
        "part_load_control",
        "high_efficiency_mode",
        "run_period",
    }

    def __init__(self, patch_map: dict[str, Any] | None = None):
        self.patch_map = patch_map or {}

    def prepare_case_input(self, base_epjson: str | Path, case: CaseSpec, output_root: str | Path) -> CaseSpec:
        case_dir = ensure_dir(Path(output_root) / "cases" / case.case_id)
        input_path = case_dir / "in.epJSON"
        shutil.copy2(base_epjson, input_path)
        with input_path.open("r", encoding="utf-8") as f:
            epjson = json.load(f)
        patched, skipped = self.apply_options(epjson, case.options)
        with input_path.open("w", encoding="utf-8") as f:
            json.dump(patched, f, ensure_ascii=False, indent=2)
        return CaseSpec(
            case_id=case.case_id,
            case_type=case.case_type,
            name=case.name,
            keywords=case.keywords,
            options=case.options,
            changed_options=case.changed_options,
            output_dir=case_dir,
            input_epjson_path=input_path,
            skipped_patches=skipped,
        )

    def apply_options(self, epjson: dict[str, Any], options: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        patched = copy.deepcopy(epjson)
        skipped: list[dict[str, Any]] = []
        for key, value in options.items():
            mapping = self.patch_map.get(key)
            if not mapping:
                skipped.append({"option": key, "value": value, "reason": "missing_patch_map"})
                continue
            try:
                self._apply_mapping(patched, mapping, value)
            except Exception as exc:
                skipped.append({"option": key, "value": value, "reason": str(exc)})
        return patched, skipped

    def _apply_mapping(self, epjson: dict[str, Any], mapping: dict[str, Any], value: Any) -> None:
        object_type = mapping["object_type"]
        object_names = mapping.get("object_names") or []
        field_path = mapping.get("field_path") or []
        strategy = mapping.get("strategy", "set_value")
        objects = epjson.get(object_type)
        if not isinstance(objects, dict):
            raise KeyError(f"object_type_not_found:{object_type}")
        names = object_names or list(objects)
        for object_name in names:
            if object_name not in objects:
                raise KeyError(f"object_name_not_found:{object_name}")
            target_parent, leaf = self._resolve_parent(objects[object_name], field_path)
            current = target_parent[leaf] if leaf is not None else objects[object_name]
            new_value = self._strategy_value(strategy, current, value)
            if leaf is None:
                objects[object_name] = new_value
            else:
                target_parent[leaf] = new_value

    def _resolve_parent(self, root: Any, field_path: list[Any]) -> tuple[Any, Any | None]:
        if not field_path:
            return root, None
        current = root
        for part in field_path[:-1]:
            current = current[part]
        return current, field_path[-1]

    def _strategy_value(self, strategy: str, current: Any, value: Any) -> Any:
        if strategy in {"set_value", "constant", "schedule_constant_value"}:
            return value
        if strategy == "scale_numeric":
            return float(current) * float(value)
        raise ValueError(f"unsupported_strategy:{strategy}")
