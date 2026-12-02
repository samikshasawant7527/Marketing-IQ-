"""Marketing IQ — Digital Marketing Intelligence Platform."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from analytics import (
    build_financial_timeline,
    build_journey_timeline,
    compare_attribution_models,
    build_validation_report,
    compute_platform_kpis,
    compute_portfolio_kpis,
    filter_sessions_and_touchpoints,
    load_csv_datasets,
    money,
    prepare_datasets,
    safe_div,
    validate_required_columns,
)
from db_connector import (
    check_mongodb_health,
    check_postgres_health,
    get_credential_status,
    load_live_databases,
)
from ui_components import (
    AMBER,
    BLUE,
    CORAL,
    CYAN,
    MINT,
    SKY,
    chart_header,
    hero_banner,
    inject_global_styles,
    insight_card,
    kpi_grid,
    render_bar_chart,
    render_donut_chart,
    render_efficiency_scatter,
    render_funnel_chart,
    render_investment_vs_return,
    render_line_chart,
    render_roas_efficiency_bar,
    render_waterfall_bridge,
    section,
)

# ================================================================
# PAGE CONFIG & GLOBAL STYLING
# ================================================================

st.set_page_config(
    page_title="Marketing IQ | Intelligence Platform",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles()

DATA_DIR = Path(__file__).resolve().parent / "data"
PAGES = [
    "Executive Command Center",
    "Campaign Intelligence",
    "Channel Performance",
    "Customer Journey",
    "Revenue & Refunds",
    "Strategic Recommendations",
    "Data Quality & Lineage",
    "Dataset Explorer",
]


@st.cache_data(show_spinner="Loading and validating the five project datasets...")
def _cached_csv_datasets(folder: str) -> dict[str, pd.DataFrame]:
    return load_csv_datasets(Path(folder))


# ================================================================
# SIDEBAR: NAVIGATION, DATA SOURCE & GLOBAL FILTERS
# ================================================================

with st.sidebar:
    st.markdown("### :material/monitoring: MARKETING IQ")
    st.caption("DIGITAL MARKETING INTELLIGENCE PLATFORM")
    st.divider()

    page = st.radio(
        "WORKSPACE",
        PAGES,
        index=0,
        key="nav_page",
    )

    st.divider()
    st.markdown("#### Data pipeline source")
    source_mode = st.segmented_control(
        "Source mode",
        ["Local CSV exports", "Live DB (read-only)"],
        default="Local CSV exports",
        key="source_mode",
        label_visibility="collapsed",
    )
    if source_mode is None:
        source_mode = "Local CSV exports"

# Load selected source with graceful fallback to CSVs.
active_source_label = "CSV Exports"
db_load_warnings: list[str] = []
raw: dict[str, pd.DataFrame] | None = None

if source_mode == "Live DB (read-only)":
    live_frames, db_load_warnings = load_live_databases()
    if live_frames is not None:
        raw = live_frames
        active_source_label = "Live DB (Neon + MongoDB)"
    else:
        active_source_label = "CSV Fallback"

if raw is None:
    try:
        raw = _cached_csv_datasets(str(DATA_DIR))
    except Exception as exc:
        st.error(f"Could not load the project datasets: {exc}")
        st.info(
            "Keep a folder named **data** beside app.py and place all five CSV files inside it: "
            "campaigns.csv, orders.csv, refunds.csv, sessions.csv, and touchpoints.csv."
        )
        st.stop()

col_errors = validate_required_columns(raw)
if col_errors:
    for err in col_errors:
        st.error(err)
    st.stop()

data = prepare_datasets(raw)
campaigns = data.campaigns
orders = data.orders
refunds = data.refunds
sessions = data.sessions
touchpoints = data.touchpoints
order_analysis = data.order_analysis
customer_activity = data.customer_activity

all_platforms = sorted(campaigns["Platform"].dropna().unique().tolist())
all_campaign_names = sorted(campaigns["Campaign"].dropna().unique().tolist())

with st.sidebar:
    if db_load_warnings:
        st.warning("Live DB unavailable; using local CSV exports.\n\n" + " ".join(db_load_warnings))

    st.divider()
    st.markdown("#### Global analysis filters")

    if "platforms" not in st.session_state:
        st.session_state["platforms"] = list(all_platforms)
    else:
        st.session_state["platforms"] = [p for p in st.session_state["platforms"] if p in all_platforms]

    sel_platforms = st.multiselect(
        "Advertising channels",
        all_platforms,
        key="platforms",
        placeholder="Select one or more channels",
    )

    platform_slice = campaigns[campaigns["Platform"].isin(sel_platforms)]
    campaign_opts = sorted(platform_slice["Campaign"].dropna().unique().tolist())

    if "campaigns" not in st.session_state:
        st.session_state["campaigns"] = list(campaign_opts)
    else:
        valid_c = [c for c in st.session_state["campaigns"] if c in campaign_opts]
        prev_p = st.session_state.get("_prev_platforms")
        if prev_p != sel_platforms and not valid_c and campaign_opts:
            valid_c = list(campaign_opts)
        st.session_state["campaigns"] = valid_c
    st.session_state["_prev_platforms"] = list(sel_platforms)

    sel_campaigns = st.multiselect(
        "Campaigns",
        campaign_opts,
        key="campaigns",
        placeholder="Select one or more campaigns",
    )

    is_filtered = (len(sel_platforms) < len(all_platforms)) or (len(sel_campaigns) < len(campaign_opts))
    if is_filtered:
        if st.button("Reset filters", icon=":material/filter_alt_off:", width="stretch", key="reset_filters"):
            st.session_state["platforms"] = list(all_platforms)
            st.session_state["campaigns"] = sorted(campaigns["Campaign"].dropna().unique().tolist())
            st.rerun()

    st.caption(
        f"Active slice: **{len(sel_campaigns)}/{len(campaigns)}** campaigns · "
        f"**{len(sel_platforms)}/{len(all_platforms)}** channels"
    )
    st.divider()
    st.caption("DATA PIPELINE · PostgreSQL + MongoDB")
    st.caption(
        "Filters apply to campaign-linked analytics. Order and refund totals remain unfiltered "
        "because no reliable order-to-campaign key exists."
    )
    if st.button("Refresh source data", icon=":material/refresh:", width="stretch", key="refresh_data"):
        st.cache_data.clear()
        st.rerun()


# ================================================================
# GLOBAL FILTERED DATASETS & AGGREGATE KPIS
# ================================================================

filtered = platform_slice[platform_slice["Campaign"].isin(sel_campaigns)].copy()
filtered_sessions, filtered_touchpoints = filter_sessions_and_touchpoints(
    campaigns, sessions, touchpoints, sel_platforms, sel_campaigns
)

kpis = compute_portfolio_kpis(filtered)
spend = kpis["spend"]
impressions = kpis["impressions"]
ad_clicks = kpis["ad_clicks"]
ad_orders = kpis["ad_orders"]
ad_revenue = kpis["ad_revenue"]
ctr = kpis["ctr"]
cpc = kpis["cpc"]
cpa = kpis["cpa"]
roas = kpis["roas"]

platform_kpis = compute_platform_kpis(filtered)

# Top hero banner
hero_banner(
    active_source=active_source_label,
    selected_platforms=len(sel_platforms),
    total_platforms=len(all_platforms),
    selected_campaigns=len(filtered),
    total_campaigns=len(campaigns),
)


def _render_empty_filter_state(context_msg: str) -> None:
    st.warning(context_msg, icon=":material/filter_list_off:")
    st.info("Adjust **Advertising channels** or **Campaigns** in the left sidebar, or click **Reset filters**.")


# =====================================================================
# 1. EXECUTIVE COMMAND CENTER
# =====================================================================
if page == "Executive Command Center":
    section(
        "01 / Executive view",
        "Performance at a glance",
        "A decision-first snapshot of the selected campaign portfolio.",
    )
    if filtered.empty:
        _render_empty_filter_state("No campaigns match the current filters. Select at least one channel and campaign.")
    else:
        kpi_grid(
            [
                {"label": "Marketing investment", "value": money(spend), "help": "Sum of selected campaign spend.", "icon": "wallet", "tone": "navy"},
                {"label": "Recorded campaign revenue", "value": money(ad_revenue), "help": "Campaign-level revenue supplied in source data.", "icon": "revenue", "tone": "blue"},
                {"label": "Campaign orders", "value": f"{ad_orders:,.0f}", "help": "Orders reported in campaign data; not an order join.", "icon": "orders", "tone": "teal"},
                {"label": "Return on ad spend", "value": f"{roas:.2f}x" if pd.notna(roas) else "—", "help": "Campaign revenue divided by ad spend; not profit.", "icon": "roas", "tone": "mint"},
            ],
            ncols=4,
            key="exec_kpi_top",
        )
        kpi_grid(
            [
                {"label": "Impressions", "value": f"{impressions:,.0f}", "help": "Total campaign impressions.", "icon": "impressions", "tone": "blue"},
                {"label": "Ad clicks", "value": f"{ad_clicks:,.0f}", "help": "Clicks from campaign performance data.", "icon": "clicks", "tone": "teal"},
                {"label": "Click-through rate", "value": f"{ctr:.2f}%" if pd.notna(ctr) else "—", "help": "Aggregate clicks divided by impressions × 100.", "icon": "ctr", "tone": "amber"},
                {"label": "Cost per acquisition", "value": money(cpa), "help": "Selected campaign spend divided by reported orders.", "icon": "cpa", "tone": "coral"},
            ],
            ncols=4,
            key="exec_kpi_bottom",
        )

        valid_roas = filtered.dropna(subset=["ROAS"])
        profitable_roas_count = int((valid_roas["ROAS"] > 1).sum())
        total_campaign_count = len(filtered)
        best_campaign = valid_roas.loc[valid_roas["ROAS"].idxmax()] if not valid_roas.empty else None
        weakest_campaign = valid_roas.loc[valid_roas["ROAS"].idxmin()] if not valid_roas.empty else None

        st.space("small")
        section(
            "Portfolio intelligence",
            "Executive insights",
            "Key performance signals from the selected campaign portfolio.",
        )
        ins_cols = st.columns(3)
        with ins_cols[0]:
            insight_card(
                "good" if profitable_roas_count > 0 else "warn",
                f"{profitable_roas_count} of {total_campaign_count} campaigns above 1.0x ROAS",
                "These campaigns generated recorded revenue greater than advertising spend. "
                "This compares gross campaign revenue to ad spend and is not a profit measure.",
            )
        with ins_cols[1]:
            if best_campaign is not None:
                insight_card(
                    "good",
                    f"Top performer: {best_campaign['Campaign']}",
                    f"ROAS: <b>{best_campaign['ROAS']:.2f}x</b> · Revenue: <b>{money(best_campaign['Revenue'])}</b> · "
                    f"Spend: <b>{money(best_campaign['Spend'])}</b>. Review its audience, offer, and creative before scaling budget.",
                )
        with ins_cols[2]:
            if weakest_campaign is not None:
                insight_card(
                    "warn",
                    f"Needs review: {weakest_campaign['Campaign']}",
                    f"ROAS: <b>{weakest_campaign['ROAS']:.2f}x</b> · Spend: <b>{money(weakest_campaign['Spend'])}</b>. "
                    "Audit conversion tracking, audience targeting, and landing-page continuity.",
                )

        st.space("small")
        col_left, col_right = st.columns([1.32, 1.0])
        with col_left:
            with st.container(border=True):
                chart_header(
                    "Investment vs return",
                    "Campaign ad spend compared against recorded campaign revenue (ordered by revenue).",
                )
                render_investment_vs_return(filtered, key="exec_investment_return")

        with col_right:
            with st.container(border=True):
                chart_header(
                    "ROAS efficiency map",
                    "Revenue per rupee of ad spend relative to the 1.0x break-even reference line.",
                )
                render_roas_efficiency_bar(filtered, "Campaign", key="exec_roas_efficiency", height=390)

        st.space("small")
        section(
            "Audience & engagement",
            "Audience mix",
            "Recorded website device distribution, touchpoint interactions, and channel spend share.",
        )
        mix_a, mix_b, mix_c = st.columns(3)
        with mix_a:
            with st.container(border=True):
                chart_header("Device mix", "Unique sessions by device type")
                if not filtered_sessions.empty:
                    d = filtered_sessions.groupby("Device", as_index=False).agg(Sessions=("Session_ID", "nunique"))
                    render_donut_chart(
                        d,
                        name_col="Device",
                        value_col="Sessions",
                        key="exec_device_mix",
                        colors=[BLUE, CORAL, MINT, AMBER],
                        height=300,
                        alt="Donut chart of session distribution across devices.",
                    )
                else:
                    st.info("No matching session records for this filter.")

        with mix_b:
            with st.container(border=True):
                chart_header("Engagement mix", "Touchpoint events by interaction type")
                if not filtered_touchpoints.empty:
                    e = filtered_touchpoints.groupby("Interaction", as_index=False).agg(Events=("Touchpoint_ID", "nunique"))
                    render_donut_chart(
                        e,
                        name_col="Interaction",
                        value_col="Events",
                        key="exec_engagement_mix",
                        colors=[SKY, AMBER, CORAL],
                        height=300,
                        alt="Donut chart of touchpoint events by interaction type.",
                    )
                else:
                    st.info("No matching touchpoint records for this filter.")

        with mix_c:
            with st.container(border=True):
                chart_header("Channel contribution", "Ad spend allocation across channels")
                if not platform_kpis.empty:
                    render_donut_chart(
                        platform_kpis,
                        name_col="Platform",
                        value_col="Spend",
                        key="exec_channel_mix",
                        colors=[BLUE, SKY, CORAL, MINT],
                        height=300,
                        value_format="₹%,.0f",
                        alt="Donut chart of advertising spend share by platform.",
                    )
                else:
                    st.info("No matching platform records for this filter.")

        st.caption(
            "Interpretation guardrail: ROAS measures recorded campaign revenue relative to ad spend. "
            "It is not profit and does not establish causal attribution."
        )

# =====================================================================
# 2. CAMPAIGN INTELLIGENCE
# =====================================================================
elif page == "Campaign Intelligence":
    section(
        "02 / Campaign lab",
        "Campaign intelligence",
        "Compare campaign-level efficiency and inspect the funnel from impressions to reported orders.",
    )
    if filtered.empty:
        _render_empty_filter_state("No campaign records match the current filters.")
    else:
        ranking = filtered.sort_values("ROAS", ascending=False).copy()
        display = ranking[
            ["Campaign", "Platform", "Spend", "Impressions", "Clicks", "Orders", "Revenue", "CTR", "CPC", "CPA", "ROAS"]
        ].round(2)
        with st.container(border=True):
            chart_header("Campaign scorecard", "Sorted by ROAS descending with base metrics and derived ratios.")
            st.dataframe(
                display,
                width="stretch",
                hide_index=True,
                column_config={
                    "Spend": st.column_config.NumberColumn(format="₹%.0f"),
                    "Revenue": st.column_config.NumberColumn(format="₹%.0f"),
                    "CPC": st.column_config.NumberColumn(format="₹%.2f"),
                    "CPA": st.column_config.NumberColumn(format="₹%.2f"),
                    "CTR": st.column_config.NumberColumn(format="%.2f%%"),
                    "ROAS": st.column_config.NumberColumn(format="%.2fx"),
                },
            )

        t1, t2, t3 = st.tabs(
            ["Funnel analysis", "Efficiency matrix", "Campaign details"],
            on_change="rerun",
        )
        if t1.open is not False:
            with t1:
                with st.container(border=True):
                    chart_header(
                        "Portfolio conversion funnel",
                        "Aggregate stage volumes across selected campaigns (minimum stage width applied for legibility).",
                    )
                    render_funnel_chart(
                        stages=["Impressions", "Ad clicks", "Reported orders"],
                        values=[impressions, ad_clicks, ad_orders],
                        key="camp_funnel",
                        height=340,
                    )
                click_rate = safe_div(ad_clicks, impressions) * 100 if impressions else np.nan
                order_click_rate = safe_div(ad_orders, ad_clicks) * 100 if ad_clicks else np.nan
                order_imp_rate = safe_div(ad_orders, impressions) * 100 if impressions else np.nan
                kpi_grid(
                    [
                        {"label": "Impression → click", "value": f"{click_rate:.2f}%" if pd.notna(click_rate) else "—", "help": "Same aggregate definition as CTR.", "icon": "ctr", "tone": "blue"},
                        {"label": "Click → reported order", "value": f"{order_click_rate:.2f}%" if pd.notna(order_click_rate) else "—", "help": "Reported campaign orders / ad clicks.", "icon": "orders", "tone": "teal"},
                        {"label": "Orders / impressions", "value": f"{order_imp_rate:.3f}%" if pd.notna(order_imp_rate) else "—", "help": "Aggregate reported orders / impressions.", "icon": "roas", "tone": "mint"},
                    ],
                    ncols=3,
                    key="camp_funnel_kpis",
                )
                st.caption("The funnel is based on aggregate campaign metrics. It is not a tracked user-level journey.")

        if t2.open:
            with t2:
                with st.container(border=True):
                    chart_header(
                        "Engagement vs revenue efficiency",
                        "CTR (%) against ROAS (x); bubble size reflects advertising spend.",
                    )
                    render_efficiency_scatter(filtered, key="camp_efficiency_scatter", height=410)
                st.caption(
                    "Bubble size represents spend. With five campaigns in the base dataset, treat this as exploratory rather than statistically conclusive."
                )

        if t3.open:
            with t3:
                chosen = st.selectbox("Inspect campaign", filtered["Campaign"].tolist(), key="inspect_campaign_select")
                row = filtered.loc[filtered["Campaign"] == chosen].iloc[0]
                kpi_grid(
                    [
                        {"label": "Spend", "value": money(row["Spend"]), "help": "Campaign spend.", "icon": "wallet", "tone": "navy"},
                        {"label": "Revenue", "value": money(row["Revenue"]), "help": "Recorded campaign revenue.", "icon": "revenue", "tone": "blue"},
                        {"label": "Orders", "value": f"{row['Orders']:,.0f}", "help": "Reported campaign orders.", "icon": "orders", "tone": "teal"},
                        {"label": "ROAS", "value": f"{row['ROAS']:.2f}x" if pd.notna(row["ROAS"]) else "—", "help": "Revenue / spend.", "icon": "roas", "tone": "mint"},
                    ],
                    ncols=4,
                    key="camp_detail_kpis",
                )
                kpi_grid(
                    [
                        {"label": "Platform", "value": str(row["Platform"]), "help": "Advertising channel.", "icon": "channel", "tone": "navy"},
                        {"label": "CTR", "value": f"{row['CTR']:.2f}%" if pd.notna(row["CTR"]) else "—", "help": "Clicks / impressions × 100.", "icon": "ctr", "tone": "blue"},
                        {"label": "CPC", "value": money(row["CPC"], 2), "help": "Spend / clicks.", "icon": "clicks", "tone": "amber"},
                        {"label": "CPA", "value": money(row["CPA"], 2), "help": "Spend / orders (undefined if 0 orders).", "icon": "cpa", "tone": "coral"},
                    ],
                    ncols=4,
                    key="camp_detail_ratios",
                )

# =====================================================================
# 3. CHANNEL PERFORMANCE
# =====================================================================
elif page == "Channel Performance":
    section(
        "03 / Channel mix",
        "Channel performance",
        "Platform-level ratios are recalculated from summed platform totals, not averaged from campaign ratios.",
    )
    if platform_kpis.empty:
        _render_empty_filter_state("No channel data matches the current filters.")
    else:
        valid_channels = platform_kpis.dropna(subset=["ROAS"])
        if valid_channels.empty:
            st.warning("No platform has a calculable ROAS in the current selection.")
        else:
            best_channel = valid_channels.loc[valid_channels["ROAS"].idxmax()]
            kpi_grid(
                [
                    {"label": "Top selected channel", "value": str(best_channel["Platform"]), "help": "Highest platform-level ROAS in selection.", "icon": "channel", "tone": "navy"},
                    {"label": "Channel ROAS", "value": f"{best_channel['ROAS']:.2f}x", "help": "Platform revenue divided by platform spend.", "icon": "roas", "tone": "mint"},
                    {"label": "Channel spend", "value": money(best_channel["Spend"]), "help": "Spend in the leading selected channel.", "icon": "wallet", "tone": "blue"},
                    {"label": "Channel revenue", "value": money(best_channel["Revenue"]), "help": "Recorded revenue in the leading selected channel.", "icon": "revenue", "tone": "teal"},
                ],
                ncols=4,
                key="channel_kpis",
            )

            left, right = st.columns(2)
            with left:
                with st.container(border=True):
                    chart_header("Platform investment vs revenue", "Total ad spend and recorded revenue per channel.")
                    render_bar_chart(
                        platform_kpis.sort_values("Revenue", ascending=False),
                        x_col="Platform",
                        y_cols=["Spend", "Revenue"],
                        series_names=["Ad spend", "Generated revenue"],
                        colors=["#334155", BLUE],
                        key="channel_spend_rev",
                        y_axis_name="Amount (₹)",
                        y_label_prefix="₹",
                        value_format="₹%,.0f",
                        height=380,
                        alt="Grouped bar chart comparing spend and revenue by platform.",
                    )
            with right:
                with st.container(border=True):
                    chart_header("ROAS by platform", "Aggregate platform ROAS against the 1.0x reference line.")
                    render_roas_efficiency_bar(platform_kpis, "Platform", key="channel_roas_bar", height=380)

            with st.container(border=True):
                chart_header("Platform KPI comparison", "Aggregate numerators, denominators, and derived efficiency ratios.")
                st.dataframe(
                    platform_kpis.sort_values("ROAS", ascending=False).round(2),
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Spend": st.column_config.NumberColumn(format="₹%.0f"),
                        "Revenue": st.column_config.NumberColumn(format="₹%.0f"),
                        "CPC": st.column_config.NumberColumn(format="₹%.2f"),
                        "CPA": st.column_config.NumberColumn(format="₹%.2f"),
                        "CTR": st.column_config.NumberColumn(format="%.2f%%"),
                        "ROAS": st.column_config.NumberColumn(format="%.2fx"),
                    },
                )
            st.info(
                "A platform with higher ROAS is not automatically more profitable. Product margin, operating costs, and campaign objectives are not included in this dataset.",
                icon=":material/info:",
            )

# =====================================================================
# 4. CUSTOMER JOURNEY
# =====================================================================
elif page == "Customer Journey":
    section(
        "04 / Audience signals",
        "Customer behaviour & journey",
        "Explore recorded sessions and touchpoint events. These are activity indicators, not proof of conversion attribution.",
    )
    kpi_grid(
        [
            {"label": "Sessions", "value": f"{filtered_sessions['Session_ID'].nunique():,}", "help": "Distinct session IDs in selected campaigns.", "icon": "sessions", "tone": "navy"},
            {"label": "Session customers", "value": f"{filtered_sessions['Customer_ID'].nunique():,}", "help": "Distinct customers represented in sessions.", "icon": "users", "tone": "blue"},
            {"label": "Touchpoint events", "value": f"{filtered_touchpoints['Touchpoint_ID'].nunique():,}", "help": "Distinct recorded interaction events.", "icon": "touchpoints", "tone": "teal"},
            {"label": "Engaged customers", "value": f"{filtered_touchpoints['Customer_ID'].nunique():,}", "help": "Distinct customers represented in touchpoints.", "icon": "clicks", "tone": "mint"},
        ],
        ncols=4,
        key="journey_kpis",
    )

    journey_timeline = build_journey_timeline(filtered_sessions, filtered_touchpoints)
    with st.container(border=True):
        chart_header(
            "Daily session & touchpoint activity timeline",
            "Recorded visit dates and touchpoint event dates for the selected campaign filters.",
        )
        render_line_chart(
            journey_timeline,
            x_col="Date",
            y_cols=["Sessions", "Touchpoints"],
            series_names=["Website sessions", "Touchpoint events"],
            colors=[BLUE, MINT],
            key="journey_timeline_line",
            y_axis_name="Events",
            value_format="%,.0f",
            height=330,
            alt="Line chart of daily website sessions and touchpoint events over time.",
        )

    a, b = st.columns(2)
    with a:
        with st.container(border=True):
            chart_header("Device preference", "Sessions and distinct customers by device category.")
            if not filtered_sessions.empty:
                d = filtered_sessions.groupby("Device", as_index=False).agg(
                    Sessions=("Session_ID", "nunique"),
                    Customers=("Customer_ID", "nunique"),
                )
                render_donut_chart(
                    d,
                    name_col="Device",
                    value_col="Sessions",
                    key="journey_device_donut",
                    colors=[BLUE, CORAL, MINT, AMBER],
                    height=320,
                    alt="Donut chart of website sessions by device preference.",
                )
                st.dataframe(d, width="stretch", hide_index=True,)
            else:
                st.info("No matching session records.")

    with b:
        with st.container(border=True):
            chart_header("Interaction types", "Distribution of recorded touchpoint interactions.")
            if not filtered_touchpoints.empty:
                d = filtered_touchpoints.groupby("Interaction", as_index=False).agg(
                    Events=("Touchpoint_ID", "nunique")
                )
                render_bar_chart(
                    d,
                    x_col="Interaction",
                    y_cols=["Events"],
                    series_names=["Events"],
                    colors=[SKY, AMBER, CORAL],
                    key="journey_interaction_bar",
                    y_axis_name="Events",
                    height=320,
                    alt="Bar chart of touchpoint events by interaction type.",
                )
                st.dataframe(d, width="stretch", hide_index=True,)
            else:
                st.info("No matching touchpoint records.")

    with st.container(border=True):
        chart_header("Campaign engagement map", "Clicks vs views recorded across selected campaigns.")
        if not filtered_touchpoints.empty:
            e = filtered_touchpoints.groupby("Campaign", as_index=False).agg(
                Interactions=("Touchpoint_ID", "nunique"),
                Unique_Customers=("Customer_ID", "nunique"),
                Clicks=("Interaction", lambda s: int((s == "Click").sum())),
                Views=("Interaction", lambda s: int((s == "View").sum())),
            )
            render_bar_chart(
                e,
                x_col="Campaign",
                y_cols=["Clicks", "Views"],
                series_names=["Clicks", "Views"],
                colors=[SKY, AMBER],
                key="journey_campaign_engagement",
                y_axis_name="Touchpoints",
                height=340,
                alt="Grouped bar chart of clicks and views per campaign.",
            )
            st.dataframe(e, width="stretch", hide_index=True,)
        else:
            st.info("No matching touchpoint records.")

    with st.container(border=True):
        chart_header("Customer activity profile", "Customer-level sessions and touchpoint counts (full dataset).")
        if not customer_activity.empty:
            st.dataframe(customer_activity, width="stretch", hide_index=True,)
        else:
            st.info("No customer activity records available.")

    st.markdown("### Attribution model comparison")
    st.caption(
        "Rule-based comparison using customer ID and recorded event dates. "
        "Touchpoints must fall within the selected lookback window and on/before the order date."
    )
    attribution_window = st.select_slider(
        "Attribution lookback window",
        options=[1, 7, 14, 30],
        value=7,
        format_func=lambda days: f"{days} day" if days == 1 else f"{days} days",
        key="attribution_window_days",
    )
    # Attribute against the full observed journey first, then display the
    # currently selected campaigns. This prevents sidebar filters from
    # artificially changing which touchpoint wins within a customer's path.
    attribution = compare_attribution_models(
        orders, refunds, touchpoints, all_campaign_names, window_days=attribution_window
    )
    attribution = attribution[attribution["Campaign"].isin(sel_campaigns)]
    if attribution.empty:
        st.info("No orders have eligible customer-matched touchpoints in this lookback window.")
    else:
        model_choice = st.radio(
            "Compare attribution rules",
            ["All models", "First-Touch", "Last-Touch", "Linear"],
            horizontal=True,
            key="attribution_model_choice",
        )
        shown_attribution = attribution if model_choice == "All models" else attribution[
            attribution["Attribution model"] == model_choice
        ]
        st.dataframe(
            shown_attribution,
            width="stretch",
            hide_index=True,
            column_config={
                "Attributed orders": st.column_config.NumberColumn(format="%.2f"),
                "Attributed gross revenue": st.column_config.NumberColumn(format="₹%.2f"),
                "Attributed refunds": st.column_config.NumberColumn(format="₹%.2f"),
                "Attributed net revenue": st.column_config.NumberColumn(format="₹%.2f"),
            },
        )
        st.caption(
            "Definitions: First-Touch credits the earliest eligible event; Last-Touch credits the latest; "
            "Linear splits credit equally across eligible events. Views and clicks are both eligible. "
            "Refunds follow the same fractional credit as their order. No eligible event means the order is un-attributed."
        )

    st.caption(
        "Limitation: matching relies on customer ID and timestamps, not a verified click/session-to-order ID. "
        "These models compare documented rules; they do not establish that a campaign caused an order."
    )

# =====================================================================
# 5. REVENUE & REFUNDS
# =====================================================================
elif page == "Revenue & Refunds":
    section(
        "05 / Financial health",
        "Sales, refunds & net revenue",
        "Order and refund metrics are shown independently from campaign filters because no reliable order-to-campaign key exists.",
    )
    gross = float(order_analysis["order_amount"].sum())
    refund_total = float(order_analysis["refund_amount"].sum())
    net = float(order_analysis["net_revenue"].sum())
    order_count = int(order_analysis["order_id"].nunique())
    refunded = int((order_analysis["refund_amount"] > 0).sum())
    refund_order_rate = safe_div(refunded, order_count) * 100 if order_count else np.nan
    refund_value_rate = safe_div(refund_total, gross) * 100 if gross else np.nan
    aov = safe_div(gross, order_count)

    kpi_grid(
        [
            {"label": "Unique orders", "value": f"{order_count:,}", "help": "Distinct order IDs.", "icon": "orders", "tone": "navy"},
            {"label": "Gross order value", "value": money(gross), "help": "Total order value before refunds.", "icon": "revenue", "tone": "blue"},
            {"label": "Refund amount", "value": money(refund_total), "help": "Sum of recorded refunds.", "icon": "refund", "tone": "coral"},
            {"label": "Net order revenue", "value": money(net), "help": "Gross order value minus refunds.", "icon": "net", "tone": "mint"},
        ],
        ncols=4,
        key="rev_kpi_top",
    )
    kpi_grid(
        [
            {"label": "Refunded orders", "value": f"{refunded:,}", "help": "Orders with a positive refund.", "icon": "refund", "tone": "amber"},
            {"label": "Refunded order rate", "value": f"{refund_order_rate:.1f}%" if pd.notna(refund_order_rate) else "—", "help": "Refunded orders / all orders.", "icon": "ctr", "tone": "coral"},
            {"label": "Refund value rate", "value": f"{refund_value_rate:.1f}%" if pd.notna(refund_value_rate) else "—", "help": "Refund amount / gross order value.", "icon": "cpa", "tone": "amber"},
            {"label": "Average order value", "value": money(aov), "help": "Gross order value / unique orders.", "icon": "wallet", "tone": "teal"},
        ],
        ncols=4,
        key="rev_kpi_bottom",
    )

    a, b = st.columns(2)
    with a:
        with st.container(border=True):
            chart_header("Gross-to-net bridge", "Reconciling gross order value and refunds to net order revenue.")
            render_waterfall_bridge(gross, refund_total, net, key="rev_waterfall_bridge", height=360)

    with b:
        with st.container(border=True):
            chart_header("Net purchase by customer", "Customer-level net order value after subtracting refunds.")
            cp = (
                order_analysis.groupby("customer_id", as_index=False)
                .agg(
                    Gross=("order_amount", "sum"),
                    Refunds=("refund_amount", "sum"),
                    Net=("net_revenue", "sum"),
                )
                .sort_values("Net", ascending=False)
            )
            render_bar_chart(
                cp,
                x_col="customer_id",
                y_cols=["Net"],
                series_names=["Net purchase"],
                colors=[BLUE],
                key="rev_customer_net",
                y_axis_name="Net purchase (₹)",
                y_label_prefix="₹",
                value_format="₹%,.0f",
                height=360,
                alt="Bar chart of net purchase amount by customer.",
            )

    fin_timeline = build_financial_timeline(orders, refunds)
    with st.container(border=True):
        chart_header(
            "Cumulative gross orders, refunds & net revenue timeline",
            "Progression across recorded order and refund dates.",
        )
        render_line_chart(
            fin_timeline,
            x_col="Date",
            y_cols=["Cumulative_Gross", "Cumulative_Net", "Cumulative_Refunds"],
            series_names=["Cumulative gross orders", "Cumulative net revenue", "Cumulative refunds"],
            colors=[SKY, MINT, CORAL],
            key="rev_cumulative_line",
            y_axis_name="Cumulative amount (₹)",
            y_label_prefix="₹",
            value_format="₹%,.0f",
            height=330,
            alt="Line chart of cumulative gross orders, net revenue, and refunds over time.",
        )

    exp_orders = st.expander("View order-level financial records", on_change="rerun")
    if exp_orders.open:
        with exp_orders:
            st.dataframe(order_analysis, width="stretch", hide_index=True,)

    exp_refunds = st.expander("View refund records", on_change="rerun")
    if exp_refunds.open:
        with exp_refunds:
            st.dataframe(refunds, width="stretch", hide_index=True,)

    st.warning(
        "This sample has one order per customer. It does not support repeat-purchase, cohort retention, or reliable customer lifetime value analysis.",
        icon=":material/warning:",
    )

# =====================================================================
# 6. STRATEGIC RECOMMENDATIONS
# =====================================================================
elif page == "Strategic Recommendations":
    section(
        "06 / Decision support",
        "Strategic insights & action plan",
        "Evidence-led recommendations generated from the currently selected campaign portfolio.",
    )
    if filtered.empty:
        _render_empty_filter_state("Select at least one campaign to generate recommendations.")
    else:
        valid = filtered.dropna(subset=["ROAS"])
        if not valid.empty:
            best = valid.loc[valid["ROAS"].idxmax()]
            worst = valid.loc[valid["ROAS"].idxmin()]
            c1, c2 = st.columns(2)
            with c1:
                insight_card(
                    "good",
                    f"Benchmark campaign: {best['Campaign']} ({best['ROAS']:.2f}x ROAS)",
                    "Strongest selected campaign by recorded revenue per rupee of ad spend. "
                    "Examine its audience, offer, creative, and landing page, then test a controlled budget increase.",
                )
            with c2:
                insight_card(
                    "risk",
                    f"Review priority: {worst['Campaign']} ({worst['ROAS']:.2f}x ROAS)",
                    "Lowest selected campaign by ROAS. Check tracking integrity, audience relevance, "
                    "creative fatigue, and landing-page continuity before deciding whether to pause or redesign it.",
                )

        st.space("small")
        c3, c4, c5 = st.columns(3)
        with c3:
            valid_platforms = platform_kpis.dropna(subset=["ROAS"])
            if not valid_platforms.empty:
                bp = valid_platforms.loc[valid_platforms["ROAS"].idxmax()]
                insight_card(
                    "good",
                    f"Channel signal: {bp['Platform']} leads at {bp['ROAS']:.2f}x",
                    f"Selected platform totals show <b>{money(bp['Spend'])}</b> spend and <b>{money(bp['Revenue'])}</b> revenue. "
                    "Validate over a longer window and compare contribution margin before reallocating budget.",
                )
        with c4:
            if not filtered_sessions.empty:
                dev = filtered_sessions.groupby("Device")["Session_ID"].nunique().sort_values(ascending=False)
                share = dev.iloc[0] / dev.sum() * 100 if dev.sum() else 0
                insight_card(
                    "info",
                    f"Device signal: {dev.index[0]} ({share:.1f}% of sessions)",
                    "Prioritise responsive layout, page speed, and checkout usability on the leading device "
                    "while keeping accessibility intact across all viewports.",
                )
            else:
                insight_card(
                    "info",
                    "Device signal: No matching sessions",
                    "Current filter selection has no mapped session records.",
                )
        with c5:
            refund_total_all = float(order_analysis["refund_amount"].sum())
            refunded_all = int((order_analysis["refund_amount"] > 0).sum())
            norders_all = int(order_analysis["order_id"].nunique())
            insight_card(
                "warn",
                f"Refund watch: {refunded_all} of {norders_all} orders ({money(refund_total_all)})",
                "Capture structured refund reasons in future data collection across product, fulfilment, payment, "
                "and customer support before prescribing corrective actions.",
            )

        st.space("small")
        with st.container(border=True):
            chart_header("Prioritised action register", "Structured next steps ranked by measurement and commercial priority.")
            actions = pd.DataFrame(
                [
                    ["1 · Validate measurement", "High", "Check campaign tracking and reconcile order attribution before budget decisions."],
                    ["2 · Learn from the leader", "High", "Review the top campaign's audience, creative, offer, and landing page."],
                    ["3 · Diagnose weak ROAS", "High", "Investigate targeting, landing-page experience, and conversion tracking."],
                    ["4 · Improve mobile journey", "Medium", "Test mobile page speed, navigation, and checkout usability."],
                    ["5 · Analyse refund causes", "Medium", "Add structured refund-reason fields and monitor trends."],
                ],
                columns=["Workstream", "Priority", "Recommended next action"],
            )
            st.dataframe(actions, width="stretch", hide_index=True,)

        st.info(
            "The dataset is small and descriptive. Recommendations are hypotheses to test, not causal conclusions. ROAS is not profit.",
            icon=":material/info:",
        )

# =====================================================================
# 7. DATA QUALITY & LINEAGE
# =====================================================================
elif page == "Data Quality & Lineage":
    section(
        "07 / Trust & governance",
        "Data quality, reconciliation & lineage",
        "Transparent validation of source files, database integration, transformation rules, and financial totals.",
    )
    inventory = pd.DataFrame(
        {
            "Dataset": list(raw.keys()),
            "Origin system": ["Neon PostgreSQL", "Neon PostgreSQL", "Neon PostgreSQL", "MongoDB Atlas", "MongoDB Atlas"],
            "Records": [len(raw[k]) for k in raw.keys()],
            "Columns": [raw[k].shape[1] for k in raw.keys()],
        }
    )
    total_records = int(inventory["Records"].sum())
    revenue_gap = abs(float(campaigns["Revenue"].sum()) - float(order_analysis["net_revenue"].sum()))

    kpi_grid(
        [
            {"label": "Integrated datasets", "value": f"{len(raw)}", "help": "Three PostgreSQL datasets and two MongoDB collections.", "icon": "database", "tone": "navy"},
            {"label": "Rows / documents", "value": f"{total_records:,}", "help": "Total records across all five source datasets.", "icon": "sessions", "tone": "blue"},
            {"label": "Source systems", "value": "2", "help": "Neon PostgreSQL and MongoDB Atlas.", "icon": "channel", "tone": "teal"},
            {"label": "Revenue total gap", "value": money(revenue_gap), "help": "Campaign revenue vs net order revenue (aggregate check).", "icon": "gap", "tone": "mint" if revenue_gap == 0 else "coral"},
        ],
        ncols=4,
        key="dq_kpis",
    )

    with st.container(border=True):
        chart_header(
            "Database integration status (Neon PostgreSQL & MongoDB Atlas)",
            "Credentials are read exclusively from .env / environment variables. Checks are strictly read-only.",
        )
        cred_status = get_credential_status()
        c_pg, c_mg = st.columns(2)
        with c_pg:
            pg_badge = ":green-badge[Configured]" if cred_status["postgres"]["configured"] else ":orange-badge[Missing in .env]"
            st.markdown(f"**Neon PostgreSQL** · {pg_badge}")
            st.caption(f"Target: `{cred_status['postgres']['target']}` · Tables: `campaign_performance`, `orders`, `refunds`")
        with c_mg:
            mg_badge = ":green-badge[Configured]" if cred_status["mongodb"]["configured"] else ":orange-badge[Missing in .env]"
            st.markdown(f"**MongoDB Atlas** · {mg_badge}")
            st.caption(f"Target: `{cred_status['mongodb']['target']}` · DB: `{cred_status['mongodb']['database']}` · Collections: `sessions`, `touchpoints`")

        if st.button("Verify live database connections (read-only)", icon=":material/cable:", key="btn_test_db"):
            pg_res = check_postgres_health()
            mg_res = check_mongodb_health()
            r1, r2 = st.columns(2)
            with r1:
                if pg_res["ok"]:
                    st.success(f"PostgreSQL: {pg_res['status']} — {pg_res['detail']} Counts: {pg_res['counts']}")
                else:
                    st.warning(f"PostgreSQL: {pg_res['status']} — {pg_res['detail']}")
            with r2:
                if mg_res["ok"]:
                    st.success(f"MongoDB: {mg_res['status']} — {mg_res['detail']} Counts: {mg_res['counts']}")
                else:
                    st.warning(f"MongoDB: {mg_res['status']} — {mg_res['detail']}")

    with st.container(border=True):
        chart_header("Dataset inventory", "Record and field counts across the active datasets.")
        st.dataframe(inventory, width="stretch", hide_index=True,)

    validation_df, meta = build_validation_report(data)
    st.caption(
        "Preprocessing trims text fields, standardises campaign-name case/spacing/punctuation to the campaign master, "
        "and removes repeated campaign-platform or source event IDs (keeping the first record). "
        "Semantic aliases such as different names for the same campaign require a maintained alias table."
    )
    with st.container(border=True):
        chart_header("Validation register", "Automated duplicate, completeness, type-parsing, and referential integrity checks.")
        st.dataframe(
            validation_df,
            width="stretch",
            hide_index=True,
            column_config={"Status": st.column_config.TextColumn("Status")},
        )

    if meta["undefined_cpa"]:
        st.info(
            f"Expected undefined KPI: CPA is unavailable for {meta['undefined_cpa']} campaign(s) "
            "with zero reported orders. This is mathematically correct, not a missing-data defect.",
            icon=":material/info:",
        )
    if meta["duplicate_campaign_names"]:
        st.warning(
            "Campaign names repeat across platforms. Session records for ambiguous campaign names "
            "are excluded from platform-specific session analysis until a unique campaign ID is available.",
            icon=":material/warning:",
        )
    else:
        st.success(
            "Campaign names are unique in this dataset, so session-to-platform mapping is unambiguous for the supplied records.",
            icon=":material/check_circle:",
        )

    section(
        "Reconciliation",
        "Financial reconciliation",
        "Aggregate comparison between order-level net revenue and campaign-reported revenue.",
    )
    gross_value = float(order_analysis["order_amount"].sum())
    refund_value = float(order_analysis["refund_amount"].sum())
    net_value = float(order_analysis["net_revenue"].sum())
    campaign_value = float(campaigns["Revenue"].sum())
    kpi_grid(
        [
            {"label": "Gross order value", "value": money(gross_value), "help": "Sum of order_amount.", "icon": "revenue", "tone": "navy"},
            {"label": "Refunds", "value": money(refund_value), "help": "Sum of refund_amount.", "icon": "refund", "tone": "coral"},
            {"label": "Net order revenue", "value": money(net_value), "help": "Gross order value minus refunds.", "icon": "net", "tone": "mint"},
            {"label": "Campaign revenue", "value": money(campaign_value), "help": "Sum of campaign-reported revenue.", "icon": "roas", "tone": "blue"},
        ],
        ncols=4,
        key="dq_recon_kpis",
    )
    if revenue_gap == 0:
        st.success("Reconciliation difference: ₹0 — Campaign revenue matches net order revenue in aggregate.", icon=":material/check_circle:")
    else:
        st.warning(f"Reconciliation difference: {money(revenue_gap)} — Investigate source discrepancies.", icon=":material/warning:")
    st.caption(
        "Campaign revenue equals net order revenue in this sample. No order-level campaign key exists, "
        "so this is aggregate reconciliation only—not proof of individual campaign attribution."
    )

    section("Architecture", "Data pipeline & lineage", "End-to-end flow from multi-database sources to interactive intelligence.")
    st.html(
        """
        <div class="miq-lineage">
          <strong>01 · Source layer</strong><br>
          Neon PostgreSQL → Campaigns · Orders · Refunds<br>
          MongoDB Atlas → Sessions · Touchpoints<br><br>
          <strong>02 · Preparation layer</strong><br>
          Python + Pandas → Type standardisation · Numeric/date validation ·
          Duplicate checks · Refund aggregation · Customer activity aggregation<br><br>
          <strong>03 · Analytical layer</strong><br>
          Campaign and platform KPIs · Device and interaction analysis ·
          Gross-to-net revenue · Data-quality and reconciliation checks<br><br>
          <strong>04 · Presentation layer</strong><br>
          Streamlit + ECharts + CCv2 → Interactive filters · Animated KPI scorecards ·
          Smooth data visualizations · Evidence-led recommendations
        </div>
        """
    )
    st.space("small")
    st.download_button(
        "Download validation report (CSV)",
        validation_df.to_csv(index=False).encode("utf-8"),
        file_name="marketing_iq_validation_report.csv",
        mime="text/csv",
        icon=":material/download:",
        key="dl_validation_report",
    )

# =====================================================================
# 8. DATASET EXPLORER
# =====================================================================
elif page == "Dataset Explorer":
    section(
        "08 / Data workspace",
        "Dataset explorer",
        "Inspect the source records and export the analytical tables used in this dashboard.",
    )
    choice = st.selectbox("Choose a source dataset", list(raw.keys()), key="explorer_dataset")
    df = raw[choice]
    kpi_grid(
        [
            {"label": "Dataset", "value": choice, "help": "Selected source table.", "icon": "database", "tone": "navy"},
            {"label": "Records", "value": f"{len(df):,}", "help": "Rows / documents loaded.", "icon": "sessions", "tone": "blue"},
            {"label": "Fields", "value": f"{df.shape[1]:,}", "help": "Number of columns.", "icon": "gap", "tone": "teal"},
            {"label": "Missing cells", "value": f"{int(df.isna().sum().sum()):,}", "help": "Missing values in source data.", "icon": "cpa", "tone": "amber"},
        ],
        ncols=4,
        key="explorer_kpis",
    )
    with st.container(border=True):
        st.dataframe(df, width="stretch", hide_index=True,)
        st.download_button(
            f"Download {choice.lower()} CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"{choice.lower()}_export.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_source_csv",
        )

    section("Exports", "Analytical output exports", "Download cleaned and aggregated analytical tables.")
    export_tabs = st.tabs(
        ["Campaign KPIs", "Platform KPIs", "Order analysis", "Customer activity"],
        on_change="rerun",
    )
    if export_tabs[0].open is not False:
        with export_tabs[0]:
            st.dataframe(campaigns, width="stretch", hide_index=True,)
            st.download_button(
                "Download campaign KPI table",
                campaigns.to_csv(index=False).encode("utf-8"),
                "campaign_kpis.csv",
                "text/csv",
                icon=":material/download:",
                key="dl_camp_kpis",
            )
    if export_tabs[1].open:
        with export_tabs[1]:
            st.dataframe(platform_kpis, width="stretch", hide_index=True,)
            st.download_button(
                "Download platform KPI table",
                platform_kpis.to_csv(index=False).encode("utf-8"),
                "platform_kpis.csv",
                "text/csv",
                icon=":material/download:",
                key="dl_plat_kpis",
            )
    if export_tabs[2].open:
        with export_tabs[2]:
            st.dataframe(order_analysis, width="stretch", hide_index=True,)
            st.download_button(
                "Download order analysis",
                order_analysis.to_csv(index=False).encode("utf-8"),
                "order_analysis.csv",
                "text/csv",
                icon=":material/download:",
                key="dl_order_analysis",
            )
    if export_tabs[3].open:
        with export_tabs[3]:
            st.dataframe(customer_activity, width="stretch", hide_index=True,)
            st.download_button(
                "Download customer activity",
                customer_activity.to_csv(index=False).encode("utf-8"),
                "customer_activity.csv",
                "text/csv",
                icon=":material/download:",
                key="dl_customer_activity",
            )

# =====================================================================
# FOOTER
# =====================================================================

st.html(
    """
    <div class="miq-footer">
      <strong>MARKETING IQ · DIGITAL MARKETING INTELLIGENCE</strong><br>
      Python · Pandas · Streamlit · Apache ECharts · Neon PostgreSQL · MongoDB Atlas<br>
      Figures are calculated strictly from the supplied project datasets
    </div>
    """
)
