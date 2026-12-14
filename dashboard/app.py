import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TEMPERATURE_ORDER = ["中证红利", "红利低波", "300红利低波", "800红利低波"]
L1_ORDER = ["煤炭", "公用事业", "银行", "钢铁", "交通运输"]
PCT_COLUMNS = {
    "PCT_AMT": "成交额",
    "PCT_TO": "换手率",
    "PCT_MA30": "30日均线上占比",
    "PCT_NH60": "60日新高占比",
    "PCT_MARGIN": "融资买入情绪",
    "PCT_MAIN_NET": "主力资金净流入",
    "PCT_ANALYST": "分析师评级",
}
TEMPERATURE_COLORS = {
    "过冷": "#2f80ed",
    "偏冷": "#56a8e8",
    "中性": "#6b7280",
    "偏热": "#e89b45",
    "过热": "#df5b57",
}

st.set_page_config(page_title="红利温度与行业拥挤度", page_icon="◉", layout="wide")
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;600;700&display=swap');
    :root { --ink: #14243b; --muted: #748094; --line: #e7ebf0; }
    .stApp { background: #f5f7fa; color: var(--ink); font-family: 'Noto Sans SC', sans-serif; }
    [data-testid="stHeader"] { background: rgba(245,247,250,.8); }
    [data-testid="stMainBlockContainer"] { max-width: 1500px; padding-top: 2rem; }
    h1, h2, h3, h4 { color: var(--ink); letter-spacing: -.02em; }
    h1 { font-size: 32px !important; }
    h2 { font-size: 27px !important; }
    h3 { font-size: 23px !important; }
    h4 { font-size: 20px !important; }
    .hero { background: linear-gradient(120deg, #13253f 0%, #1e4265 100%); color: white;
            padding: 26px 30px; border-radius: 18px; margin-bottom: 18px;
            box-shadow: 0 12px 30px rgba(20,36,59,.10); }
    .hero-title { font-size: 32px; font-weight: 700; }
    .section-kicker { color: #5d6b7e; font-size: 14px; font-weight: 600; letter-spacing: .06em; }
    .temperature-card, .industry-card { background: white; border: 1px solid var(--line); border-radius: 14px;
                     padding: 17px 16px; min-height: 132px; }
    .card-name { color: #536176; font-size: 16px; font-weight: 600; }
    .card-value { color: var(--ink); font-size: 30px; font-weight: 700; margin: 8px 0 5px; }
    .card-change { color: var(--muted); font-size: 12px; margin-top: 8px; }
    .status-pill { display: inline-block; color: white; border-radius: 20px;
                   padding: 3px 11px; font-size: 12px; font-weight: 600; }
    .note { color: var(--muted); font-size: 12px; line-height: 1.7; }
    div[data-testid="stMetric"] { background: white; border: 1px solid var(--line);
                                  border-radius: 12px; padding: 13px 14px; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; background: transparent; }
    .stTabs [data-baseweb="tab"], .stTabs [data-testid="stTab"] { background: #e9edf2; border-radius: 9px;
                                    padding: 10px 24px; color: #536176; }
    .stTabs [data-baseweb="tab"] *, .stTabs [data-testid="stTab"] * { font-size: 20px !important; font-weight: 600 !important; }
    .stTabs [aria-selected="true"] { background: #173554; color: white; }
    [data-testid="stWidgetLabel"] p { font-size: 19px; font-weight: 650; color: var(--ink); }
    [data-testid="stRadio"] [role="radiogroup"] label p { font-size: 18px; font-weight: 500; }
    [data-testid="stSelectbox"] [data-baseweb="select"] * { font-size: 17px; }
    [data-testid="stExpander"] summary p { font-size: 18px; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)


def as_float(value):
    if value is None or value == "" or pd.isna(value):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def fmt(value, digits=2):
    number = as_float(value)
    return "—" if number is None else f"{number:.{digits}f}"


def fmt_pct(value, digits=2):
    number = as_float(value)
    return "—" if number is None else f"{number * 100:.{digits}f}%"


def signed(value, digits=2):
    number = as_float(value)
    return "—" if number is None else f"{number:+.{digits}f}"


def format_date(value):
    if value is None or value == "" or pd.isna(value):
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d")


@st.cache_data(show_spinner=False)
def load_csv(file_name, modified_time):
    return pd.read_csv(DATA_DIR / file_name, low_memory=False)


def get_csv(file_name):
    path = DATA_DIR / file_name
    return load_csv(file_name, path.stat().st_mtime)


def apply_light_layout(fig, height=340):
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=28, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Noto Sans SC", color="#536176"),
        hoverlabel=dict(bgcolor="white"),
    )
    return fig


def crowding_status(value):
    number = as_float(value)
    if number is None:
        return "暂无数据", "#9aa4b2"
    if number > 1:
        return "过热", "#df5b57"
    if number < 0:
        return "过冷", "#2f80ed"
    return "正常", "#6b7280"


def temperature_gauge(value, label):
    number = as_float(value) or 0
    color = TEMPERATURE_COLORS.get(str(label), "#173554")
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=number,
            number={"font": {"size": 48, "color": "#14243b"}, "valueformat": ".2f"},
            gauge={
                "axis": {"range": [0, 100], "tickvals": [0, 20, 40, 60, 80, 100]},
                "bar": {"color": color, "thickness": 0.16},
                "bgcolor": "white",
                "borderwidth": 0,
                "steps": [
                    {"range": [0, 20], "color": "#dcecf9"},
                    {"range": [20, 40], "color": "#e9f2f8"},
                    {"range": [40, 60], "color": "#eceff2"},
                    {"range": [60, 80], "color": "#faeddc"},
                    {"range": [80, 100], "color": "#f8dfdd"},
                ],
            },
        )
    )
    fig.update_layout(height=260, margin=dict(l=30, r=30, t=24, b=10), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def component_bar(title, value):
    number = as_float(value)
    fig = go.Figure(
        go.Bar(
            x=[number if number is not None else 0],
            y=[title],
            orientation="h",
            marker_color="#315f86" if number is not None else "#e5e7eb",
            text=[fmt(number)],
            textposition="inside",
            textfont=dict(color="white", size=14),
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    fig.update_xaxes(range=[0, 100], showgrid=False, showticklabels=False)
    fig.update_yaxes(showticklabels=False)
    fig.update_layout(height=46, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
    return fig


def subindicator_bar(row):
    values = [as_float(row[field]) for field in PCT_COLUMNS]
    names = list(PCT_COLUMNS.values())
    fig = go.Figure(
        go.Bar(
            x=[value if value is not None else 0 for value in values],
            y=names,
            orientation="h",
            marker_color=["#315f86" if value is not None else "#d9dee5" for value in values],
            text=[fmt(value, 1) if value is not None else "暂无" for value in values],
            textposition="inside",
            textfont=dict(color="white", size=12),
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    fig.update_xaxes(range=[0, 100], title="历史分位（%）", gridcolor="#edf0f4")
    fig.update_yaxes(autorange="reversed", title="")
    return apply_light_layout(fig, 350)


def crowding_history_chart(history, value_column, height=350):
    fig = go.Figure()
    if value_column == "RELPOS":
        fig.add_hrect(y0=0, y1=1, fillcolor="#7b8794", opacity=0.045, line_width=0)
        fig.add_hline(y=0, line_dash="dot", line_color="#6ea6d5", annotation_text="0 · 过冷线")
        fig.add_hline(y=1, line_dash="dot", line_color="#d98c88", annotation_text="1 · 过热线")
    fig.add_trace(
        go.Scatter(
            x=history["日期"],
            y=history[value_column],
            mode="lines",
            line=dict(color="#214f76", width=2.2),
            name=value_column,
            hovertemplate="%{x|%Y-%m-%d}<br>" + value_column + " %{y:.3f}<extra></extra>",
        )
    )
    fig.update_yaxes(title=value_column, gridcolor="#edf0f4")
    fig.update_xaxes(title="", gridcolor="#edf0f4")
    return apply_light_layout(fig, height)


def render_temperature():
    snapshot = get_csv("temperature_snapshot.csv")
    daily = get_csv("temperature_daily.csv.gz")
    snapshot["日期"] = pd.to_datetime(snapshot["日期"], errors="coerce")
    daily["日期"] = pd.to_datetime(daily["日期"], errors="coerce")

    data_date = snapshot["日期"].max()
    st.markdown(f"<div class='section-kicker'>DIVIDEND INDEX TEMPERATURE · {format_date(data_date)}</div>", unsafe_allow_html=True)
    st.subheader("红利指数温度总览")
    columns = st.columns(4)
    for column, name in zip(columns, TEMPERATURE_ORDER):
        row = snapshot[snapshot["指数"] == name].iloc[0]
        label = str(row["标签"])
        color = TEMPERATURE_COLORS.get(label, "#6b7280")
        change = as_float(row["温度"]) - as_float(row["1个月前温度"])
        with column:
            st.markdown(
                f"<div class='temperature-card'><div class='card-name'>{name}</div>"
                f"<div class='card-value'>{fmt(row['温度'])}</div>"
                f"<span class='status-pill' style='background:{color}'>{label}</span>"
                f"<div class='card-change'>较1个月前 {signed(change)}</div></div>",
                unsafe_allow_html=True,
            )

    st.markdown("#### 单指数明细")
    selected = st.selectbox("选择指数", TEMPERATURE_ORDER, key="temperature_index")
    row = snapshot[snapshot["指数"] == selected].iloc[0]
    left, right = st.columns([1.05, 1.4], gap="large")
    with left:
        with st.container(border=True):
            st.plotly_chart(temperature_gauge(row["温度"], row["标签"]), width="stretch", config={"displayModeBar": False})
            color = TEMPERATURE_COLORS.get(str(row["标签"]), "#6b7280")
            st.markdown(
                f"<div style='text-align:center;margin-top:-20px;padding-bottom:12px'><span class='status-pill' style='background:{color}'>{row['标签']}</span></div>",
                unsafe_allow_html=True,
            )
    with right:
        with st.container(border=True):
            st.markdown("**三个分项**")
            for title in ["估值", "拥挤度", "情绪"]:
                st.markdown(f"<div style='display:flex;justify-content:space-between;margin-top:12px'><span>{title}</span><b>{fmt(row[title])}</b></div>", unsafe_allow_html=True)
                st.plotly_chart(component_bar(title, row[title]), width="stretch", config={"displayModeBar": False})
            st.markdown("<div class='note'>温度 =（估值度 + 情绪度 + 拥挤度）/ 3。估值维度反向处理，ERP越高代表越便宜、温度越低。</div>", unsafe_allow_html=True)

    columns = st.columns(4)
    for column, field, title in zip(columns, ["一周前温度", "1个月前温度", "6个月前温度", "1年前温度"], ["一周前", "1个月前", "6个月前", "1年前"]):
        column.metric(title, fmt(row[field]))

    history = daily[daily["指数"] == selected].copy().sort_values("日期")
    range_name = st.radio("历史区间", ["近一年", "全部有效区间"], horizontal=True, key="temperature_history_range")
    if range_name == "近一年":
        history = history[history["日期"] >= history["日期"].max() - pd.DateOffset(years=1)]
    fig = go.Figure()
    fig.add_hrect(y0=0, y1=20, fillcolor="#2f80ed", opacity=0.055, line_width=0)
    fig.add_hrect(y0=80, y1=100, fillcolor="#df5b57", opacity=0.055, line_width=0)
    fig.add_hline(y=20, line_dash="dot", line_color="#7aa9cf", annotation_text="20 · 过冷线")
    fig.add_hline(y=80, line_dash="dot", line_color="#d98c88", annotation_text="80 · 过热线")
    fig.add_trace(go.Scatter(x=history["日期"], y=history["温度"], mode="lines", line=dict(color="#214f76", width=2.4), name="温度", hovertemplate="%{x|%Y-%m-%d}<br>温度 %{y:.2f}<extra></extra>"))
    fig.update_yaxes(range=[0, 100], title="温度", gridcolor="#edf0f4")
    fig.update_xaxes(title="", gridcolor="#edf0f4")
    st.plotly_chart(apply_light_layout(fig, 380), width="stretch", config={"displayModeBar": False})


def render_l1():
    relpos = get_csv("l1_relpos.csv.gz")
    pct = get_csv("l1_pct_latest.csv")
    relpos["日期"] = pd.to_datetime(relpos["日期"], errors="coerce")
    pct["日期"] = pd.to_datetime(pct["日期"], errors="coerce")
    valid = relpos.dropna(subset=L1_ORDER, how="all")
    data_date = valid["日期"].max()
    latest = valid[valid["日期"] == data_date].iloc[-1]

    st.caption(f"一级行业底稿日期：{format_date(data_date)}")
    columns = st.columns(5)
    for column, industry in zip(columns, L1_ORDER):
        value = latest[industry]
        status, color = crowding_status(value)
        with column:
            st.markdown(
                f"<div class='industry-card'><div class='card-name'>{industry}</div>"
                f"<div class='card-value'>{fmt(value, 3)}</div>"
                f"<span class='status-pill' style='background:{color}'>{status}</span>"
                f"<div class='card-change'>RELPOS 相对位置</div></div>",
                unsafe_allow_html=True,
            )

    st.markdown("#### 七项子指标")
    pct_table = pct.set_index("行业").reindex(L1_ORDER)[list(PCT_COLUMNS)].rename(columns=PCT_COLUMNS)
    st.dataframe(pct_table.map(lambda value: fmt(value, 1)), width="stretch")

    selected = st.selectbox("选择一级行业查看明细", L1_ORDER, key="l1_industry")
    selected_pct = pct[pct["行业"] == selected].iloc[-1]
    left, right = st.columns([1, 1.35], gap="large")
    with left:
        st.markdown(f"**{selected} · 七项分位**")
        st.plotly_chart(subindicator_bar(selected_pct), width="stretch", config={"displayModeBar": False})
    with right:
        st.markdown(f"**{selected} · RELPOS历史**")
        history = relpos[["日期", selected]].dropna().rename(columns={selected: "RELPOS"})
        history = history[history["日期"] >= history["日期"].max() - pd.DateOffset(years=1)]
        st.plotly_chart(crowding_history_chart(history, "RELPOS"), width="stretch", config={"displayModeBar": False})


def sw2_display_table(frame):
    table = pd.DataFrame({
        "一级行业": frame["一级行业名称"],
        "二级行业": frame["二级行业名称"],
        "RELPOS": frame["RELPOS"],
        "状态": frame["RELPOS"].map(lambda value: crowding_status(value)[0]),
        "20日变化": frame["RELPOS_CHG1M"],
        "CROWD": frame["CROWD"],
        "股息率（%）": frame["严格股息率中位数"] * 100,
        "有效股票": frame.apply(lambda row: f"{int(row['严格有效股票数'])}/{int(row['严格成分股数'])}", axis=1),
        "覆盖率（%）": frame["严格覆盖率"] * 100,
    })
    table["样本提示"] = frame.apply(
        lambda row: "、".join(
            (["数量<10"] if row["严格有效股票数"] < 10 else [])
            + (["覆盖<50%"] if row["严格覆盖率"] < 0.5 else [])
        ), axis=1)
    table["RELPOS"] = table["RELPOS"].round(3)
    table["20日变化"] = table["20日变化"].round(3)
    table["CROWD"] = table["CROWD"].round(2)
    table["股息率（%）"] = table["股息率（%）"].round(2)
    table["覆盖率（%）"] = table["覆盖率（%）"].round(1)
    return table


def render_sw2_stocks(stocks, code, industry_name):
    industry_stocks = stocks[stocks["二级行业代码"] == code].copy()
    with st.expander(f"{industry_name} · 股息率样本与剔除明细"):
        scope = st.radio("股票范围", ["入选成分股", "被剔除成分股"], horizontal=True, key=f"sw2_stock_scope_{code}")
        if scope == "入选成分股":
            selected = industry_stocks[industry_stocks["严格口径入选"] == 1]
        else:
            selected = industry_stocks[industry_stocks["严格口径入选"] != 1]
        display = pd.DataFrame({
            "股票代码": selected["股票代码"],
            "股票名称": selected["股票简称"],
            "PE": selected["PE"],
            "三年平均分红率（%）": selected["三年平均分红率"] * 100,
            "估算股息率（%）": selected["估算股息率"] * 100,
        })
        column_config = {
            "股票代码": st.column_config.TextColumn(alignment="center", width=125, pinned=True),
            "股票名称": st.column_config.TextColumn(width=135, pinned=True),
            "PE": st.column_config.NumberColumn(format="%.4f", alignment="center", width=100),
            "三年平均分红率（%）": st.column_config.NumberColumn(format="%.4f", alignment="center", width=185),
            "估算股息率（%）": st.column_config.NumberColumn(format="%.4f", alignment="center", width=165),
        }
        if scope == "被剔除成分股":
            display["剔除原因"] = selected["严格口径剔除原因"].fillna("")
            column_config["剔除原因"] = st.column_config.TextColumn(width=460)
        st.dataframe(
            display,
            hide_index=True,
            width="stretch",
            height=min(420, 42 + 36 * (len(display) + 1)),
            row_height=36,
            column_config=column_config,
        )


def render_sw2():
    latest = get_csv("sw2_latest.csv")
    history = get_csv("sw2_history.csv.gz")
    stocks = get_csv("sw2_dividend_stocks.csv")
    latest["日期"] = pd.to_datetime(latest["日期"], errors="coerce")
    history["日期"] = pd.to_datetime(history["日期"], errors="coerce")
    latest["二级行业代码"] = latest["二级行业代码"].astype(str)
    history["二级行业代码"] = history["二级行业代码"].astype(str)
    stocks["二级行业代码"] = stocks["二级行业代码"].astype(str)

    data_date = latest["日期"].max()
    dividend_date = pd.to_datetime(latest["股息率日期"], errors="coerce").max()
    st.caption(f"二级行业拥挤度日期：{format_date(data_date)}；股息率日期：{format_date(dividend_date)}。股息率为最新截面，不展示历史曲线。")
    filter_col, sort_col = st.columns([1, 1])
    with filter_col:
        parent = st.selectbox("一级行业筛选", ["全部"] + L1_ORDER, key="sw2_parent_filter")
    with sort_col:
        sort_name = st.selectbox("排序", ["按行业分类", "拥挤度从高到低", "股息率从高到低"], key="sw2_sort")
    filtered = latest.copy()
    if parent != "全部":
        filtered = filtered[filtered["一级行业名称"] == parent]
    if sort_name == "拥挤度从高到低":
        filtered = filtered.sort_values("RELPOS", ascending=False)
    elif sort_name == "股息率从高到低":
        filtered = filtered.sort_values("严格股息率中位数", ascending=False)
    else:
        filtered = filtered.sort_values(["一级行业名称", "二级行业代码"], key=lambda s: s.map({name: i for i, name in enumerate(L1_ORDER)}) if s.name == "一级行业名称" else s)
    st.dataframe(
        sw2_display_table(filtered),
        hide_index=True,
        width="stretch",
        row_height=36,
        column_config={
            "一级行业": st.column_config.TextColumn(width=110),
            "二级行业": st.column_config.TextColumn(width=130),
            "RELPOS": st.column_config.NumberColumn(format="%.3f", alignment="center", width=105),
            "状态": st.column_config.TextColumn(width=80),
            "20日变化": st.column_config.NumberColumn(format="%.3f", alignment="center", width=115),
            "CROWD": st.column_config.NumberColumn(format="%.2f", alignment="center", width=100),
            "股息率（%）": st.column_config.NumberColumn(format="%.2f", alignment="center", width=120),
            "有效股票": st.column_config.TextColumn(alignment="center", width=110),
            "覆盖率（%）": st.column_config.NumberColumn(format="%.1f", alignment="center", width=120),
            "样本提示": st.column_config.TextColumn(width=220),
        },
    )
    st.markdown("<div class='note'>RELPOS &lt; 0 为过冷，0—1 为正常连续区间，&gt; 1 为过热；20日变化为20个交易日变化。有效股票不足10只或覆盖率不足50%时给出样本提示。</div>", unsafe_allow_html=True)

    latest = latest.assign(行业标签=latest["一级行业名称"] + "｜" + latest["二级行业名称"])
    selected_label = st.selectbox("选择二级行业查看明细", latest["行业标签"].tolist(), key="sw2_industry")
    row = latest[latest["行业标签"] == selected_label].iloc[0]
    code = row["二级行业代码"]
    industry_name = row["二级行业名称"]

    metrics = st.columns(5)
    metrics[0].metric(f"RELPOS · {crowding_status(row['RELPOS'])[0]}", fmt(row["RELPOS"], 3))
    metrics[1].metric("20日变化", signed(row["RELPOS_CHG1M"], 3))
    metrics[2].metric("CROWD", fmt(row["CROWD"], 2))
    metrics[3].metric("估算股息率中位数", fmt_pct(row["严格股息率中位数"]))
    metrics[4].metric("有效股票", f"{int(row['严格有效股票数'])}/{int(row['严格成分股数'])}")
    metrics[4].caption(f"覆盖率 {fmt_pct(row['严格覆盖率'], 1)}")
    if row["严格有效股票数"] < 10 or row["严格覆盖率"] < 0.5:
        st.warning(f"{industry_name}股息率样本偏低：{int(row['严格有效股票数'])}只有效股票，覆盖率{fmt_pct(row['严格覆盖率'], 1)}。行业中位数代表性有限。")

    st.markdown("<div class='note'>筛选口径：最近三个年度每年归母净利润&gt;0、现金分红&gt;0，且当日有收盘价、PE&gt;0；个股估算股息率 = 三年平均分红率 ÷ PE，行业取中位数。</div>", unsafe_allow_html=True)
    left, right = st.columns([1, 1.35], gap="large")
    with left:
        st.markdown(f"**{industry_name} · 七项分位**")
        st.plotly_chart(subindicator_bar(row), width="stretch", config={"displayModeBar": False})
    with right:
        st.markdown(f"**{industry_name} · 拥挤度历史**")
        industry_history = history[history["二级行业代码"] == code].copy().sort_values("日期")
        field = st.radio("指标", ["RELPOS", "CROWD"], horizontal=True, key=f"sw2_field_{code}")
        range_name = st.radio("区间", ["近一年", "全部有效区间"], horizontal=True, key=f"sw2_range_{code}")
        if range_name == "近一年":
            industry_history = industry_history[industry_history["日期"] >= industry_history["日期"].max() - pd.DateOffset(years=1)]
        industry_history = industry_history.dropna(subset=[field])
        st.plotly_chart(crowding_history_chart(industry_history, field), width="stretch", config={"displayModeBar": False})

    render_sw2_stocks(stocks, code, industry_name)


def main():
    st.markdown("<div class='hero'><div class='hero-title'>红利温度与行业拥挤度</div></div>", unsafe_allow_html=True)
    if not DATA_DIR.exists():
        st.error(f"未找到数据目录：{DATA_DIR}，请先运行 prepare_data.py。")
        st.stop()

    temperature_tab, industry_tab = st.tabs(["红利指数温度计", "行业拥挤度"])
    with temperature_tab:
        render_temperature()
    with industry_tab:
        level = st.radio("行业层级", ["一级行业", "二级行业"], index=1, horizontal=True, key="industry_level")
        if level == "一级行业":
            render_l1()
        else:
            render_sw2()
    st.caption("数据来源：聚源")


if __name__ == "__main__":
    main()
