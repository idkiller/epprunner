from energycase.runner import EnergyPlusRunner


def test_energyplus_runner_uses_subprocess_mock(tmp_path, monkeypatch):
    calls = []

    class Result:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(cmd, cwd, capture_output, text):
        calls.append({"cmd": cmd, "cwd": cwd, "capture_output": capture_output, "text": text})
        return Result()

    monkeypatch.setattr("subprocess.run", fake_run)
    input_path = tmp_path / "in.epJSON"
    input_path.write_text("{}", encoding="utf-8")
    out = tmp_path / "out"

    result = EnergyPlusRunner("energyplus", "weather.epw").run(input_path, out)

    assert result["returncode"] == 0
    assert calls[0]["cmd"] == ["energyplus", "-w", "weather.epw", "-d", str(out), str(input_path)]
    assert (out / "energyplus.stdout.log").read_text(encoding="utf-8") == "ok"
