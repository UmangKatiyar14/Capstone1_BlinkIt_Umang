from __future__ import annotations

import pandas as pd

RAW_FILE = "orders_raw.csv"
STORES_FILE = "dark_stores.csv"


def clean(raw: pd.DataFrame, stores: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicates and test_01 rows, then join canonical city/cluster."""
    df = raw.drop_duplicates(keep="first").copy()
    df = df.loc[df["customer_id"].astype(str).str.strip() != "test_01"].copy()
    df = df.drop(columns=["city"]).merge(
        stores[["store_id", "city", "cluster"]],
        on="store_id",
        how="left",
    )
    df["status"] = df["status"].astype(str).str.strip().str.lower()
    df["delivery_minutes"] = pd.to_numeric(df["delivery_minutes"], errors="coerce")
    return df[
        [
            "order_id",
            "customer_id",
            "store_id",
            "city",
            "cluster",
            "order_ts",
            "category",
            "items",
            "order_value_inr",
            "distance_km",
            "delivery_minutes",
            "status",
        ]
    ].sort_values(["order_ts", "order_id"]).reset_index(drop=True)


def check(raw: pd.DataFrame, cleaned: pd.DataFrame) -> None:
    """Print the A1 reconciliation table and assert data integrity."""
    raw_rows = len(raw)
    after_dups = raw.drop_duplicates(keep="first")
    dup_removed = raw_rows - len(after_dups)
    test_removed = int((after_dups["customer_id"].astype(str).str.strip() == "test_01").sum())
    clean_rows = len(cleaned)
    cancelled = int((cleaned["status"] == "cancelled").sum())
    delivered = int((cleaned["status"] == "delivered").sum())

    assert raw_rows - dup_removed - test_removed == clean_rows, "Row reconciliation failed!"
    assert cancelled + delivered == clean_rows, "Status reconciliation failed!"
    assert cleaned["city"].isna().sum() == 0, "Unmatched store_id after merge!"
    assert cleaned["order_id"].duplicated().sum() == 0, "Duplicate order_id found!"

    print("=== RECONCILIATION (check) ===")
    print(f"{'Raw rows':<34} {raw_rows:>8,}")
    print(f"{'Exact duplicate rows removed':<34} {dup_removed:>8,}")
    print(f"{'Test records removed (test_01)':<34} {test_removed:>8,}")
    print(f"{'Rows after cleaning':<34} {clean_rows:>8,}")
    print(f"{'  Cancelled (excl. from SLA)':<34} {cancelled:>8,}")
    print(f"{'  Delivered (SLA denominator)':<34} {delivered:>8,}")
    print("Status: PASS")


def summarize(cleaned: pd.DataFrame) -> None:
    """Print overall compliance, compliance by city, and the worst cluster."""
    deliv = cleaned.loc[cleaned["status"] == "delivered"].copy()
    deliv["on_time"] = (deliv["delivery_minutes"] <= 10.0).astype(int)
    deliv["late"] = 1 - deliv["on_time"]

    overall_n = len(deliv)
    overall_ot = int(deliv["on_time"].sum())
    overall_late = int(deliv["late"].sum())
    overall_pct = 100.0 * overall_ot / overall_n

    by_city = (
        deliv.groupby("city", as_index=False)
        .agg(
            delivered=("order_id", "count"),
            on_time=("on_time", "sum"),
            late=("late", "sum"),
            compliance_pct=("on_time", lambda s: round(100.0 * s.mean(), 2)),
        )
        .sort_values("compliance_pct", ascending=True)
    )

    by_cluster = (
        deliv.groupby(["city", "cluster"], as_index=False)
        .agg(
            delivered=("order_id", "count"),
            late=("late", "sum"),
            compliance_pct=("on_time", lambda s: round(100.0 * s.mean(), 2)),
            avg_distance_km=("distance_km", lambda s: round(float(s.mean()), 2)),
        )
        .sort_values("compliance_pct", ascending=True)
    )
    worst = by_cluster.iloc[0]

    print("\n=== SUMMARY (summarize) ===")
    print(f"Overall: {overall_ot:,} / {overall_n:,} on time ({overall_pct:.2f}%), {overall_late:,} late")
    print("\nBy city:")
    print(by_city.to_string(index=False))
    print(
        f"\nWorst cluster: {worst['cluster']} ({worst['city']}) — "
        f"{worst['compliance_pct']:.2f}% compliance, "
        f"{int(worst['late'])} late / {int(worst['delivered'])} delivered, "
        f"avg distance {worst['avg_distance_km']:.2f} km"
    )


def main() -> None:
    raw = pd.read_csv(RAW_FILE)
    stores = pd.read_csv(STORES_FILE)
    cleaned = clean(raw, stores)
    check(raw, cleaned)
    summarize(cleaned)


if __name__ == "__main__":
    main()
