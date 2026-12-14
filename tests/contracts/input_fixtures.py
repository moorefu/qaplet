"""Obtain current identity through the public resolver when constructing CLI fixtures."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def current_input_identity(*, purpose="build"):
    with tempfile.TemporaryDirectory(prefix="qaplet-fixture-inputs-") as temp:
        report = Path(temp) / "report.json"
        result = subprocess.run([sys.executable, str(ROOT / "scripts/input_lock.py"), "resolve",
                                 "--purpose", purpose, "--report", str(report)],
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        return json.loads(report.read_text(encoding="utf-8"))["input_lock"]


def current_fixture_scope():
    """Exercise the selected input only on CLIs that explicitly support it."""
    identity = current_input_identity(purpose="probe")
    probe = identity["lock_state"] == "selected_pending_validation"
    return identity, probe, ["--controlled-probe"] if probe else []
