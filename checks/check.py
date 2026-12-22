"""check.py <change folder> <main folder>: the check that decides whether a change may land.

It is always run from main's copy, so a change can't pass by editing it. It fails when a test
fails, when any test is skipped, when a test main has is missing from the change, or when
main's own tests fail on the changed code.
"""
import os
import re
import subprocess
import sys


def run(tests_from, code_from):
    """Run one folder's tests against one folder's code: (all passed, names, how many skipped)."""
    env = dict(os.environ, PYTHONPATH=os.path.abspath(code_from), PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-v", "-s", os.path.join(tests_from, "tests")],
        env=env, capture_output=True, text=True)
    print(done.stderr)
    names = set(re.findall(r"^(test_\w+) \(", done.stderr, re.M))
    skipped = len(re.findall(r"\.\.\. skipped", done.stderr))
    return done.returncode == 0, names, skipped


change, main = sys.argv[1], sys.argv[2]
problems = []
print("== the change's own tests")
ok, names, skipped = run(change, change)
if not ok:
    problems.append("a test fails")
if not names:
    problems.append("no tests ran")
if skipped:
    problems.append(f"{skipped} test(s) skipped")
print("== main's tests on the changed code")
main_ok, main_names, _ = run(main, change)
if not main_ok:
    problems.append("one of main's tests fails on the changed code")
missing = sorted(main_names - names)
if missing:
    problems.append("missing from the change: " + ", ".join(missing))
print("RESULT:", "; ".join(problems) if problems else "passed")
sys.exit(1 if problems else 0)
