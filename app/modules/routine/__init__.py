"""本期必做：从只读存档汇总可行动的周期事项。"""

from .build import TABLES, build
from .scan import builtin_ok, empty, meta, scan, summary

KEY, LABEL, LABEL_EN = "routine", "本期安排", "This Cycle"
ORDER, SELECT, SCHEMA = 0, "latest", 1
SNAPSHOT = "routine_meta.json"
