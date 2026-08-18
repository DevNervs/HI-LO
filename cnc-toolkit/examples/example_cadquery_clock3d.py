"""3D-модель часов Ø300x18 в CadQuery (бесплатный параметрический CAD на
ядре OpenCASCADE — том же, что во FreeCAD): диск, выемка под механизм с
ушком и центральное отверстие. Экспорт в STEP (для любого CAD) и STL.

Требует: pip install -r requirements-3d.txt
Run: python3 examples/example_cadquery_clock3d.py
"""
import os

import cadquery as cq

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(OUT, exist_ok=True)

PLY = 18.0
R = 150.0
HOLE_D = 8.0
BODY_D = 53.0  # выемка: корпус 50 + зазор 2x1.5
RECESS = 13.0
EAR_W, EAR_REACH = 9.0, 7.0

clock = (
    cq.Workplane("XY")
    .circle(R).extrude(PLY)
    # выемка под механизм с обратной стороны (Z=PLY)
    .faces(">Z").workplane()
    .circle(BODY_D / 2).cutBlind(-RECESS)
    # выемка под ушко (вверх от корпуса)
    .faces(">Z").workplane()
    .center(0, BODY_D / 2 - 2 + (EAR_REACH + 2) / 2)
    .rect(EAR_W, EAR_REACH + 2).cutBlind(-RECESS)
    # центральное отверстие под вал
    .faces("<Z").workplane(centerOption="CenterOfBoundBox")
    .circle(HOLE_D / 2).cutThruAll()
)

cq.exporters.export(clock, os.path.join(OUT, "clock3d.step"))
cq.exporters.export(clock, os.path.join(OUT, "clock3d.stl"))
print("Объём детали:", round(clock.val().Volume() / 1000), "см^3")
print("Готово: clock3d.step, clock3d.stl ->", OUT)
