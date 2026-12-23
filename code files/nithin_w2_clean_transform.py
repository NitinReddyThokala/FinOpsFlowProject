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
