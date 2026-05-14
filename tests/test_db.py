from energycase.db import SQLiteRepository
from energycase.models import CaseSpec


def test_schema_and_case_metadata_save(tmp_path):
    repo = SQLiteRepository(tmp_path / "results.sqlite")
    repo.init_schema()
    project_id = repo.create_project({"project_name": "p", "base_epjson": "b", "epw_file": "w"})
    repo.upsert_case(project_id, CaseSpec("BASELINE", "baseline", "baseline", ["baseline"], {"a": 1}, {}))

    rows = repo.list_cases()

    assert rows[0]["case_id"] == "BASELINE"
    assert rows[0]["status"] == "PENDING"


def test_search_by_changed_option_and_metric(tmp_path):
    repo = SQLiteRepository(tmp_path / "results.sqlite")
    repo.init_schema()
    project_id = repo.create_project({"project_name": "p", "base_epjson": "b", "epw_file": "w"})
    repo.upsert_case(project_id, CaseSpec("SENS_cooling_setpoint_28", "sensitivity", "n", [], {"cooling_setpoint": 28}, {"cooling_setpoint": 28}))
    repo.insert_summary([("SENS_cooling_setpoint_28", "peak_electricity", "10", "J")])

    assert len(repo.search(changed_option="cooling_setpoint")) == 1
    assert len(repo.search(metric="peak_electricity")) == 1
