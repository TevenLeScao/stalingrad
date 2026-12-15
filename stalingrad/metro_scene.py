"""Reusable scene assembly; the command line only chooses options and exports."""

import math
import time
from dataclasses import asdict, dataclass, replace

from .central_refinement import load_profile, refine_scene
from .geometry import Camera, Vec3
from .layout_cache import layout_key
from .metro_meshes import RibbonMesh
from .metro_ribbon import SparseMetroRibbon
from .metro_train import OrbitMetroTrain
from .orbit_checks import audit_system
from .pillar_placement import PillarPlacement
from .projection import Page
from .svg import View
from .three_body_phase import shared_snapshot
from .trajectories import TrajectorySource, load_trajectory

DEFAULT_VIEW = View("TROIS CORPS / TROIS METROS", Camera(90, 0, Vec3(0, 0, 0)))


@dataclass(frozen=True)
class MetroOptions:
    width: float = 5.2
    bay: float = 7.5
    supports: int = 5
    step: float = 0.6
    pen_width: float = 0.3
    arches: bool = True
    trains: bool = True
    optimized_orientation: bool = True
    optimize_pillars: bool = True
    refine_center: bool = True

    def __post_init__(self):
        if not all(
            math.isfinite(v) and v > 0 for v in (self.width, self.bay, self.step, self.pen_width)
        ):
            raise ValueError("Width, bay, step and pen width must be positive and finite")
        if not isinstance(self.supports, int) or self.supports < 0:
            raise ValueError("Support count must be a nonnegative integer")


def ribbon_builders(railways, options):
    result = []
    for number, railway in enumerate(railways, 1):
        anchor = railway.station_at_parameter(railway.snapshot_u)
        open_station = (
            anchor
            if options.trains and railway.metro_side * railway.frame(anchor).normal.y < 0
            else None
        )
        result.append(
            SparseMetroRibbon(
                railway,
                number,
                bay=options.bay,
                supports=options.supports,
                step=options.step,
                arches=options.arches,
                metro_side=railway.metro_side,
                open_train_station=open_station,
            )
        )
    return result


def train_meshes(railways, options):
    if not options.trains:
        return []
    return [
        OrbitMetroTrain(
            r, i, r.station_at_parameter(r.snapshot_u), normal_side=r.metro_side
        ).build()
        for i, r in enumerate(railways, 1)
    ]


def trains_are_protected(railways, trains, radius):
    """The entire fitted coach footprint must lie inside the unchanged bank window."""
    for train in trains:
        railway = railways[train.railway_index]
        anchor = railway.spatial_at_parameter(railway.snapshot_u)

        def separation(distance):
            return abs(
                (distance - anchor + railway.spatial_length / 2) % railway.spatial_length
                - railway.spatial_length / 2
            )

        for pose in train.car_poses:
            if separation(pose.spatial_station) + pose.length / 2 > radius:
                return False
            for station in pose.wheel_stations:
                distance = railway.spatial_at_parameter(railway.parameter(station))
                if separation(distance) > radius:
                    return False
    return True


def assemble_meshes(railways, options=MetroOptions()):
    """Build a given set of railway frames, without running searches or exporting."""
    tracks = [ribbon.build() for ribbon in ribbon_builders(railways, options)]
    trains = train_meshes(railways, options)
    return tracks, trains


@dataclass
class MetroScene:
    railways: list
    crossings: list
    tracks: list
    trains: list
    options: MetroOptions
    view: View
    page: Page
    reports: dict
    timings: dict
    layout_cache_hit: bool = False
    trajectory: TrajectorySource | None = None

    @property
    def meshes(self):
        return self.tracks + self.trains

    def statistics(self):
        source = getattr(self, "trajectory", None)
        snapshot = source.metadata if source is not None else shared_snapshot()
        clearances = [
            abs(self.railways[c.a].center(c.ua).y - self.railways[c.b].center(c.ub).y)
            for c in self.crossings
        ]
        central = self.reports.get("central_refinement_report", {})
        return {
            "orbits": len(self.railways),
            "metro_trains": len(self.trains),
            "cars_per_train": len(self.trains[0].car_poses) if self.trains else 0,
            "pillars": sum(len(m.pillar_records) for m in self.tracks if isinstance(m, RibbonMesh)),
            "side_arches": self.options.arches,
            "constant_rail_gauge": self.tracks[0].gauge,
            "reference_crossings": len(self.crossings),
            "minimum_centerline_depth_clearance": round(min(clearances), 3) if clearances else None,
            "trajectory": snapshot.get("name", "nc1"),
            "orbit_source": snapshot.get("source_url", ""),
            "shared_orbit_time": snapshot["time"],
            "shared_orbit_phase": snapshot["phase"],
            "train_faces": [r.metro_side for r in self.railways],
            "pillar_faces": [-r.metro_side for r in self.railways],
            "optimized_orientation": any(bool(r.roll_controls) for r in self.railways),
            "optimized_pillars": "pillar_placement_report" in self.reports,
            "central_refinement": bool(central),
            "flipped_track": central.get("bank", {}).get("track"),
            "additional_roll_degrees": [math.degrees(r.ink_roll_angle) for r in self.railways],
            "roll_controls": [list(r.roll_controls) for r in self.railways],
            "width_mm": self.page.width,
            "height_mm": self.page.height,
        }


def build_scene(
    options=MetroOptions(), *, view=DEFAULT_VIEW, page=Page(), cache=None, trajectory=None
):
    timings = {}
    start = time.perf_counter()
    source = (
        load_trajectory(trajectory or "nc1")
        if isinstance(trajectory, (str, type(None)))
        else trajectory
    )
    railways, crossings = source.build(options.width, optimized=options.optimized_orientation)
    ribbons = ribbon_builders(railways, options)
    baseline = [ribbon.layout_stations() for ribbon in ribbons]
    trains = train_meshes(railways, options)
    timings["geometry"] = time.perf_counter() - start
    reports = {"knotting_report": railways[0].knotting_report}
    cache_hit = False

    if options.supports and options.optimize_pillars:
        start = time.perf_counter()
        parameters = {
            "options": asdict(options),
            "view": asdict(view.camera),
            "page": asdict(page),
            "ribbons": [
                {key: value for key, value in vars(ribbon).items() if key != "railway"}
                for ribbon in ribbons
            ],
        }
        key = layout_key(railways, parameters) if cache is not None else None
        cached = cache.load(key, railways, options.supports) if cache is not None else None
        if cached is None:
            background = [
                replace(ribbon, supports=0, support_stations=None).build() for ribbon in ribbons
            ] + trains
            print("Scoring pillar spacing, visible shafts and existing ink...", flush=True)
            placement = PillarPlacement(
                railways,
                background,
                view.camera,
                supports=options.supports,
                pen_width=options.pen_width,
                page=page,
            )
            stations, report = placement.optimize()
            report["baseline"] = placement.measure(baseline)
            if cache is not None:
                cache.save(key, stations, report)
        else:
            stations, report = cached
            cache_hit = True
        reports["pillar_placement_report"] = report
        ribbons = [
            replace(ribbon, support_stations=tuple(values))
            for ribbon, values in zip(ribbons, stations)
        ]
        timings["pillar_layout"] = time.perf_counter() - start

    start = time.perf_counter()
    if source.approved_refinement and options.refine_center and options.optimized_orientation:
        profile = load_profile()
        if profile is not None:
            stations = [ribbon.layout_stations() for ribbon in ribbons]
            stations, report = refine_scene(railways, stations, view.camera, profile)
            ribbons = [
                replace(ribbon, supports=len(values), support_stations=tuple(values))
                for ribbon, values in zip(ribbons, stations)
            ]
            if not trains_are_protected(
                railways, trains, report["train_protected_radius_in_spatial_units"]
            ):
                trains = train_meshes(railways, options)
            reports["central_refinement_report"] = report
            if "pillar_placement_report" in reports:
                reports["pillar_placement_report"] = dict(
                    reports["pillar_placement_report"],
                    exported=report,
                    spacing_note="The optimized uniform layout is the starting grid; central pairs are omitted in the export.",
                )
    timings["central_refinement"] = time.perf_counter() - start

    start = time.perf_counter()
    tracks = [ribbon.build() for ribbon in ribbons]
    reports["invariant_report"] = audit_system(
        railways,
        tracks + trains,
        anchor_targets=source.anchor_targets(),
        require_weaving=source.requires_weaving,
    )
    reports["trajectory_report"] = source.metadata
    timings["assembly_and_audit"] = time.perf_counter() - start
    return MetroScene(
        railways,
        crossings,
        tracks,
        trains,
        options,
        view,
        page,
        reports,
        timings,
        cache_hit,
        source,
    )
