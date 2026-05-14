import json

from energycase.models import CaseSpec
from energycase.patcher import EpjsonPatcher


def test_patch_map_based_modification():
    epjson = {"Schedule:Compact": {"CLG-SETP-SCH": {"data": 26}}}
    patcher = EpjsonPatcher(
        {"cooling_setpoint": {"object_type": "Schedule:Compact", "object_names": ["CLG-SETP-SCH"], "field_path": ["data"]}}
    )

    patched, skipped = patcher.apply_options(epjson, {"cooling_setpoint": 28})

    assert skipped == []
    assert patched["Schedule:Compact"]["CLG-SETP-SCH"]["data"] == 28
    assert epjson["Schedule:Compact"]["CLG-SETP-SCH"]["data"] == 26


def test_missing_patch_map_is_skipped():
    patched, skipped = EpjsonPatcher({}).apply_options({}, {"cooling_setpoint": 28})

    assert patched == {}
    assert skipped[0]["reason"] == "missing_patch_map"


def test_prepare_case_input_copies_original(tmp_path):
    base = tmp_path / "base.epJSON"
    base.write_text(json.dumps({"Schedule:Compact": {"CLG-SETP-SCH": {"data": 26}}}), encoding="utf-8")
    case = CaseSpec("SENS_cooling_setpoint_28", "sensitivity", "n", [], {"cooling_setpoint": 28}, {"cooling_setpoint": 28})
    patcher = EpjsonPatcher(
        {"cooling_setpoint": {"object_type": "Schedule:Compact", "object_names": ["CLG-SETP-SCH"], "field_path": ["data"]}}
    )

    prepared = patcher.prepare_case_input(base, case, tmp_path / "out")

    assert prepared.input_epjson_path.exists()
    assert json.loads(base.read_text(encoding="utf-8"))["Schedule:Compact"]["CLG-SETP-SCH"]["data"] == 26
    assert json.loads(prepared.input_epjson_path.read_text(encoding="utf-8"))["Schedule:Compact"]["CLG-SETP-SCH"]["data"] == 28
