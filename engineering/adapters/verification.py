"""Run the trusted geometry worker with the pinned FreeCAD Python."""

import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from engineering.adapters.common import Record, summary

_WORKER = Path(__file__).resolve().with_name("freecad_worker.py")
_RUNTIME = _WORKER.parents[1] / "runtime" / "freecad_runtime.sh"


def _run(mode: str, source: Path | None, policy: Record, log: Path | None) -> Record:
    check_id = "FREECAD-RUNTIME" if mode == "doctor" else f"{mode.upper()}-WORKER"
    with TemporaryDirectory(prefix="br-wagons-freecad-") as directory:
        working = Path(directory)
        request = working / "request.json"
        report = working / "result.json"
        request.write_text(json.dumps({
            "source": str(source.resolve(strict=True)) if source is not None else None,
            "mode": mode,
            "policy": policy,
        }), encoding="utf-8")
        # Candidate data is only read by the trusted worker. Keep its working directory
        # and environment away from project source modules, credentials and preferences.
        environment = {"PATH": os.defpath, "LANG": "C.UTF-8", "HOME": directory}
        try:
            process = subprocess.run(
                ["/usr/bin/bash", str(_RUNTIME), str(_WORKER), str(request), str(report)],
                cwd=working, env=environment, check=False, timeout=720,
                text=True, errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            return summary({check_id: {"status": "BLOCKED", "error": str(error)}})
        output = process.stdout.strip()
        if log is not None:
            log.write_text(process.stdout, encoding="utf-8")
        if not report.is_file():
            state = "BLOCKED" if mode == "doctor" or "pinned" in output.lower() else "FAIL"
            return summary({
                check_id: {"status": state, "error": output[-4000:] or "Native worker produced no report"}
            })
        try:
            result: Record = json.loads(report.read_text(encoding="utf-8"))
            expected = int(result["status"] in {"FAIL", "BLOCKED", "NOT RUN"})
            if process.returncode != expected:
                raise ValueError(f"Native worker exit {process.returncode} disagrees with report")
            return result
        except (KeyError, ValueError) as error:
            return summary({check_id: {"status": "FAIL", "error": str(error)}})


def runtime_status() -> Record:
    """Verify the executable FreeCAD, OCCT and Python identities."""
    return _run("doctor", None, {}, None)


def verify_native(source: Path, policy: Record, log: Path | None = None) -> Record:
    """Reopen and interrogate the native master without saving into the source tree."""
    return _run("native", source, policy, log)


def verify_manufacturing(source: Path, policy: Record, log: Path | None = None) -> Record:
    """Verify actual mesh and 3MF manufacturing geometry against native CAD."""
    return _run("manufacturing", source, policy, log)
