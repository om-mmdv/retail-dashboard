"""
Retail dashboard (Streamlit).

Run from the project folder:
    streamlit run app.py
"""


import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.metrics import (
    daily_revenue,
    filter_orders,
    forecast_next_days,
    kpis_with_change,
    load_orders,
    split_periods,
)

# Palette: two main colors and one complementary
BLUE = "#3b82f6"
CYAN = "#06b6d4"
ORANGE = "#f97316"
CARD_BG = "#131c2e"

st.set_page_config(page_title="Retail dashboard", page_icon="📊", layout="wide")

# ---------- Styling ----------
st.markdown(
    f"""
    <style>
    .block-container {{ padding-top: 2rem; }}
    .kpi-card {{
        background: linear-gradient(145deg, {CARD_BG} 0%, #0f1829 100%);
        border: 1px solid #22304a;
        border-radius: 16px;
        padding: 18px 20px;
        height: 100%;
    }}
    .kpi-title {{ color: #8fa3c4; font-size: 0.85rem; margin-bottom: 6px; }}
    .kpi-value {{ color: #e6edf7; font-size: 2rem; font-weight: 700; }}
    .kpi-up {{ color: {CYAN}; font-size: 0.9rem; margin-top: 6px; }}
    .kpi-down {{ color: {ORANGE}; font-size: 0.9rem; margin-top: 6px; }}
    .kpi-none {{ color: #8fa3c4; font-size: 0.9rem; margin-top: 6px; }}
    .kpi-accent {{ border-top: 3px solid {BLUE}; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- Data ----------
@st.cache_data
def get_data():
    """Load orders once; Streamlit caches the result between reruns."""
    return load_orders()


df = get_data()

# ---------- Sidebar filters ----------
st.sidebar.header("Фильтры")

period_options = {"7 дней": 7, "30 дней": 30, "90 дней": 90, "Всё время": None}
period_label = st.sidebar.radio("Период", list(period_options), index=1)
days = period_options[period_label]

store = st.sidebar.selectbox("Магазин", ["Все"] + sorted(df["store"].unique()))
category = st.sidebar.selectbox("Категория", ["Все"] + sorted(df["category"].unique()))

filtered = filter_orders(
    df,
    store=None if store == "Все" else store,
    category=None if category == "Все" else category,
)

if filtered.empty:
    st.warning("Нет данных для выбранных фильтров.")
    st.stop()

current, previous = split_periods(filtered, days)
metrics = kpis_with_change(current, previous)


# ---------- KPI cards ----------
def kpi_card(title, value_text, change, accent=False):
    """Return the HTML of one KPI card with a change indicator."""
    if change is None:
        change_html = '<div class="kpi-none">нет сравнения</div>'
    elif change >= 0:
        change_html = f'<div class="kpi-up">↑ {change:.1f}% к прошлому периоду</div>'
    else:
        change_html = f'<div class="kpi-down">↓ {abs(change):.1f}% к прошлому периоду</div>'
    accent_class = " kpi-accent" if accent else ""
    return (
        f'<div class="kpi-card{accent_class}">'
        f'<div class="kpi-title">{title}</div>'
        f'<div class="kpi-value">{value_text}</div>'
        f"{change_html}</div>"
    )


st.title("Дашборд продаж")
st.caption(
    f"Период: {current['date'].min().date()} — {current['date'].max().date()} · "
    f"Магазин: {store} · Категория: {category} · Данные синтетические"
)

cards = [
    ("Выручка", f"{metrics['revenue']['value'] / 1e6:.2f} млн ₽",
     metrics["revenue"]["change"], True),
    ("Заказы", f"{metrics['orders']['value']:,.0f}".replace(",", " "),
     metrics["orders"]["change"], False),
    ("Средний чек", f"{metrics['avg_check']['value']:,.0f} ₽".replace(",", " "),
     metrics["avg_check"]["change"], False),
    ("Покупатели", f"{metrics['customers']['value']:,.0f}".replace(",", " "),
     metrics["customers"]["change"], False),
]

columns = st.columns(4)
for column, (title, value, change, accent) in zip(columns, cards):
    column.markdown(kpi_card(title, value, change, accent), unsafe_allow_html=True)


# ---------- Charts ----------
CHART_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#e6edf7"),
    margin=dict(l=10, r=10, t=40, b=10),
    xaxis=dict(gridcolor="#1c2740"),
    yaxis=dict(gridcolor="#1c2740"),
)

daily = daily_revenue(current)
plan = forecast_next_days(filtered, horizon=7)

st.subheader("Выручка по дням")
last_day = daily.index.max()
future_dates = pd.date_range(last_day + pd.Timedelta(days=1), periods=7, freq="D")

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=daily.index, y=daily["revenue"], name="Факт",
    line=dict(color=BLUE, width=2),
))
# Forecast band: low/high range, then the base line on top
fig.add_trace(go.Scatter(
    x=list(future_dates) + list(future_dates[::-1]),
    y=[plan["daily_high"]] * 7 + [plan["daily_low"]] * 7,
    fill="toself", fillcolor="rgba(249,115,22,0.18)",
    line=dict(color="rgba(0,0,0,0)"), name="Диапазон прогноза",
))
fig.add_trace(go.Scatter(
    x=future_dates, y=[plan["daily"]] * 7, name="Прогноз",
    line=dict(color=ORANGE, width=2, dash="dash"),
))
fig.update_layout(height=380, **CHART_LAYOUT)
st.plotly_chart(fig, use_container_width=True)

left, right = st.columns(2)

with left:
    st.subheader("Выручка по категориям")
    by_category = (current.groupby("category")["revenue"].sum()
                   .sort_values())
    fig = go.Figure(go.Bar(
        x=by_category.values, y=by_category.index,
        orientation="h", marker_color=CYAN,
    ))
    fig.update_layout(height=340, **CHART_LAYOUT)
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Средняя выручка по дням недели")
    weekday_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    by_weekday = daily.groupby(daily.index.weekday)["revenue"].mean()
    fig = go.Figure(go.Bar(
        x=weekday_names, y=by_weekday.reindex(range(7)).values,
        marker_color=BLUE,
    ))
    fig.update_layout(height=340, **CHART_LAYOUT)
    st.plotly_chart(fig, use_container_width=True)

# ---------- Forecast block ----------
st.subheader("Прогноз")
st.caption(
    f"База: последние {plan['base_days']} дней данных "
    f"({filtered['date'].max().date() - pd.Timedelta(days=plan['base_days'] - 1)}"
    f" — {filtered['date'].max().date()}). Фильтры магазина и категории учитываются."
)

plan30 = forecast_next_days(filtered, horizon=30)
f1, f7, f30 = st.columns(3)
for col, title, value in [
    (f1, "Завтра", plan["daily"]),
    (f7, "7 дней", plan["total"]),
    (f30, "30 дней", plan30["total"]),
]:
    col.markdown(
        f'<div class="kpi-card"><div class="kpi-title">{title}</div>'
        f'<div class="kpi-value">{value / 1e6:.2f} млн ₽</div></div>',
        unsafe_allow_html=True,
    )

st.markdown(
    f"""
    <div class="kpi-card kpi-accent" style="margin-top:16px; border-top-color:{ORANGE};">
      <div class="kpi-title">План на завтра</div>
      <div class="kpi-value" style="color:{ORANGE};">{plan['daily'] / 1e3:,.0f} тыс. ₽</div>
      <div class="kpi-none">Рабочий диапазон: {plan['daily_low'] / 1e3:,.0f} — {plan['daily_high'] / 1e3:,.0f} тыс. ₽</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("##### Как получено число")
s1, s2, s3, s4 = st.columns(4)
steps = [
    ("1. Факт", "Берём выручку по дням из данных"),
    ("2. База", f"Среднее последних {plan['base_days']} дней"),
    ("3. Диапазон", "Среднее ± 1,5 стандартного отклонения дневной выручки"),
    ("4. Ограничение", "Тренд и сезонность не учитываются: это грубый план"),
]
for col, (title, text) in zip((s1, s2, s3, s4), steps):
    col.markdown(
        f'<div class="kpi-card"><div class="kpi-title">{title}</div>'
        f'<div style="color:#e6edf7;font-size:0.9rem;">{text}</div></div>',
        unsafe_allow_html=True,
    )
