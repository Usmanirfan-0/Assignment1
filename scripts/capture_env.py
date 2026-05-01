"""
Capture experiment environment metadata.

Writes ``results/environment.json`` with everything the report's
*Implementation and Experiment* section needs to claim reproducibility:
OS, kernel, CPU, Python, package versions, and a hash of the source tree.

Run this immediately before any benchmark whose numbers will end up in the
report. Re-run if the environment changes.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Dict


REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"


def _safe(cmd: list) -> str:
    """Run a shell command; return stdout stripped, or '' on failure."""
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True)
        return out.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def cpu_info() -> Dict[str, str]:
    """Best-effort CPU summary; works on Linux and macOS."""
    if sys.platform == "linux":
        try:
            text = Path("/proc/cpuinfo").read_text()
        except OSError:
            return {"model": "unknown"}
        model = ""
        cores = 0
        for line in text.splitlines():
            if line.startswith("model name") and not model:
                model = line.split(":", 1)[1].strip()
            if line.startswith("processor"):
                cores += 1
        return {"model": model or "unknown", "logical_cores": str(cores)}
    if sys.platform == "darwin":
        return {
            "model": _safe(["sysctl", "-n", "machdep.cpu.brand_string"]) or "unknown",
            "logical_cores": _safe(["sysctl", "-n", "hw.logicalcpu"]) or "unknown",
        }
    return {"model": platform.processor() or "unknown"}


def package_versions() -> Dict[str, str]:
    """Versions of the libraries we actually import."""
    versions: Dict[str, str] = {}
    for name in ("lark", "pytest"):
        try:
            mod = __import__(name)
            versions[name] = getattr(mod, "__version__", "unknown")
        except ImportError:
            versions[name] = "not installed"
    return versions


def source_hash() -> str:
    """SHA-256 over every src/ and scripts/ Python file. Lets the report
    cite the exact code revision the numbers came from."""
    h = hashlib.sha256()
    paths = sorted(REPO_ROOT.glob("src/**/*.py")) + sorted(
        REPO_ROOT.glob("scripts/**/*.py")
    )
    for p in paths:
        rel = p.relative_to(REPO_ROOT).as_posix().encode()
        h.update(rel)
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()[:16]


def main() -> int:
    info = {
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "platform": platform.platform(),
        },
        "cpu": cpu_info(),
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
        },
        "packages": package_versions(),
        "source": {
            "hash_sha256_16": source_hash(),
        },
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / "environment.json"
    out_path.write_text(json.dumps(info, indent=2) + "\n")
    print(f"Wrote {out_path.relative_to(REPO_ROOT)}")
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
