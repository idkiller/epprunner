from energycase.cases import CaseGenerator


def test_case_generator_creates_required_case_types():
    config = {
        "baseline": {"cooling_setpoint": 26, "heating_setpoint": 20},
        "single_variable_sensitivity": {"cooling_setpoint": [24, 28]},
        "operation_scenarios": [
            {"id": "S02", "name": "cooling_saving", "keywords": ["saving"], "changes": {"cooling_setpoint": 28}}
        ],
        "weather_period_scenarios": [
            {
                "id": "W03",
                "name": "heatwave_week",
                "keywords": ["heatwave"],
                "period": {"begin_month": 8, "begin_day": 1, "end_month": 8, "end_day": 7},
                "recommended_operation_modes": ["baseline", "cooling_saving"],
            }
        ],
    }

    cases = CaseGenerator().generate(config)
    ids = {case.case_id for case in cases}

    assert "BASELINE" in ids
    assert "SENS_cooling_setpoint_28" in ids
    assert "OPS_S02_cooling_saving" in ids
    assert "WTH_W03_heatwave_week_baseline" in ids
    assert "WTH_W03_heatwave_week_cooling_saving" in ids
    assert next(c for c in cases if c.case_id == "SENS_cooling_setpoint_24").changed_options == {"cooling_setpoint": 24}
