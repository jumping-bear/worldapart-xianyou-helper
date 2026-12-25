"""此刻指引：当前所在地区可做事项与本期周期安排。"""

from .build import TABLES, build
from .scan import builtin_ok, empty, meta, scan, summary

KEY, LABEL, LABEL_EN = "routine", "此刻指引", "Right Now"
ORDER, SELECT, SCHEMA = 0, "latest", 2
SNAPSHOT = "routine_meta.json"
