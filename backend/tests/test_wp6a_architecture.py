"""TT-9 (mandatory WP6a architecture test; D34, decision 141;
implementation design 6.12.3, 6.12.12): production code may move a
``running`` import run to a terminal status through the service
primitives ``complete_import_run`` and ``fail_import_run`` **only** from
the terminal transition guard (``app/ingestion/requests/run_termination.py``).

The test parses every module under ``backend/app`` (no import, no
database) and fails on any call of the two primitives outside the
guard, and on any other module that calls the private ``_mark_failed``
helper or assigns a terminal run status directly. Stale-run recovery
keeps its own approved path (``fail_stale_import_run``).
"""

from __future__ import annotations

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
GUARD = APP / "ingestion" / "requests" / "run_termination.py"
SERVICE = APP / "services" / "ingestion_service.py"
PRIMITIVES = {"complete_import_run", "fail_import_run"}


def _modules() -> list[Path]:
    return sorted(path for path in APP.rglob("*.py") if "__pycache__" not in path.parts)


def _called_names(tree: ast.AST) -> list[tuple[str, int]]:
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else None)
            if name is not None:
                calls.append((name, node.lineno))
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
            # getattr-free references such as ``fn = service.fail_import_run``
            if node.attr in PRIMITIVES:
                calls.append((node.attr, node.lineno))
    return calls


def test_tt9_terminal_primitives_only_from_the_guard() -> None:
    offenders = []
    for path in _modules():
        if path in (GUARD, SERVICE):
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        for name, line in _called_names(tree):
            if name in PRIMITIVES or name == "_mark_failed":
                offenders.append(f"{path.relative_to(APP.parent)}:{line} {name}")
    assert offenders == [], (
        "complete_import_run / fail_import_run may only be called from the "
        "terminal transition guard (decision 141): " + ", ".join(offenders))


def test_tt9_guard_uses_both_primitives() -> None:
    names = {name for name, _ in _called_names(ast.parse(GUARD.read_text()))}
    assert PRIMITIVES <= names


def test_tt9_no_direct_terminal_status_assignment_outside_the_service() -> None:
    """``run.status = 'failed'`` (or a completed status) on an ORM run
    outside ``ingestion_service.py`` would bypass both the service and
    the guard; report objects (``report.status``) are not runs."""
    offenders = []
    terminal = {"completed", "completed_with_warnings", "failed"}
    for path in _modules():
        if path == SERVICE:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if (isinstance(target, ast.Attribute) and target.attr == "status"
                        and isinstance(target.value, ast.Name)
                        and target.value.id in {"run", "import_run", "retry", "failed"}
                        and isinstance(node.value, ast.Constant)
                        and node.value.value in terminal):
                    offenders.append(f"{path.relative_to(APP.parent)}:{node.lineno}")
    assert offenders == []


def test_tt9_detects_a_planted_violation(tmp_path) -> None:
    """Negative control: the scanner finds a direct call."""
    planted = "def f(service, run):\n    service.fail_import_run(run.id, None)\n"
    names = [name for name, _ in _called_names(ast.parse(planted))]
    assert "fail_import_run" in names
