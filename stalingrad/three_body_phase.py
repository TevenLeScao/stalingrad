"""Decode and sample the NC.1 orbit data used by threebodyorbits.com.

The TBO3 file contains the site's time knots, positions, and Hermite velocities.
All three bodies are evaluated at the same physical time. Rendering adds an
artistic depth lift later; it does not change the orbit's planar time relation.
"""

import json
import struct
from pathlib import Path

import numpy as np

SOURCE_URL = "https://www.threebodyorbits.com/orbit/hristov2024nc_nc1_1_1_1"
ORBIT_FILE = (
    Path(__file__).resolve().parents[1]
    / "references"
    / "three_body"
    / "hristov2024nc_nc1_1_1_1.bin"
)
SNAPSHOT_FILE = ORBIT_FILE.with_name("nc1_snapshot.json")


def shared_snapshot():
    return json.loads(SNAPSHOT_FILE.read_text())


def pin_snapshot_points(guides):
    """Subpixel correction of the traced guides at the three timed anchors."""
    # Import locally to keep the binary sampler independent of drawing classes.
    from .orbit_paths import catmull

    snapshot = shared_snapshot()
    for guide, route in zip(guides, snapshot["routes"]):
        u = route["curve_u"]
        target = np.array(route["image_position"])
        stations = np.arange(len(guide)) / len(guide)
        distance = np.abs((stations - u + 0.5) % 1 - 0.5)
        kernel = np.exp(-0.5 * (distance / 0.014) ** 2)
        response = float(catmull(kernel, u))
        guide += (target - catmull(guide, u))[None, :] * kernel[:, None] / response
    return snapshot


class TimedThreeBodyOrbit:
    def __init__(self, path=ORBIT_FILE):
        raw = Path(path).read_bytes()
        if raw[:4] != b"TBO3" or struct.unpack_from("<I", raw, 4)[0] != 3:
            raise ValueError("Expected the NC.1 TBO3 orbit file")
        self.period = struct.unpack_from("<d", raw, 8)[0]
        self.masses = np.array(struct.unpack_from("<3d", raw, 16))
        self.bbox = struct.unpack_from("<4d", raw, 40)
        counts = struct.unpack_from("<3I", raw, 264)
        offset = 276
        self.bodies = []
        for n in counts:
            times = np.frombuffer(raw, dtype="<u4", count=n, offset=offset).astype(float)
            offset += 4 * n
            x = np.frombuffer(raw, dtype="<f4", count=n, offset=offset).astype(float)
            offset += 4 * n
            y = np.frombuffer(raw, dtype="<f4", count=n, offset=offset).astype(float)
            offset += 4 * n
            vx = np.frombuffer(raw, dtype="<f2", count=n, offset=offset).astype(float)
            offset += 2 * n
            vy = np.frombuffer(raw, dtype="<f2", count=n, offset=offset).astype(float)
            offset += 2 * n
            times = times / 4294967295 * self.period
            if not np.all(np.diff(times) > 0):
                raise ValueError("Orbit times are not strictly increasing")
            self.bodies.append((times, np.column_stack((x, y)), np.column_stack((vx, vy))))
        if offset != len(raw):
            raise ValueError("Unexpected bytes in orbit data")

    def positions(self, time):
        values = np.asarray(time, dtype=float) % self.period
        scalar = values.ndim == 0
        values = np.atleast_1d(values)
        result = []
        for times, points, velocities in self.bodies:
            i = np.clip(np.searchsorted(times, values, side="right") - 1, 0, len(times) - 2)
            dt = times[i + 1] - times[i]
            u = (values - times[i]) / dt
            u2, u3 = u * u, u * u * u
            xy = (
                points[i] * (2 * u3 - 3 * u2 + 1)[:, None]
                + velocities[i] * (dt * (u3 - 2 * u2 + u))[:, None]
                + points[i + 1] * (-2 * u3 + 3 * u2)[:, None]
                + velocities[i + 1] * (dt * (u3 - u2))[:, None]
            )
            result.append(xy)
        points = np.stack(result, axis=1)
        # The file is in the centre-of-mass frame. Remove the minute interpolation
        # drift introduced by half-precision velocities in its display splines.
        center = np.sum(points * self.masses[None, :, None], axis=1) / sum(self.masses)
        points -= center[:, None, :]
        return points[0] if scalar else points
