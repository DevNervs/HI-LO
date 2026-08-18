"""Import an existing DXF (as produced by example_rectangle_pocket.py) and
cut its largest closed profile as an outside contour.

Run example_rectangle_pocket.py first so output/plate.dxf exists, then:
    python3 examples/example_import_dxf_to_gcode.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cam import ContourOperation, Machine, Tool, import_dxf

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
dxf_path = os.path.join(OUT, "plate.dxf")

if not os.path.exists(dxf_path):
    raise SystemExit("Run example_rectangle_pocket.py first to generate output/plate.dxf")


def polygon_area(points):
    total = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


paths = import_dxf(dxf_path)
outline = max(paths, key=lambda p: polygon_area(p.to_polyline()))

tool = Tool(diameter=6.0, feed_rate=800, plunge_rate=200, spindle_speed=12000)
op = ContourOperation(outline, tool, depth=6.0, step_down=2.0, side="outside")

machine = Machine(program_name="Imported DXF outline cut", spindle_speed=tool.spindle_speed)
machine.save([op], os.path.join(OUT, "plate_from_dxf.nc"))

print("Wrote plate_from_dxf.nc to", OUT)
