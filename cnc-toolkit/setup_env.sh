#!/usr/bin/env bash
# Установка полного бесплатного CAD/CAM-окружения для cnc-toolkit.
# Запускать в свежей сессии (Claude Code on the web / контейнер Ubuntu):
#   bash cnc-toolkit/setup_env.sh
set -euo pipefail

cd "$(dirname "$0")"

echo "== Базовый 2D/2.5D стек (ezdxf, shapely) =="
pip install -q -r requirements.txt

echo "== 3D стек: CadQuery (CAD) + opencamlib (CAM) =="
pip install -q -r requirements-3d.txt

echo "== OpenSCAD (параметрическое 3D-моделирование, headless) =="
if ! command -v openscad >/dev/null 2>&1; then
    apt-get update -qq || true
    apt-get install -y -qq openscad
fi

echo "== Проверка =="
python3 - << 'EOF'
import ezdxf, shapely
print("ezdxf", ezdxf.__version__, "| shapely", shapely.__version__)
try:
    import cadquery
    print("cadquery", cadquery.__version__)
except ImportError:
    print("cadquery: НЕ УСТАНОВЛЕН")
try:
    import opencamlib
    print("opencamlib", opencamlib.version() if hasattr(opencamlib, "version") else "ok")
except ImportError:
    print("opencamlib: НЕ УСТАНОВЛЕН")
EOF
openscad --version
echo "Готово."
