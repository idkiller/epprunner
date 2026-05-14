from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .models import CaseSpec
from .utils import json_dumps, utc_now


class SQLiteRepository:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)

    def connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  project_name TEXT NOT NULL,
                  base_epjson_path TEXT NOT NULL,
                  epw_file_path TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cases (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  project_id INTEGER NOT NULL,
                  case_id TEXT NOT NULL UNIQUE,
                  case_type TEXT NOT NULL,
                  name TEXT NOT NULL,
                  keywords_json TEXT NOT NULL,
                  options_json TEXT NOT NULL,
                  changed_options_json TEXT NOT NULL,
                  skipped_patches_json TEXT NOT NULL,
                  input_epjson_path TEXT,
                  output_dir TEXT,
                  status TEXT NOT NULL,
                  started_at TEXT,
                  finished_at TEXT,
                  error_message TEXT,
                  FOREIGN KEY(project_id) REFERENCES projects(id)
                );
                CREATE TABLE IF NOT EXISTS case_outputs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  case_id TEXT NOT NULL,
                  output_name TEXT NOT NULL,
                  output_type TEXT,
                  unit TEXT,
                  timestamp TEXT,
                  value REAL
                );
                CREATE TABLE IF NOT EXISTS case_summary (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  case_id TEXT NOT NULL,
                  metric_name TEXT NOT NULL,
                  metric_value TEXT NOT NULL,
                  unit TEXT
                );
                CREATE TABLE IF NOT EXISTS run_logs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  case_id TEXT NOT NULL,
                  log_type TEXT NOT NULL,
                  message TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_cases_case_type ON cases(case_type);
                CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);
                CREATE INDEX IF NOT EXISTS idx_outputs_case_name ON case_outputs(case_id, output_name);
                CREATE INDEX IF NOT EXISTS idx_summary_case_metric ON case_summary(case_id, metric_name);
                """
            )

    def create_project(self, config: dict[str, Any]) -> int:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT id FROM projects WHERE project_name=? AND base_epjson_path=? AND epw_file_path=? ORDER BY id DESC LIMIT 1",
                (config["project_name"], config["base_epjson"], config["epw_file"]),
            ).fetchone()
            if row:
                return int(row["id"])
            cur = conn.execute(
                "INSERT INTO projects(project_name, base_epjson_path, epw_file_path, created_at) VALUES (?, ?, ?, ?)",
                (config["project_name"], config["base_epjson"], config["epw_file"], utc_now()),
            )
            return int(cur.lastrowid)

    def upsert_case(self, project_id: int, case: CaseSpec, status: str = "PENDING") -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO cases(project_id, case_id, case_type, name, keywords_json, options_json,
                  changed_options_json, skipped_patches_json, input_epjson_path, output_dir, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(case_id) DO UPDATE SET
                  project_id=excluded.project_id,
                  case_type=excluded.case_type,
                  name=excluded.name,
                  keywords_json=excluded.keywords_json,
                  options_json=excluded.options_json,
                  changed_options_json=excluded.changed_options_json,
                  skipped_patches_json=excluded.skipped_patches_json,
                  input_epjson_path=excluded.input_epjson_path,
                  output_dir=excluded.output_dir
                """,
                (
                    project_id,
                    case.case_id,
                    case.case_type,
                    case.name,
                    json_dumps(case.keywords),
                    json_dumps(case.options),
                    json_dumps(case.changed_options),
                    json_dumps(case.skipped_patches),
                    str(case.input_epjson_path) if case.input_epjson_path else None,
                    str(case.output_dir) if case.output_dir else None,
                    status,
                ),
            )

    def get_case_status(self, case_id: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT status FROM cases WHERE case_id=?", (case_id,)).fetchone()
            return row["status"] if row else None

    def update_case_status(self, case_id: str, status: str, error_message: str | None = None) -> None:
        fields = []
        if status == "RUNNING":
            fields.append("started_at=?")
        if status in {"SUCCESS", "FAILED", "SKIPPED"}:
            fields.append("finished_at=?")
        fields.append("status=?")
        fields.append("error_message=?")
        params: list[Any] = []
        if status == "RUNNING":
            params.append(utc_now())
        if status in {"SUCCESS", "FAILED", "SKIPPED"}:
            params.append(utc_now())
        params.extend([status, error_message, case_id])
        with self.connect() as conn:
            conn.execute(f"UPDATE cases SET {', '.join(fields)} WHERE case_id=?", params)

    def add_log(self, case_id: str, log_type: str, message: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO run_logs(case_id, log_type, message, created_at) VALUES (?, ?, ?, ?)",
                (case_id, log_type, message, utc_now()),
            )

    def clear_outputs(self, case_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM case_outputs WHERE case_id=?", (case_id,))
            conn.execute("DELETE FROM case_summary WHERE case_id=?", (case_id,))

    def insert_outputs(self, rows: Iterable[tuple[str, str, str | None, str | None, str | None, float]]) -> None:
        with self.connect() as conn:
            conn.executemany(
                "INSERT INTO case_outputs(case_id, output_name, output_type, unit, timestamp, value) VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )

    def insert_summary(self, rows: Iterable[tuple[str, str, str, str | None]]) -> None:
        with self.connect() as conn:
            conn.executemany(
                "INSERT INTO case_summary(case_id, metric_name, metric_value, unit) VALUES (?, ?, ?, ?)",
                rows,
            )

    def list_cases(self) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return list(conn.execute("SELECT case_id, case_type, name, status, output_dir FROM cases ORDER BY case_id"))

    def show_case(self, case_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            case = conn.execute("SELECT * FROM cases WHERE case_id=?", (case_id,)).fetchone()
            if not case:
                return None
            summaries = list(conn.execute("SELECT metric_name, metric_value, unit FROM case_summary WHERE case_id=? ORDER BY metric_name", (case_id,)))
            logs = list(conn.execute("SELECT log_type, message, created_at FROM run_logs WHERE case_id=? ORDER BY id DESC LIMIT 20", (case_id,)))
            return {"case": dict(case), "summary": [dict(r) for r in summaries], "logs": [dict(r) for r in logs]}

    def search(self, keyword: str | None = None, case_type: str | None = None, changed_option: str | None = None, metric: str | None = None) -> list[sqlite3.Row]:
        sql = "SELECT DISTINCT c.case_id, c.case_type, c.name, c.status FROM cases c"
        params: list[Any] = []
        where = []
        if metric:
            sql += " JOIN case_summary s ON s.case_id = c.case_id"
            where.append("s.metric_name = ?")
            params.append(metric)
        if keyword:
            where.append("(c.case_id LIKE ? OR c.name LIKE ? OR c.keywords_json LIKE ?)")
            like = f"%{keyword}%"
            params.extend([like, like, like])
        if case_type:
            where.append("c.case_type = ?")
            params.append(case_type)
        if changed_option:
            where.append("c.changed_options_json LIKE ?")
            params.append(f"%\"{changed_option}\"%")
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY c.case_id"
        with self.connect() as conn:
            return list(conn.execute(sql, params))
