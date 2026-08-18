from .geometry import Path, LineSeg, ArcSeg, rectangle, circle, polygon, polyline
from .toolpath import ContourOperation, PocketOperation, DrillOperation, EngraveOperation, Tool
from .gcode import Machine
from .svg_io import export_svg, import_svg
from .dxf_io import export_dxf, import_dxf

# 3D-обработка (SurfaceRasterOperation) не импортируется здесь, чтобы
# базовый пакет работал без opencamlib: `from cam.surface import
# SurfaceRasterOperation` — только при установленном requirements-3d.txt.

__all__ = [
    "Path", "LineSeg", "ArcSeg", "rectangle", "circle", "polygon", "polyline",
    "ContourOperation", "PocketOperation", "DrillOperation", "EngraveOperation", "Tool",
    "Machine",
    "export_svg", "import_svg",
    "export_dxf", "import_dxf",
]
