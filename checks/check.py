"""check.py <change folder> <main folder>: the check that decides whether a change may land.

It is always run from main's copy, so a change can't pass by editing it. It fails when a test
fails, when any test is skipped, when a test main has is missing from the change, or when
main's own tests fail on the changed code.

New tests are free. When an existing test, or anything its file shares (setup, helpers, imports),
is altered or removed, the change must say why: a line in test-changes.md naming it. It is then
flagged for an independent review, which compares the old test with the new. The check can tell
that a test changed, not whether it got weaker.
"""
import ast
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


def pieces(path):
    """A test file's pieces by name. A list each, so a second definition of one shows."""
    found = {}
    for node in ast.parse(open(path).read()).body:
        if isinstance(node, ast.ClassDef):
            head = ast.dump(ast.Module(node.bases + node.keywords + node.decorator_list, []))
            found.setdefault(node.name, []).append(head)
            for part in node.body:
                name = getattr(part, "name", "other: " + ast.dump(part))
                found.setdefault(node.name + "." + name, []).append(ast.dump(part))
        else:
            found.setdefault(getattr(node, "name", "shared lines"), []).append(ast.dump(node))
    return found


def altered_tests(change, main):
    """The existing tests, and shared pieces of their files, that the change alters or removes."""
    altered = []
    folder = os.path.join(main, "tests")
    for name in sorted(f for f in os.listdir(folder) if f.endswith(".py")):
        new = os.path.join(change, "tests", name)
        was = pieces(os.path.join(folder, name))
        now = pieces(new) if os.path.exists(new) else {}
        altered += [f"{name}: {piece}" for piece in was if was[piece] != now.get(piece)]
    return altered


def reasons(folder):
    path = os.path.join(folder, "test-changes.md")
    return open(path).read().splitlines() if os.path.exists(path) else []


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
old = set(reasons(main))
written = [line for line in reasons(change) if line not in old]
for piece in altered_tests(change, main):
    if any(piece in line and len(line) > len(piece) + 20 for line in written):
        print(f"::warning title=Existing test changed::{piece}: for independent review")
    else:
        problems.append(f"{piece} altered or removed with no reason in test-changes.md")
print("RESULT:", "; ".join(problems) if problems else "passed")
sys.exit(1 if problems else 0)
