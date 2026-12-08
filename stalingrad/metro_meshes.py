"""Geometry records used by the metro audit, independent of SVG layer names."""

from .geometry import Mesh


class RibbonMesh(Mesh):
    def __init__(self, owner, railway_index, metro_side, gauge, has_trusses):
        super().__init__(owner)
        self.railway_index = railway_index
        self.metro_side = metro_side
        self.gauge = gauge
        self.has_trusses = has_trusses
        self.pillar_side = -metro_side
        self.pillar_records = []
        self.header_records = []
        self.support_stations = []


class TrainMesh(Mesh):
    def __init__(self, owner, railway_index, metro_side, gauge=1.8):
        super().__init__(owner)
        self.railway_index = railway_index
        self.metro_side = metro_side
        self.gauge = gauge
        self.car_centers = []
        self.wheel_contacts = []
        self.body_shells = []
        self.car_poses = []
        self.couplings = []
