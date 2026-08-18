"""Peck-drill a 4-hole mounting pattern with a 3mm drill, 8mm deep, 2mm pecks.

Run: python3 examples/example_circle_drill.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cam import DrillOperation, Machine, Tool

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(OUT, exist_ok=True)

hole_pattern = [(10, 10), (50, 10), (10, 30), (50, 30)]

tool = Tool(diameter=3.0, feed_rate=300, plunge_rate=150, spindle_speed=9000)
drill = DrillOperation(hole_pattern, tool, depth=8.0, peck_depth=2.0, retract_z=2.0, dwell=0.2)

machine = Machine(program_name="4x mounting hole pattern", spindle_speed=tool.spindle_speed)
machine.save([drill], os.path.join(OUT, "drill.nc"))

print("Wrote drill.nc to", OUT)
