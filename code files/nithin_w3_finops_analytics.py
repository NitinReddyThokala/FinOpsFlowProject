import os
import pandas as pd

# Expected baseline from Week 2 reconciliation
EXPECTED_BASELINE = 712092.36
FOCUS_PATH = os.path.join("output", "aws_cur_focus_v1.csv")


def load_and_verify_focus(path=FOCUS_PATH, expected_total=EXPECTED_BASELINE):
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Could not find {path}. Run nithin_w2_clean_transform.py first."
        )

    df = pd.read_csv(path)
    df["EffectiveCost"] = pd.to_numeric(df["EffectiveCost"], errors="coerce").fillna(0.0)

    total_cost = float(df["EffectiveCost"].sum())
    delta = total_cost - expected_total

    print("--- Week 3 FOCUS 1.0 Baseline Check ---")
    print(f"Loaded rows:          {len(df):,}")
    print(f"Columns:              {list(df.columns)}")
    print(f"FOCUS EffectiveCost:  {total_cost:,.2f}")
    print(f"Expected Baseline:    {expected_total:,.2f}")
    print(f"Delta vs Baseline:    {delta:.6f}")

    return df


def compute_spend_share(df, group_col, top_n=10):
    summary = (
        df.groupby(group_col, dropna=False)["EffectiveCost"]
        .agg(rows="count", total_cost="sum")
        .sort_values("total_cost", ascending=False)
        .reset_index()
    )
    grand_total = summary["total_cost"].sum()
    summary["share_pct"] = (summary["total_cost"] / grand_total) * 100
    summary["cum_share_pct"] = summary["share_pct"].cumsum()

    print(f"\n--- Spend Share by {group_col} (Top {top_n}) ---")
    print(summary.head(top_n).to_string(index=False))
    return summary


def compute_service_region_hotspots(df, top_n=10):
    usage_df = df[df["ChargeCategory"] == "Usage"].copy()
    hotspots = (
        usage_df.groupby(["ServiceName", "RegionId"], dropna=False)["EffectiveCost"]
        .agg(rows="count", total_cost="sum")
        .sort_values("total_cost", ascending=False)
        .reset_index()
    )
    total_usage = hotspots["total_cost"].sum()
    hotspots["share_pct"] = (hotspots["total_cost"] / total_usage) * 100
    hotspots["cum_share_pct"] = hotspots["share_pct"].cumsum()

    print(f"\n--- Top {top_n} Service x Region Cost Hotspots ---")
    print(hotspots.head(top_n).to_string(index=False))

    pareto_count = int((hotspots["cum_share_pct"] <= 80.0).sum()) + 1
    print(f"\nPareto Insight: {pareto_count} of {len(hotspots)} Service x Region pairs drive 80%+ of usage spend.")
    return hotspots


def main():
    df = load_and_verify_focus()

    # Core FinOps KPIs on full dataset (includes Usage, Adjustment, Tax)
    compute_spend_share(df, "ChargeCategory", top_n=10)

    # Usage-only concentration breakdowns
    usage_df = df[df["ChargeCategory"] == "Usage"].copy()
    print(f"\nUsage-only rows: {len(usage_df):,} | Total: {usage_df['EffectiveCost'].sum():,.2f}")

    compute_spend_share(usage_df, "ServiceName", top_n=10)
    compute_spend_share(usage_df, "RegionId", top_n=10)
    compute_spend_share(usage_df, "SubAccountId", top_n=10)
    compute_service_region_hotspots(df, top_n=10)


if __name__ == "__main__":
    main()
