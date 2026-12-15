"""Stalingrad: closed trajectories, track geometry and native plotting SVG."""

from .geometry import Camera, Mesh, Vec3
from .plotter import PlotterRenderer
from .ribbon_geometry import RibbonFrame, RibbonPath
from .svg import VIEWS, SvgRenderer, View

__all__ = [
    "Camera",
    "Mesh",
    "Vec3",
    "RibbonFrame",
    "RibbonPath",
    "PlotterRenderer",
    "SvgRenderer",
    "View",
    "VIEWS",
]
