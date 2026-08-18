# cnc-toolkit

Небольшой Python-инструментарий для проектирования 2D/2.5D деталей и
генерации управляющих программ (G-code) для ЧПУ-станков — то есть весь
путь "вектор -> траектория инструмента -> G-code" без внешних CAD/CAM
программ.

## Возможности

- **Геометрия** (`cam.geometry`) — линии, дуги, окружности, прямоугольники,
  полигоны; смещение контура (эквидистанта) на радиус инструмента.
- **SVG** (`cam.svg_io`) — экспорт векторов в SVG (для предпросмотра/лазера)
  и импорт базовых SVG-фигур (`rect`, `circle`, `polygon`, `polyline`,
  `path` с командами M/L/H/V/Z).
- **DXF** (`cam.dxf_io`) — экспорт/импорт DXF через `ezdxf`, с точным
  сохранением дуг и окружностей (совместимо с AutoCAD, Fusion 360,
  LibreCAD, QCAD и т.д.).
- **Траектории** (`cam.toolpath`) — операции обработки:
  - `ContourOperation` — контурная резка (снаружи/внутри/по линии),
    несколько проходов по глубине;
  - `PocketOperation` — выборка кармана растровой (зигзаг) траекторией с
    учётом радиуса инструмента и чистовым проходом по контуру;
  - `DrillOperation` — сверление с "пёклингом" (периодическим выводом
    сверла для удаления стружки);
  - `EngraveOperation` — гравировка по осевой линии контура (например,
    V-образной фрезой), без смещения на радиус инструмента.
- **G-code** (`cam.gcode`, `cam.postprocessors.grbl`) — на данный момент
  один постпроцессор, **GRBL** (популярен для настольных фрезерных,
  лазерных и плазменных станков на Arduino). У GRBL нет консервных циклов
  (G81 и т.п.), поэтому сверление уже разворачивается в явные G0/G1-команды.
  Чтобы добавить свой постпроцессор (Mach3, LinuxCNC, Fanuc и т.д.),
  создайте модуль в `cam/postprocessors/` с классом, реализующим
  `render(moves) -> str`, и зарегистрируйте его в `cam/gcode.py`.

Система координат — миллиметры, X вправо, Y вверх (математическое/CAD
соглашение, вид на стол станка сверху), Z=0 — верх заготовки, отрицательные
значения — вглубь материала.

## Установка

```bash
cd cnc-toolkit
pip install -r requirements.txt
```

Полное окружение, включая бесплатный 3D CAD/CAM-стек (одной командой,
ставит и OpenSCAD через apt):

```bash
bash cnc-toolkit/setup_env.sh
```

## 3D: бесплатный CAD/CAM-стек (аналог ArtCAM/Aspire без лицензий)

Готовых MCP-серверов для ArtCAM/Vectric не существует (у этих программ
нет публичного API), поэтому объёмная часть построена на свободных
инструментах, работающих headless прямо в этой среде:

- **CadQuery** (`pip install -r requirements-3d.txt`) — параметрический
  CAD на ядре OpenCASCADE (том же, что во FreeCAD): твердотельное
  моделирование скриптом, экспорт **STEP/STL/DXF**. Роль Fusion/FreeCAD.
- **opencamlib** — 3D CAM: обработка рельефа по STL алгоритмами
  drop-cutter/waterline (шаровая, цилиндрическая, тороидальная фреза).
  Роль 3D-модуля ArtCAM. Обёрнут в `cam.surface.SurfaceRasterOperation`:
  черновые слои + чистовой проход -> `Move` -> наш GRBL-постпроцессор.
- **OpenSCAD** (apt) — параметрическое 3D-моделирование кодом, рендер в
  STL из командной строки.

Примеры:

```bash
python3 examples/example_cadquery_clock3d.py    # 3D-модель часов -> STEP + STL
python3 examples/example_3d_relief_to_gcode.py  # рельеф -> черновая+чистовая -> G-code
```

Цепочка целиком: **CadQuery/OpenSCAD (модель) -> STL ->
SurfaceRasterOperation (CAM) -> GRBL G-code**. STEP-файлы при этом
открываются в любом настольном CAD (FreeCAD, Fusion, SolidWorks), если
захочется довести модель руками.

## Быстрый старт

```python
from cam import rectangle, Tool, ContourOperation, PocketOperation, Machine, export_svg, export_dxf

outline = rectangle(0, 0, 60, 40)          # прямоугольная заготовка 60x40мм
pocket_shape = rectangle(15, 12.5, 30, 15)  # карман 30x15мм

tool = Tool(diameter=6.0, feed_rate=800, plunge_rate=200, spindle_speed=12000)

pocket = PocketOperation(pocket_shape, tool, depth=3.0, step_down=1.5)
outside = ContourOperation(outline, tool, depth=6.0, step_down=2.0, side="outside")

export_svg([outline, pocket_shape], "plate.svg")
export_dxf([outline, pocket_shape], "plate.dxf")

Machine(program_name="60x40 plate").save([pocket, outside], "plate.nc")
```

Готовые примеры лежат в `examples/`:

```bash
python3 examples/example_rectangle_pocket.py       # карман + контурная резка -> output/
python3 examples/example_circle_drill.py           # сверление 4 отверстий -> output/
python3 examples/example_import_dxf_to_gcode.py     # импорт DXF и резка контура -> output/
```

## Тесты

```bash
pip install pytest
pytest tests/
```

## Как этим пользоваться в разговоре с Claude

Опишите деталь (форму, размеры, материал, толщину, инструмент, тип
обработки — резка/карман/сверление/гравировка) — Claude напишет или
подправит скрипт на основе `cam`, сгенерирует SVG/DXF для проверки формы и
`.nc`-файл с G-code под GRBL, готовый к загрузке в такие программы
управления станком, как Universal G-code Sender, CNCjs или bCNC.
