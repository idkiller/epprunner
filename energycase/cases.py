from __future__ import annotations

from typing import Any

from .models import CaseSpec
from .utils import slug


class CaseGenerator:
    def generate(self, config: dict[str, Any]) -> list[CaseSpec]:
        baseline = dict(config["baseline"])
        cases: list[CaseSpec] = [
            CaseSpec(
                case_id="BASELINE",
                case_type="baseline",
                name="baseline",
                keywords=["baseline"],
                options=dict(baseline),
                changed_options={},
            )
        ]
        cases.extend(self._single_variable_cases(config, baseline))
        cases.extend(self._operation_cases(config, baseline))
        cases.extend(self._weather_period_cases(config, baseline))
        return self._dedupe(cases)

    def _single_variable_cases(self, config: dict[str, Any], baseline: dict[str, Any]) -> list[CaseSpec]:
        cases = []
        for option, values in (config.get("single_variable_sensitivity") or {}).items():
            for value in values or []:
                options = dict(baseline)
                options[option] = value
                case_id = f"SENS_{slug(option)}_{slug(value)}"
                cases.append(
                    CaseSpec(
                        case_id=case_id,
                        case_type="sensitivity",
                        name=case_id,
                        keywords=["sensitivity", option, str(value)],
                        options=options,
                        changed_options={option: value},
                    )
                )
        return cases

    def _operation_cases(self, config: dict[str, Any], baseline: dict[str, Any]) -> list[CaseSpec]:
        cases = []
        for scenario in config.get("operation_scenarios") or []:
            changes = dict(scenario.get("changes") or {})
            options = {**baseline, **changes}
            scenario_id = scenario["id"]
            name = scenario.get("name", scenario_id)
            cases.append(
                CaseSpec(
                    case_id=f"OPS_{slug(scenario_id)}_{slug(name)}",
                    case_type="operation",
                    name=name,
                    keywords=list(scenario.get("keywords") or []) + ["operation", scenario_id, name],
                    options=options,
                    changed_options=changes,
                )
            )
        return cases

    def _weather_period_cases(self, config: dict[str, Any], baseline: dict[str, Any]) -> list[CaseSpec]:
        cases = []
        operations_by_name = {s.get("name"): s for s in config.get("operation_scenarios") or []}
        operations_by_id = {s.get("id"): s for s in config.get("operation_scenarios") or []}
        for scenario in config.get("weather_period_scenarios") or []:
            period = dict(scenario.get("period") or {})
            scenario_id = scenario["id"]
            name = scenario.get("name", scenario_id)
            for mode in scenario.get("recommended_operation_modes") or ["baseline"]:
                options = dict(baseline)
                changed: dict[str, Any] = {"run_period": period, "weather_operation_mode": mode}
                if mode != "baseline":
                    op = operations_by_name.get(mode) or operations_by_id.get(mode)
                    if op:
                        changes = dict(op.get("changes") or {})
                        options.update(changes)
                        changed.update(changes)
                options["run_period"] = period
                cases.append(
                    CaseSpec(
                        case_id=f"WTH_{slug(scenario_id)}_{slug(name)}_{slug(mode)}",
                        case_type="weather_period",
                        name=f"{name}_{mode}",
                        keywords=list(scenario.get("keywords") or []) + ["weather", "period", mode, scenario_id, name],
                        options=options,
                        changed_options=changed,
                    )
                )
        return cases

    def _dedupe(self, cases: list[CaseSpec]) -> list[CaseSpec]:
        seen: set[str] = set()
        unique = []
        for case in cases:
            if case.case_id in seen:
                continue
            seen.add(case.case_id)
            unique.append(case)
        return unique
