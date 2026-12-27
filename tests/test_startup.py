"""The program must start on a clean computer, or say plainly what is missing."""
import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

from server import doctor

ROOT = Path(__file__).resolve().parent.parent
# Import name -> name on PyPI, where they differ
PACKAGE_NAMES = {
    "bs4": "beautifulsoup4", "dns": "dnspython", "dotenv": "python-dotenv",
    "nmap": "python-nmap", "whois": "python-whois",
}
OWN = {"modules", "server", "main", "setup_ai", "utils"}


def third_party_imports():
    found = set()
    for path in [ROOT / "main.py", ROOT / "setup_ai.py", *(ROOT / "modules").glob("*.py"), *(ROOT / "server").glob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            found |= {name.split(".")[0] for name in names}
    return found - set(sys.stdlib_module_names) - OWN


def test_every_import_is_locked():
    locked = set(re.findall(r"^([a-z0-9-]+)==", (ROOT / "requirements.txt").read_text(), re.M))
    missing = {PACKAGE_NAMES.get(name, name) for name in third_party_imports()} - locked
    assert missing == set()


def test_a_websocket_library_is_locked():
    """uvicorn starts without one, but then every live connection gets a 404."""
    assert re.search(r"^websockets==", (ROOT / "requirements.txt").read_text(), re.M)


def test_each_package_has_one_version_for_every_python():
    """Another version for a newer Python once had no `nmap` module, so X-Recon could not start there."""
    names = re.findall(r"^([a-z0-9-]+)==", (ROOT / "requirements.txt").read_text(), re.M)
    assert {name for name in names if names.count(name) > 1} <= {"soupsieve"}


def test_doctor_reports_a_missing_package_as_fatal(monkeypatch):
    monkeypatch.setattr(doctor, "PACKAGES", {"surely_not_installed": "surely-not-installed"})
    problems = [p for p in doctor.check() if p.name == "surely-not-installed"]
    assert len(problems) == 1 and problems[0].fatal
    assert "pip install -r requirements.txt" in problems[0].message


def test_doctor_reports_missing_nmap_as_a_warning(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    problems = [p for p in doctor.check() if p.name == "nmap"]
    assert len(problems) == 1 and not problems[0].fatal


def test_doctor_rejects_an_old_python(monkeypatch):
    monkeypatch.setattr(doctor, "running_python", lambda: (3, 10))
    problems = [p for p in doctor.check() if p.name == "Python"]
    assert problems and problems[0].fatal and "3.11" in problems[0].message


def test_doctor_runs_without_any_installed_package():
    """It has to work exactly when the packages are missing."""
    code = "import server.doctor as d; print(any(p.fatal for p in d.check()))"
    result = subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.stdout.strip() == "True", result.stderr


def test_menu_program_explains_missing_packages_instead_of_crashing():
    result = subprocess.run([sys.executable, "-S", "main.py"], cwd=ROOT, capture_output=True, text=True, timeout=30,
                            stdin=subprocess.DEVNULL)
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert "pip install -r requirements.txt" in result.stdout + result.stderr


@pytest.mark.parametrize("arguments", [["web", "--port", "0"], ["web", "--port", "99999"], ["nonsense"]])
def test_bad_command_line_is_refused(arguments):
    result = subprocess.run([sys.executable, "main.py", *arguments], cwd=ROOT, capture_output=True, text=True, timeout=30,
                            stdin=subprocess.DEVNULL)
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
