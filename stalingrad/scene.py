"""One reusable scene, assembled from independent structure classes."""

import math
from dataclasses import dataclass, field

from .architecture import ParisBlock, Rotonde
from .geometry import Mesh, Vec3
from .landscape import Canal, Fountain, Square, TreeRow
from .transit import ElevatedMetro


@dataclass
class StalingradScene:
    seed: int = 7
    rotonde: Rotonde = field(default_factory=Rotonde)
    canal: Canal = field(default_factory=Canal)
    fountain: Fountain = field(default_factory=Fountain)
    metro: ElevatedMetro = field(default_factory=ElevatedMetro)
    trees: bool = True
    context: bool = True

    def tree_rows(self) -> list[TreeRow]:
        rows = []
        for side in (-1, 1):
            rows.append(
                TreeRow(Vec3(side * 42, -28), Vec3(side * 35, 35), 9, 12, 2.7, self.seed + side + 3)
            )
            rows.append(
                TreeRow(
                    Vec3(side * 39, -23), Vec3(side * 32, 31), 8, 11.5, 2.3, self.seed + side + 13
                )
            )
            rows.append(
                TreeRow(
                    Vec3(side * 28, 53),
                    Vec3(side * 28, 116),
                    10,
                    11.5,
                    2.1,
                    self.seed + side + 23,
                    poplar=True,
                )
            )
            rows.append(
                TreeRow(
                    Vec3(side * 35, 51), Vec3(side * 35, 116), 10, 12.5, 2.7, self.seed + side + 33
                )
            )
            rows.append(
                TreeRow(
                    Vec3(side * 63, -25), Vec3(side * 63, 103), 12, 12, 2.8, self.seed + side + 43
                )
            )
        return rows

    def build(self) -> tuple[Mesh, list[Mesh], list[Mesh]]:
        """Return ground, world meshes and the objects reflected in water."""
        square = Square(self.seed)
        ground = square.ground()
        ground.extend(self.canal.ground())
        rot = self.rotonde.build()
        reflected = [rot]
        world = [rot, self.canal.build(), self.fountain.build(), self.metro.build(), square.build()]
        if self.trees:
            for row in self.tree_rows():
                mesh = row.build()
                world.append(mesh)
                reflected.append(mesh)
        if self.context:
            # Opposite street behind the viaduct; spaced blocks leave sky gaps.
            for i, x in enumerate((-72, -44, -15, 15, 44, 72)):
                world.append(ParisBlock(Vec3(x, -85), 25, 12, 20 + (i % 3) * 2, seed=i).build())
            # Long buildings on either side establish the basin's city context.
            for side in (-1, 1):
                for i, y in enumerate((-15, 20, 56, 91)):
                    world.append(
                        ParisBlock(
                            Vec3(side * 77, y), 28, 13, 20 + (i % 2) * 3, math.pi / 2, self.seed + i
                        ).build()
                    )
        return ground, world, reflected

    def shadows(self) -> Mesh:
        m = Mesh("AfternoonShadows", "shadows")

        # Shadows use a single world-space sun direction for all four cameras.
        def disc(x, y, rx, ry):
            m.face(
                [
                    Vec3(
                        x + rx * math.cos(i * math.tau / 24),
                        y + ry * math.sin(i * math.tau / 24),
                        0.06,
                    )
                    for i in range(24)
                ],
                "#56614b",
                stroke=None,
                shade=False,
                opacity=0.15,
            )

        disc(8, -23, 15, 14)
        if self.trees:
            for row in self.tree_rows():
                for i in range(row.count):
                    p = row.start + (row.end - row.start) * (i / (row.count - 1))
                    disc(p.x + 4, p.y + 3, row.radius * 1.5, row.radius * 1.1)
        r = self.metro.railway
        pts = [
            r.point(-r.length / 2 + i * r.length / 40, -3, 0) + Vec3(4, 3, 0.06) for i in range(41)
        ]
        pts += [
            r.point(-r.length / 2 + i * r.length / 40, 3, 0) + Vec3(4, 3, 0.06)
            for i in reversed(range(41))
        ]
        m.face(pts, "#596354", stroke=None, two_sided=True, shade=False, opacity=0.18)
        return m
