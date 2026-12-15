"""Checksum-verified render bundles, keyed by mutable geometry and implementation."""

import hashlib
import json
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path

from .iteration_cache import source_fingerprint


def output_key(scene, kind, parameters):
    root = Path(__file__).parent
    implementation = source_fingerprint(
        root,
        (
            "canal_export",
            "canal_itinerary_check",
            "canal_detail_sheet",
            "canal_checks",
            "metro_rendering",
            "metro_ribbon",
            "metro_occlusion",
            "bridge_layers",
            "bridge_outline",
            "knot_junction",
            "render_rules",
            "plotter",
            "plot_order",
            "projection",
            "geometry",
            "svg",
            "stroke_font",
            "preview",
            "canal_output_cache",
        ),
    )
    digest = hashlib.sha256(implementation.encode())

    def primitive_data(primitive):
        def vector(value):
            return None if value is None else (float(value.x), float(value.y), float(value.z))

        return (
            primitive.owner,
            primitive.fill,
            primitive.stroke,
            primitive.width,
            primitive.two_sided,
            primitive.bias,
            primitive.stage,
            vector(primitive.normal),
            tuple(vector(p) for p in primitive.points),
            tuple(vector(p) for p in (primitive.plot_axis or ())),
            primitive.plot_width,
            tuple(vector(p) for p in getattr(primitive, "surface_facing", ())),
            tuple(vector(p) for p in getattr(primitive, "side_facing", ())),
            getattr(primitive, "deck_bound_role", None),
            tuple(getattr(primitive, "metro_stations", ())),
            tuple(primitive_data(p) for p in primitive.details),
        )

    junction = getattr(getattr(scene, "reference", None), "junction_spec", None)
    junction = asdict(junction) if junction is not None else None
    geometry = tuple(tuple(primitive_data(p) for p in mesh.primitives) for mesh in scene.meshes)
    view = (
        scene.view.title,
        scene.view.camera.azimuth,
        scene.view.camera.elevation,
        scene.view.camera.target.x,
        scene.view.camera.target.y,
        scene.view.camera.target.z,
    )
    digest.update(
        json.dumps(
            (
                geometry,
                view,
                scene.page.width,
                scene.page.height,
                scene.options.pen_width,
                scene.canal.landmarks,
                junction,
            ),
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
    )
    digest.update(json.dumps((kind, parameters), sort_keys=True).encode())
    return digest.hexdigest()


class RenderBundles:
    def __init__(self, directory):
        self.directory = Path(directory) / "render"

    def load(self, key):
        try:
            with zipfile.ZipFile(self.directory / (key + ".zip")) as archive:
                hashes = json.loads(archive.read("bundle.json"))
                if not isinstance(hashes, dict) or not hashes:
                    return None
                files = {name: archive.read(name) for name in hashes}
            if not all(
                hashlib.sha256(files[name]).hexdigest() == value for name, value in hashes.items()
            ):
                return None
            return files
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            return None

    def save(self, key, paths):
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as stream:
                temporary = Path(stream.name)
            files = {path.name: path.read_bytes() for path in map(Path, paths)}
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_STORED) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
                archive.writestr(
                    "bundle.json",
                    json.dumps(
                        {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
                    ),
                )
            temporary.replace(self.directory / (key + ".zip"))
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def bundle_cache(scene):
    directory = getattr(scene, "cache_directory", None)
    return RenderBundles(directory) if directory is not None else None


def restore_bundle(files, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        if Path(name).name != name:
            raise ValueError("Invalid render bundle filename")
        (output / name).write_bytes(data)


def output_files(scene, output, *, derived=False):
    names = {
        "canal_braid_a4.svg",
        "canal_braid_a4_plot.svg",
        "canal_braid_a4.png",
        "canal_details_a4.svg",
        "canal_details_a4.png",
        "plot_statistics.json",
        "plot_order_report.json",
        "canal_visible_bank_report.json",
    }
    names.update(name + ".json" for name in scene.reports if name != "iteration_report")
    if derived:
        names.update(
            {
                "clockwise_itinerary_check.svg",
                "clockwise_itinerary_check.png",
                "crossing_pairs_a4.svg",
                "crossing_pairs_a4.png",
                "canal_twists_a4.svg",
                "canal_twists_a4.png",
            }
        )
    return [Path(output) / name for name in sorted(names) if (Path(output) / name).is_file()]


def runtime_report(scene, output):
    report = scene.reports.get("iteration_report")
    if report is not None:
        (Path(output) / "iteration_report.json").write_text(json.dumps(report, indent=2) + "\n")
