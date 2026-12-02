# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Finds the performance tests: the tests that use `performance_monitor`."""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from pathlib import Path

_NAME = "performance_monitor"
_PACKAGE = "dj_mercury"
_SKIPPED_DIRS = {"node_modules", "site-packages", "venv", "__pycache__"}


def performance_tests(roots: Iterable[Path]) -> list[str]:
    """Dotted labels Django's runner takes, one per performance test."""
    labels: list[str] = []
    for file in sorted({file for root in roots for file in _test_files(root)}):
        source = file.read_text(encoding="utf-8")
        # A file that never names Mercury is not worth parsing.
        if _NAME in source or _PACKAGE in source:
            module = _module_name(file)
            labels += [f"{module}.{test}" for test in tests_in(source)]
    return labels


def tests_in(source: str) -> list[str]:
    """`Class.method` for each test that monitors, itself or through this file."""
    tree = ast.parse(source)
    names, modules = _imported_as(tree)
    if not names and not modules:
        return []
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    found = []
    for cls in classes:
        methods = {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef)}
        for name, method in methods.items():
            if name.startswith("test") and _monitors(method, functions, methods, names, modules, set()):
                found.append(f"{cls.name}.{name}")
    return found


def _imported_as(tree: ast.Module) -> tuple[set[str], set[str]]:
    """The names this file calls `performance_monitor` by, and the module's."""
    names: set[str] = set()
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == _PACKAGE:
            names |= {alias.asname or alias.name for alias in node.names if alias.name == _NAME}
        elif isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name.split(".")[0] == _PACKAGE}
    return names, modules


def _monitors(
    function: ast.FunctionDef,
    functions: dict[str, ast.FunctionDef],
    methods: dict[str, ast.FunctionDef],
    names: set[str],
    modules: set[str],
    seen: set[str],
) -> bool:
    """Whether `function` calls the monitor, or calls something in this file that does."""
    seen.add(function.name)
    for node in ast.walk(function):
        if not isinstance(node, ast.Call):
            continue
        called = node.func
        helper = None
        if isinstance(called, ast.Name):
            if called.id in names:
                return True
            helper = functions.get(called.id)
        elif isinstance(called, ast.Attribute) and isinstance(called.value, ast.Name):
            if called.attr == _NAME and called.value.id in modules:
                return True
            if called.value.id in ("self", "cls"):
                helper = methods.get(called.attr)
        if helper and helper.name not in seen and _monitors(helper, functions, methods, names, modules, seen):
            return True
    return False


def _test_files(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root.resolve()
        return
    for file in root.rglob("test*.py"):
        parts = file.relative_to(root).parts[:-1]
        if not any(part in _SKIPPED_DIRS or part.startswith(".") for part in parts):
            yield file.resolve()


def _module_name(file: Path) -> str:
    """The dotted name Python imports the file by: up through every package folder."""
    parts = [file.stem]
    folder = file.parent
    while (folder / "__init__.py").exists():
        parts.append(folder.name)
        folder = folder.parent
    return ".".join(reversed(parts))
