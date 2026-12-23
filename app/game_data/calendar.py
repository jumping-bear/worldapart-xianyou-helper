"""游戏历法及四字段 GameTimeCronSchedule。"""

from bisect import bisect_right
from itertools import accumulate, product


def day_index(year, month, day, months):
    """GameTime.ToTotalDays，从元年首日的零开始。"""
    if (type(year) is int and type(month) is int and type(day) is int
            and year >= 1 and 1 <= month <= len(months) and 1 <= day <= months[month - 1]):
        return (year - 1) * sum(months) + sum(months[:month - 1]) + day - 1
    return None


def next_month(year, month, months):
    """CommissionTaskManager.NeedsRefresh 按年月比较。"""
    return (year + 1, 1) if month == len(months) else (year, month + 1)


class Calendar:
    def __init__(self, month_days, units):
        self.months = tuple(month_days[str(i)] for i in range(1, len(month_days) + 1))
        self.offsets = (0, *accumulate(self.months))
        self.year_days = self.offsets[-1]
        self.units = units
        if not self.months or min(self.months) <= 0 or units <= 0:
            raise ValueError("invalid calendar")
        self.year_units = self.year_days * units

    def day(self, year, month, day):
        return day_index(year, month, day, self.months)

    def time(self, value):
        if not isinstance(value, dict):
            return None
        day = self.day(value.get("year"), value.get("month"), value.get("day"))
        unit = value.get("unit")
        if day is None or type(unit) is not int or not (1 <= unit <= self.units):
            return None
        return day * self.units + unit - 1

    def days_between(self, start, end):
        return (end - start + self.units - 1) // self.units


def _ranges(field, maximum=None):
    """解析逗号列表、范围和步进；None 上界用于不限年份。"""
    for part in field.split(","):
        span, slash, step = part.partition("/")
        try:
            stride = int(step) if slash else 1
            start, dash, stop = span.partition("-")
            if span == "*":
                first, last = 1, maximum
            else:
                first = int(start)
                last = int(stop) if dash else (maximum if slash else first)
        except ValueError as exc:
            raise ValueError("invalid cron field") from exc
        if (stride < 1 or first < 1 or (last is not None and first > last)
                or (maximum is not None and (last is None or last > maximum))):
            raise ValueError("invalid cron range")
        yield first, last, stride


def _values(field, maximum):
    return sorted({n for first, last, step in _ranges(field, maximum)
                   for n in range(first, last + 1, step)})


def cron_window(calendar, source, now):
    """返回最近一次（含当前时刻）和下一次（严格晚于当前时刻）的触发点。"""
    unit, day, month, year = (source or "").split()
    units = _values(unit, calendar.units)
    months = _values(month, len(calendar.months))
    last_day = day == "L"
    days = [] if last_day else _values(day, max(calendar.months))
    points = []
    for m in months:
        length = calendar.months[m - 1]
        for d, u in product([length] if last_day else days, units):
            if d <= length:
                points.append((calendar.offsets[m - 1] + d - 1) * calendar.units + u - 1)
    year_ranges = tuple(_ranges(year))
    if not points:
        raise ValueError("cron never occurs in the configured calendar")
    year_index, annual_time = divmod(now, calendar.year_units)

    def closest(target, previous):
        candidates = []
        for first, last, step in year_ranges:
            if previous:
                limit = target if last is None else min(target, last)
                if limit >= first:
                    candidates.append(first + (limit - first) // step * step)
            else:
                index = first + max(0, (target - first + step - 1) // step) * step
                if last is None or index <= last:
                    candidates.append(index)
        return (max if previous else min)(candidates) if candidates else None

    year_number = year_index + 1
    current_year = closest(year_number, True) == year_number
    after = bisect_right(points, annual_time)
    prev_year = closest(year_number - 1, True)
    next_year = closest(year_number + 1, False)
    prev = ((prev_year - 1) * calendar.year_units + points[-1]
            if prev_year is not None else None)
    nxt = ((next_year - 1) * calendar.year_units + points[0]
           if next_year is not None else None)
    if current_year and after:
        prev = year_index * calendar.year_units + points[after - 1]
    if current_year and after < len(points):
        nxt = year_index * calendar.year_units + points[after]
    return prev, nxt
