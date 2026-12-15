"""Scoped source keys and atomic, disposable baseline scene caches."""

import ast
import hashlib
import json
import pickle
import tempfile
from pathlib import Path


def module_dependencies(directory, modules):
    directory = Path(directory)
    pending, found = list(modules), set()
    while pending:
        name = pending.pop()
        path = directory / (name + ".py")
        if name in found or not path.is_file():
            continue
        found.add(name)
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                if node.module:
                    pending.append(node.module.split(".")[0])
                else:
                    pending.extend(alias.name.split(".")[0] for alias in node.names)
    return sorted(found)


def source_fingerprint(directory, modules, *, inputs=(), parameters=None):
    """A mapping may select definitions; a sequence hashes complete modules."""
    directory = Path(directory)
    selections = modules if isinstance(modules, dict) else dict.fromkeys(modules)
    digest = hashlib.sha256(json.dumps(parameters, sort_keys=True, allow_nan=False).encode())
    for name, definitions in sorted(selections.items()):
        tree = ast.parse((directory / (name + ".py")).read_text())
        if definitions is not None:
            selected = [node for node in tree.body if getattr(node, "name", None) in definitions]
            if len(selected) != len(definitions):
                raise ValueError(f"Unknown cache dependency in {name}")
            # Selected functions still depend on module imports and constants.
            selected = [
                node
                for node in tree.body
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                or getattr(node, "name", None) in definitions
            ]
            tree = ast.Module(body=selected, type_ignores=[])
        digest.update(name.encode())
        digest.update(ast.dump(tree, include_attributes=False).encode())
    for path in sorted(map(Path, inputs)):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


class SceneCache:
    def __init__(self, directory):
        self.directory = Path(directory)

    def load(self, stage, key):
        try:
            with (self.directory / stage / (key + ".pkl")).open("rb") as stream:
                value = pickle.load(stream)
            required = (
                ("invariant_report",)
                if stage == "metro"
                else (
                    "canal_geometry_report",
                    "canal_crossing_report",
                    "canal_member_report",
                    "junction_report",
                    "whole_bridge_report",
                )
            )
            if not all(value.reports[name]["checks_passed"] for name in required):
                return None
            return value
        except (
            OSError,
            EOFError,
            pickle.UnpicklingError,
            AttributeError,
            ImportError,
            KeyError,
            TypeError,
            ValueError,
        ):
            return None

    def save(self, stage, key, value):
        destination = self.directory / stage / (key + ".pkl")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
                temporary = Path(stream.name)
                pickle.dump(value, stream)
            temporary.replace(destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
