from pathlib import Path
import pandas as pd

data_path = Path(__file__).resolve().parent.parent / "datasets" / "AWS Raw Files" / "aws_cur_synthetic_100k.csv"
df = pd.read_csv(data_path, low_memory=False)

print("Shape (rows, columns):", df.shape)
print("Duplicate LineItemId:", df["identity/LineItemId"].duplicated().sum())

date_cols = [
    "bill/BillingPeriodStartDate",
    "bill/BillingPeriodEndDate",
    "lineItem/UsageStartDate",
    "lineItem/UsageEndDate",
]

for col in date_cols:
    df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    print(f"{col} -> dtype: {df[col].dtype} | nulls after parse: {df[col].isna().sum()}")

# --- Dec 18: Data types & missing values validation ---
print("\n--- Column Data Types ---")
print(df.dtypes)

print("\n--- Missing Values (Top Columns with Nulls) ---")
null_counts = df.isna().sum()
null_cols = null_counts[null_counts > 0].sort_values(ascending=False)
if null_cols.empty:
  print("No missing values found in any column.")
else:
  print(null_cols)

# --- Dec 19: Investigate 3,000-row null cluster & cost sanity check ---
print("\n--- LineItemType Distribution (All Rows) ---")
print(df["lineItem/LineItemType"].value_counts(dropna=False))

missing_product_mask = df["lineItem/ProductCode"].isna()
print("\n--- Rows with Missing ProductCode ---")
print("Count:", missing_product_mask.sum())
print(df.loc[missing_product_mask, "lineItem/LineItemType"].value_counts(dropna=False))

print("\n--- UnblendedCost Summary (All Rows) ---")
print(df["lineItem/UnblendedCost"].describe())
print("Negative cost rows:", (df["lineItem/UnblendedCost"] < 0).sum())
print("Zero cost rows:", (df["lineItem/UnblendedCost"] == 0).sum())

# --- Dec 20: Full LineItemType breakdown on missing ProductCode rows ---
missing_product_df = df[df["lineItem/ProductCode"].isna()]
print("\n--- Missing ProductCode: All LineItemType Counts ---")
print(missing_product_df["lineItem/LineItemType"].value_counts(dropna=False))

print("\n--- Missing ProductCode: ResourceId & UsageType Non-Null Counts ---")
print(missing_product_df[["lineItem/ResourceId", "lineItem/UsageType"]].notna().sum())

# --- Dec 21: Cost contribution of rows with missing ProductCode ---
missing_cost = missing_product_df["lineItem/UnblendedCost"].sum()
total_cost = df["lineItem/UnblendedCost"].sum()
missing_share = (missing_cost / total_cost) * 100 if total_cost else 0

print("\n--- Missing ProductCode Cost Impact ---")
print(f"Missing ProductCode sum: {missing_cost:.2f}")
print(f"Total UnblendedCost sum: {total_cost:.2f}")
print(f"Share of total cost: {missing_share:.2f}%")
