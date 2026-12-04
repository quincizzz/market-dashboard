from pathlib import Path
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "底稿"
TARGET_INDUSTRIES = ["煤炭", "公用事业", "银行", "钢铁", "交通运输"]
PCT_COLUMNS = {
    "PCT_AMT": "成交额",
    "PCT_TO": "换手率",
    "PCT_MA30": "30日均线上占比",
    "PCT_NH60": "60日新高占比",
    "PCT_MARGIN": "融资买入情绪",
    "PCT_MAIN_NET": "主力资金净流入",
    "PCT_ANALYST": "分析师评级",
}
HISTORY_FIELDS = {
    "一周前温度": "一周前",
    "1个月前温度": "1个月前",
    "6个月前温度": "6个月前",
    "1年前温度": "1年前",
}
TEMPERATURE_COLORS = {
    "过冷": "#2f80ed",
    "偏冷": "#56a8e8",
    "中性": "#6b7280",
    "偏热": "#e89b45",
    "过热": "#df5b57",
}

st.set_page_config(page_title="市场温度与行业拥挤度", page_icon="◉", layout="wide")
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;600;700&display=swap');
    :root { --ink: #14243b; --muted: #748094; --line: #e7ebf0; }
    .stApp { background: #f5f7fa; color: var(--ink); font-family: 'Noto Sans SC', sans-serif; }
    [data-testid="stHeader"] { background: rgba(245,247,250,.8); }
    [data-testid="stMainBlockContainer"] { max-width: 1440px; padding-top: 2rem; }
    h1, h2, h3 { color: var(--ink); letter-spacing: -.02em; }
    .hero { background: linear-gradient(120deg, #13253f 0%, #1e4265 100%); color: white;
            padding: 26px 30px; border-radius: 18px; margin-bottom: 18px;
            box-shadow: 0 12px 30px rgba(20,36,59,.10); }
    .hero-title { font-size: 28px; font-weight: 700; }
    .hero-subtitle { color: #c9d5e3; font-size: 13px; margin-top: 7px; }
    .panel { background: white; border: 1px solid var(--line); border-radius: 16px;
             padding: 20px 22px; box-shadow: 0 4px 16px rgba(20,36,59,.035); }
    .section-kicker { color: #718096; font-size: 12px; font-weight: 600; letter-spacing: .12em; }
    .industry-card { background: white; border: 1px solid var(--line); border-radius: 14px;
                     padding: 18px 16px; min-height: 142px; }
    .industry-name { color: var(--muted); font-size: 14px; font-weight: 600; }
    .industry-value { color: var(--ink); font-size: 30px; font-weight: 700; margin: 8px 0; }
    .status-pill { display: inline-block; color: white; border-radius: 20px;
                   padding: 3px 11px; font-size: 12px; font-weight: 600; }
    .note { color: var(--muted); font-size: 12px; line-height: 1.7; }
    div[data-testid="stMetric"] { background: white; border: 1px solid var(--line);
                                  border-radius: 12px; padding: 14px 16px; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; background: transparent; }
    .stTabs [data-baseweb="tab"] { background: #e9edf2; border-radius: 9px;
                                    padding: 8px 22px; color: #536176; }
    .stTabs [aria-selected="true"] { background: #173554; color: white; }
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


def format_date(value):
    if value is None or value == "":
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d")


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


@st.cache_data(show_spinner=False)
def load_temperature_file(file_path, modified_time):
    path = Path(file_path)
    snapshot_frame = pd.read_excel(path, sheet_name="最新快照")
    snapshot = dict(zip(snapshot_frame["指标"], snapshot_frame["数值"]))

    parameter_frame = pd.read_excel(path, sheet_name="口径与参数")
    parameters = dict(zip(parameter_frame["项目"], parameter_frame["说明"]))
    index_name = str(parameters.get("信号标的") or path.stem.replace("红利温度计_温度底稿_", ""))

    daily = pd.read_excel(path, sheet_name="温度日报")
    daily["日期"] = pd.to_datetime(daily["日期"], errors="coerce")
    numeric_columns = [column for column in daily.columns if column not in ["日期", "标签"]]
    daily[numeric_columns] = daily[numeric_columns].apply(pd.to_numeric, errors="coerce")
    daily = daily.dropna(subset=["日期", "温度"]).sort_values("日期").reset_index(drop=True)
    return {
        "index_name": index_name,
        "snapshot": snapshot,
        "parameters": parameters,
        "daily": daily,
        "file_name": path.name,
        "modified_time": modified_time,
    }


@st.cache_data(show_spinner=False)
def load_industry_file(file_path, modified_time):
    path = Path(file_path)
    relpos = pd.read_excel(path, sheet_name="RELPOS")
    relpos = relpos.rename(columns={relpos.columns[0]: "日期"})
    relpos["日期"] = pd.to_datetime(relpos["日期"], errors="coerce")
    available = [name for name in TARGET_INDUSTRIES if name in relpos.columns]
    relpos[available] = relpos[available].apply(pd.to_numeric, errors="coerce")
    relpos = relpos.dropna(subset=["日期"]).sort_values("日期").reset_index(drop=True)

    pct = pd.read_excel(path, sheet_name="PCT_ALL")
    pct["DateTD"] = pd.to_datetime(pct["DateTD"], errors="coerce")
    pct = pct[pct["IndName"].isin(TARGET_INDUSTRIES)].copy()
    pct[list(PCT_COLUMNS)] = pct[list(PCT_COLUMNS)].apply(pd.to_numeric, errors="coerce")
    pct = pct.dropna(subset=["DateTD"]).sort_values("DateTD").reset_index(drop=True)
    return {"relpos": relpos, "pct": pct, "file_name": path.name, "modified_time": modified_time}


def discover_temperature_files():
    datasets = {}
    for path in DATA_DIR.glob("红利温度计_温度底稿_*.xlsx"):
        if path.name.startswith("~$"):
            continue
        modified_time = path.stat().st_mtime
        dataset = load_temperature_file(str(path), modified_time)
        current = datasets.get(dataset["index_name"])
        candidate_date = pd.to_datetime(dataset["snapshot"].get("数据截至"), errors="coerce")
        current_date = pd.to_datetime(current["snapshot"].get("数据截至"), errors="coerce") if current else pd.NaT
        if current is None or pd.isna(current_date) or candidate_date > current_date:
            datasets[dataset["index_name"]] = dataset
        elif candidate_date == current_date and modified_time > current["modified_time"]:
            datasets[dataset["index_name"]] = dataset
    return datasets


def discover_industry_file():
    candidates = []
    for path in DATA_DIR.glob("crowding_panel_*.xlsx"):
        if path.name.startswith("~$"):
            continue
        dataset = load_industry_file(str(path), path.stat().st_mtime)
        valid_dates = dataset["relpos"].dropna(subset=TARGET_INDUSTRIES, how="all")["日期"]
        candidates.append((valid_dates.max() if not valid_dates.empty else pd.NaT, path.stat().st_mtime, dataset))
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[0], item[1]))[2]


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
    fig.update_layout(height=265, margin=dict(l=30, r=30, t=24, b=10), paper_bgcolor="rgba(0,0,0,0)")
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
    fig.update_layout(height=48, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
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


def render_temperature(dataset):
    snapshot = dataset["snapshot"]
    daily = dataset["daily"]
    index_name = dataset["index_name"]
    data_date = snapshot.get("数据截至")
    temperature = as_float(snapshot.get("当前温度"))
    label = str(snapshot.get("温度标签") or "—")

    st.markdown(f"<div class='section-kicker'>INDEX TEMPERATURE · {format_date(data_date)}</div>", unsafe_allow_html=True)
    st.subheader(f"{index_name} · 当前温度")
    left, right = st.columns([1.05, 1.4], gap="large")
    with left:
        with st.container(border=True):
            st.plotly_chart(temperature_gauge(temperature, label), width="stretch", config={"displayModeBar": False})
            color = TEMPERATURE_COLORS.get(label, "#6b7280")
            st.markdown(
                f"<div style='text-align:center;margin-top:-20px;padding-bottom:12px'><span class='status-pill' style='background:{color}'>{label}</span></div>",
                unsafe_allow_html=True,
            )
    with right:
        with st.container(border=True):
            st.markdown("**三个分项**")
            for title, field in [("估值", "估值"), ("拥挤度", "拥挤度"), ("情绪", "情绪")]:
                value = snapshot.get(field)
                st.markdown(f"<div style='display:flex;justify-content:space-between;margin-top:12px'><span>{title}</span><b>{fmt(value)}</b></div>", unsafe_allow_html=True)
                st.plotly_chart(component_bar(title, value), width="stretch", config={"displayModeBar": False})
            st.markdown("<div class='note'>温度 =（估值度 + 情绪度 + 拥挤度）/ 3。估值维度反向处理，ERP越高代表越便宜、温度越低。</div>", unsafe_allow_html=True)

    st.markdown("#### 历史温度")
    columns = st.columns(4)
    for column, (field, title) in zip(columns, HISTORY_FIELDS.items()):
        column.metric(title, fmt(snapshot.get(field)))

    st.markdown("#### 温度历史走势")
    if daily.empty:
        st.info("温度日报中暂无有效历史数据。")
        return
    range_name = st.radio("历史区间", ["近一年", "全部有效区间"], horizontal=True, key=f"temperature_range_{index_name}")
    history = daily.copy()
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


def render_industry(dataset):
    relpos = dataset["relpos"]
    pct = dataset["pct"]
    valid_relpos = relpos.dropna(subset=TARGET_INDUSTRIES, how="all")
    if valid_relpos.empty:
        st.info("行业底稿中暂无有效综合拥挤度。")
        return
    data_date = valid_relpos["日期"].max()
    latest = valid_relpos[valid_relpos["日期"] == data_date].iloc[-1]

    st.markdown(f"<div class='section-kicker'>INDUSTRY CROWDING · {data_date:%Y-%m-%d}</div>", unsafe_allow_html=True)
    st.subheader("五个行业 · 综合拥挤度")
    columns = st.columns(5)
    for column, industry in zip(columns, TARGET_INDUSTRIES):
        value = as_float(latest.get(industry))
        status, color = crowding_status(value)
        with column:
            st.markdown(
                f"<div class='industry-card'><div class='industry-name'>{industry}</div>"
                f"<div class='industry-value'>{fmt(value, 3)}</div>"
                f"<span class='status-pill' style='background:{color}'>{status}</span>"
                f"<div class='note' style='margin-top:9px'>RELPOS 相对位置</div></div>",
                unsafe_allow_html=True,
            )
    st.markdown("<div class='note' style='margin:12px 0 20px'>RELPOS &lt; 0 为过冷，0—1 为正常连续区间，&gt; 1 为过热。综合值直接取底稿，不在页面重新合成。</div>", unsafe_allow_html=True)

    st.markdown("#### 七项子指标总表")
    latest_pct_rows = []
    for industry in TARGET_INDUSTRIES:
        industry_rows = pct[(pct["IndName"] == industry) & (pct["DateTD"] <= data_date)]
        row = {"行业": industry}
        if not industry_rows.empty:
            latest_pct = industry_rows.iloc[-1]
            row.update({title: latest_pct[field] for field, title in PCT_COLUMNS.items()})
        latest_pct_rows.append(row)
    pct_table = pd.DataFrame(latest_pct_rows).set_index("行业")
    pct_display = pct_table.map(lambda value: fmt(value, 1))
    st.dataframe(pct_display, width="stretch")

    st.markdown("#### 单行业明细")
    selected = st.selectbox("选择行业", TARGET_INDUSTRIES, label_visibility="collapsed")
    selected_rows = pct[(pct["IndName"] == selected) & (pct["DateTD"] <= data_date)]
    left, right = st.columns([1, 1.35], gap="large")
    with left:
        st.markdown(f"**{selected} · 七项分位**")
        if selected_rows.empty:
            st.info("暂无子指标数据。")
        else:
            selected_pct = selected_rows.iloc[-1]
            values = [as_float(selected_pct[field]) for field in PCT_COLUMNS]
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
            st.plotly_chart(apply_light_layout(fig, 350), width="stretch", config={"displayModeBar": False})
            st.caption(f"子指标日期：{selected_rows['DateTD'].max():%Y-%m-%d}；空值不按 0 处理。")
    with right:
        st.markdown(f"**{selected} · 综合拥挤度历史**")
        history = relpos[["日期", selected]].dropna()
        history = history[history["日期"] >= history["日期"].max() - pd.DateOffset(years=1)]
        fig = go.Figure()
        fig.add_hrect(y0=0, y1=1, fillcolor="#7b8794", opacity=0.045, line_width=0)
        fig.add_hline(y=0, line_dash="dot", line_color="#6ea6d5", annotation_text="0 · 过冷线")
        fig.add_hline(y=1, line_dash="dot", line_color="#d98c88", annotation_text="1 · 过热线")
        fig.add_trace(go.Scatter(x=history["日期"], y=history[selected], mode="lines", line=dict(color="#214f76", width=2.2), name=selected, hovertemplate="%{x|%Y-%m-%d}<br>RELPOS %{y:.3f}<extra></extra>"))
        fig.update_yaxes(title="RELPOS", gridcolor="#edf0f4")
        fig.update_xaxes(title="", gridcolor="#edf0f4")
        st.plotly_chart(apply_light_layout(fig, 350), width="stretch", config={"displayModeBar": False})


def main():
    st.markdown(
        """
        <div class='hero'>
          <div class='hero-title'>市场温度与行业拥挤度</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if not DATA_DIR.exists():
        st.error(f"未找到底稿目录：{DATA_DIR}")
        st.stop()

    temperature_tab, industry_tab = st.tabs(["指数温度计", "行业拥挤度"])
    with temperature_tab:
        datasets = discover_temperature_files()
        if not datasets:
            st.warning("底稿目录中未找到红利温度计文件。")
        else:
            preferred_order = ["沪深300", "中证红利", "红利低波"]
            names = sorted(datasets, key=lambda name: (preferred_order.index(name) if name in preferred_order else 99, name))
            selected_index = st.selectbox("选择指数", names)
            render_temperature(datasets[selected_index])
    with industry_tab:
        dataset = discover_industry_file()
        if dataset is None:
            st.warning("底稿目录中未找到 crowding_panel 文件。")
        else:
            render_industry(dataset)
            with st.expander("数据来源"):
                st.code(dataset["file_name"])


if __name__ == "__main__":
    main()
