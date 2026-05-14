from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any


class EnergyPlusRunner:
    def __init__(self, energyplus_exe: str, epw_file: str):
        self.energyplus_exe = energyplus_exe
        self.epw_file = epw_file

    def run(self, input_epjson_path: str | Path, output_dir: str | Path) -> dict[str, Any]:
        input_epjson_path = Path(input_epjson_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        stdout_path = output_dir / "energyplus.stdout.log"
        stderr_path = output_dir / "energyplus.stderr.log"
        cmd = [self.energyplus_exe, "-w", self.epw_file, "-d", str(output_dir), str(input_epjson_path)]
        proc = subprocess.run(cmd, cwd=output_dir, capture_output=True, text=True)
        stdout_path.write_text(proc.stdout or "", encoding="utf-8")
        stderr_path.write_text(proc.stderr or "", encoding="utf-8")
        return {
            "returncode": proc.returncode,
            "cmd": cmd,
            "stdout_path": str(stdout_path),
            "stderr_path": str(stderr_path),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
