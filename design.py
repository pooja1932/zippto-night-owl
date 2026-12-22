"""Presentation and formatting helpers shared by all seven Streamlit pages."""
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

MINT, BLUE, RED, GOLD = '#65DECA', '#8EA9FF', '#FF9092', '#F7C777'
# Backwards-compatible aliases used by existing pages.
mint, blue, red, gold = MINT, BLUE, RED, GOLD

LINKS = [
    ('app.py', 'Overview', 'dashboard'),
    ('pages/3_Unit_Economics.py', 'Unit economics', 'payments'),
    ('pages/1_Experiment.py', 'Experiment', 'science'),
    ('pages/4_Daytime_Behaviour.py', 'Daytime behaviour', 'groups'),
    ('pages/5_Night_Forecast.py', 'Night forecast', 'timeline'),
    ('pages/2_Data_Quality.py', 'Data quality', 'fact_check'),
    ('pages/6_Ask_the_Data.py', 'Ask the data', 'forum'),
]
links = LINKS


def _indian_int(value: int) -> str:
    s = str(abs(int(value)))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.append(head[-2:])
        head = head[:-2]
    if head:
        groups.append(head)
    return ','.join(reversed(groups)) + ',' + tail


def inr(value, decimals: int = 2, signed: bool = False) -> str:
    """Format a number using Indian rupee grouping and typographic minus."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return '—'
    num_val = float(value)
    rounded = round(num_val, decimals)
    if rounded == 0:
        sign = ''
    elif rounded < 0:
        sign = '−'
    else:
        sign = '+' if signed else ''
    abs_val = abs(rounded)
    if decimals == 0:
        return f'{sign}₹{_indian_int(int(round(abs_val)))}'
    formatted = f'{abs_val:.{decimals}f}'
    whole, frac = formatted.split('.')
    return f'{sign}₹{_indian_int(int(whole))}.{frac}'


def pct(value, decimals: int = 2, signed: bool = False) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return '—'
    num_val = float(value)
    rounded = round(num_val, decimals)
    if rounded == 0:
        return f'{0:.{decimals}f}%'
    sign = '−' if rounded < 0 else ('+' if signed else '')
    return f'{sign}{abs(rounded):.{decimals}f}%'


def num(value, decimals: int = 0) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return '—'
    if decimals == 0:
        return f'{int(round(float(value))):,}'
    return f'{float(value):,.{decimals}f}'


def _css() -> str:
    return """<style>
    html, body, [data-testid="stAppViewContainer"] {
        overflow-x: clip;
    }
    .stMainBlockContainer {
        max-width: 1420px;
        padding-top: 3.4rem;
        padding-left: 2rem;
        padding-right: 2rem;
        padding-bottom: 3rem;
    }
    /* Sidebar sizing ONLY when expanded (stExpandSidebarButton is absent) */
    [data-testid="stSidebar"] {
        background: #101b2e;
        border-right: 1px solid #223451;
    }
    [data-testid="stAppViewContainer"]:not(:has([data-testid="stExpandSidebarButton"])) [data-testid="stSidebar"] {
        width: 262px !important;
        min-width: 262px !important;
        max-width: 262px !important;
    }
    [data-testid="stAppViewContainer"]:has([data-testid="stExpandSidebarButton"]) [data-testid="stSidebar"] {
        width: 0 !important;
        min-width: 0 !important;
        max-width: 0 !important;
        margin-left: 0 !important;
        transform: translateX(-100%) !important;
        overflow: hidden !important;
        border-right: none !important;
        box-shadow: none !important;
        pointer-events: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        padding: 1.05rem 0.85rem 1.35rem;
    }
    [data-testid="stSidebar"] .stVerticalBlock {
        gap: 0.3rem;
    }
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {
        border-radius: 8px;
        padding: 0.42rem 0.55rem;
        white-space: nowrap;
    }
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] p {
        font-size: 0.9rem;
        color: #d8e4f5;
        white-space: nowrap;
    }
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover {
        background: #182945;
    }
    [data-testid="stSidebar"] .stDownloadButton button {
        padding: 0.4rem 0.65rem;
        font-size: 0.82rem;
    }
    [data-testid="stSidebar"] .stDownloadButton button p {
        font-size: 0.82rem !important;
        white-space: nowrap !important;
    }
    .brand {
        display: flex;
        align-items: center;
        gap: 0.48rem;
        font-size: 1.12rem;
        font-weight: 700;
        letter-spacing: -0.03em;
        color: #edf3fc;
        white-space: nowrap;
        margin: 0.1rem 0 0.7rem;
        padding: 0 0.1rem;
        line-height: 1.2;
    }
    .brand span {
        color: #65deca;
        font-size: 1.35rem;
        line-height: 1;
        flex-shrink: 0;
    }
    .section {
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.13em;
        color: #a7bedc;
        margin: 0.85rem 0 0.2rem;
        padding: 0 0.65rem;
        white-space: nowrap;
    }
    /* Headings & contrast */
    h1, h2, h3 {
        letter-spacing: -0.03em;
        overflow-wrap: anywhere;
    }
    h1 {
        font-size: clamp(1.65rem, 2.8vw, 2.45rem) !important;
        line-height: 1.18 !important;
    }
    h2 {
        font-size: clamp(1.25rem, 2vw, 1.6rem) !important;
    }
    h3 {
        font-size: clamp(1.05rem, 1.5vw, 1.25rem) !important;
    }
    [data-testid="stCaptionContainer"] p,
    [data-testid="stCaptionContainer"],
    .stCaption p {
        color: #c2d2e8 !important;
        line-height: 1.45;
    }
    /* Responsive KPI cards */
    [data-testid="stMetric"] {
        min-height: 104px;
        height: 100%;
        padding: 14px 16px;
        border: 1px solid #2a3b54;
        border-radius: 14px;
        background: linear-gradient(125deg, #172740, #121e32);
        overflow: hidden;
    }
    [data-testid="stMetricLabel"] p {
        color: #c5d5eb !important;
        font-size: 0.86rem !important;
        white-space: normal !important;
        overflow-wrap: anywhere;
        line-height: 1.3 !important;
    }
    [data-testid="stMetricValue"] {
        font-size: clamp(1.25rem, 1.9vw, 1.95rem) !important;
        font-weight: 600 !important;
        letter-spacing: -0.03em !important;
        line-height: 1.2 !important;
        white-space: normal !important;
        overflow-wrap: anywhere;
    }
    /* Ensure buttons never truncate or clip text */
    .stButton button,
    .stDownloadButton button {
        white-space: normal !important;
        height: auto !important;
        min-height: 2.45rem;
        line-height: 1.3 !important;
        text-align: center;
    }
    .stButton button p,
    .stDownloadButton button p {
        white-space: normal !important;
        overflow-wrap: break-word;
        text-overflow: unset !important;
        overflow: visible !important;
        line-height: 1.35 !important;
        font-size: 0.89rem;
    }
    /* Callout cards */
    .decision {
        padding: 14px 18px;
        margin: 0.45rem 0 1rem;
        background: linear-gradient(100deg, #162f36, #122039);
        border-left: 3px solid #65deca;
        border-radius: 4px 14px 14px 4px;
        color: #e1eef9;
        line-height: 1.55;
        overflow-wrap: break-word;
    }
    .decision b {
        color: #80ebd8;
    }
    .chat-welcome {
        padding: 16px 20px;
        margin: 0.5rem 0 1rem;
        background: linear-gradient(120deg, #14263f, #112232);
        border: 1px solid #28405f;
        border-radius: 14px;
        color: #e2edf9;
        line-height: 1.55;
    }
    .chat-welcome-title {
        font-size: 1.05rem;
        font-weight: 600;
        color: #7eead8;
        margin-bottom: 0.3rem;
    }
    .chat-meta {
        display: inline-block;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        color: #8ce9d8;
        background: rgba(101, 222, 202, 0.1);
        border: 1px solid rgba(101, 222, 202, 0.28);
        border-radius: 999px;
        padding: 0.18rem 0.65rem;
        margin-bottom: 0.5rem;
    }
    .chat-answer {
        font-size: 0.98rem;
        color: #edf3fc;
        line-height: 1.58;
        margin: 0.15rem 0 0.65rem;
    }
    /* Chat alignment & readability */
    [data-testid="stChatMessage"] {
        border: 1px solid #22344f;
        border-radius: 12px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
        background: #101b2e;
    }
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        background: #162943;
        border-color: #2d4669;
    }
    /* Charts stay within their container */
    [data-testid="stPlotlyChart"],
    .js-plotly-plot,
    .plot-container {
        max-width: 100% !important;
        overflow: hidden;
    }
    /* Tablet & narrow desktop: 769px - 1024px */
    @media (max-width: 1024px) {
        .stMainBlockContainer {
            padding-top: 3.1rem;
            padding-left: 1.15rem;
            padding-right: 1.15rem;
        }
        [data-testid="stAppViewContainer"]:not(:has([data-testid="stExpandSidebarButton"])) [data-testid="stSidebar"] {
            width: 246px !important;
            min-width: 246px !important;
            max-width: 246px !important;
        }
        [data-testid="stAppViewContainer"]:has([data-testid="stExpandSidebarButton"]) [data-testid="stSidebar"] {
            width: 0 !important;
            min-width: 0 !important;
            max-width: 0 !important;
            margin-left: 0 !important;
            transform: translateX(-100%) !important;
            overflow: hidden !important;
            border-right: none !important;
            box-shadow: none !important;
            pointer-events: none !important;
        }
        [data-testid="stMetric"] {
            min-height: 94px;
            padding: 12px 13px;
        }
        [data-testid="stMetricValue"] {
            font-size: clamp(1.08rem, 1.75vw, 1.65rem) !important;
        }
        [data-testid="stHorizontalBlock"]:has([data-testid="stSelectbox"]) {
            flex-wrap: wrap !important;
            gap: 0.65rem !important;
        }
        [data-testid="stHorizontalBlock"]:has([data-testid="stSelectbox"]) > [data-testid="stColumn"] {
            flex: 1 1 calc(50% - 0.65rem) !important;
            min-width: calc(50% - 0.65rem) !important;
        }
    }
    /* Mobile: <= 768px */
    @media (max-width: 768px) {
        .stMainBlockContainer {
            padding-top: 3rem;
            padding-left: 0.85rem;
            padding-right: 0.85rem;
            padding-bottom: 2.2rem;
        }
        [data-testid="stAppViewContainer"]:not(:has([data-testid="stExpandSidebarButton"])) [data-testid="stSidebar"] {
            width: min(264px, 84vw) !important;
            min-width: min(264px, 84vw) !important;
            max-width: 84vw !important;
            box-shadow: 0 12px 36px rgba(0, 0, 0, 0.55);
        }
        [data-testid="stAppViewContainer"]:has([data-testid="stExpandSidebarButton"]) [data-testid="stSidebar"] {
            width: 0 !important;
            min-width: 0 !important;
            max-width: 0 !important;
            margin-left: 0 !important;
            transform: translateX(-100%) !important;
            overflow: hidden !important;
            border-right: none !important;
            box-shadow: none !important;
            pointer-events: none !important;
        }
        [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
            gap: 0.65rem !important;
        }
        [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
        [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"],
        [data-testid="stHorizontalBlock"]:has([data-testid="stSelectbox"]) > [data-testid="stColumn"] {
            flex: 1 1 100% !important;
            min-width: 100% !important;
            width: 100% !important;
        }
        [data-testid="stMetric"] {
            min-height: 86px;
            padding: 12px 14px;
        }
        .decision {
            padding: 12px 14px;
            font-size: 0.93rem;
        }
        .chat-welcome {
            padding: 13px 15px;
            font-size: 0.92rem;
        }
        [data-testid="stChatMessage"] {
            padding: 0.7rem 0.8rem;
        }
    }
    /* Compact navigation expander visibility: hidden on desktop, shown on mobile/tablet only when sidebar is collapsed via native toggle */
    .mobile-nav-hint {
        display: none;
    }
    @media (max-width: 768px) {
        .mobile-nav-hint {
            display: block;
            font-size: 0.78rem;
            color: #b7c9e2;
            margin-bottom: 0.45rem;
        }
    }
    </style>"""


def shell() -> None:
    st.markdown(_css(), unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(
            '<div class="brand"><span>◐</span>Zippto / Night Owl</div>',
            unsafe_allow_html=True,
        )
        for i, (path, label, icon) in enumerate(LINKS):
            if i in (0, 3, 5):
                heading = {0: 'PERFORMANCE', 3: 'GROWTH', 5: 'DATA EXPLORER'}[i]
                st.markdown(f'<div class="section">{heading}</div>', unsafe_allow_html=True)
            if Path(path).exists():
                st.page_link(path, label=label, icon=f':material/{icon}:')
        st.divider()
        st.caption("Launch period · 28 Sep – 22 Nov 2026\n\nNight · 00:00 to before 04:00 IST")

        folder = Path(__file__).resolve().parent / 'reports'
        for name, title in [
            ('CFO-memo.pdf', 'CFO memo · PDF'),
            ('Night-Owl-report.pdf', 'Full report · PDF'),
            ('Zippto-answers.md', '12 answers & SQL · MD'),
        ]:
            file = folder / name
            if file.exists():
                st.download_button(title, file.read_bytes(), file_name=name, width='stretch')


def draw(fig: go.Figure, height: int = 310, tick_angle: int = 0, key: str | None = None) -> None:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=12, t=28, b=16),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cddbf0', size=12),
        legend=dict(orientation='h', y=1.06, yanchor='bottom', x=0),
        hovermode='x unified',
        bargap=0.35,
    )
    fig.update_yaxes(gridcolor='#25354d', zerolinecolor='#7890af', automargin=True)
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        type='category',
        tickangle=tick_angle,
    )
    st.plotly_chart(fig, theme=None, config={'displayModeBar': False}, width='stretch', key=key)


def bars(
    frame: pd.DataFrame,
    mode: str = 'group',
    lines: bool = False,
    height: int = 310,
    key: str | None = None,
) -> None:
    fig = go.Figure()
    palette = [BLUE, MINT, GOLD, RED]
    for i, name in enumerate(frame.columns):
        color = {'Day': BLUE, 'Night': MINT, 'Observed': BLUE, 'Forecast': GOLD}.get(
            name, palette[i % len(palette)]
        )
        args = dict(x=list(frame.index), y=frame[name].tolist(), name=name)
        if lines:
            fig.add_scatter(**args, mode='lines+markers', line=dict(color=color, width=2.5))
        else:
            fig.add_bar(**args, marker_color=color, marker_cornerradius=4)
    fig.update_layout(barmode=mode)
    tick_angle = -30 if len(frame.index) >= 8 else 0
    draw(fig, height=height, tick_angle=tick_angle, key=key)


def build_forecast_figure(observed: pd.Series, predicted: pd.Series, height: int = 300) -> go.Figure:
    """Build a stacked observed + forecast bar chart ordered by real datetime."""
    obs = observed.copy()
    obs.index = pd.to_datetime(obs.index)
    pred = predicted.copy()
    pred.index = pd.to_datetime(pred.index)
    combined = pd.concat([
        pd.DataFrame({'Orders': obs.values, 'Period': 'Observed'}, index=obs.index),
        pd.DataFrame({'Orders': pred.values, 'Period': 'Forecast'}, index=pred.index),
    ])
    wide = combined.pivot(columns='Period', values='Orders').sort_index()
    for col in ('Observed', 'Forecast'):
        if col not in wide.columns:
            wide[col] = 0
    labels = wide.index.strftime('%d %b').tolist()
    fig = go.Figure()
    fig.add_bar(
        x=labels,
        y=wide['Observed'].fillna(0).tolist(),
        name='Observed',
        marker_color=BLUE,
        marker_cornerradius=4,
    )
    fig.add_bar(
        x=labels,
        y=wide['Forecast'].fillna(0).tolist(),
        name='Forecast',
        marker_color=GOLD,
        marker_cornerradius=4,
    )
    fig.update_layout(
        barmode='stack',
        height=height,
        margin=dict(l=8, r=12, t=28, b=16),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cddbf0', size=12),
        legend=dict(orientation='h', y=1.06, yanchor='bottom', x=0),
        hovermode='x unified',
        bargap=0.35,
    )
    fig.update_yaxes(gridcolor='#25354d', zerolinecolor='#7890af', automargin=True)
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        type='category',
        categoryorder='array',
        categoryarray=labels,
        tickangle=-30,
    )
    return fig


def waterfall(row) -> None:
    vals = [row.goods_margin, row.fees, -row.rider, -row.packaging, -row.store_cost, row.contribution]
    fig = go.Figure(
        go.Waterfall(
            x=['Goods margin', 'Fees', 'Rider', 'Packaging', 'Store', 'Contribution'],
            measure=['absolute', 'relative', 'relative', 'relative', 'relative', 'total'],
            y=[row.goods_margin, row.fees, -row.rider, -row.packaging, -row.store_cost, 0],
            text=[inr(v, 2) for v in vals],
            textposition='outside',
            connector_line_color='#637997',
            increasing_marker_color=MINT,
            decreasing_marker_color=RED,
            totals_marker_color=BLUE,
        )
    )
    fig.update_yaxes(range=[min(row.contribution, 0) - 28, row.revenue + 30])
    draw(fig, height=355, tick_angle=-15)
