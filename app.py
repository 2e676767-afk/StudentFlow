import sqlite3
from pathlib import Path
from contextlib import contextmanager
from datetime import time, date, datetime, timedelta
import json
import re
from difflib import SequenceMatcher

import importlib
import ai_assistant

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from vgtu_parser import parse_schedule, expand_to_dates, N_WEEKS


# ==================================================
# НЕОНОВЫЕ ГРАФИКИ АНАЛИТИКИ
# ==================================================
def render_neon_bar_chart(labels, values, color="#D95AB8", name="Количество"):
    fig = go.Figure(go.Bar(
        x=list(labels), y=list(values), name=name,
        marker=dict(color=color, line=dict(color=color, width=1),
                    opacity=0.94),
        hovertemplate="%{x}<br>%{y}<extra></extra>"
    ))
    fig.update_layout(
        template="plotly_white", height=330, margin=dict(l=12, r=12, t=22, b=12),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,250,255,0.72)",
        font=dict(color="#49345B", family="Arial"), showlegend=False,
        xaxis=dict(showgrid=False, linecolor="#EADCF3", tickfont=dict(color="#76518F")),
        yaxis=dict(showgrid=True, gridcolor="rgba(152,86,199,0.13)", zeroline=False,
                   tickfont=dict(color="#76518F")),
        bargap=0.34
    )
    fig.update_traces(marker_line_width=0, selector=dict(type="bar"))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def render_neon_line_chart(labels, values, color="#48BCCA", name="Оценка"):
    fig = go.Figure(go.Scatter(
        x=list(labels), y=list(values), mode="lines+markers", name=name,
        line=dict(color=color, width=3, shape="spline"),
        marker=dict(size=8, color=color, line=dict(color="#FFFFFF", width=2)),
        fill="tozeroy", fillcolor="rgba(72,188,202,0.12)",
        hovertemplate="%{x}<br>%{y}<extra></extra>"
    ))
    fig.update_layout(
        template="plotly_white", height=330, margin=dict(l=12, r=12, t=22, b=12),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,250,255,0.72)",
        font=dict(color="#49345B", family="Arial"), showlegend=False,
        xaxis=dict(showgrid=False, linecolor="#EADCF3", tickfont=dict(color="#76518F")),
        yaxis=dict(showgrid=True, gridcolor="rgba(152,86,199,0.13)", zeroline=False,
                   tickfont=dict(color="#76518F"))
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ==================================================
# 1. НАСТРОЙКИ СТРАНИЦЫ
# ==================================================

st.set_page_config(
    page_title="StudentFlow",
    page_icon="✦",
    layout="wide"
)

st.markdown(
    """
    <style>
    :root {
        --sf-bg: #fffaff;
        --sf-surface: #ffffff;
        --sf-surface-soft: #f8f2ff;
        --sf-lavender: #efe3fa;
        --sf-pink: #d95ab8;
        --sf-purple: #9856c7;
        --sf-cyan: #48bcca;
        --sf-ink: #30243d;
        --sf-muted: #796b86;
        --sf-border: #eadcf3;
        --sf-shadow: 0 8px 24px rgba(104, 67, 133, .08);
    }
    .stApp { background: linear-gradient(135deg, #fffaff 0%, #fbf7ff 58%, #f1fbff 100%); color: var(--sf-ink); }
    [data-testid="stHeader"] { background: rgba(255,250,255,.82); }
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #f8f0ff 0%, #f4f8ff 100%); border-right: 1px solid var(--sf-border); }
    [data-testid="stSidebar"] > div:first-child { background: transparent; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] label { color: var(--sf-ink) !important; }
    [data-testid="stSidebar"] [role="radiogroup"] label { background: rgba(255,255,255,.72); border: 1px solid transparent; border-radius: 12px; padding: .45rem .65rem; margin: .15rem 0; }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background: #efe1fb; border-color: #d9bce9; }
    [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li,
    [data-testid="stWidgetLabel"] p, label { color: #493b55; }
    h1, h2, h3 { color: var(--sf-ink) !important; letter-spacing: -.025em; }
    h1 { font-weight: 800 !important; }
    [data-testid="stMetric"] { background: linear-gradient(145deg,#fff 0%,#fbf5ff 100%); border: 1px solid var(--sf-border); border-radius: 17px; padding: 14px 17px; box-shadow: var(--sf-shadow); }
    [data-testid="stMetricLabel"] { color: #76518f !important; }
    [data-testid="stMetricValue"] { color: #43245d !important; font-weight: 750; }
    [data-testid="stDataFrame"], [data-testid="stTable"] { border: 1px solid var(--sf-border); border-radius: 14px; overflow: hidden; background: #fff; }
    [data-testid="stForm"], [data-testid="stExpander"] { border: 1px solid var(--sf-border); border-radius: 15px; background: rgba(255,255,255,.82); }
    [data-testid="stExpander"] summary { color: var(--sf-ink); }
    .stButton > button, .stFormSubmitButton > button, [data-testid="stDownloadButton"] button {
        min-height: 2.65rem; border-radius: 12px; border: 0; color: #fff !important; font-weight: 700;
        background: linear-gradient(105deg, var(--sf-pink), var(--sf-purple) 62%, var(--sf-cyan));
        box-shadow: 0 5px 16px rgba(164, 83, 183, .18); transition: transform .16s ease, box-shadow .16s ease;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover, [data-testid="stDownloadButton"] button:hover { transform: translateY(-1px); box-shadow: 0 8px 20px rgba(164,83,183,.27); }
    [data-testid="stTextInput"] input, [data-testid="stNumberInput"] input, [data-testid="stDateInput"] input,
    [data-testid="stTimeInput"] input, [data-testid="stTextArea"] textarea,
    [data-baseweb="select"] > div { background: #fff !important; color: var(--sf-ink) !important; border-color: #ddc9eb !important; border-radius: 10px !important; }
    [data-testid="stAlert"] { border-radius: 13px; border: 1px solid #e6d5f1; background: #f8f1ff; color: #49345b; }
    [data-testid="stProgressBar"] > div > div { background: linear-gradient(90deg,var(--sf-pink),var(--sf-purple),var(--sf-cyan)); }
    [data-testid="stTabs"] button[aria-selected="true"] { color: #8e45b6 !important; border-bottom-color: var(--sf-pink) !important; }
    hr { border-color: #eadcf3 !important; }
    .sf-brand { display:flex; align-items:center; gap:.7rem; margin: .1rem 0 .35rem; }
    .sf-brand-mark { display:inline-flex; align-items:center; justify-content:center; width:2.55rem; height:2.55rem; border-radius:13px; color:#fff; font-size:1.45rem; font-weight:800; background:#9856c7; box-shadow:0 5px 15px rgba(152,86,199,.25); }
    .sf-brand-name { color:var(--sf-ink); font-size:1.8rem; font-weight:850; letter-spacing:-.04em; }
    .sf-brand-sub { color:var(--sf-muted); font-size:.96rem; margin:0 0 1.15rem; }
    .sf-page-heading { display:flex; align-items:center; gap:.72rem; margin:.2rem 0 .8rem; }
    .sf-page-heading h1 { font-size:clamp(1.55rem,2.4vw,2.15rem); margin:0; line-height:1.2; }
    .sf-sticker { display:inline-flex; flex:0 0 auto; align-items:center; justify-content:center; width:2.35rem; height:2.35rem; border-radius:13px; color:#9856c7; background:linear-gradient(145deg,#f4e7ff,#e9faff); border:1px solid #e3c9f1; box-shadow:0 4px 12px rgba(152,86,199,.12); font-size:1.35rem; font-weight:900; }
    .sf-subtitle { color:var(--sf-muted); margin-top:-.35rem; margin-bottom:1.1rem; }
    .st-key-home_page { background:linear-gradient(145deg,#fffaff 0%,#f8f2ff 52%,#effbff 100%); border:1px solid #eadcf5; border-radius:24px; padding:1.35rem 1.5rem 1.6rem; box-shadow:0 16px 42px rgba(110,75,145,.10); }
    .st-key-home_page h1,.st-key-home_page h2,.st-key-home_page h3,.st-key-home_page p,.st-key-home_page li,.st-key-home_page label { color:#30243d !important; }
    .st-key-home_page [data-testid="stMetric"] { background:linear-gradient(145deg,#fff,#f8edff); }
    .home-hero { padding:1.55rem 1.7rem; margin:0 0 1.15rem; border-radius:20px; background:radial-gradient(circle at 88% 18%,rgba(116,235,244,.62),transparent 27%),radial-gradient(circle at 72% 100%,rgba(255,170,226,.65),transparent 38%),linear-gradient(112deg,#8747b5 0%,#c34fa9 54%,#58b9cb 100%); border:1px solid rgba(255,255,255,.75); box-shadow:0 10px 28px rgba(174,89,190,.20); }
    .home-hero-kicker { color:#e9fcff; font-size:.78rem; font-weight:700; letter-spacing:.13em; text-transform:uppercase; }
    .home-hero-title { color:#fff; font-size:clamp(1.7rem,3vw,2.45rem); font-weight:800; line-height:1.15; margin:.45rem 0; }
    .home-hero-copy { color:#fff7ff; font-size:1rem; margin:0; }
    .home-section-note { color:#76518f; font-size:.9rem; margin-top:-.55rem; }

    /* Единый стиль всех разделов StudentFlow */
    .sf-brand-mark { background:#9856c7 !important; color:#fff !important; box-shadow:0 5px 15px rgba(152,86,199,.20) !important; }
    .sf-sticker { color:#9856c7 !important; background:#f0e4fa !important; border:1px solid #dfc7ef !important; box-shadow:0 4px 12px rgba(152,86,199,.10) !important; }
    [data-testid="stMain"] > div { color:var(--sf-ink); }
    [data-testid="stMainBlockContainer"] { padding-top:2rem; padding-bottom:3rem; max-width:1440px; }
    [data-testid="stSidebar"] { box-shadow:4px 0 24px rgba(104,67,133,.045); }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color:#43245d !important; }
    [data-testid="stSidebar"] [role="radiogroup"] label { transition:background .16s ease,border-color .16s ease,transform .16s ease; }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover { background:#f0e4fa; border-color:#dfc7ef; transform:translateX(2px); }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        color:#713c98 !important; font-weight:750; background:#efe3fa !important;
        border:1px solid #c99be8 !important; box-shadow:0 0 0 2px rgba(152,86,199,.10), 0 0 16px rgba(217,90,184,.16);
    }
    input, [role="radio"], [role="checkbox"] { accent-color:#9856c7 !important; }
    /* Календарь: выходные, включая воскресенье, остаются в фиолетовой палитре. */
    [data-testid="stDateInput"] [data-baseweb="calendar"] *,
    [data-testid="stDateInput"] [role="grid"] button { color:#49345b !important; }
    [data-testid="stDateInput"] [role="grid"] button[aria-selected="true"] {
        background:#9856c7 !important; color:#fff !important; border-radius:9px !important;
        box-shadow:0 0 12px rgba(152,86,199,.32);
    }
    [data-testid="stDateInput"] [role="grid"] button:hover {
        background:#efe3fa !important; color:#713c98 !important;
    }
    h1, h2, h3 { color:#30243d !important; }
    h2 { font-weight:760 !important; letter-spacing:-.02em; }
    h3 { font-weight:700 !important; }
    [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] { gap:1rem; }
    [data-testid="stMetric"] { min-height:112px; display:flex; flex-direction:column; justify-content:center; }
    [data-testid="stMetricDelta"] { color:#48aeba !important; }
    [data-testid="stForm"] { padding:1.1rem 1.15rem; box-shadow:0 5px 18px rgba(104,67,133,.045); }
    [data-testid="stExpander"] { box-shadow:0 4px 16px rgba(104,67,133,.035); }
    [data-testid="stDataFrame"] { box-shadow:0 5px 18px rgba(104,67,133,.045); }
    [data-testid="stDataFrame"] [role="grid"] { background:#fff; }
    [data-testid="stRadio"] label, [data-testid="stCheckbox"] label { color:#493b55 !important; }
    [data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] { background:#9856c7; border-color:#9856c7; }
    [data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stMultiSelect"] [data-baseweb="select"] > div { min-height:2.6rem; }
    [data-testid="stAlert"] p { color:#49345b !important; }
    [data-testid="stNotification"] { border-radius:14px; }
    [data-testid="stTabs"] [data-baseweb="tab-list"] { gap:.45rem; }
    [data-testid="stTabs"] button { border-radius:10px 10px 0 0; }
    [data-testid="stPlotlyChart"] { background:#fff; border:1px solid #eadcf3; border-radius:16px; padding:.45rem; box-shadow:0 5px 18px rgba(104,67,133,.04); }
    [data-testid="stFileUploader"] section { background:#fff; border:1px dashed #c9a9df; border-radius:14px; }
    [data-testid="stFileUploader"] section:hover { border-color:#9856c7; background:#fcf8ff; }
    .sf-page-heading { padding:.15rem 0 .25rem; }
    .sf-subtitle { color:#796b86 !important; }
    @media (max-width: 700px) {
        [data-testid="stMainBlockContainer"] { padding-left:1rem; padding-right:1rem; padding-top:1.2rem; }
        .sf-brand-name { font-size:1.55rem; }
        .home-hero { padding:1.2rem; }
        [data-testid="stMetric"] { padding:11px 12px; min-height:94px; }
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown(
    '<div class="sf-brand"><span class="sf-brand-mark">✦</span><span class="sf-brand-name">StudentFlow</span></div>'
    '<div class="sf-brand-sub">Интеллектуальный помощник студента · Планируй учёбу, контролируй нагрузку и находи время для отдыха.</div>',
    unsafe_allow_html=True
)


# ==================================================
# 2. ПУТЬ К БАЗЕ ДАННЫХ
# ==================================================

# База данных хранится в той же папке, что и app.py.
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "studentflow.db"


# ==================================================
# 3. ПОДКЛЮЧЕНИЕ К SQLITE
# ==================================================

@contextmanager
def get_connection():
    """Открывает соединение с базой и корректно его закрывает."""
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ==================================================
# 4. СОЗДАНИЕ ТАБЛИЦ
# ==================================================

def init_database():
    """Создаёт таблицы задач и расписания, если их ещё нет."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                subject TEXT DEFAULT '',
                deadline TEXT NOT NULL,
                hours REAL NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Не выполнена',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Прогноз ML и фактическое время хранятся отдельно от исходной оценки hours.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS task_forecasts (
                task_id INTEGER PRIMARY KEY,
                task_type TEXT NOT NULL,
                estimate_hours REAL NOT NULL,
                days_left INTEGER NOT NULL,
                predicted_hours REAL NOT NULL,
                actual_hours REAL,
                actual_recorded_at TEXT
            )
        """)

        # Новая таблица для занятий.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                weekday INTEGER NOT NULL,
                subject TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                room TEXT DEFAULT ''
            )
        """)

        # Импортированное расписание хранит занятия с конкретными датами.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS group_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_name TEXT DEFAULT '',
                subgroup TEXT NOT NULL,
                week INTEGER NOT NULL,
                lesson_date TEXT NOT NULL,
                weekday INTEGER NOT NULL,
                day_name TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                kind TEXT DEFAULT '',
                subject TEXT NOT NULL,
                teachers TEXT DEFAULT '',
                auditorium TEXT DEFAULT '',
                base TEXT DEFAULT '',
                campus TEXT NOT NULL DEFAULT 'Основной корпус'
            )
        """)

        # Внутреннее повторяющееся расписание КБХА хранится отдельно от Excel ВГТУ.
        # parity: odd = числитель, even = знаменатель, all = обе недели.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS campus_weekly_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campus TEXT NOT NULL DEFAULT 'КБХА',
                parity TEXT NOT NULL CHECK(parity IN ('odd', 'even', 'all')),
                weekday INTEGER NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                subject TEXT NOT NULL,
                kind TEXT DEFAULT '',
                teachers TEXT DEFAULT '',
                auditorium TEXT DEFAULT ''
            )
        """)

        # Разовые изменения расписания на конкретную дату.
        # Они хранятся отдельно и не стираются при повторном импорте Excel.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schedule_exceptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lesson_date TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action IN ('cancel', 'modify', 'add')),
                source TEXT NOT NULL DEFAULT '',
                original_subject TEXT DEFAULT '',
                original_kind TEXT DEFAULT '',
                original_start_time TEXT DEFAULT '',
                original_end_time TEXT DEFAULT '',
                original_campus TEXT DEFAULT '',
                subject TEXT DEFAULT '',
                kind TEXT DEFAULT '',
                start_time TEXT DEFAULT '',
                end_time TEXT DEFAULT '',
                campus TEXT DEFAULT '',
                teachers TEXT DEFAULT '',
                auditorium TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Журнал действий с разовыми изменениями. Записи не удаляются при отмене правки.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schedule_exception_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exception_id INTEGER,
                operation TEXT NOT NULL CHECK(operation IN ('created', 'undone', 'replaced')),
                lesson_date TEXT NOT NULL,
                action TEXT NOT NULL,
                source TEXT DEFAULT '',
                original_subject TEXT DEFAULT '',
                original_kind TEXT DEFAULT '',
                original_start_time TEXT DEFAULT '',
                original_end_time TEXT DEFAULT '',
                original_campus TEXT DEFAULT '',
                subject TEXT DEFAULT '',
                kind TEXT DEFAULT '',
                start_time TEXT DEFAULT '',
                end_time TEXT DEFAULT '',
                campus TEXT DEFAULT '',
                teachers TEXT DEFAULT '',
                auditorium TEXT DEFAULT '',
                happened_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Настройка соответствия номера недели числителю/знаменателю.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS semester_config (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                week_one_parity TEXT NOT NULL DEFAULT 'odd',
                semester_start TEXT
            )
        """)
        conn.execute("INSERT OR IGNORE INTO semester_config (id, week_one_parity, semester_start) VALUES (1, 'odd', NULL)")
        semester_columns = {row[1] for row in conn.execute("PRAGMA table_info(semester_config)")}
        if "semester_start" not in semester_columns:
            conn.execute("ALTER TABLE semester_config ADD COLUMN semester_start TEXT")

        # Справочник корпусов: время дороги от дома и обратно задаётся отдельно.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS campuses (
                name TEXT PRIMARY KEY,
                home_to_minutes INTEGER NOT NULL DEFAULT 45,
                home_from_minutes INTEGER NOT NULL DEFAULT 45
            )
        """)
        conn.execute("""
            INSERT OR IGNORE INTO campuses (name, home_to_minutes, home_from_minutes)
            VALUES ('Основной корпус', 45, 45)
        """)
        conn.execute("""
            INSERT OR IGNORE INTO campuses (name, home_to_minutes, home_from_minutes)
            VALUES ('КБХА', 60, 60)
        """)

        # Пользовательские настройки умного планировщика.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS planner_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                weekday_min_hours REAL NOT NULL,
                weekday_max_hours REAL NOT NULL,
                weekend_min_hours REAL NOT NULL,
                weekend_max_hours REAL NOT NULL,
                block_minutes INTEGER NOT NULL,
                break_minutes INTEGER NOT NULL,
                day_start TEXT NOT NULL,
                day_end TEXT NOT NULL,
                reserve_days INTEGER NOT NULL,
                travel_buffer INTEGER NOT NULL,
                free_days TEXT NOT NULL
            )
        """)

        # Последняя версия сформированного умного плана.
        # Храним отдельно от настроек, чтобы план переживал перезапуск приложения.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS saved_study_plan (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                generated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                plan_start TEXT NOT NULL,
                horizon_days INTEGER NOT NULL,
                plan_json TEXT NOT NULL,
                warnings_json TEXT NOT NULL DEFAULT '[]',
                remaining_json TEXT NOT NULL DEFAULT '{}'
            )
        """)

        # Ежедневная самооценка учебной перегрузки. Одна запись на дату.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_checkins (
                checkin_date TEXT PRIMARY KEY,
                overload_rating INTEGER NOT NULL CHECK (overload_rating BETWEEN 1 AND 5),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Миграция существующей базы: исходное расписание сохраняется,
        # а фактическое посещение и изменённое время записываются отдельно.
        group_columns = {row[1] for row in conn.execute("PRAGMA table_info(group_schedule)")}
        if "is_attending" not in group_columns:
            conn.execute("ALTER TABLE group_schedule ADD COLUMN is_attending INTEGER NOT NULL DEFAULT 1")
        if "actual_start_time" not in group_columns:
            conn.execute("ALTER TABLE group_schedule ADD COLUMN actual_start_time TEXT")
        if "actual_end_time" not in group_columns:
            conn.execute("ALTER TABLE group_schedule ADD COLUMN actual_end_time TEXT")

        # Миграции для новых настроек поездок и времени на сборы.
        group_columns = {row[1] for row in conn.execute("PRAGMA table_info(group_schedule)")}
        if "campus" not in group_columns:
            conn.execute("ALTER TABLE group_schedule ADD COLUMN campus TEXT NOT NULL DEFAULT 'Основной корпус'")
        conn.execute("""
            UPDATE group_schedule
            SET campus = 'КБХА'
            WHERE (campus IS NULL OR campus = '' OR campus = 'Основной корпус')
              AND base LIKE '%КБХА%'
        """)

        planner_columns = {row[1] for row in conn.execute("PRAGMA table_info(planner_settings)")}
        if "after_class_buffer" not in planner_columns:
            conn.execute("ALTER TABLE planner_settings ADD COLUMN after_class_buffer INTEGER NOT NULL DEFAULT 60")
        if "morning_prep_minutes" not in planner_columns:
            conn.execute("ALTER TABLE planner_settings ADD COLUMN morning_prep_minutes INTEGER NOT NULL DEFAULT 30")
        if "arrival_buffer_minutes" not in planner_columns:
            conn.execute("ALTER TABLE planner_settings ADD COLUMN arrival_buffer_minutes INTEGER NOT NULL DEFAULT 15")
        if "between_campuses_minutes" not in planner_columns:
            conn.execute("ALTER TABLE planner_settings ADD COLUMN between_campuses_minutes INTEGER NOT NULL DEFAULT 45")
        if "after_class_rest_minutes" not in planner_columns:
            conn.execute("ALTER TABLE planner_settings ADD COLUMN after_class_rest_minutes INTEGER NOT NULL DEFAULT 60")

        # Для уже импортированного расписания определяем понедельник первой недели,
        # чтобы внутреннее расписание КБХА заработало без повторного импорта Excel.
        semester_row = conn.execute("SELECT semester_start FROM semester_config WHERE id = 1").fetchone()
        if semester_row and not semester_row["semester_start"]:
            first_lesson = conn.execute("""
                SELECT lesson_date, week, weekday FROM group_schedule
                ORDER BY week, lesson_date LIMIT 1
            """).fetchone()
            if first_lesson:
                inferred_monday = (
                    date.fromisoformat(first_lesson["lesson_date"])
                    - timedelta(weeks=int(first_lesson["week"]) - 1, days=int(first_lesson["weekday"]))
                )
                conn.execute(
                    "UPDATE semester_config SET semester_start = ? WHERE id = 1",
                    (inferred_monday.isoformat(),)
                )


# ==================================================
# 5. ФУНКЦИИ ДЛЯ ЗАДАЧ
# ==================================================

def detect_task_type(name):
    """Определяет категорию учебной задачи по её названию."""
    low = str(name).lower().replace("ё", "е")
    if "лаборатор" in low:
        return "lab"
    if any(word in low for word in ("реферат", "доклад", "эссе")):
        return "essay"
    if any(word in low for word in ("подготов", "экзамен", "зачет")):
        return "exam"
    if any(word in low for word in ("проект", "курсов", "диплом", "вкр")):
        return "project"
    return "homework"


def forecast_task_hours(name, deadline, estimate):
    """Рассчитывает прогноз ML и признаки, которые нужно сохранить."""
    task_type = detect_task_type(name)
    days_left = (date.fromisoformat(str(deadline)[:10]) - date.today()).days
    # Модель обучена на диапазоне 1–20 дней; сохраняем тот же диапазон.
    days_left = min(max(days_left, 1), 20)

    from ml.predict import predict_hours
    predicted_hours = predict_hours(task_type, float(estimate), days_left)
    return task_type, days_left, predicted_hours


def get_task_forecast(task_id):
    """Возвращает ML-прогноз и фактическое время для одной задачи."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM task_forecasts WHERE task_id = ?",
            (int(task_id),)
        ).fetchone()
    return dict(row) if row else None


def get_task_forecasts():
    """Возвращает ML-прогнозы для отображения в списке задач."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT task_id, task_type, predicted_hours, actual_hours
            FROM task_forecasts
            ORDER BY task_id
        """).fetchall()
    return pd.DataFrame(
        [dict(row) for row in rows],
        columns=["task_id", "task_type", "predicted_hours", "actual_hours"]
    )


def get_ml_observations():
    """Возвращает только реальные наблюдения с введённым фактическим временем."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                f.task_id,
                f.task_type,
                f.estimate_hours,
                f.days_left,
                f.predicted_hours,
                f.actual_hours,
                f.actual_recorded_at
            FROM task_forecasts AS f
            INNER JOIN tasks AS t ON t.id = f.task_id
            WHERE f.actual_hours IS NOT NULL
              AND f.actual_hours > 0
            ORDER BY f.actual_recorded_at, f.task_id
        """).fetchall()
    return pd.DataFrame(
        [dict(row) for row in rows],
        columns=[
            "task_id", "task_type", "estimate_hours", "days_left",
            "predicted_hours", "actual_hours", "actual_recorded_at"
        ]
    )


def save_actual_task_hours(task_id, actual_hours):
    """Сохраняет фактическое время выполнения задачи."""
    actual_hours = float(actual_hours)
    if actual_hours <= 0:
        raise ValueError("Фактическое время должно быть больше нуля.")
    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE task_forecasts
            SET actual_hours = ?, actual_recorded_at = CURRENT_TIMESTAMP
            WHERE task_id = ?
        """, (actual_hours, int(task_id)))
        if cursor.rowcount == 0:
            raise ValueError("Для этой задачи не найден ML-прогноз.")


def add_task(name, subject, deadline, hours, priority):
    """Добавляет задачу, рассчитывает ML-прогноз и возвращает её ID."""
    task_type, days_left, predicted_hours = forecast_task_hours(
        name, deadline, hours
    )

    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO tasks (
                name, subject, deadline, hours, priority, status
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            name, subject, deadline, hours, priority, "Не выполнена"
        ))
        task_id = cursor.lastrowid

        conn.execute("""
            INSERT INTO task_forecasts (
                task_id, task_type, estimate_hours, days_left, predicted_hours
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            task_id, task_type, float(hours), days_left, predicted_hours
        ))

    with get_connection() as conn:
        saved_task = conn.execute(
            "SELECT id FROM tasks WHERE id = ?",
            (task_id,)
        ).fetchone()
        saved_forecast = conn.execute(
            "SELECT task_id FROM task_forecasts WHERE task_id = ?",
            (task_id,)
        ).fetchone()

        if saved_task is None or saved_forecast is None:
            raise RuntimeError("Задача или её ML-прогноз не сохранились.")

    return task_id



def parse_task_request(text):
    """Базовое распознавание просьбы создать учебную задачу."""
    raw = str(text or '').strip()
    low = raw.lower().replace('ё', 'е')
    task_words = ('проект', 'курсов', 'лаборатор', 'реферат', 'доклад', 'подготов', 'сделать', 'выполнить', 'написать')
    if not any(word in low for word in task_words):
        return None

    month_names = {
        'января': 1, 'февраля': 2, 'марта': 3, 'апреля': 4, 'мая': 5,
        'июня': 6, 'июля': 7, 'августа': 8, 'сентября': 9,
        'октября': 10, 'ноября': 11, 'декабря': 12
    }
    deadline = None
    match = re.search(r'\b(\d{1,2})\s+(' + '|'.join(month_names) + r')(?:\s+(20\d{2}))?\b', low)
    if match:
        day, month, year = int(match.group(1)), month_names[match.group(2)], int(match.group(3) or date.today().year)
        try:
            deadline_date = date(year, month, day)
            if not match.group(3) and deadline_date < date.today():
                deadline_date = date(year + 1, month, day)
            deadline = deadline_date.isoformat()
        except ValueError:
            pass
    else:
        # Если указан только день (например, «дедлайн 25»),
        # считаем, что речь о текущем месяце. Если этот день уже прошёл,
        # переносим срок на такой же день следующего месяца.
        day_match = re.search(r'\b(?:дедлайн|срок|до)\s*(?:на|:)?\s*(\d{1,2})\b', low)
        if day_match:
            day = int(day_match.group(1))
            today = date.today()
            try:
                deadline_date = date(today.year, today.month, day)
                if deadline_date < today:
                    next_month = 1 if today.month == 12 else today.month + 1
                    next_year = today.year + 1 if today.month == 12 else today.year
                    deadline_date = date(next_year, next_month, day)
                deadline = deadline_date.isoformat()
            except ValueError:
                pass

    subject = ''
    quoted = re.search(r'[«"“](.+?)[»"”]', raw)
    if quoted:
        subject = quoted.group(1).strip()
    else:
        subject_match = re.search(r'по предмету\s+(.+?)(?:,|\s+дедлайн|\s+срок|$)', raw, re.I)
        if subject_match:
            subject = subject_match.group(1).strip(' .,:;«»\"')

    title = ''
    if subject:
        if 'курсов' in low:
            title = f'Курсовой проект по {subject}'
        elif 'проект' in low:
            title = f'Проект по {subject}'
        else:
            title = f'Учебная работа по {subject}'
    else:
        title = 'Учебный проект' if 'проект' in low else 'Учебная задача'

    size_words = set(re.findall(r'[а-яa-z]+', low))
    suggested_hours = 12.0 if (size_words & {'большой', 'объемный', 'объёмный', 'масштабный'}) else 4.0
    return {'action': 'create_task', 'name': title, 'subject': subject,
            'deadline': deadline, 'hours': suggested_hours}


def get_tasks():
    """Загружает все задачи из базы."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, name, subject, deadline, hours,
                   priority, status, created_at
            FROM tasks
            ORDER BY deadline, id
        """).fetchall()

    return pd.DataFrame([dict(row) for row in rows])


def update_task_status(task_id, status):
    """Изменяет статус существующей задачи."""
    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE tasks
            SET status = ?
            WHERE id = ?
        """, (status, task_id))

        if cursor.rowcount == 0:
            raise ValueError("Задача не найдена.")


def delete_task(task_id):
    """Удаляет задачу и связанный с ней ML-прогноз."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,)
        )

        if cursor.rowcount == 0:
            raise ValueError("Задача не найдена.")

        conn.execute(
            "DELETE FROM task_forecasts WHERE task_id = ?",
            (task_id,)
        )


def get_daily_checkin(checkin_date=None):
    """Возвращает самооценку за указанную дату или None."""
    checkin_date = checkin_date or date.today()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT checkin_date, overload_rating, created_at, updated_at "
            "FROM daily_checkins WHERE checkin_date = ?",
            (checkin_date.isoformat(),)
        ).fetchone()
    return dict(row) if row else None


def save_daily_checkin(overload_rating, checkin_date=None):
    """Сохраняет или обновляет самооценку; не создаёт дубликат за день."""
    checkin_date = checkin_date or date.today()
    if not 1 <= int(overload_rating) <= 5:
        raise ValueError("Оценка должна быть от 1 до 5.")
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO daily_checkins (checkin_date, overload_rating)
            VALUES (?, ?)
            ON CONFLICT(checkin_date) DO UPDATE SET
                overload_rating = excluded.overload_rating,
                updated_at = CURRENT_TIMESTAMP
        """, (checkin_date.isoformat(), int(overload_rating)))


def get_recent_checkins(limit=7):
    """Возвращает последние самооценки для отображения истории."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT checkin_date AS Дата, overload_rating AS Оценка
            FROM daily_checkins
            ORDER BY checkin_date DESC
            LIMIT ?
        """, (int(limit),)).fetchall()
    return pd.DataFrame([dict(row) for row in rows])


# ==================================================
# 6. ФУНКЦИИ ДЛЯ РАСПИСАНИЯ
# ==================================================

# Числовые значения нужны для сортировки дней недели.
WEEKDAYS = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье"
]


def add_lesson(weekday, subject, start_time, end_time, room):
    """
    Добавляет занятие.
    Перед сохранением проверяет, нет ли пересечения по времени
    с другим занятием в этот же день.
    """
    start_text = start_time.strftime("%H:%M")
    end_text = end_time.strftime("%H:%M")

    if start_text >= end_text:
        raise ValueError("Время окончания должно быть позже времени начала.")

    with get_connection() as conn:
        conflict = conn.execute("""
            SELECT id, subject, start_time, end_time
            FROM schedule
            WHERE weekday = ?
              AND start_time < ?
              AND end_time > ?
        """, (weekday, end_text, start_text)).fetchone()

        if conflict is not None:
            raise ValueError(
                f"Есть пересечение с занятием «{conflict['subject']}» "
                f"({conflict['start_time']}–{conflict['end_time']})."
            )

        conn.execute("""
            INSERT INTO schedule (
                weekday, subject, start_time, end_time, room
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            weekday,
            subject.strip(),
            start_text,
            end_text,
            room.strip()
        ))


def get_schedule():
    """Загружает расписание, отсортированное по дням и времени."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, weekday, subject, start_time, end_time, room
            FROM schedule
            ORDER BY weekday, start_time
        """).fetchall()

    return pd.DataFrame(
        [dict(row) for row in rows],
        columns=["id", "weekday", "subject", "start_time", "end_time", "room"]
    )


def delete_lesson(lesson_id):
    """Удаляет занятие по его ID."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM schedule WHERE id = ?",
            (lesson_id,)
        )

        if cursor.rowcount == 0:
            raise ValueError("Занятие не найдено.")



def save_imported_schedule(dated_schedule, subgroup):
    """Полностью заменяет ранее импортированное расписание выбранной группы."""
    if dated_schedule.empty:
        raise ValueError("В выбранной подгруппе не найдено занятий.")

    records = []
    for _, row in dated_schedule.iterrows():
        records.append((
            str(row.get("group", "")),
            str(subgroup),
            int(row["week"]),
            row["date"].isoformat(),
            int(row["day"]),
            str(row["day_name"]),
            str(row["start"]),
            str(row["end"]),
            str(row.get("kind", "")),
            str(row.get("subject", "")),
            str(row.get("teachers", "")),
            str(row.get("aud", "")),
            str(row.get("base", "")),
            "КБХА" if "КБХА" in str(row.get("base", "")) else "Основной корпус"
        ))

    with get_connection() as conn:
        conn.execute("DELETE FROM group_schedule")
        conn.executemany("""
            INSERT INTO group_schedule (
                group_name, subgroup, week, lesson_date, weekday,
                day_name, start_time, end_time, kind, subject,
                teachers, auditorium, base, campus
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, records)
        first_row = dated_schedule.iloc[0]
        semester_monday = first_row["date"] - timedelta(weeks=int(first_row["week"]) - 1, days=int(first_row["day"]))
        conn.execute("UPDATE semester_config SET semester_start = ? WHERE id = 1", (semester_monday.isoformat(),))


def get_campuses():
    """Возвращает справочник корпусов и времени дороги."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT name, home_to_minutes, home_from_minutes
            FROM campuses ORDER BY name
        """).fetchall()
    return pd.DataFrame([dict(row) for row in rows],
                        columns=["name", "home_to_minutes", "home_from_minutes"])


def save_campus(name, home_to_minutes, home_from_minutes):
    """Добавляет корпус или обновляет его время дороги."""
    clean_name = str(name).strip()
    if not clean_name:
        raise ValueError("Укажи название корпуса.")
    if int(home_to_minutes) < 0 or int(home_from_minutes) < 0:
        raise ValueError("Время дороги не может быть отрицательным.")
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO campuses (name, home_to_minutes, home_from_minutes)
            VALUES (?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                home_to_minutes=excluded.home_to_minutes,
                home_from_minutes=excluded.home_from_minutes
        """, (clean_name, int(home_to_minutes), int(home_from_minutes)))


def update_imported_lesson(lesson_id, is_attending, actual_start, actual_end, campus):
    """Сохраняет фактическое посещение и, при необходимости, новое время пары."""
    start_text = actual_start.strftime("%H:%M")
    end_text = actual_end.strftime("%H:%M")
    if start_text >= end_text:
        raise ValueError("Окончание занятия должно быть позже начала.")

    with get_connection() as conn:
        original = conn.execute(
            "SELECT start_time, end_time FROM group_schedule WHERE id = ?",
            (lesson_id,)
        ).fetchone()
        if original is None:
            raise ValueError("Занятие не найдено. Возможно, расписание было импортировано заново.")

        # Если время вернули к исходному, удаляем переопределение.
        stored_start = None if start_text == original["start_time"] else start_text
        stored_end = None if end_text == original["end_time"] else end_text
        conn.execute("""
            UPDATE group_schedule
            SET is_attending = ?, actual_start_time = ?, actual_end_time = ?, campus = ?
            WHERE id = ?
        """, (int(bool(is_attending)), stored_start, stored_end, str(campus), lesson_id))


def add_campus_lesson(parity, weekday, start_time, end_time, subject, kind="", teachers="", auditorium=""):
    """Добавляет занятие внутреннего расписания КБХА для числителя/знаменателя."""
    start_text = start_time.strftime("%H:%M")
    end_text = end_time.strftime("%H:%M")
    if start_text >= end_text:
        raise ValueError("Окончание занятия должно быть позже начала.")
    if not str(subject).strip():
        raise ValueError("Укажи название предмета.")
    with get_connection() as conn:
        conflict = conn.execute("""
            SELECT id, subject, start_time, end_time, parity
            FROM campus_weekly_schedule
            WHERE weekday = ? AND (parity = 'all' OR ? = 'all' OR parity = ?)
              AND start_time < ? AND end_time > ?
        """, (int(weekday), parity, parity, end_text, start_text)).fetchone()
        if conflict:
            raise ValueError(
                f"Есть пересечение с «{conflict['subject']}» "
                f"({conflict['start_time']}–{conflict['end_time']}, {conflict['parity']})."
            )
        conn.execute("""
            INSERT INTO campus_weekly_schedule
            (campus, parity, weekday, start_time, end_time, subject, kind, teachers, auditorium)
            VALUES ('КБХА', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (parity, int(weekday), start_text, end_text, subject.strip(),
              str(kind).strip(), str(teachers).strip(), str(auditorium).strip()))


def get_campus_weekly_schedule():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, campus, parity, weekday, start_time, end_time, subject, kind, teachers, auditorium
            FROM campus_weekly_schedule ORDER BY weekday, parity, start_time
        """).fetchall()
    return pd.DataFrame([dict(row) for row in rows], columns=[
        "id", "campus", "parity", "weekday", "start_time", "end_time",
        "subject", "kind", "teachers", "auditorium"
    ])


def delete_campus_lesson(lesson_id):
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM campus_weekly_schedule WHERE id = ?", (int(lesson_id),))
        if cur.rowcount == 0:
            raise ValueError("Занятие внутреннего расписания не найдено.")


def get_week_one_parity():
    with get_connection() as conn:
        row = conn.execute("SELECT week_one_parity FROM semester_config WHERE id = 1").fetchone()
    return row["week_one_parity"] if row else "odd"


def save_week_one_parity(value):
    if value not in ("odd", "even"):
        raise ValueError("Недопустимое значение первой недели.")
    with get_connection() as conn:
        conn.execute("UPDATE semester_config SET week_one_parity = ? WHERE id = 1", (value,))


def save_schedule_exception(lesson_date, action, lesson=None, subject="", kind="",
                            start_time="", end_time="", campus="", teachers="", auditorium=""):
    """Сохраняет отмену, изменение или дополнительное занятие на одну дату."""
    lesson_date_text = lesson_date.isoformat() if hasattr(lesson_date, "isoformat") else str(lesson_date)
    if action not in ("cancel", "modify", "add"):
        raise ValueError("Неизвестный тип изменения расписания.")

    if action in ("modify", "add"):
        subject = str(subject).strip()
        start_time = str(start_time).strip()
        end_time = str(end_time).strip()
        if not subject:
            raise ValueError("Укажи название занятия.")
        if not start_time or not end_time or start_time >= end_time:
            raise ValueError("Проверь время: окончание должно быть позже начала.")
        if not str(campus).strip():
            raise ValueError("Укажи корпус.")

    if action in ("cancel", "modify") and lesson is None:
        raise ValueError("Выбери занятие, к которому относится изменение.")

    original = lesson or {}
    with get_connection() as conn:
        # Для одной и той же исходной пары на дату оставляем только последнее правило.
        if action in ("cancel", "modify"):
            matching = conn.execute("""
                SELECT * FROM schedule_exceptions
                WHERE lesson_date = ? AND action IN ('cancel', 'modify')
                  AND source = ? AND original_subject = ? AND original_kind = ?
                  AND original_start_time = ? AND original_end_time = ?
                  AND original_campus = ?
            """, (lesson_date_text, str(original.get("_base_source", original.get("source", ""))),
                  str(original.get("_base_subject", original.get("subject", ""))),
                  str(original.get("_base_kind", original.get("kind", ""))),
                  str(original.get("_base_start_time", original.get("start_time", ""))),
                  str(original.get("_base_end_time", original.get("end_time", ""))),
                  str(original.get("_base_campus", original.get("campus", ""))))).fetchall()
            for previous in matching:
                old = dict(previous)
                conn.execute("""
                    INSERT INTO schedule_exception_history (
                        exception_id, operation, lesson_date, action, source, original_subject, original_kind,
                        original_start_time, original_end_time, original_campus, subject, kind, start_time,
                        end_time, campus, teachers, auditorium
                    ) VALUES (?, 'replaced', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (old["id"], old["lesson_date"], old["action"], old["source"],
                      old["original_subject"], old["original_kind"], old["original_start_time"],
                      old["original_end_time"], old["original_campus"], old["subject"], old["kind"],
                      old["start_time"], old["end_time"], old["campus"], old["teachers"], old["auditorium"]))
            conn.execute("""
                DELETE FROM schedule_exceptions
                WHERE lesson_date = ? AND action IN ('cancel', 'modify')
                  AND source = ? AND original_subject = ? AND original_kind = ?
                  AND original_start_time = ? AND original_end_time = ?
                  AND original_campus = ?
            """, (lesson_date_text, str(original.get("_base_source", original.get("source", ""))),
                  str(original.get("_base_subject", original.get("subject", ""))),
                  str(original.get("_base_kind", original.get("kind", ""))),
                  str(original.get("_base_start_time", original.get("start_time", ""))),
                  str(original.get("_base_end_time", original.get("end_time", ""))),
                  str(original.get("_base_campus", original.get("campus", "")))))

        values = (
            lesson_date_text, action, str(original.get("_base_source", original.get("source", ""))),
            str(original.get("_base_subject", original.get("subject", ""))),
            str(original.get("_base_kind", original.get("kind", ""))),
            str(original.get("_base_start_time", original.get("start_time", ""))),
            str(original.get("_base_end_time", original.get("end_time", ""))),
            str(original.get("_base_campus", original.get("campus", ""))), str(subject).strip(), str(kind).strip(),
            str(start_time).strip(), str(end_time).strip(), str(campus).strip(),
            str(teachers).strip(), str(auditorium).strip()
        )
        cursor = conn.execute("""
            INSERT INTO schedule_exceptions (
                lesson_date, action, source, original_subject, original_kind,
                original_start_time, original_end_time, original_campus,
                subject, kind, start_time, end_time, campus, teachers, auditorium
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, values)
        exception_id = cursor.lastrowid
        conn.execute("""
            INSERT INTO schedule_exception_history (
                exception_id, operation, lesson_date, action, source, original_subject, original_kind,
                original_start_time, original_end_time, original_campus, subject, kind, start_time,
                end_time, campus, teachers, auditorium
            ) VALUES (?, 'created', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (exception_id, *values))


def get_schedule_exceptions():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, lesson_date, action, source, original_subject,
                   original_start_time, original_end_time, subject,
                   start_time, end_time, campus, created_at
            FROM schedule_exceptions ORDER BY lesson_date, id
        """).fetchall()
    return pd.DataFrame([dict(row) for row in rows])


def delete_schedule_exception(exception_id):
    """Отменяет активное изменение, сохраняя событие об отмене в истории."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM schedule_exceptions WHERE id = ?", (int(exception_id),)).fetchone()
        if row is None:
            raise ValueError("Изменение не найдено или уже отменено.")
        item = dict(row)
        conn.execute("""
            INSERT INTO schedule_exception_history (
                exception_id, operation, lesson_date, action, source, original_subject, original_kind,
                original_start_time, original_end_time, original_campus, subject, kind, start_time,
                end_time, campus, teachers, auditorium
            ) VALUES (?, 'undone', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (item["id"], item["lesson_date"], item["action"], item["source"],
              item["original_subject"], item["original_kind"], item["original_start_time"],
              item["original_end_time"], item["original_campus"], item["subject"], item["kind"],
              item["start_time"], item["end_time"], item["campus"], item["teachers"], item["auditorium"]))
        conn.execute("DELETE FROM schedule_exceptions WHERE id = ?", (int(exception_id),))


def get_schedule_exception_history():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, exception_id, operation, lesson_date, action, original_subject,
                   original_start_time, original_end_time, subject, start_time, end_time,
                   campus, happened_at
            FROM schedule_exception_history ORDER BY id DESC
        """).fetchall()
    return pd.DataFrame([dict(row) for row in rows])


def get_imported_schedule():
    """Собирает фактическое расписание: ВГТУ из Excel + внутреннее КБХА по чётности недели."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, group_name, subgroup, week, lesson_date, weekday, day_name,
                   start_time AS original_start_time, end_time AS original_end_time,
                   COALESCE(actual_start_time, start_time) AS start_time,
                   COALESCE(actual_end_time, end_time) AS end_time,
                   is_attending, kind, subject, teachers, auditorium, base, campus
            FROM group_schedule
            ORDER BY lesson_date, COALESCE(actual_start_time, start_time)
        """).fetchall()
        internal_rows = conn.execute("""
            SELECT id, parity, weekday, start_time, end_time, subject, kind, teachers, auditorium, campus
            FROM campus_weekly_schedule ORDER BY weekday, start_time
        """).fetchall()
        semester_config = conn.execute("SELECT semester_start, week_one_parity FROM semester_config WHERE id = 1").fetchone()
        exception_rows = conn.execute("SELECT * FROM schedule_exceptions ORDER BY id").fetchall()

    official_columns = [
        "id", "group_name", "subgroup", "week", "lesson_date", "weekday", "day_name",
        "original_start_time", "original_end_time", "start_time", "end_time",
        "is_attending", "kind", "subject", "teachers", "auditorium", "base", "campus"
    ]
    official = pd.DataFrame([dict(row) for row in rows], columns=official_columns)
    official["source"] = "ВГТУ / Excel"
    # Сохраняем исходные поля как ключ: после переноса пары пользователь
    # сможет повторно открыть и изменить уже сохранённое исключение.
    for field in ("subject", "kind", "start_time", "end_time", "campus", "source"):
        official[f"_base_{field}"] = official[field]
    # Строки, помеченные парсером как КБХА, заменяются внутренним расписанием КБХА.
    is_kbha_source = official["base"].fillna("").astype(str).str.contains("КБХА", case=False)
    official = official.loc[~is_kbha_source].copy()

    # Внутренние занятия расширяем по датам, если есть дата начала семестра.
    semester_start_value = semester_config["semester_start"] if semester_config else None
    if internal_rows and semester_start_value:
        semester_start = date.fromisoformat(semester_start_value)
        group_name = str(official["group_name"].iloc[0]) if not official.empty else ""
        subgroup = str(official["subgroup"].iloc[0]) if not official.empty else ""
        first_parity = semester_config["week_one_parity"] if semester_config else "odd"
        expanded = []
        for week_number in range(1, N_WEEKS + 1):
            parity_code = first_parity if week_number % 2 == 1 else ("even" if first_parity == "odd" else "odd")
            for weekday in range(7):
                lesson_date = semester_start + timedelta(weeks=week_number - 1, days=weekday)
                for lesson in internal_rows:
                    if int(lesson["weekday"]) != weekday:
                        continue
                    if lesson["parity"] not in (parity_code, "all"):
                        continue
                    expanded.append({
                        "id": -int(lesson["id"]),
                        "group_name": group_name,
                        "subgroup": subgroup,
                        "week": week_number,
                        "lesson_date": lesson_date.isoformat(),
                        "weekday": weekday,
                        "day_name": WEEKDAYS[weekday],
                        "original_start_time": lesson["start_time"],
                        "original_end_time": lesson["end_time"],
                        "start_time": lesson["start_time"],
                        "end_time": lesson["end_time"],
                        "is_attending": 1,
                        "kind": lesson["kind"],
                        "subject": lesson["subject"],
                        "teachers": lesson["teachers"],
                        "auditorium": lesson["auditorium"],
                        "base": "КБХА",
                        "campus": "КБХА",
                        "source": "Внутреннее КБХА",
                        "_base_subject": lesson["subject"], "_base_kind": lesson["kind"],
                        "_base_start_time": lesson["start_time"], "_base_end_time": lesson["end_time"],
                        "_base_campus": "КБХА", "_base_source": "Внутреннее КБХА"
                    })
        if expanded:
            official = pd.concat([official, pd.DataFrame(expanded)], ignore_index=True)

    # Накладываем разовые изменения поверх постоянного расписания.
    # Сначала применяем отмены/переносы, затем добавляем дополнительные занятия.
    additions = []
    for exception in exception_rows:
        ex = dict(exception)
        ex_date = ex["lesson_date"]
        if ex["action"] == "add":
            additions.append({
                "id": -1000000 - int(ex["id"]),
                "group_name": str(official["group_name"].iloc[0]) if not official.empty else "",
                "subgroup": str(official["subgroup"].iloc[0]) if not official.empty else "",
                "week": 0, "lesson_date": ex_date,
                "weekday": date.fromisoformat(ex_date).weekday(),
                "day_name": WEEKDAYS[date.fromisoformat(ex_date).weekday()],
                "original_start_time": ex["start_time"],
                "original_end_time": ex["end_time"],
                "start_time": ex["start_time"], "end_time": ex["end_time"],
                "is_attending": 1, "kind": ex["kind"], "subject": ex["subject"],
                "teachers": ex["teachers"], "auditorium": ex["auditorium"],
                "base": ex["campus"], "campus": ex["campus"],
                "source": "Разовое изменение",
                "_base_subject": ex["subject"], "_base_kind": ex["kind"],
                "_base_start_time": ex["start_time"], "_base_end_time": ex["end_time"],
                "_base_campus": ex["campus"], "_base_source": "Разовое изменение"
            })
            continue

        mask = (
            official["lesson_date"].astype(str).eq(ex_date)
            & official["_base_source"].astype(str).eq(ex["source"])
            & official["_base_subject"].astype(str).eq(ex["original_subject"])
            & official["_base_kind"].astype(str).eq(ex["original_kind"])
            & official["_base_start_time"].astype(str).eq(ex["original_start_time"])
            & official["_base_end_time"].astype(str).eq(ex["original_end_time"])
            & official["_base_campus"].astype(str).eq(ex["original_campus"])
        )
        if ex["action"] == "cancel":
            official = official.loc[~mask].copy()
        elif ex["action"] == "modify" and mask.any():
            official.loc[mask, "subject"] = ex["subject"]
            official.loc[mask, "kind"] = ex["kind"]
            official.loc[mask, "start_time"] = ex["start_time"]
            official.loc[mask, "end_time"] = ex["end_time"]
            official.loc[mask, "campus"] = ex["campus"]
            official.loc[mask, "teachers"] = ex["teachers"]
            official.loc[mask, "auditorium"] = ex["auditorium"]

    if additions:
        official = pd.concat([official, pd.DataFrame(additions)], ignore_index=True)
    return official.sort_values(["lesson_date", "start_time"]).reset_index(drop=True)


# ==================================================
# 7. НАСТРОЙКИ И АЛГОРИТМ УМНОГО ПЛАНИРОВЩИКА
# ==================================================

DEFAULT_PLANNER_SETTINGS = {
    "weekday_min_hours": 1.0,
    "weekday_max_hours": 3.0,
    "weekend_min_hours": 1.0,
    "weekend_max_hours": 4.0,
    "block_minutes": 60,
    "break_minutes": 15,
    "day_start": "08:00",
    "day_end": "21:00",
    "reserve_days": 1,
    "travel_buffer": 30,
    "after_class_buffer": 60,  # старое поле оставлено для совместимости с базой
    "morning_prep_minutes": 30,
    "arrival_buffer_minutes": 15,
    "between_campuses_minutes": 45,
    "after_class_rest_minutes": 60,
    "free_days": []
}


def get_planner_settings():
    """Загружает настройки планировщика или возвращает значения по умолчанию."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM planner_settings WHERE id = 1"
        ).fetchone()

    if row is None:
        return DEFAULT_PLANNER_SETTINGS.copy()

    settings = dict(row)
    settings["free_days"] = json.loads(settings["free_days"] or "[]")
    return settings


def save_planner_settings(settings):
    """Сохраняет настройки планировщика в SQLite."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO planner_settings (
                id, weekday_min_hours, weekday_max_hours,
                weekend_min_hours, weekend_max_hours,
                block_minutes, break_minutes, day_start, day_end,
                reserve_days, travel_buffer, free_days, after_class_buffer,
                morning_prep_minutes, arrival_buffer_minutes,
                between_campuses_minutes, after_class_rest_minutes
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                weekday_min_hours=excluded.weekday_min_hours,
                weekday_max_hours=excluded.weekday_max_hours,
                weekend_min_hours=excluded.weekend_min_hours,
                weekend_max_hours=excluded.weekend_max_hours,
                block_minutes=excluded.block_minutes,
                break_minutes=excluded.break_minutes,
                day_start=excluded.day_start,
                day_end=excluded.day_end,
                reserve_days=excluded.reserve_days,
                travel_buffer=excluded.travel_buffer,
                free_days=excluded.free_days,
                after_class_buffer=excluded.after_class_buffer,
                morning_prep_minutes=excluded.morning_prep_minutes,
                arrival_buffer_minutes=excluded.arrival_buffer_minutes,
                between_campuses_minutes=excluded.between_campuses_minutes,
                after_class_rest_minutes=excluded.after_class_rest_minutes
        """, (
            settings["weekday_min_hours"], settings["weekday_max_hours"],
            settings["weekend_min_hours"], settings["weekend_max_hours"],
            settings["block_minutes"], settings["break_minutes"],
            settings["day_start"], settings["day_end"],
            settings["reserve_days"], settings["travel_buffer"],
            json.dumps(settings["free_days"], ensure_ascii=False),
            settings.get("after_class_buffer", 60),
            settings["morning_prep_minutes"],
            settings["arrival_buffer_minutes"],
            settings["between_campuses_minutes"],
            settings["after_class_rest_minutes"]
        ))



def save_last_study_plan(plan, warnings, remaining, plan_start, horizon_days):
    """Сохраняет последнюю версию плана в SQLite."""
    if plan is None or plan.empty:
        plan_json = "[]"
    else:
        # pandas преобразует даты и время в JSON-совместимые строки.
        plan_json = plan.to_json(orient="records", date_format="iso", force_ascii=False)

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO saved_study_plan (
                id, generated_at, plan_start, horizon_days,
                plan_json, warnings_json, remaining_json
            ) VALUES (1, CURRENT_TIMESTAMP, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                generated_at=CURRENT_TIMESTAMP,
                plan_start=excluded.plan_start,
                horizon_days=excluded.horizon_days,
                plan_json=excluded.plan_json,
                warnings_json=excluded.warnings_json,
                remaining_json=excluded.remaining_json
        """, (
            plan_start.isoformat(),
            int(horizon_days),
            plan_json,
            json.dumps(warnings or [], ensure_ascii=False),
            json.dumps(remaining or {}, ensure_ascii=False)
        ))


def get_last_study_plan():
    """Возвращает последнюю сохранённую версию плана или None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM saved_study_plan WHERE id = 1"
        ).fetchone()

    if row is None:
        return None

    saved = dict(row)
    saved["plan"] = pd.DataFrame(json.loads(saved.pop("plan_json") or "[]"))
    saved["warnings"] = json.loads(saved.pop("warnings_json") or "[]")
    saved["remaining"] = json.loads(saved.pop("remaining_json") or "{}")
    return saved


def _time_on(day, value):
    """Преобразует HH:MM в datetime для указанной даты."""
    parsed = datetime.strptime(str(value), "%H:%M").time()
    return datetime.combine(day, parsed)


def _free_intervals(day, imported_schedule, day_start, day_end,
                    settings, campuses, occupied_sessions):
    """Находит окна с учётом дороги, сборов, переходов и отдыха."""
    start = _time_on(day, day_start)
    finish = _time_on(day, day_end)
    blocked = []
    commute_warnings = []

    day_rows = pd.DataFrame()
    if not imported_schedule.empty:
        day_rows = imported_schedule[
            pd.to_datetime(imported_schedule["lesson_date"]).dt.date == day
        ].copy()
        if "is_attending" in day_rows.columns:
            day_rows = day_rows[day_rows["is_attending"].fillna(1).astype(int) == 1]
        day_rows = day_rows.sort_values("start_time").reset_index(drop=True)

    campus_map = {}
    if not campuses.empty:
        campus_map = campuses.set_index("name").to_dict("index")

    if not day_rows.empty:
        # Сами пары всегда заняты.
        for _, lesson in day_rows.iterrows():
            lesson_start = _time_on(day, lesson["start_time"])
            lesson_end = _time_on(day, lesson["end_time"])
            blocked.append((max(start, lesson_start), min(finish, lesson_end)))

        arrival = int(settings.get("arrival_buffer_minutes", 15))
        prep = int(settings.get("morning_prep_minutes", 30))
        between = int(settings.get("between_campuses_minutes", 45))
        rest = int(settings.get("after_class_rest_minutes", 60))

        # Первая посещаемая пара: сборы дома + дорога до корпуса + запас до начала.
        first = day_rows.iloc[0]
        first_campus = str(first.get("campus", "Основной корпус") or "Основной корпус")
        first_route = campus_map.get(first_campus, {})
        home_to = int(first_route.get("home_to_minutes", 45))
        first_start = _time_on(day, first["start_time"])
        before_first = prep + home_to + arrival
        blocked.append((max(start, first_start - timedelta(minutes=before_first)),
                        min(finish, first_start)))

        # Между парами: запас до занятия всегда, переезд — если корпус меняется.
        previous = first
        for index in range(1, len(day_rows)):
            lesson = day_rows.iloc[index]
            previous_end = _time_on(day, previous["end_time"])
            lesson_start = _time_on(day, lesson["start_time"])
            previous_campus = str(previous.get("campus", "Основной корпус") or "Основной корпус")
            next_campus = str(lesson.get("campus", "Основной корпус") or "Основной корпус")
            transfer = between if previous_campus != next_campus else 0
            required = transfer + arrival
            gap = int((lesson_start - previous_end).total_seconds() // 60)
            if transfer and gap < required:
                commute_warnings.append(
                    f"{day:%d.%m.%Y}: между занятиями в корпусах «{previous_campus}» и "
                    f"«{next_campus}» только {max(gap, 0)} мин., а на переезд и приход к паре "
                    f"заложено {required} мин. Проверь расписание или настройку перехода."
                )
            blocked.append((max(start, lesson_start - timedelta(minutes=required)),
                            min(finish, lesson_start)))
            previous = lesson

        # После последней посещаемой пары: дорога домой из конкретного корпуса и отдых.
        last = day_rows.iloc[-1]
        last_campus = str(last.get("campus", "Основной корпус") or "Основной корпус")
        last_route = campus_map.get(last_campus, {})
        home_from = int(last_route.get("home_from_minutes", 45))
        last_end = _time_on(day, last["end_time"])
        after_end = last_end + timedelta(minutes=home_from + rest)
        blocked.append((max(start, last_end), min(finish, after_end)))

    # Уже сформированные блоки самостоятельной работы и перерывы между ними.
    for session in occupied_sessions:
        if session["date"] == day:
            blocked.append((session["start_dt"], session["end_dt"]))
            if session.get("break_end_dt"):
                blocked.append((session["end_dt"], session["break_end_dt"]))

    blocked = sorted((a, b) for a, b in blocked if b > a)
    free = []
    cursor = start
    for block_start, block_end in blocked:
        if block_start > cursor:
            free.append((cursor, min(block_start, finish)))
        cursor = max(cursor, block_end)
        if cursor >= finish:
            break
    if cursor < finish:
        free.append((cursor, finish))
    intervals = [(a, b) for a, b in free if b > a]
    return intervals, commute_warnings


def build_study_plan(tasks_df, imported_schedule, settings, plan_start, horizon_days, campuses):
    """Распределяет активные задачи по свободным окнам до дедлайнов."""
    sessions = []
    warnings = []
    if tasks_df.empty:
        return pd.DataFrame(), ["Сначала добавь учебные задачи."], {}
    if imported_schedule.empty:
        return pd.DataFrame(), ["Сначала импортируй расписание группы из Excel."], {}

    active = tasks_df[tasks_df["status"] != "Выполнена"].copy()
    if active.empty:
        return pd.DataFrame(), ["Все задачи уже выполнены — планировать нечего!"], {}

    active["deadline_date"] = pd.to_datetime(active["deadline"], errors="coerce").dt.date
    active["hours"] = pd.to_numeric(active["hours"], errors="coerce").fillna(0)
    priority_order = {"Высокий": 0, "Средний": 1, "Низкий": 2}
    active["priority_order"] = active["priority"].map(priority_order).fillna(3)
    active = active.sort_values(
        ["deadline_date", "priority_order", "id"], na_position="last"
    )

    horizon_end = plan_start + timedelta(days=horizon_days - 1)
    remaining_by_task = {}
    for _, task in active.iterrows():
        task_id = int(task["id"])
        remaining_minutes = max(0, int(round(float(task["hours"]) * 60)))
        remaining_by_task[task_id] = remaining_minutes
        deadline = task["deadline_date"]

        if pd.isna(deadline):
            warnings.append(f"У задачи «{task['name']}» некорректный дедлайн.")
            continue
        if deadline < plan_start:
            warnings.append(f"Задача «{task['name']}» уже просрочена (дедлайн {deadline:%d.%m.%Y}).")
            continue

        last_day = min(deadline - timedelta(days=int(settings["reserve_days"])), horizon_end)
        if last_day < plan_start:
            warnings.append(
                f"Для задачи «{task['name']}» не осталось времени до дедлайна "
                f"с учётом запаса {settings['reserve_days']} дн."
            )
            continue

        current_day = plan_start
        while current_day <= last_day and remaining_minutes > 0:
            if current_day.weekday() in settings["free_days"]:
                current_day += timedelta(days=1)
                continue

            is_weekend = current_day.weekday() >= 5
            max_hours = settings["weekend_max_hours"] if is_weekend else settings["weekday_max_hours"]
            max_daily_minutes = int(round(float(max_hours) * 60))
            used_today = sum(
                item["duration_minutes"] for item in sessions if item["date"] == current_day
            )
            capacity = max_daily_minutes - used_today
            if capacity < 30:
                current_day += timedelta(days=1)
                continue

            intervals, commute_issues = _free_intervals(
                current_day, imported_schedule,
                settings["day_start"], settings["day_end"],
                settings, campuses, sessions
            )
            for issue in commute_issues:
                if issue not in warnings:
                    warnings.append(issue)

            for interval_index, (interval_start, interval_end) in enumerate(intervals):
                cursor = interval_start
                # В одном свободном окне может поместиться несколько блоков
                # одной задачи, между ними оставляем заданный перерыв.
                while remaining_minutes > 0 and capacity >= 30:
                    available = int((interval_end - cursor).total_seconds() // 60)
                    block_limit = int(settings["block_minutes"])
                    duration = min(block_limit, remaining_minutes, capacity, available)
                    # Если в этом окне помещается только укороченный блок, а дальше
                    # есть более длинное окно, бережём остаток задачи для него.
                    if (available < block_limit and interval_index < len(intervals) - 1
                            and remaining_minutes > block_limit):
                        break
                    # Не создаём совсем короткие обрывки.
                    if duration < 30 or available < 30:
                        break

                    session_end = cursor + timedelta(minutes=duration)
                    break_end = session_end + timedelta(minutes=int(settings["break_minutes"]))
                    sessions.append({
                        "date": current_day,
                        "day_name": WEEKDAYS[current_day.weekday()],
                        "start_dt": cursor,
                        "end_dt": session_end,
                        "break_end_dt": break_end if settings["break_minutes"] else None,
                        "start": cursor.strftime("%H:%M"),
                        "end": session_end.strftime("%H:%M"),
                        "task_id": task_id,
                        "task": str(task["name"]),
                        "subject": str(task.get("subject", "")),
                        "priority": str(task["priority"]),
                        "duration_minutes": duration
                    })
                    remaining_minutes -= duration
                    remaining_by_task[task_id] = remaining_minutes
                    capacity -= duration
                    cursor = break_end
                    if cursor >= interval_end:
                        break

            current_day += timedelta(days=1)

        if remaining_minutes > 0:
            remaining_hours = remaining_minutes / 60
            if deadline > horizon_end:
                reason = f"часть объёма выходит за горизонт планирования до {horizon_end:%d.%m.%Y}"
            else:
                reason = "не удалось разместить весь объём до дедлайна с текущими ограничениями"
            warnings.append(
                f"Для задачи «{task['name']}» осталось {remaining_hours:.1f} ч: {reason}."
            )

    result = pd.DataFrame(sessions)
    if not result.empty:
        result = result.sort_values(["date", "start_dt"]).reset_index(drop=True)
        result["Часы"] = (result["duration_minutes"] / 60).round(2)
        result = result.rename(columns={
            "date": "Дата", "day_name": "День", "start": "Начало",
            "end": "Окончание", "task": "Задача", "subject": "Предмет",
            "priority": "Приоритет"
        })
    return result, warnings, remaining_by_task


def assess_task_capacity(task_id):
    """Сравнивает ML-прогноз выбранной задачи с доступной ёмкостью до дедлайна.

    Для расчёта использует тот же алгоритм, что и «Умный план», поэтому
    учитываются расписание, дорога, отдых, дневные лимиты и другие задачи.
    """
    tasks_df = get_tasks()
    imported_schedule = get_imported_schedule()
    if imported_schedule.empty:
        return {"status": "no_schedule"}

    selected_rows = tasks_df[tasks_df["id"] == int(task_id)]
    if selected_rows.empty:
        return {"status": "error", "message": "Задача не найдена."}

    selected_task = selected_rows.iloc[0]
    forecast = get_task_forecast(task_id)
    if not forecast:
        return {"status": "error", "message": "Для задачи пока нет ML-прогноза."}

    deadline = date.fromisoformat(str(selected_task["deadline"])[:10])
    today = date.today()
    if deadline < today:
        return {"status": "error", "message": "Дедлайн этой задачи уже прошёл."}

    # Для уже прогнозированных задач берём прогноз ML; для старых задач — исходную оценку.
    forecasts = get_task_forecasts()
    if not forecasts.empty:
        tasks_df = tasks_df.merge(
            forecasts[["task_id", "predicted_hours"]],
            left_on="id", right_on="task_id", how="left"
        )
        tasks_df["hours"] = pd.to_numeric(
            tasks_df["predicted_hours"], errors="coerce"
        ).fillna(pd.to_numeric(tasks_df["hours"], errors="coerce"))
        tasks_df = tasks_df.drop(columns=["task_id", "predicted_hours"])

    # У выбранной задачи используем именно её ML-прогноз.
    tasks_df.loc[tasks_df["id"] == int(task_id), "hours"] = float(
        forecast["predicted_hours"]
    )

    horizon_days = (deadline - today).days + 1
    settings = get_planner_settings()
    _, warnings, remaining_by_task = build_study_plan(
        tasks_df, imported_schedule, settings,
        today, horizon_days, get_campuses()
    )

    predicted_hours = float(forecast["predicted_hours"])
    remaining_minutes = remaining_by_task.get(int(task_id))
    if remaining_minutes is None:
        return {
            "status": "error",
            "message": "Не удалось оценить свободное время. Проверь расписание и настройки планировщика."
        }

    remaining_hours = max(0.0, float(remaining_minutes) / 60)
    available_hours = max(0.0, predicted_hours - remaining_hours)
    return {
        "status": "ok",
        "predicted_hours": predicted_hours,
        "available_hours": available_hours,
        "remaining_hours": remaining_hours,
        "warnings": warnings
    }


# ==================================================
# 8. ЗАПУСК И ПРОВЕРКА БАЗЫ
# ==================================================

try:
    init_database()
    tasks = get_tasks()
    schedule = get_schedule()
except Exception as error:
    st.error("Не удалось открыть базу данных.")
    st.exception(error)
    st.stop()


def render_text_assistant():
    """Показывает текстового помощника на главной странице."""
    st.markdown('<div class="sf-page-heading"><span class="sf-sticker">✦</span><h1>Текстовый помощник</h1></div>', unsafe_allow_html=True)
    st.write(
        "Опиши обычной фразой, что нужно сделать: изменить расписание или создать учебную задачу. "
        "Помощник подготовит предложение, а сохранение произойдёт только после подтверждения."
    )
    st.info(
        "Примеры: «В следующий четверг вместо ... будет ... в 12» или "
        "«Мне нужно сделать большой проект по предмету «Теория ЖРД», дедлайн 25 декабря»."
    )

    command_text = st.text_area(
        "Что нужно сделать?",
        placeholder="Например: Мне нужно сделать большой проект по предмету «Теория ЖРД», дедлайн 25 декабря",
        height=110,
        key="assistant_command_text"
    )

    if st.button("Распознать команду", type="primary", key="assistant_parse_button"):
        st.session_state.pop("assistant_result", None)
        st.session_state.pop("assistant_preview", None)
        st.session_state.pop("assistant_lesson", None)
        st.session_state.pop("assistant_duration_hours", None)
        task_request = parse_task_request(command_text)
        if task_request:
            st.session_state["assistant_result"] = task_request
        else:
            importlib.reload(ai_assistant)
            parsed = ai_assistant.parse_command(command_text)
            st.session_state["assistant_result"] = parsed

    parsed = st.session_state.get("assistant_result")

    if parsed:
        st.divider()
        st.subheader("1. Что удалось распознать")
        if parsed.get("action") == "create_task":
            st.success("Похоже, ты хочешь создать учебную задачу. Я подготовила черновик — проверь и поправь его.")
            with st.form("assistant_task_preview_form"):
                task_name = st.text_input("Название задачи", value=parsed.get("name", ""))
                task_subject = st.text_input("Предмет", value=parsed.get("subject", ""))
                default_deadline = date.fromisoformat(parsed["deadline"]) if parsed.get("deadline") else date.today() + timedelta(days=7)
                task_deadline = st.date_input("Дедлайн", value=default_deadline, min_value=date.today())
                task_hours = st.number_input("Предварительная оценка времени (часы)", min_value=0.5, max_value=300.0, value=float(parsed.get("hours", 4.0)), step=0.5)
                task_priority = st.selectbox("Приоритет", ["Низкий", "Средний", "Высокий"], index=2 if parsed.get("hours", 4) >= 10 else 1)
                st.caption("Оценка часов — предварительное предложение. На следующем этапе помощник научится разбивать большие проекты на этапы и распределять их по дням.")
                task_submit = st.form_submit_button("Добавить задачу", type="primary")
            if task_submit:
                if not task_name.strip():
                    st.error("Укажи название задачи.")
                else:
                    try:
                        add_task(task_name.strip(), task_subject.strip(), task_deadline.isoformat(), float(task_hours), task_priority)
                        st.success("Задача добавлена в StudentFlow!")
                        st.session_state.pop("assistant_result", None)
                        st.rerun()
                    except Exception as error:
                        st.error(f"Не удалось добавить задачу: {error}")

        elif parsed.get("missing"):

            st.warning("Нужно уточнить: " + ", ".join(parsed["missing"]) + ".")
        elif parsed.get("action") != "replace":
            st.warning(
                "Сейчас помощник умеет распознавать только замену существующей пары. "
                "Отмену и добавление занятий подключим отдельно."
            )
        else:
            target_date = date.fromisoformat(parsed["date"])
            imported_for_assistant = get_imported_schedule()
            if imported_for_assistant.empty:
                st.warning("Сначала добавь или импортируй расписание в разделе «Моё расписание».")
            else:
                day_rows = imported_for_assistant[
                    imported_for_assistant["lesson_date"].astype(str).eq(target_date.isoformat())
                ].copy()

                def _assistant_normalize(value):
                    value = str(value or "").lower().replace("ё", "е")
                    return re.sub(r"[^а-яa-z0-9]+", " ", value).strip()

                requested_subject = _assistant_normalize(parsed.get("old_subject", ""))
                candidates = []
                for _, lesson_row in day_rows.iterrows():
                    actual_subject = _assistant_normalize(lesson_row.get("subject", ""))
                    score = SequenceMatcher(None, requested_subject, actual_subject).ratio()
                    requested_words = set(requested_subject.split())
                    actual_words = set(actual_subject.split())
                    if requested_words and actual_words:
                        overlap = len(requested_words & actual_words) / max(1, len(requested_words))
                        score = max(score, overlap)
                    if score >= 0.62:
                        candidate = lesson_row.to_dict()
                        candidate["_assistant_score"] = score
                        candidates.append(candidate)

                candidates.sort(key=lambda item: item["_assistant_score"], reverse=True)

                st.write(f"**Дата:** {target_date.strftime('%d.%m.%Y')}")
                st.write(f"**Что заменить:** {parsed['old_subject']}")
                st.write(f"**На что заменить:** {parsed['new_subject']}")
                st.write(f"**Новое начало:** {parsed['new_start_time']}")

                if not candidates:
                    st.warning(
                        "Не нашла на эту дату занятие с таким или похожим названием. "
                        "Проверь дату и название предмета. Ничего не сохранено."
                    )
                else:
                    st.subheader("2. Найденное занятие")
                    candidate_labels = [
                        (
                            f"{item['start_time']}–{item['end_time']} | "
                            f"{item['subject']} | {item.get('kind', '')} | "
                            f"{item.get('campus', '')}"
                        )
                        for item in candidates
                    ]
                    selected_candidate_index = 0
                    if len(candidates) > 1:
                        st.warning(
                            f"Нашлось несколько похожих занятий ({len(candidates)}). "
                            "Выбери нужное, чтобы помощник не изменил не ту пару."
                        )
                        selected_label = st.selectbox(
                            "Какую пару нужно заменить?",
                            candidate_labels,
                            key="assistant_candidate_choice"
                        )
                        selected_candidate_index = candidate_labels.index(selected_label)
                    else:
                        st.write(candidate_labels[0])

                    selected_lesson = candidates[selected_candidate_index]
                    st.caption(
                        f"Совпадение названия: {selected_lesson['_assistant_score']:.0%}. "
                        "Это автоматическое сопоставление, поэтому проверь выбранную пару."
                    )

                    st.write("**Уточни продолжительность новой пары:**")
                    duration_hours = st.number_input(
                        "Сколько часов будет длиться новая пара?",
                        min_value=0.0,
                        max_value=5.0,
                        value=0.0,
                        step=0.5,
                        key="assistant_duration_hours",
                        help="Например: 1.5 — это 1 час 30 минут."
                    )
                    if duration_hours == 0:
                        st.caption("Укажи продолжительность пары, чтобы рассчитать время окончания.")

                    if st.button(
                        "Подготовить предварительный просмотр",
                        key="assistant_prepare_button",
                        disabled=duration_hours == 0
                    ):
                        try:
                            duration_minutes = int(round(float(duration_hours) * 60))
                            new_start = datetime.strptime(
                                parsed["new_start_time"], "%H:%M"
                            )
                            new_end = (new_start + timedelta(minutes=duration_minutes)).strftime("%H:%M")
                            preview = {
                                "date": target_date.isoformat(),
                                "old_subject": str(selected_lesson["subject"]),
                                "new_subject": str(parsed["new_subject"]),
                                "old_start": str(selected_lesson["start_time"]),
                                "old_end": str(selected_lesson["end_time"]),
                                "new_start": parsed["new_start_time"],
                                "new_end": new_end,
                                "duration_minutes": duration_minutes,
                                "kind": str(selected_lesson.get("kind", "") or ""),
                                "campus": str(selected_lesson.get("campus", "") or ""),
                                "teachers": str(selected_lesson.get("teachers", "") or ""),
                                "auditorium": str(selected_lesson.get("auditorium", "") or "")
                            }
                            st.session_state["assistant_preview"] = preview
                            st.session_state["assistant_lesson"] = selected_lesson
                        except Exception as error:
                            st.error(f"Не удалось подготовить изменение: {error}")

    preview = st.session_state.get("assistant_preview")
    original_lesson = st.session_state.get("assistant_lesson")
    if preview and original_lesson:
        st.divider()
        st.subheader("3. Проверь изменение перед сохранением")
        st.markdown(
            f"**Дата:** {date.fromisoformat(preview['date']).strftime('%d.%m.%Y')}\n\n"
            f"**Было:** {preview['old_start']}–{preview['old_end']} · "
            f"{preview['old_subject']}\n\n"
            f"**Станет:** {preview['new_start']}–{preview['new_end']} · "
            f"{preview['new_subject']}\n\n"
            f"**Тип занятия:** {preview['kind'] or 'не указан'}  \n"
            f"**Корпус:** {preview['campus'] or 'не указан'}"
        )
        st.caption(
            f"Продолжительность новой пары: {preview.get('duration_minutes', 0) / 60:g} ч. "
            "Время окончания рассчитано автоматически. Проверь его перед подтверждением."
        )
        confirm_col, cancel_col = st.columns(2)
        with confirm_col:
            if st.button(
                "Подтвердить и сохранить",
                type="primary",
                use_container_width=True,
                key="assistant_confirm_button"
            ):
                try:
                    save_schedule_exception(
                        date.fromisoformat(preview["date"]),
                        "modify",
                        original_lesson,
                        preview["new_subject"],
                        preview["kind"],
                        preview["new_start"],
                        preview["new_end"],
                        preview["campus"],
                        preview["teachers"],
                        preview["auditorium"]
                    )
                    st.success(
                        "Изменение сохранено. Оно появится в расписании и будет учтено "
                        "умным планировщиком."
                    )
                    st.session_state.pop("assistant_result", None)
                    st.session_state.pop("assistant_preview", None)
                    st.session_state.pop("assistant_lesson", None)
                    st.session_state.pop("assistant_duration_hours", None)
                    st.rerun()
                except Exception as error:
                    st.error(f"Не удалось сохранить изменение: {error}")
        with cancel_col:
            if st.button(
                "Не сохранять",
                use_container_width=True,
                key="assistant_cancel_button"
            ):
                st.session_state.pop("assistant_preview", None)
                st.session_state.pop("assistant_lesson", None)
                st.rerun()


def render_daily_checkin():
    """Показывает ежедневную самооценку перегрузки на главной странице."""
    st.markdown('<div class="sf-page-heading"><span class="sf-sticker">✦</span><h1>Как ты себя чувствуешь сегодня?</h1></div>', unsafe_allow_html=True)
    st.write(
        "Отметь, насколько сильно ты сегодня чувствуешь учебную "
        "перегрузку. Оценка нужна для изучения динамики нагрузки, "
        "а не для медицинской диагностики."
    )

    today = date.today()
    existing_checkin = get_daily_checkin(today)
    default_rating = int(existing_checkin["overload_rating"]) if existing_checkin else 3

    rating_labels = {
        1: "1 — Совсем не чувствую перегрузку",
        2: "2 — Небольшая перегрузка",
        3: "3 — Умеренная перегрузка",
        4: "4 — Сильная перегрузка",
        5: "5 — Очень сильная перегрузка"
    }

    st.subheader(f"Оценка за {today.strftime('%d.%m.%Y')}")
    with st.form("daily_overload_checkin_form"):
        rating = st.slider(
            "Насколько сильно ты сегодня чувствуешь учебную перегрузку?",
            min_value=1, max_value=5, value=default_rating, step=1,
            format="%d"
        )
        st.caption(rating_labels[rating])
        submitted_checkin = st.form_submit_button(
            "Обновить оценку" if existing_checkin else "Сохранить оценку",
            use_container_width=True
        )

    if submitted_checkin:
        save_daily_checkin(rating, today)
        st.success("Оценка сохранена. Спасибо за обратную связь!")
        st.rerun()

    if existing_checkin:
        st.info(
            f"Сегодня уже сохранена оценка: "
            f"{existing_checkin['overload_rating']} из 5. "
            "При повторном сохранении она обновится, а не создаст новую запись."
        )

    # Режим отдыха располагается непосредственно под ежедневной самооценкой.
    st.divider()
    st.subheader("☕ Сегодня отдыхаем?")
    st.write(
        "Может, сегодня выделим немного времени для себя — выпьем чаю, "
        "почитаем книгу и перенесём часть учёбы на ближайшие дни?"
    )

    with st.form("today_rest_choice_form"):
        rest_choice = st.radio(
            "Как поступим сегодня?",
            ["Да, хочу немного отдохнуть", "Нет, сегодня занимаюсь по плану"],
            horizontal=True
        )
        submitted_rest_choice = st.form_submit_button(
            "Подтвердить выбор", use_container_width=True
        )

    if submitted_rest_choice:
        st.session_state["rest_mode_today"] = (
            rest_choice == "Да, хочу немного отдохнуть"
        )
        if st.session_state["rest_mode_today"]:
            st.success(
                "Отдых сегодня выбран. Следующим шагом подключим перенос "
                "учебных задач на ближайшие дни с проверкой дедлайнов."
            )
        else:
            st.info("Оставляем сегодняшний учебный план без изменений.")



# ==================================================
# 9. НАВИГАЦИЯ
# ==================================================

st.sidebar.title("Навигация")

page = st.sidebar.radio(
    "Раздел:",
    [
        "Главная",
        "Мои задачи",
        "Моё расписание",
        "Умный план",
        "Аналитика"
    ]
)


# ==================================================
# 10. ДИАГНОСТИКА БАЗЫ ДАННЫХ
# ==================================================

with st.sidebar.expander("Диагностика базы данных"):
    st.write("Путь к базе данных:")
    st.code(str(DB_PATH))
    st.write("Файл существует:", DB_PATH.exists())

    if DB_PATH.exists():
        st.write("Размер файла:", f"{DB_PATH.stat().st_size} байт")

    st.write("Количество задач:", len(tasks))
    st.write("Количество занятий (ручное):", len(schedule))
    st.write("Количество импортированных занятий:", len(get_imported_schedule()))
    st.write("Занятий во внутреннем расписании КБХА:", len(get_campus_weekly_schedule()))


# ==================================================
# 11. ГЛАВНАЯ
# ==================================================

if page == "Главная":
    with st.container(key="home_page"):
        st.markdown(
            """
            <div class="home-hero">
                <div class="home-hero-kicker">YOUR STUDY SPACE</div>
                <div class="home-hero-title">Твой учебный штаб</div>
                <p class="home-hero-copy">Всё под контролем: задачи, расписание и твой баланс нагрузки.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

        total = len(tasks)
        completed = (
            int((tasks["status"] == "Выполнена").sum())
            if total else 0
        )
        active = total - completed

        col1, col2, col3 = st.columns(3)
        col1.metric("Всего задач", total, help="Все задачи, сохранённые в StudentFlow")
        col2.metric("Выполнено", completed, help="Задачи со статусом «Выполнена»")
        col3.metric("В работе", active, help="Задачи, которые ещё предстоит выполнить")

        st.divider()
        render_text_assistant()
        st.divider()
        render_daily_checkin()
        st.divider()

        if tasks.empty:
            st.info("Пока задач нет. Добавь первую задачу — и здесь появится твой прогресс!")
        else:
            st.subheader("Твои задачи")
            st.markdown('<div class="home-section-note">Краткий список текущих учебных дел</div>', unsafe_allow_html=True)
            st.dataframe(
                tasks[
                    ["name", "subject", "deadline", "hours", "priority", "status"]
                ].rename(columns={
                    "name": "Задача",
                    "subject": "Предмет",
                    "deadline": "Дедлайн",
                    "hours": "Часы",
                    "priority": "Приоритет",
                    "status": "Статус"
                }),
                use_container_width=True,
                hide_index=True
            )

        st.subheader("Ближайшее расписание")
        st.markdown('<div class="home-section-note">Следующие занятия из сохранённого расписания</div>', unsafe_allow_html=True)
        imported_home = get_imported_schedule()
        if not imported_home.empty:
            upcoming = imported_home[
                imported_home["lesson_date"].astype(str) >= date.today().isoformat()
            ].copy().sort_values(["lesson_date", "start_time"]).head(8)
            if not upcoming.empty:
                upcoming["Дата"] = pd.to_datetime(upcoming["lesson_date"]).dt.strftime("%d.%m.%Y")
                st.dataframe(
                    upcoming[["Дата", "start_time", "end_time", "subject", "auditorium"]].rename(columns={
                        "start_time": "Начало", "end_time": "Окончание",
                        "subject": "Предмет", "auditorium": "Аудитория"
                    }), use_container_width=True, hide_index=True
                )
            else:
                st.info("Ближайших занятий пока нет.")
        elif not schedule.empty:
            next_lessons = schedule.copy()
            next_lessons["День"] = next_lessons["weekday"].map(lambda number: WEEKDAYS[number])
            st.dataframe(
                next_lessons[["День", "start_time", "end_time", "subject", "room"]].rename(columns={
                    "start_time": "Начало", "end_time": "Окончание",
                    "subject": "Предмет", "room": "Аудитория"
                }), use_container_width=True, hide_index=True
            )
        else:
            st.info("Расписание пока не заполнено. Импортируй файл в разделе «Моё расписание».")


# ==================================================
# 12. МОИ ЗАДАЧИ
# ==================================================

elif page == "Мои задачи":
    st.markdown('<div class="sf-page-heading"><span class="sf-sticker">✦</span><h1>Мои учебные задачи</h1></div>', unsafe_allow_html=True)
    st.caption("Прогноз времени — демонстрационная ML-модель, обученная на синтетических данных; он не является подтверждённой оценкой реальной точности.")
    st.subheader("Добавить новую задачу")

    with st.form("add_task_form", clear_on_submit=True):
        name = st.text_input("Название задачи")
        subject = st.text_input("Предмет")
        deadline = st.date_input("Дедлайн")
        hours = st.number_input(
            "Необходимое время (часы)",
            min_value=0.5,
            max_value=100.0,
            value=2.0,
            step=0.5
        )
        priority = st.selectbox(
            "Приоритет",
            ["Низкий", "Средний", "Высокий"]
        )
        submitted = st.form_submit_button("Добавить задачу")

    if submitted:
        if not name.strip():
            st.warning("Введите название задачи.")
        else:
            try:
                task_id = add_task(
                    name.strip(),
                    subject.strip(),
                    deadline.isoformat(),
                    hours,
                    priority
                )
                st.success(f"Задача №{task_id} сохранена в SQLite!")
                st.session_state["last_added_task_id"] = int(task_id)
                st.rerun()
            except Exception as error:
                st.error("Ошибка при сохранении задачи.")
                st.exception(error)

    tasks = get_tasks()
    st.divider()
    st.subheader("Список задач")

    if tasks.empty:
        st.info("Список задач пока пуст.")
    else:
        forecasts = get_task_forecasts()
        display_source = tasks.merge(
            forecasts,
            left_on="id",
            right_on="task_id",
            how="left"
        )
        display_tasks = display_source[
            ["id", "name", "subject", "deadline", "hours", "predicted_hours",
             "actual_hours", "priority", "status"]
        ].rename(columns={
            "id": "ID",
            "name": "Задача",
            "subject": "Предмет",
            "deadline": "Дедлайн",
            "hours": "Твоя оценка, ч",
            "predicted_hours": "Прогноз ML, ч",
            "actual_hours": "Фактически, ч",
            "priority": "Приоритет",
            "status": "Статус"
        })

        st.dataframe(
            display_tasks,
            use_container_width=True,
            hide_index=True
        )

        st.divider()
        st.subheader("Управление задачами")

        task_options = {
            f"№{row['id']} — {row['name']}": row["id"]
            for _, row in tasks.iterrows()
        }

        task_labels = list(task_options.keys())
        last_added_id = st.session_state.get("last_added_task_id")
        default_task_index = (
            list(task_options.values()).index(last_added_id)
            if last_added_id in task_options.values() else 0
        )
        selected_label = st.selectbox(
            "Выбери задачу",
            task_labels,
            index=default_task_index
        )
        selected_id = task_options[selected_label]
        selected_task = tasks[tasks["id"] == selected_id].iloc[0]

        selected_forecast = get_task_forecast(selected_id)

        if selected_forecast and selected_task["status"] != "Выполнена":
            st.markdown("**Проверка срока выполнения**")
            capacity_check = assess_task_capacity(selected_id)
            if capacity_check["status"] == "no_schedule":
                st.info(
                    "Чтобы оценить свободное время, сначала импортируй актуальное "
                    "расписание в разделе «Моё расписание»."
                )
            elif capacity_check["status"] == "error":
                st.warning(capacity_check["message"])
            else:
                predicted = capacity_check["predicted_hours"]
                available = capacity_check["available_hours"]
                remaining = capacity_check["remaining_hours"]
                st.write(
                    f"Прогноз выполнения: **{predicted:.1f} ч** · "
                    f"В расписании можно выделить до дедлайна: **{available:.1f} ч**."
                )
                if remaining > 0.05:
                    st.warning(
                        f"Риск не успеть: не хватает примерно **{remaining:.1f} ч**. "
                        "Рекомендация: начни раньше или пересмотри нагрузку по другим задачам."
                    )
                else:
                    st.success(
                        "По текущему расписанию времени должно хватить. "
                        "Лучше распределить работу на несколько подходов."
                    )
                st.caption(
                    "Расчёт учитывает импортированные пары, дорогу, сборы, отдых, "
                    "дневные лимиты, свободные дни, запас до дедлайна и другие активные задачи. "
                    "Это оценка по текущим настройкам планировщика."
                )

        with st.form("update_task_form"):
            new_status = st.selectbox(
                "Статус задачи",
                ["Не выполнена", "Выполнена"],
                index=(
                    1 if selected_task["status"] == "Выполнена" else 0
                )
            )
            actual_hours_input = None
            if selected_forecast:
                st.caption(
                    f"Прогноз ML: {selected_forecast['predicted_hours']:.1f} ч. "
                    "Если отмечаешь задачу выполненной, укажи фактически затраченное время."
                )
                default_actual = selected_forecast.get("actual_hours")
                if default_actual is None:
                    default_actual = 0.0
                actual_hours_input = st.number_input(
                    "Фактическое время выполнения (часы)",
                    min_value=0.0,
                    max_value=500.0,
                    value=float(default_actual),
                    step=0.5,
                    help="Введи реальное время, которое потратил(а) на задачу. Не копируй сюда прогноз ML."
                )
            update_button = st.form_submit_button("Сохранить статус")

        if update_button:
            try:
                if new_status == "Выполнена" and selected_forecast:
                    if actual_hours_input is None or float(actual_hours_input) <= 0:
                        raise ValueError(
                            "Укажи фактически затраченное время больше нуля. "
                            "Прогноз ML не считается фактическим результатом."
                        )
                    save_actual_task_hours(selected_id, actual_hours_input)
                update_task_status(selected_id, new_status)
                st.success("Статус обновлён!")
                st.rerun()
            except Exception as error:
                st.error("Не удалось обновить статус.")
                st.exception(error)

        if st.button("Удалить выбранную задачу", type="secondary"):
            try:
                delete_task(selected_id)
                st.success("Задача удалена.")
                st.rerun()
            except Exception as error:
                st.error("Не удалось удалить задачу.")
                st.exception(error)


# ==================================================
# 13. ИМПОРТ РАСПИСАНИЯ ИЗ EXCEL
# ==================================================
# ==================================================

if page == "Моё расписание":
    st.divider()
    st.subheader("Импорт расписания группы")
    st.write(
        "Загрузи Excel-файл с расписанием. StudentFlow распознает занятия, "
        "подгруппы и недели семестра, а затем сохранит занятия с конкретными датами."
    )

    uploaded_file = st.file_uploader(
        "Выбери Excel-файл расписания",
        type=["xlsx"]
    )

    col1, col2 = st.columns(2)
    with col1:
        subgroup = st.selectbox(
            "Твоя подгруппа",
            options=[1, 2],
            format_func=lambda value: f"{value}-я подгруппа"
        )
    with col2:
        semester_start = st.date_input(
            "Понедельник первой недели семестра",
            value=date.today() - pd.Timedelta(days=date.today().weekday())
        )

    st.caption(
        "Важно: укажи именно дату понедельника первой учебной недели. "
        "Парсер разворачивает расписание на 17 недель."
    )
    current_week_one = get_week_one_parity()
    week_one_label = st.selectbox(
        "Первая неделя семестра — это",
        ["Числитель", "Знаменатель"],
        index=0 if current_week_one == "odd" else 1,
        key="week_one_parity_choice"
    )
    if st.button("Сохранить тип первой недели"):
        save_week_one_parity("odd" if week_one_label == "Числитель" else "even")
        st.success("Соответствие числителя и знаменателя сохранено.")
        st.rerun()

    # Внутреннее повторяющееся расписание КБХА — независимо от Excel.
    st.divider()
    st.markdown(
        '<div class="sf-page-heading"><span class="sf-sticker">✦</span>'
        '<h2>Внутреннее расписание КБХА</h2></div>',
        unsafe_allow_html=True
    )
    st.caption(
        "Добавляй пары КБХА отдельно для числителя и знаменателя. "
        "Они сохраняются в базе и автоматически учитываются в общем расписании."
    )

    with st.form("add_kbha_lesson_form", clear_on_submit=True):
        kbha_col1, kbha_col2 = st.columns(2)
        with kbha_col1:
            kbha_parity_label = st.selectbox(
                "Неделя", ["Числитель", "Знаменатель", "Каждую неделю"],
                key="kbha_parity_input"
            )
            kbha_weekday = st.selectbox(
                "День недели", options=list(range(7)),
                format_func=lambda value: WEEKDAYS[value], key="kbha_weekday_input"
            )
            kbha_subject = st.text_input("Название предмета", key="kbha_subject_input")
            kbha_kind = st.text_input("Тип занятия (лекция, практика и т. п.)", key="kbha_kind_input")
        with kbha_col2:
            kbha_start = st.time_input("Начало", value=time(9, 0), key="kbha_start_input")
            kbha_end = st.time_input("Окончание", value=time(10, 30), key="kbha_end_input")
            kbha_teachers = st.text_input("Преподаватель", key="kbha_teacher_input")
            kbha_auditorium = st.text_input("Аудитория", key="kbha_room_input")
        kbha_submitted = st.form_submit_button("Добавить пару КБХА", type="primary")

    if kbha_submitted:
        parity_value = {
            "Числитель": "odd", "Знаменатель": "even", "Каждую неделю": "all"
        }[kbha_parity_label]
        try:
            add_campus_lesson(
                parity_value, kbha_weekday, kbha_start, kbha_end,
                kbha_subject, kbha_kind, kbha_teachers, kbha_auditorium
            )
            st.success("Пара КБХА добавлена и сохранена.")
            st.rerun()
        except Exception as error:
            st.error(str(error))

    kbha_schedule = get_campus_weekly_schedule()
    st.subheader("Сохранённые пары КБХА")
    if kbha_schedule.empty:
        st.info("Внутреннее расписание КБХА пока пустое. Добавь первую пару выше.")
    else:
        kbha_display = kbha_schedule.copy()
        kbha_display["weekday"] = kbha_display["weekday"].map(
            lambda value: WEEKDAYS[int(value)]
        )
        kbha_display["parity"] = kbha_display["parity"].map({
            "odd": "Числитель", "even": "Знаменатель", "all": "Каждую неделю"
        }).fillna(kbha_display["parity"])
        kbha_display = kbha_display.rename(columns={
            "weekday": "День", "parity": "Неделя", "start_time": "Начало",
            "end_time": "Окончание", "subject": "Предмет", "kind": "Тип занятия",
            "teachers": "Преподаватель", "auditorium": "Аудитория"
        })
        st.dataframe(
            kbha_display[["День", "Неделя", "Начало", "Окончание", "Предмет",
                          "Тип занятия", "Преподаватель", "Аудитория"]],
            use_container_width=True, hide_index=True
        )
        kbha_options = kbha_schedule.to_dict("records")
        selected_kbha_id = st.selectbox(
            "Выбери пару для удаления",
            options=[int(row["id"]) for row in kbha_options],
            format_func=lambda lesson_id: next(
                f"{WEEKDAYS[int(row['weekday'])]} · {row['start_time']}–{row['end_time']} · "
                f"{row['subject']} ({ {'odd': 'числитель', 'even': 'знаменатель', 'all': 'каждую неделю'}.get(row['parity'], row['parity']) })"
                for row in kbha_options if int(row["id"]) == lesson_id
            ),
            key="delete_kbha_lesson_choice"
        )
        if st.button("Удалить выбранную пару КБХА", key="delete_kbha_lesson_button"):
            try:
                delete_campus_lesson(selected_kbha_id)
                st.success("Пара удалена из внутреннего расписания КБХА.")
                st.rerun()
            except Exception as error:
                st.error(str(error))

    if st.button("Прочитать и импортировать расписание", type="primary"):
        if uploaded_file is None:
            st.warning("Сначала выбери Excel-файл.")
        elif semester_start.weekday() != 0:
            st.error("Дата начала семестра должна быть понедельником.")
        else:
            try:
                with st.spinner("Читаю Excel и формирую расписание..."):
                    weekly = parse_schedule(uploaded_file)
                    if weekly.empty:
                        st.error("В файле не удалось найти занятия. Проверь структуру Excel.")
                    else:
                        dated = expand_to_dates(
                            weekly,
                            semester_start,
                            subgroup=subgroup,
                            n_weeks=N_WEEKS
                        )
                        save_imported_schedule(dated, subgroup)
                        st.success(
                            f"Импортировано занятий: {len(dated)}. "
                            f"Группа: {weekly['group'].iloc[0] or 'не определена'}, "
                            f"подгруппа: {subgroup}."
                        )
                        st.rerun()
            except Exception as error:
                st.error("Не удалось обработать файл расписания.")
                st.exception(error)



    st.divider()
    st.markdown('<div class="sf-page-heading"><span class="sf-sticker">✦</span><h2>Корпуса и время дороги</h2></div>', unsafe_allow_html=True)
    st.caption(
        "Укажи время от дома до каждого корпуса и обратно. При импорте КБХА "
        "распознаётся автоматически; для остальных занятий корпус можно выбрать вручную."
    )
    campus_df = get_campuses()
    if not campus_df.empty:
        campus_display = campus_df.rename(columns={
            "name": "Корпус",
            "home_to_minutes": "Дом → корпус, мин",
            "home_from_minutes": "Корпус → дом, мин"
        })
        st.dataframe(campus_display, use_container_width=True, hide_index=True)

    with st.expander("Добавить корпус или изменить время дороги"):
        campus_names = get_campuses()["name"].tolist()
        selected_existing = st.selectbox(
            "Выбери существующий корпус для изменения или добавь новый",
            ["＋ Добавить новый"] + campus_names,
            key="campus_edit_choice"
        )
        if selected_existing == "＋ Добавить новый":
            campus_name = st.text_input("Название нового корпуса", key="new_campus_name")
            default_to, default_from = 45, 45
        else:
            campus_name = selected_existing
            existing_row = get_campuses().set_index("name").loc[selected_existing]
            default_to = int(existing_row["home_to_minutes"])
            default_from = int(existing_row["home_from_minutes"])
        with st.form("campus_travel_form"):
            travel_col1, travel_col2 = st.columns(2)
            with travel_col1:
                home_to_minutes = st.number_input(
                    "Дорога от дома до корпуса (мин)", 0, 240, default_to, 5,
                    key=f"home_to_{selected_existing}"
                )
            with travel_col2:
                home_from_minutes = st.number_input(
                    "Дорога от корпуса домой (мин)", 0, 240, default_from, 5,
                    key=f"home_from_{selected_existing}"
                )
            save_campus_button = st.form_submit_button("Сохранить корпус")
        if save_campus_button:
            try:
                save_campus(campus_name, home_to_minutes, home_from_minutes)
                st.success("Корпус и время дороги сохранены.")
                st.rerun()
            except Exception as error:
                st.error(str(error))

    st.caption(
        "Время перехода между любыми двумя разными корпусами пока задаётся одним общим "
        "значением в разделе «Умный план». При необходимости позже добавим отдельные "
        "маршруты для каждой пары корпусов."
    )

    st.divider()
    st.subheader("Сохранённое расписание группы")
    imported = get_imported_schedule()

    if imported.empty:
        st.info("Расписание группы ещё не импортировано.")
    else:
        st.write(
            f"Сохранено занятий: **{len(imported)}**. "
            f"Группа: **{imported['group_name'].iloc[0] or 'не определена'}**. "
            f"Подгруппа: **{imported['subgroup'].iloc[0]}**."
        )
        display_imported = imported[
            ["lesson_date", "day_name", "start_time", "end_time",
             "kind", "subject", "campus", "auditorium", "teachers", "week", "is_attending", "source"]
        ].copy()
        display_imported["is_attending"] = display_imported["is_attending"].map(
            {1: "Посещаю", 0: "Не посещаю"}
        )
        display_imported = display_imported.rename(columns={
            "lesson_date": "Дата",
            "day_name": "День",
            "start_time": "Начало",
            "end_time": "Окончание",
            "kind": "Тип занятия",
            "subject": "Предмет",
            "auditorium": "Аудитория",
            "teachers": "Преподаватель",
            "week": "Неделя",
            "is_attending": "Посещение",
            "campus": "Корпус",
            "source": "Источник"
        })
        st.dataframe(
            display_imported,
            use_container_width=True,
            hide_index=True,
            height=460
        )

        with st.expander("Изменить фактическое расписание"): 
            st.write(
                "Можно отметить, что ты не идёшь на конкретную пару, "
                "или изменить её фактическое время. Исходное расписание Excel "
                "остаётся в базе отдельно от этих правок."
            )
            editable_imported = imported[imported["source"] == "ВГТУ / Excel"].copy()
            if editable_imported.empty:
                st.info("В исходном расписании ВГТУ нет занятий для индивидуальной правки. Для разовых изменений выбери нужную дату ниже.")
                lesson_dates = []
            else:
                lesson_dates = sorted(pd.to_datetime(editable_imported["lesson_date"]).dt.date.unique())
            if lesson_dates:
                default_date = next((d for d in lesson_dates if d >= date.today()), lesson_dates[0])
                selected_date = st.selectbox(
                    "Дата занятия", lesson_dates,
                    index=lesson_dates.index(default_date),
                    format_func=lambda d: d.strftime("%d.%m.%Y")
                )
                lessons_on_date = editable_imported[
                    pd.to_datetime(editable_imported["lesson_date"]).dt.date == selected_date
                ].copy()
                lesson_options = {
                    f"{row['start_time']}–{row['end_time']} | {row['subject']} | {row['kind']} | ID {row['id']}": int(row["id"])
                    for _, row in lessons_on_date.iterrows()
                }
                selected_lesson_label = st.selectbox(
                    "Занятие для изменения", list(lesson_options.keys()),
                    key="edit_imported_lesson_choice"
                )
                selected_lesson = imported[
                    imported["id"] == lesson_options[selected_lesson_label]
                ].iloc[0]
                current_start = datetime.strptime(selected_lesson["start_time"], "%H:%M").time()
                current_end = datetime.strptime(selected_lesson["end_time"], "%H:%M").time()
                known_campuses = get_campuses()["name"].tolist()
                current_campus = str(selected_lesson.get("campus", "Основной корпус") or "Основной корпус")
                if current_campus not in known_campuses:
                    known_campuses.append(current_campus)
                with st.form("edit_imported_lesson_form"):
                    is_attending = st.checkbox(
                        "Учитывать пару при планировании (я планирую её посещать)",
                        value=bool(selected_lesson.get("is_attending", 1))
                    )
                    edit_col1, edit_col2 = st.columns(2)
                    with edit_col1:
                        actual_start = st.time_input("Фактическое начало", value=current_start)
                    with edit_col2:
                        actual_end = st.time_input("Фактическое окончание", value=current_end)
                    actual_campus = st.selectbox(
                        "Корпус, где проходит занятие",
                        known_campuses,
                        index=known_campuses.index(current_campus)
                    )
                    save_lesson_changes = st.form_submit_button("Сохранить изменения")

                if save_lesson_changes:
                    try:
                        update_imported_lesson(
                            int(selected_lesson["id"]), is_attending, actual_start, actual_end,
                            actual_campus
                        )
                        st.success("Фактическое расписание обновлено.")
                        st.rerun()
                    except Exception as error:
                        st.error(str(error))

                st.caption(
                    "При повторном импорте Excel расписание загружается заново, "
                    "и ручные изменения посещения/времени для прежних записей сбрасываются."
                )

        st.divider()
        st.subheader("Разовые изменения на конкретную дату")
        st.caption(
            "Здесь можно отменить пару, перенести или изменить её, а также добавить дополнительное занятие. "
            "Изменения хранятся отдельно от Excel и внутреннего расписания КБХА."
        )

        exception_date = st.date_input(
            "Дата, на которую нужно внести изменение",
            value=max(date.today(), date.fromisoformat(str(imported["lesson_date"].min()))),
            key="exception_date"
        )
        date_lessons = imported[imported["lesson_date"].astype(str) == exception_date.isoformat()].copy()
        action_label = st.radio(
            "Что нужно сделать?",
            ["Отменить существующую пару", "Изменить существующую пару", "Добавить новую пару"],
            horizontal=True, key="exception_action"
        )
        action_code = {
            "Отменить существующую пару": "cancel",
            "Изменить существующую пару": "modify",
            "Добавить новую пару": "add"
        }[action_label]

        selected_exception_lesson = None
        if action_code in ("cancel", "modify"):
            if date_lessons.empty:
                st.info("На выбранную дату нет занятий. Выбери другую дату или добавь новую пару.")
            else:
                lesson_options = {
                    f"{row['start_time']}–{row['end_time']} | {row['subject']} | {row['campus']} | {row['source']}": idx
                    for idx, row in date_lessons.iterrows()
                }
                chosen_label = st.selectbox("Выбери пару", list(lesson_options.keys()), key="exception_lesson")
                selected_exception_lesson = date_lessons.loc[lesson_options[chosen_label]].to_dict()

        if action_code == "cancel":
            st.warning("После сохранения выбранная пара исчезнет из расписания на эту дату и не будет блокировать время в планировщике.")
            if selected_exception_lesson is not None:
                with st.form("save_schedule_cancellation_form"):
                    save_cancellation_button = st.form_submit_button(
                        "Сохранить отмену пары", type="primary", use_container_width=True
                    )
                if save_cancellation_button:
                    try:
                        save_schedule_exception(
                            exception_date, "cancel", selected_exception_lesson
                        )
                        st.success("Отмена пары сохранена и учтена в расписании.")
                        st.rerun()
                    except Exception as error:
                        st.error(f"Не удалось сохранить отмену: {error}")
        elif action_code == "modify" or action_code == "add":
            default_start = "09:00" if selected_exception_lesson is None else str(selected_exception_lesson["start_time"])
            default_end = "10:30" if selected_exception_lesson is None else str(selected_exception_lesson["end_time"])
            default_subject = "" if selected_exception_lesson is None else str(selected_exception_lesson["subject"])
            default_kind = "" if selected_exception_lesson is None else str(selected_exception_lesson["kind"])
            campus_names = get_campuses()["name"].tolist()
            default_campus = "Основной корпус" if selected_exception_lesson is None else str(selected_exception_lesson["campus"])
            if default_campus not in campus_names:
                campus_names.append(default_campus)
            with st.form("save_schedule_exception_form"):
                ex_col1, ex_col2 = st.columns(2)
                with ex_col1:
                    ex_subject = st.text_input("Название занятия", value=default_subject)
                    ex_kind = st.text_input("Тип занятия", value=default_kind, placeholder="Лекция, практика, лабораторная...")
                    ex_start = st.text_input("Начало (ЧЧ:ММ)", value=default_start)
                with ex_col2:
                    ex_campus = st.selectbox("Корпус", campus_names, index=campus_names.index(default_campus))
                    ex_end = st.text_input("Окончание (ЧЧ:ММ)", value=default_end)
                    ex_teachers = st.text_input("Преподаватель", value="" if selected_exception_lesson is None else str(selected_exception_lesson.get("teachers", "")))
                ex_auditorium = st.text_input("Аудитория", value="" if selected_exception_lesson is None else str(selected_exception_lesson.get("auditorium", "")))
                save_exception_button = st.form_submit_button("Сохранить разовое изменение")
            if save_exception_button:
                try:
                    # Проверяем формат времени до записи в базу.
                    datetime.strptime(ex_start.strip(), "%H:%M")
                    datetime.strptime(ex_end.strip(), "%H:%M")
                    save_schedule_exception(
                        exception_date, action_code, selected_exception_lesson,
                        ex_subject, ex_kind, ex_start, ex_end, ex_campus, ex_teachers, ex_auditorium
                    )
                    st.success("Разовое изменение сохранено и учтено в расписании.")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error) if "time data" not in str(error) else "Введи время в формате ЧЧ:ММ, например 09:00.")
                except Exception as error:
                    st.error(f"Не удалось сохранить изменение: {error}")

        exceptions_df = get_schedule_exceptions()
        if not exceptions_df.empty:
            st.markdown("**Сохранённые разовые изменения**")
            exception_view = exceptions_df.rename(columns={
                "lesson_date": "Дата", "action": "Действие", "original_subject": "Исходная пара",
                "original_start_time": "Исходное начало", "original_end_time": "Исходное окончание",
                "subject": "Новое название", "start_time": "Новое начало",
                "end_time": "Новое окончание", "campus": "Корпус", "source": "Источник", "id": "ID"
            })
            st.dataframe(exception_view[["Дата", "Действие", "Исходная пара", "Исходное начало", "Исходное окончание", "Новое название", "Новое начало", "Новое окончание", "Корпус", "ID"]], use_container_width=True, hide_index=True)
            exception_ids = exceptions_df["id"].astype(int).tolist()
            exception_labels = {
                int(row["id"]): f"{row['lesson_date']} | {row['action']} | {row['original_subject'] or row['subject']}"
                for _, row in exceptions_df.iterrows()
            }
            undo_exception_id = st.selectbox(
                "Выбери изменение, которое нужно отменить", exception_ids,
                format_func=lambda value: exception_labels.get(int(value), str(value)),
                key="undo_exception_id"
            )
            if st.button("↩️ Отменить выбранное изменение", key="undo_exception_button"):
                try:
                    delete_schedule_exception(undo_exception_id)
                    st.success("Изменение отменено. Исходное расписание восстановлено.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Не удалось отменить изменение: {error}")

        history_df = get_schedule_exception_history()
        if not history_df.empty:
            st.divider()
            st.markdown("**История изменений**")
            history_view = history_df.copy()
            history_view["operation"] = history_view["operation"].map({
                "created": "Изменение сохранено", "undone": "Изменение отменено",
                "replaced": "Изменение заменено новой правкой"
            }).fillna(history_view["operation"])
            history_view["action"] = history_view["action"].map({
                "cancel": "Отмена пары", "modify": "Изменение пары", "add": "Добавление пары"
            }).fillna(history_view["action"])
            history_view = history_view.rename(columns={
                "happened_at": "Когда", "lesson_date": "Дата занятия",
                "operation": "Событие", "action": "Тип правки",
                "original_subject": "Исходная пара", "original_start_time": "Исходное начало",
                "original_end_time": "Исходное окончание", "subject": "Новое название",
                "start_time": "Новое начало", "end_time": "Новое окончание", "campus": "Корпус",
                "exception_id": "ID изменения"
            })
            st.dataframe(history_view[["Когда", "Дата занятия", "Событие", "Тип правки",
                                       "Исходная пара", "Исходное начало", "Исходное окончание",
                                       "Новое название", "Новое начало", "Новое окончание",
                                       "Корпус", "ID изменения"]], use_container_width=True, hide_index=True)

        if st.button("Удалить импортированное расписание", type="secondary"):
            with get_connection() as conn:
                conn.execute("DELETE FROM group_schedule")
            st.success("Импортированное расписание удалено.")
            st.rerun()


# ==================================================
# 14. ТЕКСТОВЫЙ ПОМОЩНИК РАСПИСАНИЯ
# ==================================================



# ==================================================
# 15. УМНЫЙ ПЛАН
# ==================================================

elif page == "Умный план":
    st.markdown('<div class="sf-page-heading"><span class="sf-sticker">✦</span><h1>Умный план учебных задач</h1></div>', unsafe_allow_html=True)
    st.write(
        "Планировщик размещает задачи в свободных окнах, учитывает сборы, дорогу до корпуса, "
        "переезды между корпусами, возвращение домой, отдых, дедлайны и дневные лимиты."
    )
    st.info(
        "Это первая версия алгоритма на правилах, а не ML-модель. "
        "Она не ставит блоки в расписание автоматически навсегда — "
        "сначала формирует предложение, которое можно проверить."
    )

    settings = get_planner_settings()
    st.subheader("Настройки нагрузки")
    with st.form("planner_settings_form"):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Будни**")
            weekday_min = st.number_input(
                "Минимум часов самостоятельной работы", 0.0, 12.0,
                float(settings["weekday_min_hours"]), 0.5, key="weekday_min"
            )
            weekday_max = st.number_input(
                "Максимум часов в день", 0.5, 12.0,
                float(settings["weekday_max_hours"]), 0.5, key="weekday_max"
            )
        with c2:
            st.markdown("**Выходные**")
            weekend_min = st.number_input(
                "Минимум часов самостоятельной работы", 0.0, 12.0,
                float(settings["weekend_min_hours"]), 0.5, key="weekend_min"
            )
            weekend_max = st.number_input(
                "Максимум часов в день", 0.5, 12.0,
                float(settings["weekend_max_hours"]), 0.5, key="weekend_max"
            )

        c3, c4, c5 = st.columns(3)
        with c3:
            block_minutes = st.selectbox(
                "Длительность блока (мин)", [45, 60, 75, 90],
                index=[45, 60, 75, 90].index(int(settings["block_minutes"])),
                key="block_minutes"
            )
        with c4:
            break_minutes = st.number_input(
                "Перерыв между блоками (мин)", 0, 60,
                int(settings["break_minutes"]), 5, key="break_minutes"
            )
        with c5:
            reserve_days = st.number_input(
                "Запас до дедлайна (дней)", 0, 7,
                int(settings["reserve_days"]), 1, key="reserve_days"
            )

        c6, c7 = st.columns(2)
        with c6:
            day_start_value = st.time_input(
                "Начало доступного времени",
                value=datetime.strptime(settings["day_start"], "%H:%M").time(),
                key="day_start"
            )
        with c7:
            day_end_value = st.time_input(
                "Конец доступного времени",
                value=datetime.strptime(settings["day_end"], "%H:%M").time(),
                key="day_end"
            )

        st.markdown("**Дорога, сборы и отдых**")
        commute_col1, commute_col2, commute_col3 = st.columns(3)
        with commute_col1:
            morning_prep_minutes = st.number_input(
                "Сборы перед выходом (мин)", 0, 180,
                int(settings.get("morning_prep_minutes", 30)), 5,
                key="morning_prep_minutes"
            )
        with commute_col2:
            arrival_buffer_minutes = st.number_input(
                "Запас перед каждой парой (мин)", 0, 90,
                int(settings.get("arrival_buffer_minutes", 15)), 5,
                key="arrival_buffer_minutes"
            )
        with commute_col3:
            between_campuses_minutes = st.number_input(
                "Переход между корпусами (мин)", 0, 180,
                int(settings.get("between_campuses_minutes", 45)), 5,
                key="between_campuses_minutes"
            )
        after_class_rest_minutes = st.number_input(
            "Отдых после возвращения домой (мин)", 0, 240,
            int(settings.get("after_class_rest_minutes", 60)), 5,
            key="after_class_rest_minutes"
        )

        free_days = st.multiselect(
            "Дни без самостоятельных задач",
            options=list(range(7)),
            default=settings["free_days"],
            format_func=lambda value: WEEKDAYS[value],
            key="free_days"
        )
        save_settings = st.form_submit_button("Сохранить настройки")

    if save_settings:
        if weekday_min > weekday_max or weekend_min > weekend_max:
            st.error("Минимум часов не может быть больше максимума.")
        elif day_start_value >= day_end_value:
            st.error("Конец доступного времени должен быть позже начала.")
        else:
            new_settings = {
                "weekday_min_hours": weekday_min,
                "weekday_max_hours": weekday_max,
                "weekend_min_hours": weekend_min,
                "weekend_max_hours": weekend_max,
                "block_minutes": block_minutes,
                "break_minutes": break_minutes,
                "day_start": day_start_value.strftime("%H:%M"),
                "day_end": day_end_value.strftime("%H:%M"),
                "reserve_days": reserve_days,
                "travel_buffer": settings.get("travel_buffer", 30),
                "after_class_buffer": settings.get("after_class_buffer", 60),
                "morning_prep_minutes": morning_prep_minutes,
                "arrival_buffer_minutes": arrival_buffer_minutes,
                "between_campuses_minutes": between_campuses_minutes,
                "after_class_rest_minutes": after_class_rest_minutes,
                "free_days": free_days
            }
            save_planner_settings(new_settings)
            st.success("Настройки сохранены.")
            st.rerun()

    st.caption(
        "Минимум часов — ориентир желаемой нагрузки. Максимум — жёсткое ограничение. "
        "Дни без задач полностью исключаются из автоматического планирования. "
        "Перед первой парой учитываются сборы и дорога из дома, перед каждой парой — запас на вход в корпус. "
        "Между разными корпусами учитывается переезд, после последней пары — дорога домой и отдых. "
        "Время дороги от дома до каждого корпуса задаётся в разделе «Моё расписание». "
        "Сейчас для переезда между любыми разными корпусами используется одно общее значение."
    )
    st.divider()
    st.subheader("Сформировать план")
    plan_start = st.date_input("Начать планирование с", value=date.today(), key="plan_start")
    horizon_days = st.selectbox("Горизонт планирования", [7, 14, 21, 30], index=1)

    imported_for_plan = get_imported_schedule()
    tasks_for_plan = get_tasks()
    st.write(f"Активных задач: **{int((tasks_for_plan['status'] != 'Выполнена').sum()) if not tasks_for_plan.empty else 0}**")
    st.write(f"Импортированных занятий: **{len(imported_for_plan)}**")

    if st.button("Сформировать умный план", type="primary"):
        current_settings = get_planner_settings()
        plan, plan_warnings, remaining = build_study_plan(
            tasks_for_plan, imported_for_plan, current_settings,
            plan_start, int(horizon_days), get_campuses()
        )
        save_last_study_plan(
            plan, plan_warnings, remaining, plan_start, int(horizon_days)
        )
        st.rerun()

    st.divider()
    st.subheader("Последняя сохранённая версия")
    saved_plan = get_last_study_plan()

    if saved_plan is None:
        st.info("Ты ещё не формировала умный план. Настрой параметры выше и нажми «Сформировать умный план».")
    else:
        generated_at = saved_plan.get("generated_at", "")
        st.caption(
            f"Сформирован: {generated_at} · Начало периода: "
            f"{saved_plan['plan_start']} · Горизонт: {saved_plan['horizon_days']} дн."
        )
        st.info(
            "План сохраняется в базе данных и останется здесь после закрытия и повторного запуска приложения. "
            "Если ты изменила задачи или расписание, сформируй план заново, чтобы учесть изменения."
        )

        saved_df = saved_plan["plan"]
        if saved_df.empty:
            st.warning("В сохранённой версии нет размещённых блоков.")
        else:
            total_planned = float(pd.to_numeric(saved_df["Часы"], errors="coerce").fillna(0).sum())
            st.success(
                f"Сохранено блоков: {len(saved_df)} · Запланировано: {total_planned:.1f} ч"
            )
            visible_columns = [
                column for column in
                ["Дата", "День", "Начало", "Окончание", "Задача", "Предмет", "Приоритет", "Часы"]
                if column in saved_df.columns
            ]
            st.markdown("**Ручная корректировка блоков**")
            st.caption(
                "Меняй дату, время начала и окончания прямо в таблице. "
                "Формат даты: ГГГГ-ММ-ДД, времени: ЧЧ:ММ. Изменения вступят в силу "
                "только после нажатия кнопки сохранения."
            )
            editable_columns = [c for c in ["Дата", "Начало", "Окончание", "Задача", "Предмет", "Приоритет", "Часы"] if c in saved_df.columns]
            editor_data = saved_df[editable_columns].copy()
            if "Дата" in editor_data.columns:
                # Убираем техническую временную часть ISO-строки и показываем только дату.
                editor_data["Дата"] = pd.to_datetime(editor_data["Дата"], errors="coerce").dt.date
            for time_column in ("Начало", "Окончание"):
                if time_column in editor_data.columns:
                    editor_data[time_column] = editor_data[time_column].apply(
                        lambda value: datetime.strptime(str(value), "%H:%M").time()
                    )
            edited_view = st.data_editor(
                editor_data,
                use_container_width=True,
                hide_index=True,
                disabled=[c for c in editable_columns if c not in {"Дата", "Начало", "Окончание"}],
                key="manual_study_plan_editor",
                column_config={
                    "Дата": st.column_config.DateColumn("Дата", format="DD.MM.YYYY"),
                    "Начало": st.column_config.TimeColumn("Начало", format="HH:mm"),
                    "Окончание": st.column_config.TimeColumn("Окончание", format="HH:mm")
                }
            )
            if st.button("Сохранить ручные изменения", key="save_manual_study_plan"):
                try:
                    revised = saved_df.copy()
                    parsed_rows = []
                    for row_index, row in edited_view.iterrows():
                        new_date = pd.to_datetime(row["Дата"]).date()
                        new_start = row["Начало"] if isinstance(row["Начало"], time) else datetime.strptime(str(row["Начало"]), "%H:%M").time()
                        new_end = row["Окончание"] if isinstance(row["Окончание"], time) else datetime.strptime(str(row["Окончание"]), "%H:%M").time()
                        start_dt = datetime.combine(new_date, new_start)
                        end_dt = datetime.combine(new_date, new_end)
                        if end_dt <= start_dt:
                            raise ValueError(f"В блоке №{row_index + 1} окончание должно быть позже начала.")
                        parsed_rows.append((row_index, new_date, start_dt, end_dt))

                    # Проверяем, что вручную перемещённые блоки не пересекаются между собой.
                    by_day = {}
                    for row_index, new_date, start_dt, end_dt in parsed_rows:
                        by_day.setdefault(new_date, []).append((start_dt, end_dt, row_index))
                    for day, intervals in by_day.items():
                        intervals.sort(key=lambda item: item[0])
                        for previous, current in zip(intervals, intervals[1:]):
                            if current[0] < previous[1]:
                                raise ValueError(
                                    f"Есть пересечение блоков {previous[2] + 1} и {current[2] + 1} "
                                    f"на {day:%d.%m.%Y}."
                                )

                    for row_index, new_date, start_dt, end_dt in parsed_rows:
                        revised.at[row_index, "Дата"] = new_date.isoformat()
                        revised.at[row_index, "День"] = WEEKDAYS[new_date.weekday()]
                        revised.at[row_index, "Начало"] = start_dt.strftime("%H:%M")
                        revised.at[row_index, "Окончание"] = end_dt.strftime("%H:%M")
                        revised.at[row_index, "Часы"] = round((end_dt - start_dt).total_seconds() / 3600, 2)
                        if "date" in revised.columns:
                            revised.at[row_index, "date"] = new_date.isoformat()
                        if "start_dt" in revised.columns:
                            revised.at[row_index, "start_dt"] = start_dt.isoformat()
                        if "end_dt" in revised.columns:
                            revised.at[row_index, "end_dt"] = end_dt.isoformat()
                        if "start" in revised.columns:
                            revised.at[row_index, "start"] = start_dt.strftime("%H:%M")
                        if "end" in revised.columns:
                            revised.at[row_index, "end"] = end_dt.strftime("%H:%M")
                        if "duration_minutes" in revised.columns:
                            revised.at[row_index, "duration_minutes"] = int((end_dt - start_dt).total_seconds() // 60)

                    save_last_study_plan(
                        revised, saved_plan["warnings"], saved_plan["remaining"],
                        date.fromisoformat(saved_plan["plan_start"]), int(saved_plan["horizon_days"])
                    )
                    st.success("Ручные изменения сохранены в последней версии умного плана.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Не удалось сохранить изменения: {error}")

            if "Дата" in saved_df.columns and "Часы" in saved_df.columns:
                daily = saved_df.groupby("Дата", as_index=False)["Часы"].sum()
                st.subheader("Нагрузка по дням")
                render_neon_bar_chart(daily["Дата"], daily["Часы"], color="#9856C7", name="Часы")

        if saved_plan["warnings"]:
            st.subheader("Что не удалось разместить")
            for warning in saved_plan["warnings"]:
                st.warning(warning)
        elif not saved_df.empty:
            st.success("Все задачи, попавшие в выбранный горизонт, удалось разместить с заданными ограничениями.")


# ==================================================
# 15. ЕЖЕДНЕВНАЯ САМООЦЕНКА СОСТОЯНИЯ
# ==================================================



# ==================================================
# 16. АНАЛИТИКА
# ==================================================

elif page == "Аналитика":
    st.markdown('<div class="sf-page-heading"><span class="sf-sticker">✦</span><h1>Аналитика</h1></div>', unsafe_allow_html=True)
    st.caption("Здесь собраны учебная нагрузка, фактическое время и ежедневная самооценка. Самооценка не является медицинской диагностикой.")

    all_tasks = get_tasks()
    forecasts_df = get_task_forecasts()
    checkins_df = get_recent_checkins(30)

    total_tasks = len(all_tasks)
    completed_tasks = int((all_tasks["status"] == "Выполнена").sum()) if total_tasks else 0
    active_tasks = total_tasks - completed_tasks
    m1, m2, m3 = st.columns(3)
    m1.metric("Всего задач", total_tasks)
    m2.metric("Выполнено", completed_tasks)
    m3.metric("В работе", active_tasks)

    if total_tasks:
        st.subheader("Учебные задачи")
        total_estimate = float(pd.to_numeric(all_tasks["hours"], errors="coerce").fillna(0).sum())
        st.metric("Сумма первоначальных оценок", f"{total_estimate:.1f} ч")
        priority_counts = all_tasks["priority"].value_counts().rename_axis("Приоритет").reset_index(name="Количество")
        st.markdown("**Распределение задач по приоритетам**")
        render_neon_bar_chart(priority_counts["Приоритет"], priority_counts["Количество"], color="#D95AB8", name="Задачи")
    else:
        st.info("Добавь задачи, чтобы увидеть статистику выполнения.")

    st.divider()
    st.subheader("Прогноз ML и фактическое время")
    observations = get_ml_observations()
    f1, f2 = st.columns(2)
    f1.metric("Задач с ML-прогнозом", len(forecasts_df))
    f2.metric("Реальных наблюдений собрано", len(observations))

    if not observations.empty:
        measured = observations.copy()
        measured["error"] = measured["actual_hours"] - measured["predicted_hours"]
        measured["absolute_error"] = measured["error"].abs()
        mae = float(measured["absolute_error"].mean())
        rmse = float((measured["error"].pow(2).mean()) ** 0.5)
        actual_mean = float(measured["actual_hours"].mean())
        total_sum_squares = float(((measured["actual_hours"] - actual_mean) ** 2).sum())
        residual_sum_squares = float((measured["actual_hours"] - measured["predicted_hours"]).pow(2).sum())
        r2 = (1.0 - residual_sum_squares / total_sum_squares) if len(measured) >= 2 and total_sum_squares > 0 else None

        m1, m2, m3 = st.columns(3)
        m1.metric("MAE", f"{mae:.2f} ч")
        m2.metric("RMSE", f"{rmse:.2f} ч")
        m3.metric("R²", f"{r2:.3f}" if r2 is not None else "Недостаточно данных")
        st.caption(
            "Это описательные показатели по уже собранным задачам, а не независимая "
            "проверка качества модели. При малом числе наблюдений метрики нестабильны."
        )

        measured_view = measured[[
            "task_id", "task_type", "estimate_hours", "days_left",
            "predicted_hours", "actual_hours", "error", "actual_recorded_at"
        ]].rename(columns={
            "task_id": "ID задачи", "task_type": "Тип задачи",
            "estimate_hours": "Первоначальная оценка, ч",
            "days_left": "Дней до дедлайна", "predicted_hours": "Прогноз ML, ч",
            "actual_hours": "Фактически, ч", "error": "Отклонение, ч",
            "actual_recorded_at": "Когда записано"
        })
        st.dataframe(measured_view, use_container_width=True, hide_index=True)

        st.markdown("**Ошибки по типам задач**")
        by_type = measured.groupby("task_type").agg(
            Наблюдений=("task_id", "count"),
            MAE=("absolute_error", "mean"),
            RMSE=("error", lambda values: float((values.pow(2).mean()) ** 0.5))
        ).reset_index().rename(columns={"task_type": "Тип задачи"})
        by_type[["MAE", "RMSE"]] = by_type[["MAE", "RMSE"]].round(2)
        st.dataframe(by_type, use_container_width=True, hide_index=True)

        csv_bytes = observations.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Скачать реальные наблюдения (CSV)",
            data=csv_bytes,
            file_name="studentflow_real_observations.csv",
            mime="text/csv",
            help="В файл попадают только задачи, для которых студент указал фактическое время."
        )
    else:
        st.info(
            "Реальных наблюдений пока нет. Добавь задачу, дождись её выполнения, "
            "укажи фактически затраченное время и сохрани статус «Выполнена». "
            "После этого запись появится здесь и попадёт в CSV-выгрузку."
        )

    st.divider()
    st.subheader("Самооценка учебной перегрузки")
    if not checkins_df.empty:
        checkins_view = checkins_df.copy()
        checkins_view["Дата"] = pd.to_datetime(checkins_view["Дата"], errors="coerce")
        checkins_view = checkins_view.dropna(subset=["Дата"]).sort_values("Дата")
        if not checkins_view.empty:
            render_neon_line_chart(checkins_view["Дата"].dt.strftime("%d.%m"), checkins_view["Оценка"], color="#48BCCA", name="Перегрузка")
            latest_rating = int(checkins_view.iloc[-1]["Оценка"])
            st.metric("Последняя оценка перегрузки", f"{latest_rating} из 5")
            st.dataframe(
                checkins_view.assign(Дата=checkins_view["Дата"].dt.strftime("%d.%m.%Y"))[["Дата", "Оценка"]],
                use_container_width=True, hide_index=True
            )
    else:
        st.info("Оценки появятся здесь после ежедневного заполнения блока на главной странице.")

    st.divider()
    st.subheader("Расписание")
    imported_analytics = get_imported_schedule()
    if not imported_analytics.empty:
        by_weekday = imported_analytics.groupby("day_name").size().reindex(WEEKDAYS, fill_value=0)
        render_neon_bar_chart(by_weekday.index, by_weekday.values, color="#48BCCA", name="Занятия")
    elif not schedule.empty:
        lesson_counts = schedule["weekday"].value_counts().reindex(range(7), fill_value=0).rename(index=lambda number: WEEKDAYS[number])
        render_neon_bar_chart(lesson_counts.index, lesson_counts.values, color="#9856C7", name="Занятия")
    else:
        st.info("Добавь или импортируй расписание, чтобы увидеть распределение занятий.")
