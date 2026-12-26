import pandas as pd

DATA_PATH = r"C:\Users\tyash\OneDrive\Desktop\FINOPS\FinOpsFlowProject\datasets\AWS Raw Files\aws_cur_synthetic_100k.csv"

df = pd.read_csv(DATA_PATH, low_memory=False)

# Parse timestamp columns to UTC
date_cols = [
    "bill/BillingPeriodStartDate",
    "bill/BillingPeriodEndDate",
    "lineItem/UsageStartDate",
    "lineItem/UsageEndDate",
]
for col in date_cols:
    df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")

# Separate Usage vs Non-Usage (Credit, Tax, Refund)
usage_df = df[df["lineItem/LineItemType"] == "Usage"].copy()
non_usage_df = df[df["lineItem/LineItemType"] != "Usage"].copy()

print("Total rows:", len(df))
print("Usage rows:", len(usage_df))
print("Non-Usage rows:", len(non_usage_df))

print("\n--- Cost Reconciliation ---")
print(f"Total UnblendedCost:     {df['lineItem/UnblendedCost'].sum():,.2f}")
print(f"Usage UnblendedCost:     {usage_df['lineItem/UnblendedCost'].sum():,.2f}")
print(f"Non-Usage UnblendedCost: {non_usage_df['lineItem/UnblendedCost'].sum():,.2f}")
print(f"Difference (check = 0):  {df['lineItem/UnblendedCost'].sum() - (usage_df['lineItem/UnblendedCost'].sum() + non_usage_df['lineItem/UnblendedCost'].sum()):.6f}")

print("\n--- Non-Usage Breakdown by LineItemType ---")
print(non_usage_df.groupby("lineItem/LineItemType")["lineItem/UnblendedCost"].agg(["count", "sum"]))
def summarize_cost_concentration(usage_df, cost_col="lineItem/UnblendedCost"):
    """Compute service, account, and region concentration + negative-cost check."""
    if usage_df.empty:
        raise ValueError("usage_df is empty; cannot compute cost concentration.")

    total_usage = float(usage_df[cost_col].sum())
    neg_count = int((usage_df[cost_col] < 0).sum())
    neg_sum = float(usage_df.loc[usage_df[cost_col] < 0, cost_col].sum())

    print(f"Usage total ({cost_col}): {total_usage:,.2f} across {len(usage_df):,} rows")
    print(f"Negative usage rows: {neg_count:,} (sum: {neg_sum:,.2f})")
    print("Note: Gross usage is kept separate from credits, refunds, and taxes for auditability.")

    dimensions = [
        ("Service / Product", ["lineItem/ProductCode", "product_code", "service_name"]),
        ("Account", ["lineItem/UsageAccountId", "usage_account_id", "account_id"]),
        ("Region", ["region", "product/region", "availability_zone"]),
    ]

    for label, candidates in dimensions:
        col = next((c for c in candidates if c in usage_df.columns), None)
        if not col:
            print(f"\n[{label}] Skipped — no matching column found in usage_df.")
            continue

        grouped = (
            usage_df.groupby(col, dropna=False)[cost_col]
            .agg(rows="count", total="sum")
            .sort_values("total", ascending=False)
        )
        grouped["share_pct"] = (grouped["total"] / total_usage * 100) if total_usage else 0.0
        grouped["cum_share_pct"] = grouped["share_pct"].cumsum()

        print(f"\n[{label}] Top 5 by {cost_col} (column: {col}):")
        print(grouped.head(5).to_string())
summarize_cost_concentration(usage_df)
def normalize_to_focus_v1(raw_df):
    """Map raw AWS CUR columns into a minimal FOCUS 1.0-aligned schema."""
    focus_df = pd.DataFrame({
        "ProviderName": "AWS",
        "ChargeCategory": raw_df["lineItem/LineItemType"].map(
            lambda t: "Usage" if t == "Usage" else ("Adjustment" if t in ("Credit", "Refund") else "Tax")
        ),
        "ServiceName": raw_df["lineItem/ProductCode"].fillna("Unknown"),
        "SubAccountId": raw_df["lineItem/UsageAccountId"].astype(str),
        "RegionId": raw_df["product/region"].fillna("global"),
        "EffectiveCost": pd.to_numeric(raw_df["lineItem/UnblendedCost"], errors="coerce").fillna(0.0),
    })

    raw_total = float(pd.to_numeric(raw_df["lineItem/UnblendedCost"], errors="coerce").sum())
    focus_total = float(focus_df["EffectiveCost"].sum())
    delta = raw_total - focus_total

    print("\n--- FOCUS 1.0 Normalization Check ---")
    print(f"Normalized rows: {len(focus_df):,}")
    print(f"Raw total:   {raw_total:,.2f} | FOCUS EffectiveCost: {focus_total:,.2f} | Delta: {delta:.6f}")
    print("\nSpend by FOCUS ChargeCategory:")
    print(focus_df.groupby("ChargeCategory")["EffectiveCost"].agg(["count", "sum"]).to_string())
    return focus_df

focus_df = normalize_to_focus_v1(df)
def export_focus_outputs(focus_df, output_dir="output"):
    """Save the normalized FOCUS 1.0 dataset and a service-region summary CSV."""
    import os

    os.makedirs(output_dir, exist_ok=True)
    focus_path = os.path.join(output_dir, "aws_cur_focus_v1.csv")
    summary_path = os.path.join(output_dir, "aws_focus_service_region_summary.csv")

    focus_df.to_csv(focus_path, index=False)

    summary = (
        focus_df.groupby(["ChargeCategory", "ServiceName", "RegionId"], dropna=False)["EffectiveCost"]
        .agg(rows="count", total_effective_cost="sum")
        .reset_index()
        .sort_values("total_effective_cost", ascending=False)
    )
    summary.to_csv(summary_path, index=False)

    print("\n--- FOCUS 1.0 Export Complete ---")
    print(f"Saved full dataset: {focus_path} ({len(focus_df):,} rows)")
    print(f"Saved summary:      {summary_path} ({len(summary):,} rows)")
    print(f"Columns exported:   {list(focus_df.columns)}")

export_focus_outputs(focus_df)
def verify_focus_exports(output_dir="output", expected_total=None):
    """Read back the exported FOCUS summary CSV and verify totals match."""
    import os

    summary_path = os.path.join(output_dir, "aws_focus_service_region_summary.csv")
    summary_df = pd.read_csv(summary_path)
    exported_total = float(summary_df["total_effective_cost"].sum())

    print("\n--- Exported FOCUS Summary Verification ---")
    print(f"Summary rows loaded: {len(summary_df):,}")
    print(f"Exported total cost: {exported_total:,.2f}")
    if expected_total is not None:
        print(f"Delta vs raw total:  {exported_total - expected_total:.6f}")

    print("\nTop 5 Service-Region Cost Drivers (Usage):")
    usage_top = summary_df[summary_df["ChargeCategory"] == "Usage"].head(5)
    print(usage_top.to_string(index=False))

raw_total_check = float(pd.to_numeric(df["lineItem/UnblendedCost"], errors="coerce").sum())
verify_focus_exports(expected_total=raw_total_check)
