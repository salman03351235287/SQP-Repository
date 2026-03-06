"""
SQP Intelligence Dashboard
---------------------------
Run locally:  streamlit run sqp_dashboard.py
Deploy free:  https://streamlit.io/cloud  (see README below)

Supports: up to 12 weekly GB_Search_query_performance_Brand_view_Simple_Week_*.csv files
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import re
from datetime import datetime
import io

# ── Page config ────────────────────────────────────────────────────
st.set_page_config(
    page_title="SQP Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ─────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&display=swap');
  .main { background: #080b12; }
  .block-container { padding: 1.5rem 2rem; max-width: 1500px; }
  h1 { font-family: 'Syne', sans-serif !important; color: #22d3ee !important; }
  .metric-card {
    background: #131720; border: 1px solid #1d2438; border-radius: 12px;
    padding: 16px 20px; position: relative; overflow: hidden;
  }
  .metric-card::before {
    content: ''; position: absolute; top: 0; left: 0; right: 0;
    height: 2px; border-radius: 12px 12px 0 0;
  }
  .kpi-val { font-size: 2rem; font-weight: 800; font-family: 'Syne', sans-serif; }
  div[data-testid="metric-container"] { background: #131720; border: 1px solid #1d2438; border-radius: 10px; padding: 12px; }
  .stDataFrame { background: #131720 !important; }
  [data-testid="stExpander"] { background: #131720; border: 1px solid #1d2438; border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

# ── Colours ────────────────────────────────────────────────────────
COLORS = {
    "imp": "#22d3ee",
    "clk": "#a78bfa",
    "pur": "#fb923c",
    "vol": "#34d399",
    "green": "#10b981",
    "red": "#f87171",
    "bg": "#080b12",
    "card": "#131720",
    "border": "#1d2438",
}

# ── CSV parser ─────────────────────────────────────────────────────
def parse_sqp_csv(uploaded_file) -> dict | None:
    """Parse an Amazon SQP Brand-view CSV and return a structured dict."""
    try:
        raw = uploaded_file.read().decode("utf-8-sig")
        uploaded_file.seek(0)
    except Exception:
        return None

    lines = raw.split("\n")

    # Line 0: metadata  →  extract week label + end-date
    meta = lines[0]
    m = re.search(r'Select week=\["(Week \d+) \| ([\d-]+) - ([\d-]+)', meta)
    if not m:
        return None

    week_label = m.group(1)                      # "Week 9"
    week_num   = int(week_label.replace("Week ", ""))
    date_end   = m.group(3)                      # "2026-02-28"
    week_year  = int(date_end.split("-")[0])     # 2026
    sort_key   = datetime.strptime(date_end, "%Y-%m-%d")  # real calendar date
    week_short = f"W{week_num} '{str(week_year)[2:]}"     # "W9 '26"

    # Find header row
    header_idx = next((i for i, l in enumerate(lines) if l.startswith('"Search Query"')), None)
    if header_idx is None:
        return None

    # Parse into DataFrame
    csv_body = "\n".join(lines[header_idx:])
    df = pd.read_csv(io.StringIO(csv_body), dtype=str)
    df.columns = df.columns.str.strip()

    # Coerce numeric columns
    numeric_cols = [c for c in df.columns if c != "Search Query"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["_week"]      = week_short
    df["_week_full"] = week_label
    df["_week_year"] = week_year
    df["_sort_key"]  = sort_key

    return {
        "week_label": week_label,
        "week_short": week_short,
        "week_num":   week_num,
        "week_year":  week_year,
        "week_date":  date_end,
        "sort_key":   sort_key,
        "df":         df,
    }

# ── Helpers ────────────────────────────────────────────────────────
def safe_col(df, col, default=0):
    return df[col] if col in df.columns else pd.Series([default] * len(df))

def agg_share(week, total_col, brand_col):
    df = week["df"]
    t = safe_col(df, total_col).sum()
    b = safe_col(df, brand_col).sum()
    return round(b / t * 100, 2) if t > 0 else 0.0

def week_kpis(week):
    return {
        "imp": agg_share(week, "Impressions: Total Count", "Impressions: Brand Count"),
        "clk": agg_share(week, "Clicks: Total Count",      "Clicks: Brand Count"),
        "pur": agg_share(week, "Purchases: Total Count",   "Purchases: Brand Count"),
        "vol": safe_col(week["df"], "Search Query Volume").sum(),
    }

def fmt_delta(val, unit="%"):
    if val is None:
        return "–"
    sign = "+" if val > 0 else ""
    if unit == "%":
        return f"{sign}{val:.1f}pp"
    else:
        return f"{sign}{int(val):,}"

def delta_color(val):
    if val is None or val == 0:
        return "normal"
    return "normal" if val > 0 else "inverse"

# ── Sparkline (Plotly) ─────────────────────────────────────────────
def make_sparkline(values, color, height=60):
    fig = go.Figure()
    x = list(range(len(values)))
    fig.add_trace(go.Scatter(
        x=x, y=values, mode="lines+markers",
        line=dict(color=color, width=2),
        marker=dict(size=[4] * (len(values) - 1) + [7],
                    color=[color] * (len(values) - 1) + [COLORS["green"] if values[-1] >= values[-2] else COLORS["red"]]),
        fill="tozeroy",
        fillcolor=f"rgba({int(color[1:3],16)},{int(color[3:5],16)},{int(color[5:7],16)},0.12)",
    ))
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        showlegend=False,
    )
    return fig

# ── WoW detail chart ───────────────────────────────────────────────
def make_wow_chart(kw_history: pd.DataFrame, chart_type="share"):
    weeks = kw_history["_week"].tolist()

    if chart_type == "share":
        fig = go.Figure()
        for key, label, color in [
            ("Impressions: Brand Share %", "Imp Share", COLORS["imp"]),
            ("Clicks: Brand Share %",       "Clk Share", COLORS["clk"]),
            ("Purchases: Brand Share %",    "Pur Share", COLORS["pur"]),
        ]:
            vals = safe_col(kw_history, key).tolist()
            fig.add_trace(go.Scatter(x=weeks, y=vals, name=label, mode="lines+markers",
                                     line=dict(color=color, width=2), marker=dict(size=5)))
        fig.update_layout(yaxis_ticksuffix="%", title="Brand Share % WoW")

    elif chart_type == "volume":
        vals = safe_col(kw_history, "Search Query Volume").tolist()
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=weeks, y=vals, name="SQ Volume", mode="lines+markers",
            line=dict(color=COLORS["vol"], width=2), marker=dict(size=5),
            fill="tozeroy",
            fillcolor=f"rgba(52,211,153,0.15)",
        ))
        fig.update_layout(title="Search Query Volume WoW")

    elif chart_type == "counts":
        fig = go.Figure()
        for key, label, color in [
            ("Impressions: Brand Count", "Impressions", COLORS["imp"]),
            ("Clicks: Brand Count",      "Clicks",      COLORS["clk"]),
            ("Purchases: Brand Count",   "Purchases",   COLORS["pur"]),
        ]:
            vals = safe_col(kw_history, key).tolist()
            fig.add_trace(go.Bar(x=weeks, y=vals, name=label, marker_color=color, opacity=0.85))
        fig.update_layout(barmode="group", title="Brand Counts WoW")

    fig.update_layout(
        height=240,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0e1118",
        font=dict(color="#94a3b8", size=11),
        margin=dict(l=0, r=0, t=32, b=0),
        legend=dict(orientation="h", y=-0.15, font=dict(size=10)),
        xaxis=dict(gridcolor="#1d2438", tickfont=dict(size=10)),
        yaxis=dict(gridcolor="#1d2438", tickfont=dict(size=10)),
    )
    return fig

# ── Session state ──────────────────────────────────────────────────
if "all_weeks" not in st.session_state:
    st.session_state.all_weeks = []

# ── Header ─────────────────────────────────────────────────────────
st.markdown("# 📊 SQP Intelligence")
st.markdown("<p style='color:#64748b;margin-top:-12px;font-size:13px'>Search Query Performance · Brand View</p>", unsafe_allow_html=True)

# ── File upload ────────────────────────────────────────────────────
uploaded = st.file_uploader(
    "Upload weekly SQP CSV files (up to 12 weeks)",
    type="csv",
    accept_multiple_files=True,
    help="GB_Search_query_performance_Brand_view_Simple_Week_*.csv",
)

if uploaded:
    new_weeks = []
    for f in uploaded:
        parsed = parse_sqp_csv(f)
        if parsed:
            exists = any(w["week_label"] == parsed["week_label"] for w in st.session_state.all_weeks)
            if not exists:
                new_weeks.append(parsed)

    if new_weeks:
        st.session_state.all_weeks.extend(new_weeks)
        # KEY: sort by real calendar date — Week 50/2025 before Week 1/2026
        st.session_state.all_weeks.sort(key=lambda w: w["sort_key"])
        st.session_state.all_weeks = st.session_state.all_weeks[-12:]  # keep max 12

if st.session_state.all_weeks:
    col_reset, col_info = st.columns([1, 5])
    with col_reset:
        if st.button("🗑 Clear all weeks"):
            st.session_state.all_weeks = []
            st.rerun()
    with col_info:
        pills = " → ".join(
            f"**{w['week_short']}**" if i == len(st.session_state.all_weeks) - 1 else w["week_short"]
            for i, w in enumerate(st.session_state.all_weeks)
        )
        st.markdown(f"<p style='color:#64748b;font-size:12px;padding-top:8px'>Loaded: {pills}</p>", unsafe_allow_html=True)

# ── Main dashboard ─────────────────────────────────────────────────
if not st.session_state.all_weeks:
    st.info("⬆️ Upload one or more SQP CSV files to get started. Supports up to 12 weeks of WoW comparison.")
    st.stop()

all_weeks  = st.session_state.all_weeks
latest     = all_weeks[-1]
prev       = all_weeks[-2] if len(all_weeks) >= 2 else None
trend_data = [week_kpis(w) for w in all_weeks]
week_labels = [w["week_short"] for w in all_weeks]

latest_kpis = trend_data[-1]
prev_kpis   = trend_data[-2] if prev else None

# ── KPI Summary Cards ──────────────────────────────────────────────
st.markdown("---")
c1, c2, c3, c4 = st.columns(4)

def render_kpi_card(col, label, key, color, suffix="", fmt_fn=None):
    val  = latest_kpis[key]
    dval = (val - prev_kpis[key]) if prev_kpis else None
    spark_vals = [t[key] for t in trend_data]
    display = fmt_fn(val) if fmt_fn else f"{val:.1f}{suffix}"

    with col:
        st.metric(
            label=f"{'🔵' if key=='imp' else '🟣' if key=='clk' else '🟠' if key=='pur' else '🟢'} {label}",
            value=display,
            delta=fmt_delta(dval, unit=suffix if suffix else "n") if dval is not None else None,
        )
        if len(spark_vals) >= 2:
            st.plotly_chart(make_sparkline(spark_vals, color), use_container_width=True, config={"displayModeBar": False})

render_kpi_card(c1, "Impression Share", "imp", COLORS["imp"], suffix="%")
render_kpi_card(c2, "Click Share",      "clk", COLORS["clk"], suffix="%")
render_kpi_card(c3, "Purchase Share",   "pur", COLORS["pur"], suffix="%")
render_kpi_card(c4, "Search Volume",    "vol", COLORS["vol"], fmt_fn=lambda v: f"{int(v):,}")

# ── Aggregate WoW Trend Charts ────────────────────────────────────
st.markdown("---")
st.subheader("📈 Aggregate WoW Trends")

trend_col1, trend_col2 = st.columns(2)

with trend_col1:
    fig_share = go.Figure()
    for key, label, color in [("imp","Imp Share",COLORS["imp"]),("clk","Clk Share",COLORS["clk"]),("pur","Pur Share",COLORS["pur"])]:
        fig_share.add_trace(go.Scatter(
            x=week_labels, y=[t[key] for t in trend_data],
            name=label, mode="lines+markers",
            line=dict(color=color, width=2.5), marker=dict(size=6),
        ))
    fig_share.update_layout(
        title="Brand Share % — Week over Week", height=280,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#0e1118",
        font=dict(color="#94a3b8", size=11), yaxis_ticksuffix="%",
        margin=dict(l=0, r=0, t=36, b=0),
        xaxis=dict(gridcolor="#1d2438"), yaxis=dict(gridcolor="#1d2438"),
        legend=dict(orientation="h", y=-0.18),
    )
    st.plotly_chart(fig_share, use_container_width=True, config={"displayModeBar": False})

with trend_col2:
    vol_vals = [t["vol"] for t in trend_data]
    fig_vol = go.Figure()
    fig_vol.add_trace(go.Scatter(
        x=week_labels, y=vol_vals, name="SQ Volume", mode="lines+markers",
        line=dict(color=COLORS["vol"], width=2.5), marker=dict(size=6),
        fill="tozeroy", fillcolor="rgba(52,211,153,0.12)",
    ))
    # WoW delta annotation
    if len(vol_vals) >= 2:
        d = vol_vals[-1] - vol_vals[-2]
        pct_chg = d / vol_vals[-2] * 100 if vol_vals[-2] else 0
        fig_vol.add_annotation(
            x=week_labels[-1], y=vol_vals[-1],
            text=f"WoW: {'+'if d>=0 else ''}{int(d):,} ({pct_chg:+.1f}%)",
            showarrow=True, arrowhead=2, font=dict(color=COLORS["green"] if d >= 0 else COLORS["red"], size=11),
            bgcolor="#131720", bordercolor=COLORS["border"],
        )
    fig_vol.update_layout(
        title="Total Search Query Volume — Week over Week", height=280,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#0e1118",
        font=dict(color="#94a3b8", size=11),
        margin=dict(l=0, r=0, t=36, b=0),
        xaxis=dict(gridcolor="#1d2438"), yaxis=dict(gridcolor="#1d2438"),
        showlegend=False,
    )
    st.plotly_chart(fig_vol, use_container_width=True, config={"displayModeBar": False})

# ── Keyword Table ──────────────────────────────────────────────────
st.markdown("---")
st.subheader(f"🔍 Keywords — {latest['week_short']}  ·  {len(latest['df'])} terms")

# Search filter
search_term = st.text_input("Filter keywords", placeholder="Type to filter...", label_visibility="collapsed")

# Sort controls
sort_options = {
    "Impression Share %":  "Impressions: Brand Share %",
    "Click Share %":       "Clicks: Brand Share %",
    "Purchase Share %":    "Purchases: Brand Share %",
    "Search Query Volume": "Search Query Volume",
    "Search Query Score":  "Search Query Score",
}
sort_col1, sort_col2 = st.columns([2, 1])
with sort_col1:
    sort_by = st.selectbox("Sort by", list(sort_options.keys()), label_visibility="collapsed")
with sort_col2:
    sort_asc = st.checkbox("Ascending", value=False)

# Build display dataframe from latest week
df_latest = latest["df"].copy()
df_prev   = prev["df"].copy() if prev else None

if search_term:
    df_latest = df_latest[df_latest["Search Query"].str.contains(search_term, case=False, na=False)]

sort_field = sort_options[sort_by]
if sort_field in df_latest.columns:
    df_latest = df_latest.sort_values(sort_field, ascending=sort_asc)

# Build per-keyword history map for sparklines
all_dfs   = [w["df"].set_index("Search Query") for w in all_weeks]
kw_history = {}
for kw in df_latest["Search Query"].tolist():
    rows = []
    for w_df in all_dfs:
        if kw in w_df.index:
            rows.append(w_df.loc[kw])
        else:
            rows.append(pd.Series(dtype=float))
    kw_history[kw] = pd.DataFrame(rows)
    kw_history[kw]["_week"] = week_labels

# ── Per-keyword expandable rows ────────────────────────────────────
PAGE_SIZE = 20
if "kw_page" not in st.session_state:
    st.session_state.kw_page = 0

total_kws = len(df_latest)
total_pages = (total_kws + PAGE_SIZE - 1) // PAGE_SIZE
page = min(st.session_state.kw_page, max(0, total_pages - 1))

kw_page_df = df_latest.iloc[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]

# Header row
hcols = st.columns([3, 1.5, 1.5, 1.5, 1.5, 1.5])
for col, label in zip(hcols, ["Keyword", "SQ Volume", "Imp Share", "Click Share", "Pur Share", "Score"]):
    col.markdown(f"<p style='color:#64748b;font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:1px;margin:0'>{label}</p>", unsafe_allow_html=True)

st.markdown("<hr style='margin:4px 0;border-color:#1d2438'>", unsafe_allow_html=True)

for _, row in kw_page_df.iterrows():
    kw = row["Search Query"]

    # Latest values
    imp  = float(row.get("Impressions: Brand Share %", 0))
    clk  = float(row.get("Clicks: Brand Share %",      0))
    pur  = float(row.get("Purchases: Brand Share %",   0))
    vol  = int(row.get("Search Query Volume",          0))
    score = row.get("Search Query Score", "–")

    # Prev values for WoW delta
    prev_row = None
    if df_prev is not None:
        match = df_prev[df_prev["Search Query"] == kw]
        if not match.empty:
            prev_row = match.iloc[0]

    p_imp = float(prev_row.get("Impressions: Brand Share %", 0)) if prev_row is not None else None
    p_clk = float(prev_row.get("Clicks: Brand Share %",      0)) if prev_row is not None else None
    p_pur = float(prev_row.get("Purchases: Brand Share %",   0)) if prev_row is not None else None
    p_vol = int(prev_row.get("Search Query Volume",          0)) if prev_row is not None else None

    # Sparkline data for each KPI
    hist = kw_history.get(kw, pd.DataFrame())
    sp_imp = [float(r) for r in hist.get("Impressions: Brand Share %", pd.Series([0])).fillna(0)] if not hist.empty else [0]
    sp_clk = [float(r) for r in hist.get("Clicks: Brand Share %",      pd.Series([0])).fillna(0)] if not hist.empty else [0]
    sp_pur = [float(r) for r in hist.get("Purchases: Brand Share %",   pd.Series([0])).fillna(0)] if not hist.empty else [0]
    sp_vol = [float(r) for r in hist.get("Search Query Volume",        pd.Series([0])).fillna(0)] if not hist.empty else [0]

    # Expandable keyword row
    with st.expander(f"**{kw}**  ·  Score: {score}  ·  Vol: {vol:,}  ·  Imp: {imp:.1f}%  ·  Clk: {clk:.1f}%  ·  Pur: {pur:.1f}%"):

        # Mini summary strip with sparklines
        r1, r2, r3, r4 = st.columns(4)

        def kpi_mini(col, label, val, prev_val, spark_vals, color, is_pct=True):
            d = (val - prev_val) if prev_val is not None else None
            suffix = "%" if is_pct else ""
            col.metric(
                label=label,
                value=f"{val:.1f}{suffix}" if is_pct else f"{int(val):,}",
                delta=fmt_delta(d, unit="%" if is_pct else "n") if d is not None else None,
            )
            if len(spark_vals) >= 2:
                col.plotly_chart(make_sparkline(spark_vals, color, height=50), use_container_width=True, config={"displayModeBar": False})

        kpi_mini(r1, "🔵 Imp Share",   imp, p_imp, sp_imp, COLORS["imp"])
        kpi_mini(r2, "🟣 Click Share", clk, p_clk, sp_clk, COLORS["clk"])
        kpi_mini(r3, "🟠 Pur Share",   pur, p_pur, sp_pur, COLORS["pur"])
        kpi_mini(r4, "🟢 SQ Volume",   vol, p_vol, sp_vol, COLORS["vol"], is_pct=False)

        # Chart tabs
        tab_share, tab_vol, tab_counts, tab_table = st.tabs(["📈 Brand Share %", "📊 Search Volume", "📦 Brand Counts", "📋 WoW Table"])

        hist_for_chart = hist.copy()
        hist_for_chart["_week"] = week_labels

        with tab_share:
            if not hist.empty:
                st.plotly_chart(make_wow_chart(hist_for_chart, "share"), use_container_width=True, config={"displayModeBar": False})

        with tab_vol:
            if not hist.empty:
                st.plotly_chart(make_wow_chart(hist_for_chart, "volume"), use_container_width=True, config={"displayModeBar": False})

        with tab_counts:
            if not hist.empty:
                st.plotly_chart(make_wow_chart(hist_for_chart, "counts"), use_container_width=True, config={"displayModeBar": False})

        with tab_table:
            table_rows = []
            for i, w in enumerate(all_weeks):
                wdf = w["df"]
                match = wdf[wdf["Search Query"] == kw]
                if match.empty:
                    continue
                r = match.iloc[0]
                prev_r = None
                if i > 0:
                    pdf = all_weeks[i - 1]["df"]
                    pm  = pdf[pdf["Search Query"] == kw]
                    prev_r = pm.iloc[0] if not pm.empty else None

                row_data = {
                    "Week":      w["week_short"],
                    "SQ Vol":    f"{int(r.get('Search Query Volume', 0)):,}",
                    "Δ Vol":     fmt_delta(int(r.get("Search Query Volume",0)) - int(prev_r.get("Search Query Volume",0)), "n") if prev_r is not None else "–",
                    "Imp %":     f"{float(r.get('Impressions: Brand Share %', 0)):.1f}%",
                    "Δ Imp":     fmt_delta(float(r.get("Impressions: Brand Share %",0)) - float(prev_r.get("Impressions: Brand Share %",0))) if prev_r is not None else "–",
                    "Clk %":     f"{float(r.get('Clicks: Brand Share %', 0)):.1f}%",
                    "Δ Clk":     fmt_delta(float(r.get("Clicks: Brand Share %",0)) - float(prev_r.get("Clicks: Brand Share %",0))) if prev_r is not None else "–",
                    "Pur %":     f"{float(r.get('Purchases: Brand Share %', 0)):.1f}%",
                    "Δ Pur":     fmt_delta(float(r.get("Purchases: Brand Share %",0)) - float(prev_r.get("Purchases: Brand Share %",0))) if prev_r is not None else "–",
                }
                table_rows.append(row_data)

            if table_rows:
                st.dataframe(pd.DataFrame(table_rows), hide_index=True, use_container_width=True)

# ── Pagination ─────────────────────────────────────────────────────
if total_pages > 1:
    st.markdown("---")
    p_cols = st.columns([1, 3, 1])
    with p_cols[0]:
        if st.button("← Prev") and page > 0:
            st.session_state.kw_page = page - 1
            st.rerun()
    with p_cols[1]:
        st.markdown(f"<p style='text-align:center;color:#64748b;font-size:12px'>Page {page+1} of {total_pages} · {total_kws} keywords</p>", unsafe_allow_html=True)
    with p_cols[2]:
        if st.button("Next →") and page < total_pages - 1:
            st.session_state.kw_page = page + 1
            st.rerun()
