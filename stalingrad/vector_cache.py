"""Atomic, content-addressed caches for projected lines and visibility masks."""

import hashlib
import json
import tempfile
from pathlib import Path

import shapely
from shapely import from_wkb, to_wkb


def vector_key(source, parameters, geometries=()):
    digest = hashlib.sha256(
        json.dumps(
            [source, shapely.__version__, parameters], sort_keys=True, allow_nan=False
        ).encode()
    )
    for geometry in geometries:
        digest.update(to_wkb(geometry))
    return digest.hexdigest()


class VectorCache:
    """Corrupt entries are cache misses; only validated geometry is reused."""

    def __init__(self, directory):
        self.directory = Path(directory)

    def load(self, stage, key):
        try:
            payload = json.loads((self.directory / stage / f"{key}.json").read_text())
            geometry = from_wkb(payload["wkb"])
            if (
                not geometry.is_valid
                or geometry.is_empty
                or not isinstance(payload["metadata"], dict)
            ):
                return None
            return geometry, payload["metadata"]
        except (OSError, ValueError, KeyError, TypeError, shapely.errors.GEOSException):
            return None

    def save(self, stage, key, geometry, metadata=None):
        destination = self.directory / stage / f"{key}.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(
                {"wkb": to_wkb(geometry, hex=True), "metadata": metadata or {}},
                stream,
                allow_nan=False,
            )
        temporary.replace(destination)
