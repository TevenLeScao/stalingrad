"""Closed coach meshes built from rigid bogie-contact poses."""

import math
from dataclasses import dataclass

from . import palette as P
from .geometry import Vec3
from .metro_meshes import TrainMesh
from .train_geometry import fit_train


@dataclass
class OrbitMetroTrain:
    railway: object
    number: int
    station: float
    cars: int = 3
    car_length: float = 8.3
    gap: float = 0.8
    width: float = 2.6
    height: float = 2.65
    normal_side: int | None = None

    def build(self):
        r = self.railway
        normal_side = (
            self.normal_side
            if self.normal_side is not None
            else (1 if r.frame(self.station).normal.y >= 0 else -1)
        )
        if normal_side not in (-1, 1):
            raise ValueError("normal_side must be +1 or -1")
        m = TrainMesh(
            f"{self.number:02d} / METRO ORBIT / metro train",
            getattr(r, "index", self.number - 1),
            normal_side,
        )
        length_limit = min(self.car_length, getattr(r, "orientation_coach_length", self.car_length))
        poses = fit_train(
            r, self.station, self.cars, length_limit, self.gap, self.width, self.height, normal_side
        )
        m.car_poses = poses
        transforms = []
        for i, pose in enumerate(poses):
            first_primitive = len(m.primitives)
            t = pose.transform
            transforms.append(t)
            length = pose.length
            scale = length / 8.3
            half, w, h = length / 2, self.width / 2, self.height
            shell = []
            underframe = m.box(
                Vec3(0, 0, 0.27),
                Vec3(length - 0.3, self.width - 0.2, 0.1),
                P.STEEL,
                transform=t,
                stroke=None,
            )
            m.detail(
                underframe[0],
                (
                    t(Vec3(-1.1 * scale, -0.55, 0.22)),
                    t(Vec3(1.1 * scale, -0.55, 0.22)),
                    t(Vec3(1.1 * scale, 0.55, 0.22)),
                    t(Vec3(-1.1 * scale, 0.55, 0.22)),
                ),
                P.STEEL_LIGHT,
            )
            for j, s in enumerate(pose.wheel_stations):
                f = r.frame(s)
                bt = lambda p, f=f: (
                    f.origin
                    + f.tangent * p.x
                    + f.across * (normal_side * p.y)
                    + f.normal * (normal_side * p.z)
                )
                bogie = m.box(
                    Vec3(0, 0, 0.18), Vec3(1.7, 1.8, 0.36), P.STEEL, transform=bt, stroke=None
                )
                contact = (bt(Vec3(0, -0.9, 0)), bt(Vec3(0, 0.9, 0)))
                m.detail(bogie[0], contact, None, P.STEEL)
                m.wheel_contacts.append((s, contact))
                attachment = t(Vec3((-1 if j == 0 else 1) * pose.wheelbase / 2, 0, 0.14))
                m.beam(bt(Vec3(0, 0, 0.36)), attachment, 0.14, 0.14, P.STEEL, stroke=None)
            for side in (-1, 1):
                y = side * w
                points = (
                    t(Vec3(-half, y, 0.32)),
                    t(Vec3(half, y, 0.32)),
                    t(Vec3(half, y, h - 0.22)),
                    t(Vec3(-half, y, h - 0.22)),
                )
                if side > 0:
                    points = tuple(reversed(points))
                face = m.face(points, P.TEAL, stroke=None, normal=pose.across * side)
                shell.append(face)
                for x, door in ((-2.8, False), (-0.9, True), (0.9, True), (2.8, False)):
                    x *= scale
                    z0 = 0.48 if door else 1.25
                    width = (0.60 if door else 0.67) * scale
                    m.detail(
                        face,
                        (
                            t(Vec3(x - width, y, z0)),
                            t(Vec3(x + width, y, z0)),
                            t(Vec3(x + width, y, h - 0.48)),
                            t(Vec3(x - width, y, h - 0.48)),
                        ),
                        P.GLASS,
                    )
                    if door:
                        m.detail(
                            face, (t(Vec3(x, y, 0.48)), t(Vec3(x, y, h - 0.48))), None, P.STEEL
                        )
            cross = ((-w, h - 0.22), (-w * 0.72, h), (w * 0.72, h), (w, h - 0.22))
            for (y, z), (yy, zz) in zip(cross, cross[1:]):
                roof = m.face(
                    (
                        t(Vec3(-half, y, z)),
                        t(Vec3(half, y, z)),
                        t(Vec3(half, yy, zz)),
                        t(Vec3(-half, yy, zz)),
                    ),
                    P.STEEL_LIGHT,
                    stroke=None,
                )
                shell.append(roof)
                if z == h and zz == h:
                    for x in (-1.9, 1.9):
                        x *= scale
                        m.detail(
                            roof,
                            (
                                t(Vec3(x - 0.75 * scale, -0.5, h)),
                                t(Vec3(x + 0.75 * scale, -0.5, h)),
                                t(Vec3(x + 0.75 * scale, 0.5, h)),
                                t(Vec3(x - 0.75 * scale, 0.5, h)),
                            ),
                            P.STEEL_LIGHT,
                        )
                        for dx in (-0.3, 0.3):
                            m.detail(
                                roof,
                                (t(Vec3(x + dx * scale, -0.5, h)), t(Vec3(x + dx * scale, 0.5, h))),
                                None,
                                P.STEEL,
                            )
            floor = m.face(
                (
                    t(Vec3(-half, -w, 0.32)),
                    t(Vec3(-half, w, 0.32)),
                    t(Vec3(half, w, 0.32)),
                    t(Vec3(half, -w, 0.32)),
                ),
                P.STEEL,
                stroke=None,
                normal=pose.normal * -1,
            )
            shell.append(floor)
            for end in (-1, 1):
                x = end * half
                points = (
                    t(Vec3(x, -w, 0.32)),
                    t(Vec3(x, w, 0.32)),
                    t(Vec3(x, w, h - 0.22)),
                    t(Vec3(x, w * 0.72, h)),
                    t(Vec3(x, -w * 0.72, h)),
                    t(Vec3(x, -w, h - 0.22)),
                )
                if end < 0:
                    points = tuple(reversed(points))
                face = m.face(points, P.TEAL, stroke=None, normal=pose.tangent * end)
                shell.append(face)
                cab = (i == 0 and end == -1) or (i == self.cars - 1 and end == 1)
                if cab:
                    m.detail(
                        face,
                        (
                            t(Vec3(x, -0.98, 1.25)),
                            t(Vec3(x, 0.98, 1.25)),
                            t(Vec3(x, 0.98, h - 0.45)),
                            t(Vec3(x, -0.98, h - 0.45)),
                        ),
                        P.GLASS,
                    )
                    for y in (-0.8, 0.8):
                        m.detail(
                            face,
                            [
                                t(
                                    Vec3(
                                        x,
                                        y + 0.22 * math.cos(j * math.tau / 12),
                                        0.77 + 0.22 * math.sin(j * math.tau / 12),
                                    )
                                )
                                for j in range(12)
                            ],
                            P.STEEL_LIGHT,
                        )
                else:
                    m.detail(
                        face,
                        (
                            t(Vec3(x, -0.48, 0.65)),
                            t(Vec3(x, 0.48, 0.65)),
                            t(Vec3(x, 0.48, 2.05)),
                            t(Vec3(x, -0.48, 2.05)),
                        ),
                        P.GLASS,
                    )
            car_primitives = m.primitives[first_primitive:]
            m.car_centers.append(
                sum((p.center for p in car_primitives), Vec3(0, 0, 0)) * (1 / len(car_primitives))
            )
            m.body_shells.append(tuple(shell))
        m.couplings = []
        for a, b in zip(poses, poses[1:]):
            ends = (
                a.transform(Vec3(a.length / 2, 0, 0.45)),
                b.transform(Vec3(-b.length / 2, 0, 0.45)),
            )
            m.couplings.append(ends)
            m.beam(*ends, 0.16, 0.16, P.STEEL, stroke=None)
        return m
