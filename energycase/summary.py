from __future__ import annotations

from collections import defaultdict
from typing import Any


DEFAULT_SUMMARY_RULES = {
    "total_electricity": {"match_keywords": ["Electricity:Facility"], "aggregation": "sum", "unit": "J"},
    "peak_electricity": {"match_keywords": ["Electricity:Facility"], "aggregation": "max", "unit": "J"},
    "peak_electricity_time": {"match_keywords": ["Electricity:Facility"], "aggregation": "max_time", "unit": None},
    "avg_zone_temperature": {"match_keywords": ["Zone Mean Air Temperature"], "aggregation": "avg", "unit": "C"},
    "max_zone_temperature": {"match_keywords": ["Zone Mean Air Temperature"], "aggregation": "max", "unit": "C"},
    "min_zone_temperature": {"match_keywords": ["Zone Mean Air Temperature"], "aggregation": "min", "unit": "C"},
    "total_cooling_energy": {"match_keywords": ["Cooling", "Energy"], "aggregation": "sum", "unit": "J"},
    "total_heating_energy": {"match_keywords": ["Heating", "Energy"], "aggregation": "sum", "unit": "J"},
    "total_fan_energy": {"match_keywords": ["Fan", "Energy"], "aggregation": "sum", "unit": "J"},
    "total_pump_energy": {"match_keywords": ["Pump", "Energy"], "aggregation": "sum", "unit": "J"},
    "total_chiller_energy": {"match_keywords": ["Chiller", "Energy"], "aggregation": "sum", "unit": "J"},
}


class SummaryCalculator:
    def __init__(self, rules: dict[str, Any] | None = None):
        self.rules = rules or DEFAULT_SUMMARY_RULES

    def calculate(self, output_rows: list[dict[str, Any]]) -> list[tuple[str, str, str | None]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in output_rows:
            for metric, rule in self.rules.items():
                keywords = rule.get("match_keywords") or []
                if all(keyword.lower() in row["output_name"].lower() for keyword in keywords):
                    grouped[metric].append(row)
        result = []
        for metric, rows in grouped.items():
            rule = self.rules[metric]
            agg = rule.get("aggregation", "sum")
            values = [r for r in rows if isinstance(r.get("value"), (int, float))]
            if not values:
                continue
            if agg == "sum":
                metric_value = sum(float(r["value"]) for r in values)
            elif agg == "max":
                metric_value = max(float(r["value"]) for r in values)
            elif agg == "min":
                metric_value = min(float(r["value"]) for r in values)
            elif agg in {"avg", "mean"}:
                metric_value = sum(float(r["value"]) for r in values) / len(values)
            elif agg == "max_time":
                metric_value = max(values, key=lambda r: float(r["value"])).get("timestamp")
            else:
                continue
            result.append((metric, str(metric_value), rule.get("unit")))
        return result
