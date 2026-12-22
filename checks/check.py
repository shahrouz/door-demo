"""check.py <change folder> <main folder>: the check that decides whether a change may land.

It is always run from main's copy, so a change can't pass by editing it. It fails when a test
fails, when any test is skipped, when a test main has is missing from the change, or when
main's own tests fail on the changed code.

New tests are free. For what main's test files already hold (tests, setup, helpers, imports):
- altered: the change must say why, in a new line of test-changes.md that gives the piece's
  name, a colon and the reason ("test_score.py: TotalTests.test_adds_points: why"). It is then
  flagged for an independent review, which compares the old with the new.
- removed or renamed: stopped, whatever the reason. Letting one go is a change to this check.
The check can tell that a test changed, not whether it got weaker, nor that a review happened.

A change to this file is judged by main's copy of it, the version before the change. A pass says
nothing about the new version, which has to be tried separately before it is adopted.

Known limits, left alone because this is an example: test files in sub-folders aren't compared;
an added setUp, or a function that takes an imported name, isn't flagged; widening an import line
needs a reason; an async test in a plain TestCase never runs and isn't noticed; a
test that hangs has no time limit; main's old test must still pass, so a change that alters a
rule on purpose fails even with a reason.
"""
import ast
import os
import re
import subprocess
import sys


def run(tests_from, code_from):
    """Run one folder's tests against one folder's code: (all passed, names, how many skipped)."""
    # Run from the tests' own folder: Python looks in the current folder first, and run from a
    # copy of the repo it would test that copy's code instead of the change's.
    folder = os.path.abspath(os.path.join(tests_from, "tests"))
    env = dict(os.environ, PYTHONPATH=os.path.abspath(code_from), PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-v", "-s", folder],
        cwd=folder, env=env, capture_output=True, text=True)
    print(done.stderr)
    names = set(re.findall(r"^(test_\w+) \(", done.stderr, re.M))
    count = re.search(r"\bskipped=(\d+)", (done.stderr.strip().splitlines() or [""])[-1])
    skipped = int(count.group(1)) if count else 0
    return done.returncode == 0, names, skipped


def label(node):
    """What a piece is called: its own name, the names it sets or imports, or "other lines"."""
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return "import " + ", ".join(a.asname or a.name for a in node.names)
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return ", ".join(t.id for t in targets if isinstance(t, ast.Name)) or "other lines"
    return getattr(node, "name", "other lines")


def pieces(path):
    """A test file's pieces by name. A list each, so a second definition of one shows."""
    found = {}
    with open(path, "rb") as file:
        body = ast.parse(file.read()).body
    for node in body:
        if isinstance(node, ast.ClassDef):
            head = ast.dump(ast.Module(node.bases + node.keywords + node.decorator_list, []))
            found.setdefault(node.name, []).append(head)
            for part in node.body:
                found.setdefault(node.name + "." + label(part), []).append(ast.dump(part))
        else:
            found.setdefault(label(node), []).append(ast.dump(node))
    return found


def existing_tests_changed(change, main):
    """What the change does to main's test files: (altered, removed), as "file: piece" names."""
    altered, removed = [], []
    folder = os.path.join(main, "tests")
    for name in sorted(f for f in os.listdir(folder) if f.endswith(".py")):
        new = os.path.join(change, "tests", name)
        was = pieces(os.path.join(folder, name))
        now = pieces(new) if os.path.exists(new) else {}
        for piece in was:
            if piece not in now and not piece.startswith("import ") and not piece.endswith("other lines"):
                removed.append(f"{name}: {piece}")
            elif was[piece] != now.get(piece):
                altered.append(f"{name}: {piece}")
    return altered, removed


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
altered, removed = existing_tests_changed(change, main)
for piece in removed:
    problems.append(f"{piece} removed or renamed, which is not allowed with or without a reason")
for piece in altered:
    why = [line.split(piece + ":", 1)[1].strip() for line in written if piece + ":" in line]
    if any(len(reason) >= 10 for reason in why):
        print(f"::warning title=Existing test changed::{piece}: for independent review")
    else:
        problems.append(f"{piece} altered; test-changes.md needs a new line '{piece}: the reason'")
print("RESULT:", "; ".join(problems) if problems else "passed")
sys.exit(1 if problems else 0)
