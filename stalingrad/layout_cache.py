"""Content-addressed pillar layouts; geometry or source changes invalidate them."""

import hashlib
import json
import math
import tempfile
from pathlib import Path

from .iteration_cache import module_dependencies, source_fingerprint


def layout_key(railways, parameters):
    digest = hashlib.sha256(json.dumps(parameters, sort_keys=True).encode())
    for railway in railways:
        digest.update(railway.guide.tobytes())
        digest.update(railway.depth_profile.tobytes())
        digest.update(
            json.dumps(
                [
                    railway.width,
                    railway.metro_side,
                    railway.snapshot_u,
                    railway.roll_controls,
                    getattr(railway, "plan_origin", (1074.0, 980.0)),
                    getattr(railway, "plan_scale", 0.1),
                    getattr(railway, "plan_y_direction", -1),
                ]
            ).encode()
        )
    # Hash the actual implementation as well: changing an algorithm must not
    # silently reuse a layout computed by an older version.
    root = Path(__file__).parent
    modules = dict.fromkeys(module_dependencies(root, ("metro_scene",)))
    modules["iteration_cache"] = ("module_dependencies", "source_fingerprint")
    digest.update(source_fingerprint(root, modules).encode())
    digest.update((root.parent / "uv.lock").read_bytes())
    return digest.hexdigest()


class PlacementCache:
    def __init__(self, directory):
        self.directory = Path(directory)

    def load(self, key, railways, count):
        path = self.directory / f"{key}.json"
        try:
            payload = json.loads(path.read_text())
            stations = payload["stations"]
            if len(stations) != len(railways) or not isinstance(payload["report"], dict):
                return None
            for values, railway in zip(stations, railways):
                if len(values) != count or not all(
                    math.isfinite(s) and 0 <= s < railway.length for s in values
                ):
                    return None
            return [tuple(values) for values in stations], payload["report"]
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def save(self, key, stations, report):
        self.directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", dir=self.directory, suffix=".tmp", delete=False
        ) as file:
            temporary = Path(file.name)
            json.dump({"stations": stations, "report": report}, file, indent=2, allow_nan=False)
            file.write("\n")
        temporary.replace(self.directory / f"{key}.json")
