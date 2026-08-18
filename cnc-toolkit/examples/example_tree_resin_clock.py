"""Настенные часы Ø300мм из фанеры 18мм: силуэты деревьев под заливку
эпоксидной смолой на лицевой стороне, центральное отверстие Ø8мм под вал
механизма, и выемка на обратной стороне под стандартный кварцевый часовой
механизм с ушком (антиповоротным выступом).

Узор — как на референсе: сплошные СИЛУЭТЫ стволов и веток переменной
ширины (широкие у основания, сужаются к вершине), растущие из нижне-левой
кромки диска и расходящиеся веером вверх, срезанные краем круга. Каждый
силуэт выбирается карманной операцией на глубину RESIN_DEPTH и заливается
смолой. Стволы выходят на кромку диска — при заливке торец в этих местах
нужно закрыть скотчем/опалубкой, иначе смола вытечет.

ВАЖНО про механизм: ниже заданы ТИПОВЫЕ размеры самого распространённого
дешёвого "тихого" механизма с ушком, который обычно и берут под такие
проекты (резин-арт из фанеры), в варианте с удлинённым валом под толстую
фанеру. У конкретного экземпляра они могут отличаться на 1-3мм — перед
резкой ОБЯЗАТЕЛЬНО измерьте штангенциркулем:
  - диаметр круглого корпуса механизма (MVT_BODY_D),
  - высоту корпуса от привалочной плоскости до задней стенки, БЕЗ
    выпуклой крышки батарейного отсека (MVT_BODY_HEIGHT),
  - длину вала от привалочной плоскости до кончика резьбы (MVT_SHAFT_LENGTH),
  - ширину и вылет ушка (MVT_EAR_WIDTH / MVT_EAR_REACH),
и поправьте константы.

Run: python3 examples/example_tree_resin_clock.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cam import (
    ContourOperation,
    DrillOperation,
    Machine,
    PocketOperation,
    Tool,
    circle,
    export_dxf,
    export_svg,
    polygon,
)

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------------------
# Заготовка
# ---------------------------------------------------------------------------
PLY_THICKNESS = 18.0  # мм, толщина фанеры
DISC_DIAMETER = 300.0  # мм, диаметр часов
CENTER_HOLE_D = 8.0  # мм, отверстие по центру под вал механизма

CX, CY = 0.0, 0.0  # центр диска — начало координат
R = DISC_DIAMETER / 2

# ---------------------------------------------------------------------------
# Механизм (см. предупреждение в шапке файла — сверьте со своим!)
# ---------------------------------------------------------------------------
MVT_BODY_D = 50.0  # мм, диаметр круглого корпуса механизма
MVT_BODY_CLEARANCE = 1.5  # мм, зазор на посадку корпуса (на радиус)
MVT_BODY_HEIGHT = 12.0  # мм, высота корпуса от привалочной плоскости до
# задней стенки (без крышки батарейного отсека — она обычно и так
# выступает наружу за пределы выемки, это нормально)
MVT_SHAFT_LENGTH = 20.0  # мм, длина вала от привалочной плоскости до
# кончика резьбы (вариант "под толстую фанеру")
MVT_EAR_WIDTH = 9.0  # мм, ширина ушка
MVT_EAR_REACH = 7.0  # мм, вылет ушка за пределы корпуса
MVT_EAR_ANGLE = 90.0  # градус направления ушка от центра (90° = вверх)

HANDS_STACK = 8.0  # мм, минимальный запас вала перед лицевой стороной
# под ступицы стрелок + шайбу + гайку
STRUCTURAL_MIN_SKIN = 5.0  # мм, минимальная толщина "кожи" под циферблатом
# для прочности (не резать тоньше, иначе будет хрупко и поведёт)

# --- расчёт глубины выемки под механизм ------------------------------------
# Цель — утопить механизм максимально глубоко (минимум корпуса торчит
# сзади), но не тоньше конструктивного минимума "кожи" под циферблатом и
# так, чтобы вала хватало на стрелки+шайбу+гайку. Запас вала СВЕРХ
# необходимого — не проблема (гайка просто накрутится дальше по резьбе),
# а вот нехватка — проблема, поэтому в качестве "кожи" берём наименьшее
# из допустимых значений.
skin_min = STRUCTURAL_MIN_SKIN
skin_max_for_hands = MVT_SHAFT_LENGTH - HANDS_STACK  # толще нельзя — не
# хватит выступа вала под стрелки

if skin_min <= skin_max_for_hands:
    front_skin = skin_min
else:
    # Вала физически не хватает на конструктивный минимум "кожи" + запас
    # под стрелки одновременно — берём максимум, что даёт вал, и громко
    # предупреждаем (нужен механизм с более длинным валом).
    front_skin = skin_max_for_hands

RECESS_DEPTH = round(PLY_THICKNESS - front_skin, 1)
front_protrusion = MVT_SHAFT_LENGTH - front_skin

print(f"Толщина фанеры: {PLY_THICKNESS} мм")
print(f"Толщина 'кожи' под циферблатом (над выемкой): {front_skin:.1f} мм")
print(f"Глубина выемки под механизм: {RECESS_DEPTH:.1f} мм")
print(
    f"Вал выступит перед лицевой стороной на ~{front_protrusion:.1f} мм "
    f"(нужно от {HANDS_STACK:.0f} мм под стрелки/шайбу/гайку)"
)
if skin_min > skin_max_for_hands:
    print(
        "ВНИМАНИЕ: длины вала не хватает одновременно и на конструктивный "
        "минимум 'кожи', и на запас под стрелки — нужен механизм с более "
        "длинным валом (или уменьшите STRUCTURAL_MIN_SKIN на свой страх и риск)."
    )

# ---------------------------------------------------------------------------
# Геометрия выемки под механизм (нужна раньше узора — узор проверяется на
# пересечение с ней по остаточной толщине)
# ---------------------------------------------------------------------------
from shapely.geometry import Polygon
from shapely.ops import unary_union

body_r = MVT_BODY_D / 2 + MVT_BODY_CLEARANCE


def _rotate(pt, angle_deg, origin=(0.0, 0.0)):
    a = math.radians(angle_deg)
    ox, oy = origin
    x, y = pt[0] - ox, pt[1] - oy
    return (x * math.cos(a) - y * math.sin(a) + ox, x * math.sin(a) + y * math.cos(a) + oy)


ear_inner = body_r - 2.0  # немного заходит под корпус, чтобы не было ступеньки
ear_outer = body_r + MVT_EAR_REACH
half_w = MVT_EAR_WIDTH / 2
ear_local = [(-half_w, ear_inner), (half_w, ear_inner), (half_w, ear_outer), (-half_w, ear_outer)]
ear_pts = [_rotate(p, MVT_EAR_ANGLE - 90.0) for p in ear_local]

body_poly = Polygon(circle(CX, CY, body_r).to_polyline())
ear_poly = Polygon(ear_pts)
recess_zone = unary_union([body_poly, ear_poly])
combined_pts = list(recess_zone.exterior.coords)[:-1]
movement_pocket_front_view = polygon(combined_pts)

# Обратная сторона фрезеруется после переворота заготовки слева направо
# (вокруг вертикальной оси) — поэтому X зеркалим, Y оставляем как есть.
# ВАЖНО: реальная точность совмещения передней/задней операций зависит от
# базирования — рекомендуется сверлить 2 технологических отверстия под
# штифты в жертвенной подложке при первой установке и использовать их же
# при перевороте, этот скрипт фиксацию не считает и не генерирует.
back_pocket_shape = polygon([(-x, y) for x, y in combined_pts])

# ---------------------------------------------------------------------------
# Узор: силуэты деревьев переменной ширины (как на референсе).
# Каждая ветка задана опорными точками осевой линии (x, y, ширина_мм):
# широкая у основания, сужается к вершине. Из осевой линии строится
# замкнутый сужающийся полигон, обрезается кругом диска и выбирается
# карманом под заливку смолой.
# ---------------------------------------------------------------------------
RESIN_DEPTH = 4.0  # мм, глубина выборки под смолу

# Композиция по референсу. Ключевые черты оригинала:
#   - главный ствол НАКЛОНЁН — растёт снизу-слева и уходит вправо-вверх,
#     вся композиция читается диагональю;
#   - его V-развилка раскрывается прямо над стрелками, обе ветви уходят
#     за верхнюю кромку диска (~12 и ~1 час);
#   - в верхне-левой четверти — веер из тонких, почти параллельных
#     диагональных веток (сильный контраст толщины со стволами);
#   - у левой кромки — обрезанный кромкой фрагмент ствола и пара
#     тонких прутиков.
# Ветки начинаются точно на осевой линии родителя (перекрываются с ним).
BRANCHES = [
    # === дерево А (главное, наклонное) ==================================
    # ствол: снизу-слева, наклоняется вправо по мере роста, доходит до
    # развилки чуть выше уровня стрелок
    [(-58, -142, 15), (-45, -60, 14), (-38, 20, 13), (-32, 48, 12)],
    # левая ветвь V — продолжение ствола, уходит за верх у ~12 часов
    [(-32, 48, 12), (-18, 110, 10), (-8, 154, 9)],
    # правая ветвь V — раскрывается над стрелками, уходит за верх у ~1 часа
    [(-32, 48, 10), (0, 95, 7), (38, 154, 5.5)],
    # === дерево B (левое, с веером тонких веток) ========================
    # ствол почти вертикальный, уходит за верхне-левую кромку
    [(-98, -116, 12), (-90, -20, 10), (-84, 60, 9), (-79, 132, 7.5)],
    # веер тонких веток вправо-вверх (~30°), параллельных друг другу
    [(-88, -5, 5), (-60, 60, 4), (-40, 105, 3.5)],
    [(-86, 30, 5), (-60, 90, 4), (-44, 132, 3.5)],
    [(-83, 65, 4.5), (-64, 110, 3.8), (-50, 147, 3.2)],
    # === дерево C (фрагмент у левой кромки, обрезан кромкой) ============
    [(-132, -74, 9), (-120, 0, 8), (-114, 60, 7)],
    # тонкая ветка-вилка от него
    [(-119, 10, 4.5), (-104, 55, 3.5)],
    # === одинокий прутик ниже, у кромки (как на фото) ===================
    [(-142, -56, 5), (-123, -5, 4), (-116, 25, 3.5)],
]


def tapered_polygon(nodes):
    """Замкнутый полигон переменной ширины вокруг осевой линии.

    nodes: [(x, y, width), ...] от основания к вершине. Нормаль в вершине
    ломаной — усреднение нормалей соседних сегментов (для плавных линий
    без самопересечений этого достаточно).
    """
    pts = [(n[0], n[1]) for n in nodes]
    widths = [n[2] for n in nodes]
    normals = []
    seg_normals = []
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        seg_normals.append((-dy / length, dx / length))
    for i in range(len(pts)):
        if i == 0:
            nx, ny = seg_normals[0]
        elif i == len(pts) - 1:
            nx, ny = seg_normals[-1]
        else:
            nx = seg_normals[i - 1][0] + seg_normals[i][0]
            ny = seg_normals[i - 1][1] + seg_normals[i][1]
            length = math.hypot(nx, ny)
            nx, ny = nx / length, ny / length
        normals.append((nx, ny))
    left = [(p[0] + nx * w / 2, p[1] + ny * w / 2) for p, (nx, ny), w in zip(pts, normals, widths)]
    right = [(p[0] - nx * w / 2, p[1] - ny * w / 2) for p, (nx, ny), w in zip(pts, normals, widths)]
    return Polygon(left + right[::-1]).buffer(0)


disc_poly = Polygon(circle(CX, CY, R).to_polyline())

tree_paths = []  # cam.Path полигоны для экспорта/фрезеровки
tree_shapely = []  # те же контуры в shapely для проверок
for i, br in enumerate(BRANCHES):
    poly = tapered_polygon(br).intersection(disc_poly)
    if poly.is_empty:
        continue
    pieces = poly.geoms if poly.geom_type == "MultiPolygon" else [poly]
    for piece in pieces:
        if piece.area < 20:  # отсечь микрообрезки на кромке
            continue
        pts = list(piece.exterior.coords)[:-1]
        tree_paths.append(polygon(pts))
        tree_shapely.append(piece)

# --- проверки узора --------------------------------------------------------
# 1) Пересечение с зоной выемки механизма по остаточной толщине:
pattern_union = unary_union(tree_shapely)
overlap = pattern_union.intersection(recess_zone)
remaining_over_recess = PLY_THICKNESS - RECESS_DEPTH - RESIN_DEPTH
if not overlap.is_empty and overlap.area > 1:
    print(
        f"ВНИМАНИЕ: узор пересекается с зоной выемки механизма "
        f"(площадь {overlap.area:.0f} мм²), остаточная стенка там всего "
        f"{remaining_over_recess:.1f} мм — сдвиньте ветки или уменьшите глубины!"
    )
else:
    dist = pattern_union.distance(recess_zone)
    print(f"Узор не заходит в зону выемки механизма (зазор {dist:.1f} мм) — ок")

# 2) Зазор вокруг центрального отверстия (под шайбу/гайку и ступицы стрелок):
hub_clear = pattern_union.distance(Polygon(circle(CX, CY, CENTER_HOLE_D / 2).to_polyline()))
print(f"Зазор от узора до центрального отверстия: {hub_clear:.1f} мм")

# 3) Объём смолы на заливку (с ~10% запасом на впитывание в фанеру):
resin_ml = pattern_union.area * RESIN_DEPTH / 1000.0
print(f"Площадь выборки под смолу: {pattern_union.area:.0f} мм², "
      f"смолы ~{resin_ml:.0f}-{resin_ml * 1.15:.0f} мл")

# ---------------------------------------------------------------------------
# Прочая геометрия
# ---------------------------------------------------------------------------
outline = circle(CX, CY, R)
center_hole = circle(CX, CY, CENTER_HOLE_D / 2)

# ---------------------------------------------------------------------------
# Инструмент и режимы (ориентировочные — подстройте под свой станок/фрезы)
# ---------------------------------------------------------------------------
# Кончики веток тоньше диаметра фрезы фреза физически не выберет — карман
# просто закончится там, где фреза уже не влезает (кончик получится чуть
# короче и скруглённым, на общий вид не влияет).
pattern_tool = Tool(diameter=3.0, feed_rate=700, plunge_rate=180, spindle_speed=18000)

hole_tool = Tool(diameter=8.0, feed_rate=200, plunge_rate=120, spindle_speed=14000)
HOLE_DEPTH = PLY_THICKNESS + 0.3  # с запасом на жертвенную подложку

cutout_tool = Tool(diameter=6.0, feed_rate=900, plunge_rate=250, spindle_speed=18000)
OUTER_CUT_DEPTH = PLY_THICKNESS + 0.3

pocket_tool = Tool(diameter=6.0, feed_rate=900, plunge_rate=200, spindle_speed=18000)

# ---------------------------------------------------------------------------
# Операции
# ---------------------------------------------------------------------------
pattern_ops = []
for p in tree_paths:
    try:
        pattern_ops.append(
            PocketOperation(p, pattern_tool, depth=RESIN_DEPTH, step_down=2.0, stepover=0.4)
        )
    except ValueError:
        pass  # осколок уже, чем фреза — пропускаем

hole_op = DrillOperation([(CX, CY)], hole_tool, depth=HOLE_DEPTH, peck_depth=4.0, retract_z=2.0)
outer_cut_op = ContourOperation(outline, cutout_tool, depth=OUTER_CUT_DEPTH, step_down=6.0, side="outside")
back_pocket_op = PocketOperation(back_pocket_shape, pocket_tool, depth=RECESS_DEPTH, step_down=4.0, stepover=0.4)

# ---------------------------------------------------------------------------
# Экспорт
# ---------------------------------------------------------------------------
export_svg([outline, center_hole] + tree_paths, os.path.join(OUT, "clock_face_preview.svg"))
export_dxf([outline, center_hole] + tree_paths, os.path.join(OUT, "clock_front.dxf"))
export_dxf([movement_pocket_front_view, center_hole], os.path.join(OUT, "clock_back_pocket_reference.dxf"))

front_machine = Machine(program_name="Clock 300mm - front (tree pockets + hole + cutout)", spindle_speed=18000)
front_machine.save(
    pattern_ops + [hole_op, outer_cut_op],
    os.path.join(OUT, "clock_front.nc"),
)

back_machine = Machine(program_name="Clock 300mm - back (movement recess, flip left-right)", spindle_speed=18000)
back_machine.save([back_pocket_op], os.path.join(OUT, "clock_back.nc"))

print("Готово: clock_face_preview.svg, clock_front.dxf, clock_back_pocket_reference.dxf,")
print("        clock_front.nc, clock_back.nc  ->", OUT)
