from __future__ import annotations

import pandas as pd

#A1

def main() -> None:
    raw = pd.read_csv("orders_raw.csv")
    stores = pd.read_csv("dark_stores.csv")

    raw_rows = len(raw)

    dedup = raw.drop_duplicates(keep="first").copy()
    duplicates_removed = raw_rows - len(dedup)

    is_test = dedup["customer_id"].astype(str).str.strip() == "test_01"
    test_removed = int(is_test.sum())
    cleaned = dedup.loc[~is_test].copy()

    cleaned = cleaned.drop(columns=["city"]).merge(
        stores[["store_id", "city", "cluster"]],
        on="store_id",
        how="left",
    )

    cleaned["status"] = cleaned["status"].astype(str).str.strip().str.lower()
    cleaned["delivery_minutes"] = pd.to_numeric(cleaned["delivery_minutes"], errors="coerce")
    cleaned = cleaned[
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

    assert cleaned["city"].isna().sum() == 0, "Unmatched store_id after merge!"
    assert cleaned["cluster"].isna().sum() == 0, "Missing cluster after merge!"
    assert sorted(cleaned["city"].unique().tolist()) == ["Bengaluru", "Mumbai"], "Unexpected city values!"
    assert cleaned["order_id"].duplicated().sum() == 0, "Duplicate order_id remains!"

    clean_rows = len(cleaned)
    cancelled = int((cleaned["status"] == "cancelled").sum())
    delivered = int((cleaned["status"] == "delivered").sum())

    assert (raw_rows, duplicates_removed, test_removed, clean_rows, cancelled, delivered) == (
        20702, 240, 30, 20432, 660, 19772
    ), f"Checkpoint mismatch: {(raw_rows, duplicates_removed, test_removed, clean_rows, cancelled, delivered)}"

    cleaned.to_csv("orders_clean.csv", index=False)

    print("Reconciliation Table (orders_raw.csv -> orders_clean.csv)")
    print("-" * 58)
    print(f"{'Step / Metric':<38} {'Rows':>10} {'Status':>8}")
    print("-" * 58)
    print(f"{'Raw rows':<38} {raw_rows:>10,} {'OK':>8}")
    print(f"{'Exact duplicate rows removed':<38} {duplicates_removed:>10,} {'OK':>8}")
    print(f"{'Test records removed (test_01)':<38} {test_removed:>10,} {'OK':>8}")
    print(f"{'Rows after cleaning':<38} {clean_rows:>10,} {'OK':>8}")
    print(f"{'  - Cancelled (blank delivery_minutes)':<38} {cancelled:>10,} {'OK':>8}")
    print(f"{'  - Delivered (SLA denominator)':<38} {delivered:>10,} {'OK':>8}")
    print("-" * 58)
    print(f"Unique cities after merge  : {sorted(cleaned['city'].unique().tolist())}")
    print(f"Unique clusters after merge: {cleaned['cluster'].nunique()} ({sorted(cleaned['cluster'].unique().tolist())})")
    print(f"Check: {raw_rows} - {duplicates_removed} - {test_removed} = {raw_rows - duplicates_removed - test_removed} == {clean_rows}")
    print(f"Check: {cancelled} + {delivered} = {cancelled + delivered} == {clean_rows}")
    print("Saved orders_clean.csv")


if __name__ == "__main__":
    main()
