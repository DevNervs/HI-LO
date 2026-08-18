"""CAM operations: turn a `Path` into a machine-agnostic list of `Move`s.

Moves are in the same Y-up millimeter coordinate system as `cam.geometry`,
with Z=0 at the top of the stock and negative Z going down into the
material. A `Move` is deliberately controller-agnostic (no G-code here) so
any postprocessor (GRBL today, others later) can render it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence

from .geometry import ArcSeg, LineSeg, Path, Point, offset_polygon, point_on_circle, polygon


@dataclass
class Tool:
    diameter: float
    feed_rate: float  # XY cutting feed, mm/min
    plunge_rate: float  # Z feed, mm/min
    spindle_speed: int = 10000


@dataclass
class Move:
    kind: str  # "rapid" | "line" | "arc_cw" | "arc_ccw" | "dwell"
    x: float
    y: float
    z: float
    i: float = None
    j: float = None
    feed: float = None
    dwell: float = None  # seconds, only for kind == "dwell"


def _depth_passes(total_depth: float, step_down: float) -> List[float]:
    total_depth = abs(total_depth)
    step_down = max(abs(step_down), 1e-6)
    n = max(1, math.ceil(total_depth / step_down))
    return [min(step_down * i, total_depth) for i in range(1, n + 1)]


def _segment_to_moves(seg, z: float, feed: float) -> List[Move]:
    if isinstance(seg, LineSeg):
        return [Move("line", seg.end[0], seg.end[1], z, feed=feed)]

    kind = "arc_ccw" if seg.direction == "ccw" else "arc_cw"
    if seg.is_full_circle():
        # Split into two half-circles: some controllers reject an arc whose
        # start and end point are identical.
        half_sweep = 180 if seg.direction == "ccw" else -180
        mid = point_on_circle(seg.center, seg.radius, seg.start_angle + half_sweep)
        i1, j1 = seg.center[0] - seg.start[0], seg.center[1] - seg.start[1]
        i2, j2 = seg.center[0] - mid[0], seg.center[1] - mid[1]
        return [
            Move(kind, mid[0], mid[1], z, i=i1, j=j1, feed=feed),
            Move(kind, seg.end[0], seg.end[1], z, i=i2, j=j2, feed=feed),
        ]
    i, j = seg.center[0] - seg.start[0], seg.center[1] - seg.start[1]
    return [Move(kind, seg.end[0], seg.end[1], z, i=i, j=j, feed=feed)]


@dataclass
class ContourOperation:
    """Cut along (or offset from) a closed or open path."""

    path: Path
    tool: Tool
    depth: float
    step_down: float = 1.0
    side: str = "outside"  # "outside" | "inside" | "on" (no tool-radius offset)
    safe_z: float = 5.0

    def generate(self) -> List[Move]:
        if self.side == "on":
            segments = self.path.segments
        else:
            pts = self.path.to_polyline()
            if pts[0] == pts[-1]:
                pts = pts[:-1]
            radius = self.tool.diameter / 2
            distance = radius if self.side == "outside" else -radius
            offset_pts = offset_polygon(pts, distance)
            if not offset_pts:
                raise ValueError("Tool offset removes the entire contour geometry")
            segments = polygon(offset_pts).segments

        start = segments[0].start
        moves: List[Move] = []
        for depth in _depth_passes(self.depth, self.step_down):
            z = -depth
            moves.append(Move("rapid", start[0], start[1], self.safe_z))
            moves.append(Move("line", start[0], start[1], z, feed=self.tool.plunge_rate))
            for seg in segments:
                moves.extend(_segment_to_moves(seg, z, self.tool.feed_rate))
        moves.append(Move("rapid", start[0], start[1], self.safe_z))
        return moves


def _row_segments(poly, y: float, min_x: float, max_x: float):
    from shapely.geometry import LineString, MultiLineString

    inter = poly.intersection(LineString([(min_x - 1, y), (max_x + 1, y)]))
    if inter.is_empty:
        return []
    geoms = inter.geoms if hasattr(inter, "geoms") else [inter]
    segs = []
    for g in geoms:
        if isinstance(g, LineString) and len(g.coords) >= 2:
            coords = list(g.coords)
            segs.append((coords[0], coords[-1]))
    return segs


@dataclass
class PocketOperation:
    """Clear the interior of a closed path with a raster (zigzag) toolpath."""

    path: Path
    tool: Tool
    depth: float
    step_down: float = 1.0
    stepover: float = 0.4  # fraction of tool diameter between raster rows
    safe_z: float = 5.0
    finishing_pass: bool = True

    def generate(self) -> List[Move]:
        from shapely.geometry import Polygon

        pts = self.path.to_polyline()
        if pts[0] == pts[-1]:
            pts = pts[:-1]
        radius = self.tool.diameter / 2
        rough_pts = offset_polygon(pts, -radius)
        if not rough_pts:
            raise ValueError("Pocket too small for the given tool diameter")
        poly = Polygon(rough_pts)
        min_x, min_y, max_x, max_y = poly.bounds
        step = max(self.tool.diameter * self.stepover, 0.05)

        moves: List[Move] = []
        for depth in _depth_passes(self.depth, self.step_down):
            z = -depth
            y = min_y
            row_index = 0
            while y <= max_y + 1e-9:
                segs = _row_segments(poly, y, min_x, max_x)
                if row_index % 2:
                    segs = [(b, a) for a, b in reversed(segs)]
                for a, b in segs:
                    moves.append(Move("rapid", a[0], a[1], self.safe_z))
                    moves.append(Move("line", a[0], a[1], z, feed=self.tool.plunge_rate))
                    moves.append(Move("line", b[0], b[1], z, feed=self.tool.feed_rate))
                y += step
                row_index += 1
            if self.finishing_pass:
                finish = polygon(rough_pts).segments
                start = finish[0].start
                moves.append(Move("rapid", start[0], start[1], self.safe_z))
                moves.append(Move("line", start[0], start[1], z, feed=self.tool.plunge_rate))
                for seg in finish:
                    moves.extend(_segment_to_moves(seg, z, self.tool.feed_rate))
        moves.append(Move("rapid", moves[-1].x, moves[-1].y, self.safe_z))
        return moves


@dataclass
class DrillOperation:
    """Peck-drill a set of points. GRBL has no canned drilling cycles, so
    this expands the peck cycle into explicit rapid/feed moves."""

    points: Sequence[Point]
    tool: Tool
    depth: float
    peck_depth: float = 2.0
    retract_z: float = 2.0  # height above the surface to retract to between pecks
    safe_z: float = 5.0
    dwell: float = 0.0  # seconds to dwell at the bottom of each peck

    def generate(self) -> List[Move]:
        moves: List[Move] = []
        for x, y in self.points:
            moves.append(Move("rapid", x, y, self.safe_z))
            moves.append(Move("rapid", x, y, self.retract_z))
            current = 0.0
            while current < self.depth - 1e-9:
                current = min(current + self.peck_depth, self.depth)
                moves.append(Move("line", x, y, -current, feed=self.tool.plunge_rate))
                if self.dwell:
                    moves.append(Move("dwell", x, y, -current, dwell=self.dwell))
                moves.append(Move("rapid", x, y, self.retract_z))
            moves.append(Move("rapid", x, y, self.safe_z))
        return moves


@dataclass
class EngraveOperation:
    """Follow the path centerline at a fixed depth (e.g. V-bit engraving);
    no tool-radius offset is applied."""

    path: Path
    tool: Tool
    depth: float
    safe_z: float = 5.0

    def generate(self) -> List[Move]:
        start = self.path.segments[0].start
        z = -self.depth
        moves: List[Move] = [
            Move("rapid", start[0], start[1], self.safe_z),
            Move("line", start[0], start[1], z, feed=self.tool.plunge_rate),
        ]
        for seg in self.path.segments:
            moves.extend(_segment_to_moves(seg, z, self.tool.feed_rate))
        moves.append(Move("rapid", moves[-1].x, moves[-1].y, self.safe_z))
        return moves
