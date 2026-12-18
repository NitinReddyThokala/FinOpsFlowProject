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
