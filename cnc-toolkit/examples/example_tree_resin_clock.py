"""Настенные часы Ø300мм из фанеры 18мм: узор "берёзки/ветки" под заливку
эпоксидной смолой на лицевой стороне, центральное отверстие Ø8мм под вал
механизма, и выемка на обратной стороне под стандартный кварцевый часовой
механизм с ушком (антиповоротным выступом).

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
    EngraveOperation,
    Machine,
    PocketOperation,
    Tool,
    circle,
    export_dxf,
    export_svg,
    polygon,
    polyline,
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
if MVT_BODY_HEIGHT > RECESS_DEPTH:
    print(
        f"Корпус механизма ({MVT_BODY_HEIGHT:.0f} мм) глубже выемки "
        f"({RECESS_DEPTH:.1f} мм) — задняя часть корпуса будет выступать "
        f"за плоскость фанеры на {MVT_BODY_HEIGHT - RECESS_DEPTH:.1f} мм. "
        "Для настенных часов это нормально (в стену не упирается)."
    )

# ---------------------------------------------------------------------------
# Узор "берёзки" — центральные линии канавок под заливку смолой.
# Стилизованная, а не фотографическая копия референса: несколько стволов
# слева от центра, идущих от нижнего края диска вверх с лёгким изгибом,
# у части стволов — развилка ближе к вершине.
# ---------------------------------------------------------------------------
BASE_Y = -(R - 3.0)  # почти у нижнего края диска (запас 3мм от кромки)

TRUNKS = [
    dict(x=-95, top=70, bend=[(-4, 0.3), (3, 0.6), (-2, 0.85)]),
    dict(x=-70, top=95, bend=[(3, 0.25), (-3, 0.5), (2, 0.75)], fork=(0.6, 18, 25)),
    dict(x=-45, top=60, bend=[(-2, 0.4), (2, 0.7)]),
    dict(x=-20, top=110, bend=[(4, 0.3), (-2, 0.6), (3, 0.85)], fork=(0.55, -15, 20)),
    dict(x=5, top=85, bend=[(-3, 0.35), (3, 0.65)]),
    dict(x=25, top=50, bend=[(2, 0.5)]),
]


def _make_trunk(x_base, top_y, bend, base_y=BASE_Y):
    pts = [(x_base, base_y)]
    for dx, frac in bend:
        y = base_y + frac * (top_y - base_y)
        pts.append((x_base + dx, y))
    pts.append((x_base, top_y))
    return pts


def _make_fork(x_base, top_y, frac, end_dx, end_dy, base_y=BASE_Y):
    y0 = base_y + frac * (top_y - base_y)
    return [(x_base, y0), (x_base + end_dx, y0 + end_dy)]


branch_paths = []
for t in TRUNKS:
    branch_paths.append(polyline(_make_trunk(t["x"], t["top"], t["bend"])))
    if "fork" in t:
        frac, edx, edy = t["fork"]
        branch_paths.append(polyline(_make_fork(t["x"], t["top"], frac, edx, edy)))

# ---------------------------------------------------------------------------
# Геометрия
# ---------------------------------------------------------------------------
outline = circle(CX, CY, R)
center_hole = circle(CX, CY, CENTER_HOLE_D / 2)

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

# Объединяем круглую выемку под корпус и выемку под ушко в один контур,
# чтобы выбрать их одной карманной операцией.
from shapely.geometry import Polygon
from shapely.ops import unary_union

body_poly = Polygon(circle(CX, CY, body_r).to_polyline())
ear_poly = Polygon(ear_pts)
combined = unary_union([body_poly, ear_poly])
combined_pts = list(combined.exterior.coords)[:-1]
movement_pocket_front_view = polygon(combined_pts)

# Обратная сторона фрезеруется после переворота заготовки слева направо
# (вокруг вертикальной оси) — поэтому X зеркалим, Y оставляем как есть.
# ВАЖНО: реальная точность совмещения передней/задней операций зависит от
# базирования — рекомендуется сверлить 2 технологических отверстия под
# штифты в жертвенной подложке при первой установке и использовать их же
# при перевороте, этот скрипт фиксацию не считает и не генерирует.
back_pocket_shape = polygon([(-x, y) for x, y in combined_pts])

# ---------------------------------------------------------------------------
# Инструмент и режимы (ориентировочные — подстройте под свой станок/фрезы)
# ---------------------------------------------------------------------------
branch_tool = Tool(diameter=3.0, feed_rate=600, plunge_rate=150, spindle_speed=16000)
BRANCH_DEPTH = 2.0  # мм, неглубокая канавка под заливку смолой

hole_tool = Tool(diameter=8.0, feed_rate=200, plunge_rate=120, spindle_speed=14000)
HOLE_DEPTH = PLY_THICKNESS + 0.3  # с запасом на жертвенную подложку

cutout_tool = Tool(diameter=6.0, feed_rate=900, plunge_rate=250, spindle_speed=18000)
OUTER_CUT_DEPTH = PLY_THICKNESS + 0.3

pocket_tool = Tool(diameter=6.0, feed_rate=900, plunge_rate=200, spindle_speed=18000)

# Проверка на пересечение по толщине: там, где ветки проходят над зоной
# выемки механизма, суммарная снятая толщина не должна съедать материал
# насквозь.
worst_case_removed = BRANCH_DEPTH + RECESS_DEPTH
remaining_wall = PLY_THICKNESS - worst_case_removed
print(
    f"Мин. толщина стенки там, где ветки могут пересечься с выемкой "
    f"механизма: {remaining_wall:.1f} мм"
)
if remaining_wall < 3.0:
    print(
        "ВНИМАНИЕ: в зоне пересечения веток и выемки механизма материала "
        "остаётся меньше 2мм — уменьшите BRANCH_DEPTH или отодвиньте узор "
        f"от центра (тела веток проходят в радиусе до "
        f"{max(abs(t['x']) for t in TRUNKS) + 30}мм от центра, выемка — "
        f"{body_r:.0f}мм)."
    )

# ---------------------------------------------------------------------------
# Операции
# ---------------------------------------------------------------------------
branch_ops = [EngraveOperation(p, branch_tool, depth=BRANCH_DEPTH, safe_z=5.0) for p in branch_paths]
hole_op = DrillOperation([(CX, CY)], hole_tool, depth=HOLE_DEPTH, peck_depth=4.0, retract_z=2.0)
outer_cut_op = ContourOperation(outline, cutout_tool, depth=OUTER_CUT_DEPTH, step_down=6.0, side="outside")
pocket_op = PocketOperation(back_pocket_shape, pocket_tool, depth=RECESS_DEPTH, step_down=4.0, stepover=0.4)

# ---------------------------------------------------------------------------
# Экспорт
# ---------------------------------------------------------------------------
export_svg([outline, center_hole] + branch_paths, os.path.join(OUT, "clock_face_preview.svg"))
export_dxf([outline, center_hole] + branch_paths, os.path.join(OUT, "clock_front.dxf"))
export_dxf([movement_pocket_front_view, center_hole], os.path.join(OUT, "clock_back_pocket_reference.dxf"))

front_machine = Machine(program_name="Clock 300mm - front (branches + hole + cutout)", spindle_speed=16000)
front_machine.save(
    branch_ops + [hole_op, outer_cut_op],
    os.path.join(OUT, "clock_front.nc"),
)

back_machine = Machine(program_name="Clock 300mm - back (movement recess, flip left-right)", spindle_speed=18000)
back_machine.save([pocket_op], os.path.join(OUT, "clock_back.nc"))

print("Готово: clock_face_preview.svg, clock_front.dxf, clock_back_pocket_reference.dxf,")
print("        clock_front.nc, clock_back.nc  ->", OUT)
