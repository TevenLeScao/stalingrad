"""Reusable columns for elevated tracks and their support geometry."""

import math
from dataclasses import dataclass

from . import palette as P
from .geometry import Mesh, Vec3


@dataclass
class Column:
    position: Vec3
    height: float = 5.7
    radius: float = 0.42
    material: str = P.STONE_LIGHT
    iron: bool = False

    def build(self) -> Mesh:
        m = Mesh("IronColumn" if self.iron else "TuscanColumn")
        r, h, p = self.radius, self.height, self.position
        m.box(p + Vec3(0, 0, 0.18), Vec3(r * 3, r * 3, 0.36), self.material)
        m.cylinder(p + Vec3(0, 0, 0.36), r * 1.3, 0.2, self.material, 16)
        # A taper and narrow facets give Tuscan shafts / fluted iron columns.
        n = 16 if self.iron else 20
        for i in range(n):
            a, b = i * math.tau / n, (i + 1) * math.tau / n
            pt = lambda t, z, rr: p + Vec3(rr * math.cos(t), rr * math.sin(t), z)
            f = m.face(
                (
                    pt(a, 0.56, r),
                    pt(b, 0.56, r),
                    pt(b, h - 0.65, r * 0.86),
                    pt(a, h - 0.65, r * 0.86),
                ),
                self.material,
                stroke=None,
            )
            if self.iron and i % 2 == 0:
                m.detail(
                    f,
                    (pt((a + b) / 2, 0.8, r), pt((a + b) / 2, h - 0.8, r * 0.87)),
                    None,
                    P.STEEL_DARK,
                    0.055,
                )
        m.cylinder(p + Vec3(0, 0, h - 0.66), r * 1.15, 0.18, self.material, 16)
        m.cylinder(p + Vec3(0, 0, h - 0.48), r * 1.45, 0.2, self.material, 16)
        m.box(p + Vec3(0, 0, h - 0.13), Vec3(r * 3.2, r * 3.2, 0.26), self.material)
        if self.iron:
            for z in (h * 0.38, h * 0.64):
                m.cylinder(p + Vec3(0, 0, z), r * 1.09, 0.16, self.material, 16)
        return m
