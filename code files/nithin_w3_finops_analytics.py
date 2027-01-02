import json
from pathlib import Path
import pandas as pd

EXPECTED_BASELINE = 712092.36
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR.parent / "output"
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FOCUS_PATH = INPUT_DIR / "aws_cur_focus_v1.csv"
HOTSPOTS_OUT = OUTPUT_DIR / "aws_focus_service_region_hotspots.csv"
ANOMALIES_OUT = OUTPUT_DIR / "aws_focus_cost_anomalies.csv"
SUMMARY_OUT = OUTPUT_DIR / "w3_finops_summary.json"


def load_and_verify_focus(path=FOCUS_PATH, expected_total=EXPECTED_BASELINE):
    source_path = Path(path)
    if not source_path.exists():
        fallback_path = OUTPUT_DIR / source_path.name
        if fallback_path.exists():
            source_path = fallback_path
        else:
            raise FileNotFoundError(
                f"Could not find {source_path} or {fallback_path}. Run nithin_w2_clean_transform.py first."
            )

    df = pd.read_csv(source_path)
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


def compute_service_region_hotspots(df, top_n=10, export_path=HOTSPOTS_OUT):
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

    out_path = Path(export_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    hotspots.to_csv(out_path, index=False)
    print(f"Exported hotspots to: {out_path}")
    return hotspots


def detect_cost_anomalies(df, top_n=10, export_path=ANOMALIES_OUT):
    usage_df = df[df["ChargeCategory"] == "Usage"].copy()
    anomaly_frames = []

    for service, grp in usage_df.groupby("ServiceName", dropna=False):
        q1 = grp["EffectiveCost"].quantile(0.25)
        q3 = grp["EffectiveCost"].quantile(0.75)
        iqr = q3 - q1
        upper_bound = q3 + 1.5 * iqr
        outliers = grp[grp["EffectiveCost"] > upper_bound].copy()
        if not outliers.empty:
            outliers["service_upper_bound"] = upper_bound
            outliers["excess_over_bound"] = outliers["EffectiveCost"] - upper_bound
            anomaly_frames.append(outliers)

    if not anomaly_frames:
        print("\n--- Anomaly Detection (IQR) ---")
        print("No upper-bound cost anomalies detected.")
        return pd.DataFrame()

    anomalies = pd.concat(anomaly_frames, ignore_index=True)
    anomalies = anomalies.sort_values("excess_over_bound", ascending=False)

    print(f"\n--- Cost Anomalies Detected (IQR Method) ---")
    print(f"Total anomalous rows: {len(anomalies):,} / {len(usage_df):,} usage rows")
    print(f"Total anomalous cost: {anomalies['EffectiveCost'].sum():,.2f}")
    print(f"\nTop {top_n} Anomalies:")
    print(
        anomalies[
            ["ServiceName", "RegionId", "SubAccountId", "EffectiveCost", "service_upper_bound", "excess_over_bound"]
        ]
        .head(top_n)
        .to_string(index=False)
    )

    out_path = Path(export_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    anomalies.to_csv(out_path, index=False)
    print(f"Exported anomalies to: {out_path}")
    return anomalies


def export_executive_summary(df, hotspots, anomalies, export_path=SUMMARY_OUT):
    usage_df = df[df["ChargeCategory"] == "Usage"]
    pareto_count = int((hotspots["cum_share_pct"] <= 80.0).sum()) + 1
    top_hotspot = hotspots.iloc[0].to_dict() if not hotspots.empty else {}
    top_anomaly_service = (
        anomalies["ServiceName"].value_counts().idxmax()
        if not anomalies.empty
        else None
    )

    summary = {
        "total_rows": int(len(df)),
        "usage_rows": int(len(usage_df)),
        "total_effective_cost": round(float(df["EffectiveCost"].sum()), 2),
        "usage_effective_cost": round(float(usage_df["EffectiveCost"].sum()), 2),
        "expected_baseline": EXPECTED_BASELINE,
        "delta_vs_baseline": round(float(df["EffectiveCost"].sum() - EXPECTED_BASELINE), 6),
        "pareto_pairs_for_80pct": pareto_count,
        "total_service_region_pairs": int(len(hotspots)),
        "top_hotspot": {
            "ServiceName": top_hotspot.get("ServiceName"),
            "RegionId": top_hotspot.get("RegionId"),
            "total_cost": round(float(top_hotspot.get("total_cost", 0.0)), 2),
        },
        "anomaly_rows": int(len(anomalies)),
        "anomaly_total_cost": round(float(anomalies["EffectiveCost"].sum()), 2) if not anomalies.empty else 0.0,
        "top_anomaly_service": top_anomaly_service,
    }

    out_path = Path(export_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nExported executive summary to: {out_path}")
    return summary


def main():
    df = load_and_verify_focus()

    compute_spend_share(df, "ChargeCategory", top_n=10)

    usage_df = df[df["ChargeCategory"] == "Usage"].copy()
    print(f"\nUsage-only rows: {len(usage_df):,} | Total: {usage_df['EffectiveCost'].sum():,.2f}")

    compute_spend_share(usage_df, "ServiceName", top_n=10)
    compute_spend_share(usage_df, "RegionId", top_n=10)
    compute_spend_share(usage_df, "SubAccountId", top_n=10)
    hotspots = compute_service_region_hotspots(df, top_n=10)
    anomalies = detect_cost_anomalies(df, top_n=10)
    export_executive_summary(df, hotspots, anomalies)


if __name__ == "__main__":
    main()
