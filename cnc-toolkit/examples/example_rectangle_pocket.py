"""Mill a 60x40mm plate: pocket a 30x15mm rectangle 3mm deep, then cut the
outside profile through 6mm stock with a 6mm end mill.

Run: python3 examples/example_rectangle_pocket.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cam import ContourOperation, Machine, PocketOperation, Tool, export_dxf, export_svg, rectangle

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(OUT, exist_ok=True)

outline = rectangle(0, 0, 60, 40)
pocket_shape = rectangle(15, 12.5, 30, 15)

tool = Tool(diameter=6.0, feed_rate=800, plunge_rate=200, spindle_speed=12000)

pocket = PocketOperation(pocket_shape, tool, depth=3.0, step_down=1.5, stepover=0.4)
outside = ContourOperation(outline, tool, depth=6.0, step_down=2.0, side="outside")

export_svg([outline, pocket_shape], os.path.join(OUT, "plate.svg"))
export_dxf([outline, pocket_shape], os.path.join(OUT, "plate.dxf"))

machine = Machine(program_name="60x40 plate - pocket + cutout", spindle_speed=tool.spindle_speed)
machine.save([pocket, outside], os.path.join(OUT, "plate.nc"))

print("Wrote plate.svg, plate.dxf, plate.nc to", OUT)
