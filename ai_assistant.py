"""Первый локальный модуль распознавания команд StudentFlow.

Пока поддерживает формулировки замены занятия вида:
«В следующий четверг вместо Математического моделирования
будет Технология конструкционных материалов в 12».

Модуль только разбирает текст и ничего не меняет в базе данных.
"""

import re
from datetime import date, datetime, timedelta


WEEKDAYS = {
    "понедельник": 0,
    "вторник": 1,
    "среду": 2,
    "среда": 2,
    "четверг": 3,
    "пятницу": 4,
    "пятница": 4,
    "субботу": 5,
    "суббота": 5,
    "воскресенье": 6,
}


def _find_date(text: str, today: date | None = None) -> date | None:
    """Распознаёт относительные даты и дни недели.

    День недели без слова «следующий» означает ближайшее будущее совпадение.
    Формулировка «в следующий/следующую ...» означает день на следующей
    календарной неделе, если ближайшее совпадение ещё приходится на текущую.
    """
    today = today or date.today()
    normalized = text.lower().replace("ё", "е")

    if "послезавтра" in normalized:
        return today + timedelta(days=2)
    if "завтра" in normalized:
        return today + timedelta(days=1)
    if "сегодня" in normalized:
        return today

    for day_name, weekday_number in WEEKDAYS.items():
        pattern = rf"\b(?:в\s+)?(?P<next>следующ(?:ий|ую|ее)\s+)?{day_name}\b"
        match = re.search(pattern, normalized)
        if match:
            days_ahead = (weekday_number - today.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            candidate = today + timedelta(days=days_ahead)

            # «Следующая пятница» — не завтра, если завтра пятница
            # этой же календарной недели, а пятница следующей недели.
            if match.group("next") and candidate.isocalendar()[:2] == today.isocalendar()[:2]:
                candidate += timedelta(days=7)
            return candidate

    numeric_date = re.search(r"\b(\d{1,2})[.](\d{1,2})(?:[.](\d{4}))?\b", normalized)
    if numeric_date:
        day, month, year = numeric_date.groups()
        year = int(year) if year else today.year
        try:
            candidate = date(year, int(month), int(day))
            if not numeric_date.group(3) and candidate < today:
                candidate = date(year + 1, int(month), int(day))
            return candidate
        except ValueError:
            return None

    return None


def _find_time(text: str) -> str | None:
    """Распознаёт время: «в 12», «в 12:30», «в 9.15»."""
    match = re.search(
        r"\bв\s+(\d{1,2})(?:(:|\.)(\d{2}))?\s*(?:час(?:а|ов)?\b)?",
        text.lower(),
    )
    if not match:
        return None

    hour = int(match.group(1))
    minute = int(match.group(3) or 0)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def parse_command(text: str, today: date | None = None) -> dict:
    """Преобразует простую текстовую команду в структуру данных.

    Возвращает словарь с полями action, date, old_subject, new_subject,
    new_start_time, missing и message.
    """
    if not isinstance(text, str) or not text.strip():
        return {
            "action": None,
            "date": None,
            "old_subject": None,
            "new_subject": None,
            "new_start_time": None,
            "missing": ["описание изменения"],
            "message": "Напиши, какое занятие и на какую дату нужно изменить.",
        }

    normalized = text.strip().replace("ё", "е")
    parsed_date = _find_date(normalized, today=today)
    parsed_time = _find_time(normalized)

    replacement = re.search(
        r"вместо\s+(.+?)\s+будет\s+(.+?)(?=\s+в\s+\d{1,2}(?::\d{2}|\.\d{2})?\b|$)",
        normalized,
        flags=re.IGNORECASE,
    )

    old_subject = new_subject = None
    if replacement:
        old_subject = replacement.group(1).strip(" ,.!?«»\"'")
        new_subject = replacement.group(2).strip(" ,.!?«»\"'")

    missing = []
    if parsed_date is None:
        missing.append("дата")
    if not old_subject:
        missing.append("название занятия, которое нужно заменить")
    if not new_subject:
        missing.append("название нового занятия")
    if not parsed_time:
        missing.append("время начала нового занятия")

    if missing:
        message = "Пока не удалось определить: " + ", ".join(missing) + "."
    else:
        message = "Команда распознана. Нужно сверить занятие с расписанием перед сохранением."

    return {
        "action": "replace" if replacement else None,
        "date": parsed_date.isoformat() if parsed_date else None,
        "old_subject": old_subject,
        "new_subject": new_subject,
        "new_start_time": parsed_time,
        "missing": missing,
        "message": message,
    }


if __name__ == "__main__":
    example = (
        "В следующий четверг вместо Математического моделирования "
        "будет Технология конструкционных материалов в 12"
    )
    print(parse_command(example))
