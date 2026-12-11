import re
from datetime import date, datetime, timedelta

import openpyxl
import pandas as pd

DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
COL_SG1, COL_AUD1, COL_SG2, COL_AUD2, COL_AUD_ALL = 4, 5, 6, 7, 8
TIME_SLOT = re.compile(r"(\d{1,2}:\d{2})(?::\d{2})?\s*-\s*(\d{1,2}:\d{2})(?::\d{2})?")
TIME_OVERRIDE = re.compile(r"с\s*(\d{1,2}:\d{2})\s*-?\s*до\s*(\d{1,2}:\d{2})")
WEEKS = re.compile(r"((?:\d+\s*,\s*)*\d+)\s*нед\.")
TEACHER = re.compile(r"[А-ЯЁ][а-яё\-]+\s[А-ЯЁ]\.\s?[А-ЯЁ]\.")
N_WEEKS = 17
KINDS = {"Лекцион": "Лекция", "Практическ": "Практика", "Лабораторн": "Лабораторная"}


def _hhmm(s):
    h, m = s.split(":")
    return f"{int(h):02d}:{m}"


def _parse_cell(text):
    """Разбирает текст одной ячейки занятия."""
    lines = [line.strip() for line in str(text).split("\n") if line.strip()]
    if not lines:
        return None

    override = None
    match = TIME_OVERRIDE.search(lines[0])
    if match:
        override = (_hhmm(match.group(1)), _hhmm(match.group(2)))
        lines[0] = lines[0][match.end():].strip()
        if not lines[0]:
            lines.pop(0)
    if not lines:
        return None

    kind_raw = lines[0]
    subject = lines[1] if len(lines) > 1 else ""
    rest = " ".join(lines[2:])
    kind = next((value for key, value in KINDS.items() if kind_raw.startswith(key)), kind_raw)
    weeks_match = WEEKS.search(rest)
    weeks = tuple(int(x) for x in re.split(r"\s*,\s*", weeks_match.group(1))) if weeks_match else None
    teachers = list(dict.fromkeys(TEACHER.findall(rest)))
    return dict(
        kind=kind,
        subject=subject,
        teachers="; ".join(teachers),
        weeks=weeks,
        base="КБХА" if "КБХА" in rest else "",
        override=override
    )


def parse_schedule(file):
    """Читает Excel-файл расписания группы и возвращает таблицу занятий."""
    ws = openpyxl.load_workbook(file, data_only=True).worksheets[0]
    merged_top_left = {(r.min_row, r.min_col): r for r in ws.merged_cells.ranges}

    header = [str(ws.cell(5, c).value or "") for c in (COL_SG1, COL_SG2)]
    if "1" not in header[0] or "2" not in header[1]:
        raise ValueError(
            f"Неожиданная шапка таблицы: {header}. "
            "Парсер рассчитан на колонки D/F = 1 и 2 подгруппы."
        )
    group = str(ws.cell(4, COL_SG1).value or "").strip()

    rows, day, slot_no, slot_top = [], None, 0, None
    for row_num in range(6, ws.max_row + 1):
        day_cell = ws.cell(row_num, 1).value
        if day_cell and str(day_cell).strip() in DAYS:
            day, slot_no = DAYS.index(str(day_cell).strip()), 0

        time_cell = ws.cell(row_num, 2).value
        time_match = TIME_SLOT.search(str(time_cell)) if time_cell else None
        if time_match:
            slot_no += 1
            slot_start = _hhmm(time_match.group(1))
            slot_end = _hhmm(time_match.group(2))
            slot_top = row_num

        if day is None or slot_top is None or row_num not in (slot_top, slot_top + 1):
            continue

        for col in (COL_SG1, COL_SG2):
            value = ws.cell(row_num, col).value
            if value is None or not str(value).strip():
                continue

            merged_range = merged_top_left.get((row_num, col))
            if col == COL_SG1 and merged_range is not None and merged_range.max_col >= COL_AUD2:
                subgroup, auditorium = "all", ws.cell(row_num, COL_AUD_ALL).value
            elif col == COL_SG1:
                subgroup, auditorium = 1, ws.cell(row_num, COL_AUD1).value
            else:
                subgroup, auditorium = 2, ws.cell(row_num, COL_AUD2).value

            parsed = _parse_cell(value)
            if parsed is None:
                continue
            start, end = parsed.pop("override") or (slot_start, slot_end)
            line = row_num - slot_top + 1
            weeks_source = "явно" if parsed["weeks"] else "по строке пары"
            if not parsed["weeks"]:
                parsed["weeks"] = tuple(
                    week for week in range(1, N_WEEKS + 1)
                    if week % 2 == (1 if line == 1 else 0)
                )

            rows.append(dict(
                group=group, day=day, day_name=DAYS[day], slot=slot_no, line=line,
                start=start, end=end, subgroup=subgroup,
                aud=str(auditorium).strip() if auditorium else "",
                weeks_src=weeks_source, **parsed
            ))

    columns = [
        "group", "day", "day_name", "slot", "line", "start", "end", "subgroup",
        "aud", "weeks_src", "kind", "subject", "teachers", "weeks", "base"
    ]
    df = pd.DataFrame(rows, columns=columns)
    if df.empty:
        return df

    # Одинаковое занятие у 1 и 2 подгрупп объединяется в одно занятие для всей группы.
    keys = [column for column in df.columns if column != "subgroup"]
    df["_key"] = df[keys].apply(lambda row: "|".join(map(str, row)), axis=1)
    both = df.groupby("_key")["subgroup"].transform(lambda values: {1, 2} <= set(values))
    df.loc[both, "subgroup"] = "all"
    df = df.drop_duplicates(subset=keys + ["subgroup"]).drop(columns="_key")
    return df.sort_values(
        ["day", "start", "subgroup"], key=lambda series: series.astype(str)
    ).reset_index(drop=True)


def semester_start_from(today, week_no):
    """Вычисляет понедельник первой недели семестра."""
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(weeks=week_no - 1)


def expand_to_dates(df, semester_start, subgroup=1, n_weeks=N_WEEKS):
    """Разворачивает недельный шаблон расписания в конкретные даты."""
    if df.empty:
        return pd.DataFrame()
    out = []
    for _, row in df[df.subgroup.isin(["all", subgroup])].iterrows():
        for week in range(1, n_weeks + 1):
            if week in row.weeks:
                lesson_date = semester_start + timedelta(weeks=week - 1, days=int(row.day))
                start_dt = datetime.combine(
                    lesson_date, datetime.strptime(row.start, "%H:%M").time()
                )
                end_dt = datetime.combine(
                    lesson_date, datetime.strptime(row.end, "%H:%M").time()
                )
                out.append({
                    **row.to_dict(), "week": week, "date": lesson_date,
                    "start_dt": start_dt, "end_dt": end_dt
                })
    if not out:
        return pd.DataFrame()
    return pd.DataFrame(out).sort_values("start_dt").reset_index(drop=True)


def free_windows(dated, day, day_from="08:00", day_to="21:00", min_minutes=45):
    """Возвращает свободные интервалы в конкретный день."""
    if dated.empty:
        return []
    day_lessons = dated[dated.date == day].sort_values("start_dt")
    current = datetime.combine(day, datetime.strptime(day_from, "%H:%M").time())
    stop = datetime.combine(day, datetime.strptime(day_to, "%H:%M").time())
    windows = []
    for _, row in day_lessons.iterrows():
        if (row.start_dt - current).total_seconds() / 60 >= min_minutes:
            windows.append((current, row.start_dt))
        current = max(current, row.end_dt)
    if (stop - current).total_seconds() / 60 >= min_minutes:
        windows.append((current, stop))
    return [
        (start.strftime("%H:%M"), end.strftime("%H:%M"),
         int((end - start).total_seconds() // 60))
        for start, end in windows
    ]
