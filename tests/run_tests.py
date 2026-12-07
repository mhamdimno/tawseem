"""Tawseem test runner — runs every tests/test_*.py without needing pytest.

Each test module is executed in its OWN subprocess, so modules that put different folders on sys.path (and both
define a module named `db`) cannot collide.

Run everything:            python tests/run_tests.py
Run one module:            python tests/run_tests.py tests/test_denials.py
With pytest (if installed): pytest tests/ -v
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent


# Imports one test module by file path and runs every function whose name starts with "test_".
def run_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    passed = failed = 0
    for name in sorted(dir(module)):
        if name.startswith("test_"):
            try:
                getattr(module, name)()
                passed += 1
                print(f"  \u2713 {name}")
            except Exception as e:  # noqa: BLE001  (report any failure, keep going)
                failed += 1
                print(f"  \u2717 {name}: {type(e).__name__}: {e}")
    return passed, failed


# Runs one module in-process (called in a child subprocess).
def main_child(path):
    print(f"\n{path.name}")
    passed, failed = run_module(path)
    return 0 if failed == 0 else 1


# Discovers every test module and runs each in a fresh subprocess.
def main():
    explicit = [Path(a) for a in sys.argv[1:]]
    modules = explicit or sorted(TESTS.glob("test_*.py"))
    total_p = total_f = 0
    for path in modules:
        result = subprocess.run([sys.executable, __file__, str(path)])
        if result.returncode != 0:
            total_f += 1
        else:
            total_p += 1
    print(f"\nModules: {total_p + total_f} run, {total_f} with failures")
    return 0 if total_f == 0 else 1


if __name__ == "__main__":
    # If we were handed a single existing file path, we are the child: run it directly.
    if len(sys.argv) == 2 and Path(sys.argv[1]).exists():
        sys.exit(main_child(Path(sys.argv[1])))
    sys.exit(main())
