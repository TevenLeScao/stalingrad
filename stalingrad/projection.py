"""Physical page layout and one shared model-to-page projection."""

from dataclasses import dataclass

from .geometry import Camera


@dataclass(frozen=True)
class Page:
    width: float = 297
    height: float = 210

    @property
    def drawing_rect(self):
        return 8.0, 17.0, self.width - 16.0, self.height - 31.0


@dataclass(frozen=True)
class Projection:
    camera: Camera
    scale: float
    offset_x: float
    offset_y: float

    @classmethod
    def fit(cls, primitives, camera, rect):
        points = [camera.project(point) for primitive in primitives for point in primitive.points]
        if not points:
            raise ValueError("Cannot fit an empty drawing")
        minx, maxx = min(p[0] for p in points), max(p[0] for p in points)
        miny, maxy = min(p[1] for p in points), max(p[1] for p in points)
        x, y, width, height = rect
        if min(width, height) <= 5:
            raise ValueError("The drawing rectangle needs room for its five-unit padding")
        factor = min((width - 5) / max(maxx - minx, 1e-12), (height - 5) / max(maxy - miny, 1e-12))
        return cls(
            camera,
            factor,
            x + width / 2 - (maxx + minx) * factor / 2,
            y + height / 2 - (maxy + miny) * factor / 2,
        )

    def to_page(self, x, y):
        return x * self.scale + self.offset_x, y * self.scale + self.offset_y

    def to_model(self, x, y):
        return (x - self.offset_x) / self.scale, (y - self.offset_y) / self.scale
