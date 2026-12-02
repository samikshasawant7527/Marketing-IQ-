"""Analytical preparation, KPI computation, validation, and formatting helpers.

Preserves all original Marketing IQ business definitions and data-quality
checks while keeping pure transformation logic cleanly separated from UI code.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np
import pandas as pd

DATA_FILES: dict[str, str] = {
    "Campaigns": "campaigns.csv",
    "Orders": "orders.csv",
    "Refunds": "refunds.csv",
    "Sessions": "sessions.csv",
    "Touchpoints": "touchpoints.csv",
}

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "Campaigns": ["Campaign", "Platform", "Spend", "Impressions", "Clicks", "Orders", "Revenue"],
    "Orders": ["order_id", "customer_id", "order_date", "order_amount"],
    "Refunds": ["refund_id", "order_id", "refund_amount", "refund_date"],
    "Sessions": ["Session_ID", "Campaign", "Customer_ID", "Device", "Visit_Date"],
    "Touchpoints": ["Touchpoint_ID", "Campaign", "Customer_ID", "Interaction", "Platform", "Touchpoint_Date"],
}


def money(value: float | int | None, decimals: int = 0) -> str:
    """Format a rupee currency figure cleanly, returning an em-dash for NaN."""
    if value is None or pd.isna(value):
        return "—"
    if value < 0:
        return f"-₹{abs(value):,.{decimals}f}"
    return f"₹{value:,.{decimals}f}"


def safe_div(numerator: float | int | None, denominator: float | int | None) -> float:
    """Divide safely, returning NaN if either side is missing or denominator is zero."""
    if pd.notna(numerator) and pd.notna(denominator) and denominator != 0:
        return float(numerator) / float(denominator)
    return float("nan")


def load_csv_datasets(folder: Path) -> dict[str, pd.DataFrame]:
    """Load all five source CSV datasets from the project's data directory."""
    return {name: pd.read_csv(folder / filename) for name, filename in DATA_FILES.items()}


def validate_required_columns(raw: dict[str, pd.DataFrame]) -> list[str]:
    """Return human-readable errors for any missing required columns."""
    errors: list[str] = []
    for name, cols in REQUIRED_COLUMNS.items():
        if name not in raw:
            errors.append(f"Missing dataset: {name}")
            continue
        missing = [c for c in cols if c not in raw[name].columns]
        if missing:
            errors.append(f"{name} is missing required column(s): {', '.join(missing)}")
    return errors


@dataclass
class PreparedData:
    raw: dict[str, pd.DataFrame]
    source_frames: dict[str, pd.DataFrame]
    campaigns: pd.DataFrame
    orders: pd.DataFrame
    refunds: pd.DataFrame
    sessions: pd.DataFrame
    touchpoints: pd.DataFrame
    order_analysis: pd.DataFrame
    customer_activity: pd.DataFrame
    numeric_conversion_errors: list[list[object]]
    date_conversion_errors: list[list[object]]
    deduplication_counts: dict[str, int]


def _campaign_key(value: object) -> str:
    """Create a comparison key for case, spacing, and punctuation variants."""
    if pd.isna(value):
        return ""
    return re.sub(r"[^a-z0-9]+", "", str(value).casefold())


def prepare_datasets(raw: dict[str, pd.DataFrame]) -> PreparedData:
    """Clean types, recalculate base-measure KPIs, and build analytical tables."""
    campaigns = raw["Campaigns"].copy()
    orders = raw["Orders"].copy()
    refunds = raw["Refunds"].copy()
    sessions = raw["Sessions"].copy()
    touchpoints = raw["Touchpoints"].copy()
    source_frames = {name: frame.copy() for name, frame in raw.items()}

    # Trim identifier and campaign fields before matching duplicate keys.
    for frame, cols in [
        (campaigns, ["Campaign", "Platform"]),
        (orders, ["order_id", "customer_id"]),
        (refunds, ["refund_id", "order_id"]),
        (sessions, ["Session_ID", "Campaign", "Customer_ID", "Device"]),
        (touchpoints, ["Touchpoint_ID", "Campaign", "Customer_ID", "Interaction", "Platform"]),
    ]:
        for col in cols:
            frame[col] = frame[col].astype("string").str.strip()

    # Deduplicate only on source-system event identifiers. Keep the first
    # occurrence deterministically; repeated customer activity is legitimate.
    deduplication_counts: dict[str, int] = {}
    for name, frame, key in [
        ("Campaigns", campaigns, ["Campaign", "Platform"]),
        ("Orders", orders, ["order_id"]),
        ("Refunds", refunds, ["refund_id"]),
        ("Sessions", sessions, ["Session_ID"]),
        ("Touchpoints", touchpoints, ["Touchpoint_ID"]),
    ]:
        before = len(frame)
        frame.drop_duplicates(subset=key, keep="first", inplace=True)
        deduplication_counts[name] = before - len(frame)

    # Map formatting variants to the canonical campaign spelling found in
    # the campaign master. This does not guess semantic aliases.
    canonical = {}
    for name in campaigns["Campaign"].dropna().astype(str):
        canonical.setdefault(_campaign_key(name), name.strip())
    for frame in (campaigns, sessions, touchpoints):
        frame["Campaign"] = frame["Campaign"].map(
            lambda value: canonical.get(_campaign_key(value), str(value).strip())
            if pd.notna(value) else value
        )
    before_campaign_canonical_dedup = len(campaigns)
    campaigns.drop_duplicates(subset=["Campaign", "Platform"], keep="first", inplace=True)
    deduplication_counts["Campaigns"] += before_campaign_canonical_dedup - len(campaigns)

    for frame, cols in [
        (campaigns, ["Campaign", "Platform"]),
        (orders, ["order_id", "customer_id"]),
        (refunds, ["refund_id", "order_id"]),
        (sessions, ["Session_ID", "Campaign", "Customer_ID", "Device"]),
        (touchpoints, ["Touchpoint_ID", "Campaign", "Customer_ID", "Interaction", "Platform"]),
    ]:
        for col in cols:
            frame[col] = frame[col].astype("string").str.strip()

    numeric_conversion_errors: list[list[object]] = []
    for frame_name, frame, cols in [
        ("Campaigns", campaigns, ["Spend", "Impressions", "Clicks", "Orders", "Revenue"]),
        ("Orders", orders, ["order_amount"]),
        ("Refunds", refunds, ["refund_amount"]),
    ]:
        for col in cols:
            original = frame[col].copy()
            converted = pd.to_numeric(original, errors="coerce")
            bad = int((original.notna() & converted.isna()).sum())
            numeric_conversion_errors.append([f"Invalid numeric values · {frame_name}.{col}", bad])
            frame[col] = converted

    date_conversion_errors: list[list[object]] = []
    for frame_name, frame, cols in [
        ("Orders", orders, ["order_date"]),
        ("Refunds", refunds, ["refund_date"]),
        ("Sessions", sessions, ["Visit_Date"]),
        ("Touchpoints", touchpoints, ["Touchpoint_Date"]),
    ]:
        for col in cols:
            original = frame[col].copy()
            converted = pd.to_datetime(original, errors="coerce")
            bad = int((original.notna() & converted.isna()).sum())
            date_conversion_errors.append([f"Invalid dates · {frame_name}.{col}", bad])
            frame[col] = converted

    # Recalculate campaign KPIs from base measures.
    campaigns["CTR"] = np.where(
        campaigns["Impressions"] > 0,
        campaigns["Clicks"] / campaigns["Impressions"] * 100,
        np.nan,
    )
    campaigns["CPC"] = np.where(
        campaigns["Clicks"] > 0,
        campaigns["Spend"] / campaigns["Clicks"],
        np.nan,
    )
    campaigns["CPA"] = np.where(
        campaigns["Orders"] > 0,
        campaigns["Spend"] / campaigns["Orders"],
        np.nan,
    )
    campaigns["ROAS"] = np.where(
        campaigns["Spend"] > 0,
        campaigns["Revenue"] / campaigns["Spend"],
        np.nan,
    )

    refund_summary = refunds.groupby("order_id", as_index=False)["refund_amount"].sum()
    order_analysis = orders.merge(refund_summary, on="order_id", how="left")
    order_analysis["refund_amount"] = order_analysis["refund_amount"].fillna(0.0)
    order_analysis["net_revenue"] = order_analysis["order_amount"] - order_analysis["refund_amount"]

    session_summary = sessions.groupby("Customer_ID", dropna=False).agg(
        Sessions=("Session_ID", "nunique"),
        Last_Visit=("Visit_Date", "max"),
        Devices=("Device", lambda s: ", ".join(sorted(s.dropna().astype(str).unique()))),
    ).reset_index()
    touchpoint_summary = touchpoints.groupby("Customer_ID", dropna=False).agg(
        Touchpoints=("Touchpoint_ID", "nunique"),
        Touchpoint_Clicks=("Interaction", lambda s: (s == "Click").sum()),
        Touchpoint_Views=("Interaction", lambda s: (s == "View").sum()),
    ).reset_index()
    customer_activity = session_summary.merge(touchpoint_summary, on="Customer_ID", how="outer")

    return PreparedData(
        raw=raw,
        source_frames=source_frames,
        campaigns=campaigns,
        orders=orders,
        refunds=refunds,
        sessions=sessions,
        touchpoints=touchpoints,
        order_analysis=order_analysis,
        customer_activity=customer_activity,
        numeric_conversion_errors=numeric_conversion_errors,
        date_conversion_errors=date_conversion_errors,
        deduplication_counts=deduplication_counts,
    )


def compute_portfolio_kpis(filtered: pd.DataFrame) -> dict[str, float]:
    """Compute aggregate KPIs from summed numerators and denominators."""
    spend = float(filtered["Spend"].sum()) if not filtered.empty else 0.0
    impressions = float(filtered["Impressions"].sum()) if not filtered.empty else 0.0
    ad_clicks = float(filtered["Clicks"].sum()) if not filtered.empty else 0.0
    ad_orders = float(filtered["Orders"].sum()) if not filtered.empty else 0.0
    ad_revenue = float(filtered["Revenue"].sum()) if not filtered.empty else 0.0
    ctr = safe_div(ad_clicks, impressions) * 100 if impressions else float("nan")
    cpc = safe_div(spend, ad_clicks)
    cpa = safe_div(spend, ad_orders)
    roas = safe_div(ad_revenue, spend)
    return {
        "spend": spend,
        "impressions": impressions,
        "ad_clicks": ad_clicks,
        "ad_orders": ad_orders,
        "ad_revenue": ad_revenue,
        "ctr": ctr,
        "cpc": cpc,
        "cpa": cpa,
        "roas": roas,
    }


def compute_platform_kpis(filtered: pd.DataFrame) -> pd.DataFrame:
    """Aggregate platform KPIs by summing numerators and denominators."""
    if filtered.empty:
        return pd.DataFrame(
            columns=["Platform", "Spend", "Impressions", "Clicks", "Orders", "Revenue", "CTR", "CPC", "CPA", "ROAS"]
        )
    platform_kpis = filtered.groupby("Platform", as_index=False).agg(
        Spend=("Spend", "sum"),
        Impressions=("Impressions", "sum"),
        Clicks=("Clicks", "sum"),
        Orders=("Orders", "sum"),
        Revenue=("Revenue", "sum"),
    )
    for name, numerator, denominator in [
        ("CTR", "Clicks", "Impressions"),
        ("CPC", "Spend", "Clicks"),
        ("CPA", "Spend", "Orders"),
        ("ROAS", "Revenue", "Spend"),
    ]:
        multiplier = 100 if name == "CTR" else 1
        platform_kpis[name] = np.where(
            platform_kpis[denominator] > 0,
            platform_kpis[numerator] / platform_kpis[denominator] * multiplier,
            np.nan,
        )
    return platform_kpis


def filter_sessions_and_touchpoints(
    campaigns: pd.DataFrame,
    sessions: pd.DataFrame,
    touchpoints: pd.DataFrame,
    sel_platforms: list[str],
    sel_campaigns: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter touchpoints directly and sessions only for unambiguous campaigns."""
    filtered_touchpoints = touchpoints[
        touchpoints["Campaign"].isin(sel_campaigns) & touchpoints["Platform"].isin(sel_platforms)
    ].copy()

    campaign_platform_counts = campaigns.groupby("Campaign")["Platform"].nunique()
    unambiguous_campaigns = campaign_platform_counts[campaign_platform_counts == 1].index
    map_cp = campaigns[campaigns["Campaign"].isin(unambiguous_campaigns)][
        ["Campaign", "Platform"]
    ].drop_duplicates()
    filtered_sessions = sessions.merge(
        map_cp, on="Campaign", how="inner", validate="many_to_one"
    )
    filtered_sessions = filtered_sessions[
        filtered_sessions["Campaign"].isin(sel_campaigns)
        & filtered_sessions["Platform"].isin(sel_platforms)
    ].copy()
    return filtered_sessions, filtered_touchpoints


def build_validation_report(data: PreparedData) -> tuple[pd.DataFrame, dict[str, int]]:
    """Run all source data quality, integrity, and relationship checks."""
    campaigns = data.campaigns
    orders = data.orders
    refunds = data.refunds
    sessions = data.sessions
    touchpoints = data.touchpoints
    order_analysis = data.order_analysis

    duplicate_checks = [
        ["Duplicate Campaign + Platform", int(campaigns.duplicated(["Campaign", "Platform"]).sum())],
        ["Duplicate Order ID", int(orders["order_id"].duplicated().sum())],
        ["Duplicate Refund ID", int(refunds["refund_id"].duplicated().sum())],
        ["Duplicate Session ID", int(sessions["Session_ID"].duplicated().sum())],
        ["Duplicate Touchpoint ID", int(touchpoints["Touchpoint_ID"].duplicated().sum())],
    ]
    missing_checks = [
        [f"Missing source cells · {name}", int(frame.isna().sum().sum())]
        for name, frame in data.source_frames.items()
    ]

    validation: list[list[object]] = []
    validation.extend([[f"Duplicate rows removed during preprocessing · {name}", count, "INFO"]
                       for name, count in data.deduplication_counts.items()])
    validation.extend([[name, count, "PASS" if count == 0 else "REVIEW"] for name, count in duplicate_checks])
    validation.extend([
        [
            name,
            count,
            "INFO"
            if name == "Missing source cells · Campaigns" and count == 1
            else ("PASS" if count == 0 else "REVIEW"),
        ]
        for name, count in missing_checks
    ])
    validation.extend([
        [name, count, "PASS" if count == 0 else "REVIEW"]
        for name, count in data.numeric_conversion_errors + data.date_conversion_errors
    ])

    negative_campaign_rows = int((campaigns[["Spend", "Impressions", "Clicks", "Orders", "Revenue"]] < 0).any(axis=1).sum())
    clicks_over_impressions = int((campaigns["Clicks"] > campaigns["Impressions"]).sum())
    invalid_order_amounts = int((orders["order_amount"].isna() | (orders["order_amount"] < 0)).sum())
    invalid_refund_amounts = int((refunds["refund_amount"].isna() | (refunds["refund_amount"] < 0)).sum())
    orphan_refunds = int((~refunds["order_id"].isin(orders["order_id"])).sum())
    excessive_refunds = int((order_analysis["refund_amount"] > order_analysis["order_amount"]).sum())
    unknown_session_campaigns = int((~sessions["Campaign"].isin(campaigns["Campaign"])).sum())
    unknown_touchpoint_campaigns = int((~touchpoints["Campaign"].isin(campaigns["Campaign"])).sum())

    platform_map = campaigns[["Campaign", "Platform"]].drop_duplicates()
    expected_platforms = touchpoints[["Campaign", "Platform"]].merge(
        platform_map, on="Campaign", how="left", suffixes=("_event", "_campaign")
    )
    platform_mismatches = int(
        (expected_platforms["Platform_event"] != expected_platforms["Platform_campaign"]).sum()
    )

    relationship_checks = [
        ["Negative campaign metric rows", negative_campaign_rows],
        ["Clicks greater than impressions", clicks_over_impressions],
        ["Invalid / negative order amounts", invalid_order_amounts],
        ["Invalid / negative refund amounts", invalid_refund_amounts],
        ["Refunds with unknown order IDs", orphan_refunds],
        ["Refund amount exceeds order value", excessive_refunds],
        ["Sessions with unknown campaigns", unknown_session_campaigns],
        ["Touchpoints with unknown campaigns", unknown_touchpoint_campaigns],
        ["Touchpoint platform mismatches", platform_mismatches],
    ]
    validation.extend([[name, count, "PASS" if count == 0 else "REVIEW"] for name, count in relationship_checks])

    meta = {
        "undefined_cpa": int(((campaigns["Orders"] == 0) & campaigns["CPA"].isna()).sum()),
        "duplicate_campaign_names": int(campaigns["Campaign"].duplicated(keep=False).sum()),
    }
    return pd.DataFrame(validation, columns=["Validation check", "Count", "Status"]), meta


def build_journey_timeline(filtered_sessions: pd.DataFrame, filtered_touchpoints: pd.DataFrame) -> pd.DataFrame:
    """Aggregate real daily session and touchpoint activity over recorded dates."""
    s_daily = (
        filtered_sessions.dropna(subset=["Visit_Date"])
        .assign(Date=lambda d: d["Visit_Date"].dt.strftime("%Y-%m-%d"))
        .groupby("Date", as_index=False)
        .agg(Sessions=("Session_ID", "nunique"))
        if not filtered_sessions.empty
        else pd.DataFrame(columns=["Date", "Sessions"])
    )
    t_daily = (
        filtered_touchpoints.dropna(subset=["Touchpoint_Date"])
        .assign(Date=lambda d: d["Touchpoint_Date"].dt.strftime("%Y-%m-%d"))
        .groupby("Date", as_index=False)
        .agg(Touchpoints=("Touchpoint_ID", "nunique"))
        if not filtered_touchpoints.empty
        else pd.DataFrame(columns=["Date", "Touchpoints"])
    )
    if s_daily.empty and t_daily.empty:
        return pd.DataFrame(columns=["Date", "Sessions", "Touchpoints"])
    timeline = s_daily.merge(t_daily, on="Date", how="outer").fillna(0).sort_values("Date")
    timeline["Sessions"] = timeline["Sessions"].astype(int)
    timeline["Touchpoints"] = timeline["Touchpoints"].astype(int)
    return timeline.reset_index(drop=True)


def build_financial_timeline(orders: pd.DataFrame, refunds: pd.DataFrame) -> pd.DataFrame:
    """Aggregate real daily and cumulative gross orders, refunds, and net revenue."""
    o_daily = (
        orders.dropna(subset=["order_date"])
        .assign(Date=lambda d: d["order_date"].dt.strftime("%Y-%m-%d"))
        .groupby("Date", as_index=False)
        .agg(Gross=("order_amount", "sum"))
        if not orders.empty
        else pd.DataFrame(columns=["Date", "Gross"])
    )
    r_daily = (
        refunds.dropna(subset=["refund_date"])
        .assign(Date=lambda d: d["refund_date"].dt.strftime("%Y-%m-%d"))
        .groupby("Date", as_index=False)
        .agg(Refunds=("refund_amount", "sum"))
        if not refunds.empty
        else pd.DataFrame(columns=["Date", "Refunds"])
    )
    if o_daily.empty and r_daily.empty:
        return pd.DataFrame(columns=["Date", "Gross", "Refunds", "Cumulative_Gross", "Cumulative_Refunds", "Cumulative_Net"])
    df = o_daily.merge(r_daily, on="Date", how="outer").fillna(0.0).sort_values("Date").reset_index(drop=True)
    df["Cumulative_Gross"] = df["Gross"].cumsum()
    df["Cumulative_Refunds"] = df["Refunds"].cumsum()
    df["Cumulative_Net"] = df["Cumulative_Gross"] - df["Cumulative_Refunds"]
    return df


def compare_attribution_models(
    orders: pd.DataFrame,
    refunds: pd.DataFrame,
    touchpoints: pd.DataFrame,
    campaign_names: list[str],
    window_days: int = 7,
) -> pd.DataFrame:
    """Compare first-touch, last-touch and linear attribution by campaign.

    Orders are matched to touchpoints by customer ID, with touchpoints in the
    inclusive lookback window ending on the order date. All recorded interaction
    types are eligible. This is deterministic rule-based attribution, not proof
    of causality. Refunds follow the same fractional order-credit weights.
    """
    model_rows: list[dict[str, object]] = []
    refund_totals = refunds.groupby("order_id")["refund_amount"].sum().to_dict()
    for _, order in orders.iterrows():
        if pd.isna(order.get("order_date")) or pd.isna(order.get("customer_id")):
            continue
        order_date = pd.Timestamp(order["order_date"])
        lower_bound = order_date - pd.Timedelta(days=window_days)
        eligible = touchpoints[
            (touchpoints["Customer_ID"] == order["customer_id"])
            & (touchpoints["Touchpoint_Date"] <= order_date)
            & (touchpoints["Touchpoint_Date"] >= lower_bound)
            & touchpoints["Campaign"].isin(campaign_names)
        ].sort_values(["Touchpoint_Date", "Touchpoint_ID"], kind="stable")
        if eligible.empty:
            continue
        first_campaign = str(eligible.iloc[0]["Campaign"])
        last_campaign = str(eligible.iloc[-1]["Campaign"])
        gross = float(order["order_amount"])
        refund = float(refund_totals.get(order["order_id"], 0.0))
        allocations = {
            "First-Touch": {first_campaign: 1.0},
            "Last-Touch": {last_campaign: 1.0},
        }
        linear_weights = eligible.groupby("Campaign").size().astype(float)
        linear_weights = (linear_weights / linear_weights.sum()).to_dict()
        allocations["Linear"] = linear_weights
        for model, weights in allocations.items():
            for campaign, weight in weights.items():
                model_rows.append({
                    "Attribution model": model,
                    "Campaign": campaign,
                    "Attributed orders": weight,
                    "Attributed gross revenue": gross * weight,
                    "Attributed refunds": refund * weight,
                    "Attributed net revenue": (gross - refund) * weight,
                })

    columns = ["Attribution model", "Campaign", "Attributed orders",
               "Attributed gross revenue", "Attributed refunds", "Attributed net revenue"]
    if not model_rows:
        return pd.DataFrame(columns=columns)
    result = pd.DataFrame(model_rows).groupby(
        ["Attribution model", "Campaign"], as_index=False
    )[columns[2:]].sum()
    return result
