from energycase.db import SQLiteRepository
from energycase.ingest import ResultIngestor


def test_csv_ingest_long_format_and_summary(tmp_path):
    out = tmp_path / "case"
    out.mkdir()
    (out / "eplusout.csv").write_text(
        "Date/Time,Zone Mean Air Temperature,Electricity:Facility\n"
        "01/01 01:00:00,21.3,10\n"
        "01/01 02:00:00,22.7,15\n",
        encoding="utf-8",
    )
    repo = SQLiteRepository(tmp_path / "results.sqlite")
    repo.init_schema()

    ResultIngestor(repo).ingest_case("BASELINE", out)

    with repo.connect() as conn:
        output_count = conn.execute("SELECT COUNT(*) AS c FROM case_outputs").fetchone()["c"]
        summaries = {r["metric_name"]: r["metric_value"] for r in conn.execute("SELECT metric_name, metric_value FROM case_summary")}

    assert output_count == 4
    assert summaries["total_electricity"] == "25.0"
    assert summaries["peak_electricity"] == "15.0"
    assert summaries["avg_zone_temperature"] == "22.0"
