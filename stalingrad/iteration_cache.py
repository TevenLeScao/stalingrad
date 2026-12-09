"""Scoped source fingerprints and atomic caches for independent build stages."""

import ast
import hashlib
import json
import math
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


class IterationCache:
    def __init__(self, directory):
        self.directory = Path(directory)

    def _save(self, stage, key, payload, binary=False):
        destination = self.directory / stage / (key + (".pkl" if binary else ".json"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb" if binary else "w", dir=destination.parent, delete=False
            ) as stream:
                temporary = Path(stream.name)
                if binary:
                    pickle.dump(payload, stream)
                else:
                    json.dump(payload, stream, allow_nan=False)
            temporary.replace(destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def load_reference(self, key):
        try:
            with (self.directory / "reference" / (key + ".pkl")).open("rb") as stream:
                reference = pickle.load(stream)
            if not all(
                hasattr(reference, name)
                for name in ("railways", "tracks", "trains", "view", "page", "options", "reports")
            ) or not reference.reports.get("invariant_report", {}).get("checks_passed"):
                return None
            return reference
        except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ImportError):
            return None

    def save_reference(self, key, reference):
        self._save("reference", key, reference, binary=True)

    def load_scene(self, key):
        try:
            with (self.directory / "scene" / (key + ".pkl")).open("rb") as stream:
                scene = pickle.load(stream)
            required = ("canal_geometry_report", "canal_crossing_report", "canal_member_report")
            if not all(scene.reports[name]["checks_passed"] for name in required):
                return None
            return scene
        except (
            OSError,
            EOFError,
            pickle.UnpicklingError,
            AttributeError,
            ImportError,
            KeyError,
            TypeError,
        ):
            return None

    def save_scene(self, key, scene):
        self._save("scene", key, scene, binary=True)

    def load_ribbon(self, key):
        try:
            with (self.directory / "ribbon" / (key + ".pkl")).open("rb") as stream:
                ribbon = pickle.load(stream)
            expected = 10 if len(getattr(ribbon, "face_signs", (1,))) == 2 else 6
            if ribbon.features or len(ribbon.boundaries) != expected or not ribbon.primitives:
                return None
            return ribbon
        except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ImportError):
            return None

    def save_ribbon(self, key, ribbon):
        if ribbon.features:
            raise ValueError("Only an undecorated canal ribbon can be cached")
        self._save("ribbon", key, ribbon, binary=True)

    def load_depth(self, key):
        try:
            payload = json.loads((self.directory / "depth" / (key + ".json")).read_text())
            if (
                len(payload["values"]) != 4096
                or not isinstance(payload["report"], dict)
                or payload["report"].get("samples") != 4096
                or not isinstance(payload["report"].get("itinerary"), list)
                or not math.isfinite(payload["length"])
                or payload["length"] <= 0
                or not all(math.isfinite(v) for v in payload["values"])
            ):
                return None
            return payload
        except (OSError, KeyError, TypeError, ValueError):
            return None

    def save_depth(self, key, plan):
        self._save(
            "depth",
            key,
            {
                "values": plan.depth.values.tolist(),
                "length": plan.path.length,
                "report": plan.report,
            },
        )
