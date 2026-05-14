from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from .db import SQLiteRepository
from .summary import SummaryCalculator


class ResultIngestor:
    def __init__(self, repository: SQLiteRepository, summary_rules: dict[str, Any] | None = None, batch_size: int = 1000):
        self.repository = repository
        self.summary = SummaryCalculator(summary_rules)
        self.batch_size = batch_size

    def ingest_case(self, case_id: str, output_dir: str | Path) -> None:
        csv_path = Path(output_dir) / "eplusout.csv"
        if not csv_path.exists():
            self.repository.add_log(case_id, "WARNING", f"eplusout.csv not found: {csv_path}")
            return
        self.repository.clear_outputs(case_id)
        all_rows: list[dict[str, Any]] = []
        batch: list[tuple[str, str, str | None, str | None, str | None, float]] = []
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or "Date/Time" not in reader.fieldnames:
                self.repository.add_log(case_id, "WARNING", "eplusout.csv has no Date/Time column")
                return
            for record in reader:
                timestamp = (record.get("Date/Time") or "").strip()
                for output_name, raw in record.items():
                    if output_name == "Date/Time":
                        continue
                    try:
                        value = float(raw)
                    except (TypeError, ValueError):
                        self.repository.add_log(case_id, "WARNING", f"Non-numeric CSV value for {output_name}: {raw}")
                        continue
                    row = {
                        "case_id": case_id,
                        "output_name": output_name,
                        "output_type": None,
                        "unit": None,
                        "timestamp": timestamp,
                        "value": value,
                    }
                    all_rows.append(row)
                    batch.append((case_id, output_name, None, None, timestamp, value))
                    if len(batch) >= self.batch_size:
                        self.repository.insert_outputs(batch)
                        batch.clear()
        if batch:
            self.repository.insert_outputs(batch)
        summary_rows = [(case_id, metric, value, unit) for metric, value, unit in self.summary.calculate(all_rows)]
        if summary_rows:
            self.repository.insert_summary(summary_rows)
