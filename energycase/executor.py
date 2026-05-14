from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from .cases import CaseGenerator
from .db import SQLiteRepository
from .ingest import ResultIngestor
from .models import CaseSpec
from .patcher import EpjsonPatcher
from .runner import EnergyPlusRunner


def _run_energyplus_job(case_id: str, input_epjson_path: str, output_dir: str, energyplus_exe: str, epw_file: str) -> dict[str, Any]:
    result = EnergyPlusRunner(energyplus_exe, epw_file).run(input_epjson_path, output_dir)
    err_path = Path(output_dir) / "eplusout.err"
    err_text = err_path.read_text(encoding="utf-8", errors="replace") if err_path.exists() else ""
    result.update({"case_id": case_id, "output_dir": output_dir, "err_text": err_text})
    return result


class JobExecutor:
    def __init__(self, config: dict[str, Any], repository: SQLiteRepository):
        self.config = config
        self.repository = repository

    def run(self, force: bool = False) -> None:
        self.repository.init_schema()
        project_id = self.repository.create_project(self.config)
        patcher = EpjsonPatcher(self.config.get("patch_map"))
        prepared_cases: list[CaseSpec] = []
        for case in CaseGenerator().generate(self.config):
            status = self.repository.get_case_status(case.case_id)
            if status == "SUCCESS" and not force:
                self.repository.add_log(case.case_id, "SKIPPED", "Already SUCCESS; use --force to rerun")
                continue
            prepared = patcher.prepare_case_input(self.config["base_epjson"], case, self.config["output_root"])
            self.repository.upsert_case(project_id, prepared, status="PENDING")
            prepared_cases.append(prepared)

        max_workers = max(1, int(self.config.get("max_workers", 1)))
        with ProcessPoolExecutor(max_workers=max_workers) as pool:
            futures = {}
            for case in prepared_cases:
                assert case.input_epjson_path and case.output_dir
                self.repository.update_case_status(case.case_id, "RUNNING")
                future = pool.submit(
                    _run_energyplus_job,
                    case.case_id,
                    str(case.input_epjson_path),
                    str(case.output_dir),
                    self.config["energyplus_exe"],
                    self.config["epw_file"],
                )
                futures[future] = case
            for future in as_completed(futures):
                case = futures[future]
                try:
                    result = future.result()
                    self.repository.add_log(case.case_id, "STDOUT", str(result.get("stdout_path")))
                    self.repository.add_log(case.case_id, "STDERR", str(result.get("stderr_path")))
                    if result.get("err_text"):
                        self.repository.add_log(case.case_id, "EPLUS_ERR", self._summarize_err(result["err_text"]))
                    if result["returncode"] != 0:
                        self.repository.update_case_status(case.case_id, "FAILED", result.get("stderr") or f"EnergyPlus failed: {result['returncode']}")
                        continue
                    ResultIngestor(self.repository, self.config.get("summary_rules")).ingest_case(case.case_id, case.output_dir or "")
                    self.repository.update_case_status(case.case_id, "SUCCESS")
                except Exception as exc:
                    self.repository.update_case_status(case.case_id, "FAILED", str(exc))
                    self.repository.add_log(case.case_id, "ERROR", str(exc))

    def _summarize_err(self, text: str) -> str:
        lines = [line.strip() for line in text.splitlines() if "warning" in line.lower() or "error" in line.lower()]
        return "\n".join(lines[:200]) if lines else text[:4000]
