from pathlib import Path

import pytest
import yaml

from energycase.config import ConfigLoader


def minimal_config(tmp_path: Path) -> dict:
    return {
        "project_name": "p",
        "energyplus_exe": "energyplus",
        "base_epjson": "model.epJSON",
        "epw_file": "weather.epw",
        "output_root": "out",
        "sqlite_db": "out/results.sqlite",
        "max_workers": 1,
        "baseline": {"cooling_setpoint": 26},
        "single_variable_sensitivity": {},
        "operation_scenarios": [],
        "weather_period_scenarios": [],
    }


def test_config_loading_normalizes_paths(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(minimal_config(tmp_path)), encoding="utf-8")

    config = ConfigLoader().load(path)

    assert config["project_name"] == "p"
    assert Path(config["base_epjson"]).is_absolute()
    assert Path(config["sqlite_db"]).is_absolute()


def test_config_missing_required_key(tmp_path):
    data = minimal_config(tmp_path)
    data.pop("baseline")
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(ValueError, match="baseline"):
        ConfigLoader().load(path)
