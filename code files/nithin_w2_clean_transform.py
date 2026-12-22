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
