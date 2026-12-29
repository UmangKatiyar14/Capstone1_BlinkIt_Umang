from __future__ import annotations

import json
import math
import os
import sqlite3
import pandas as pd


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUT_DIR, exist_ok=True)


def assign_day_part(hour: int) -> str:
    if 7 <= hour <= 10:
        return "Morning (07-10)"
    if 11 <= hour <= 14:
        return "Midday (11-14)"
    if 15 <= hour <= 18:
        return "Afternoon (15-18)"
    if 19 <= hour <= 21:
        return "Evening (19-21)"
    return "Night (22-23)"


def welch_ci(s1: pd.Series, s2: pd.Series, label: str, comp_label: str) -> dict:
    n1, n2 = int(len(s1)), int(len(s2))
    m1, m2 = float(s1.mean()), float(s2.mean())
    sd1, sd2 = float(s1.std(ddof=1)), float(s2.std(ddof=1))
    gap = m1 - m2
    se = math.sqrt((sd1 ** 2) / n1 + (sd2 ** 2) / n2)
    ci_lo = gap - 1.96 * se
    ci_hi = gap + 1.96 * se
    includes_zero = bool(ci_lo <= 0.0 <= ci_hi)
    return {
        "segment": label,
        "comparison": comp_label,
        "n1": n1,
        "mean1_min": round(m1, 3),
        "sd1_min": round(sd1, 3),
        "n2": n2,
        "mean2_min": round(m2, 3),
        "sd2_min": round(sd2, 3),
        "gap_min": round(gap, 3),
        "se_min": round(se, 4),
        "ci_95_low": round(ci_lo, 3),
        "ci_95_high": round(ci_hi, 3),
        "includes_zero": includes_zero,
    }


def main() -> None:
    df = pd.read_csv("orders_clean.csv")
    con = sqlite3.connect("qc.db")
    df.to_sql("orders_clean", con, if_exists="replace", index=False)

    # Derived helper columns in pandas (delivered orders only for SLA analysis)
    deliv = df[df["status"] == "delivered"].copy()
    deliv["order_dt"] = pd.to_datetime(deliv["order_ts"])
    deliv["hour"] = deliv["order_dt"].dt.hour
    deliv["day_part"] = deliv["hour"].apply(assign_day_part)
    deliv["is_evening"] = deliv["hour"].between(19, 21)
    deliv["is_late"] = (deliv["delivery_minutes"] > 10.0).astype(int)
    deliv["is_on_time"] = (deliv["delivery_minutes"] <= 10.0).astype(int)
    deliv["city_category"] = deliv["city"] + " | " + deliv["category"]

    n_deliv = len(deliv)
    total_late = int(deliv["is_late"].sum())
    overall_late_rate = total_late / n_deliv

    # A2

    n_le_10 = int((deliv["delivery_minutes"] <= 10.0).sum())
    n_lt_10 = int((deliv["delivery_minutes"] < 10.0).sum())
    n_eq_10 = int((deliv["delivery_minutes"] == 10.0).sum())
    pct_le_10 = round(100.0 * n_le_10 / n_deliv, 4)
    pct_lt_10 = round(100.0 * n_lt_10 / n_deliv, 4)
    a2 = {
        "delivered_orders": n_deliv,
        "on_time_le_10": n_le_10,
        "compliance_le_10_pct": round(pct_le_10, 2),
        "compliance_le_10_pct_4dp": pct_le_10,
        "on_time_lt_10": n_lt_10,
        "compliance_lt_10_pct": round(pct_lt_10, 2),
        "compliance_lt_10_pct_4dp": pct_lt_10,
        "exactly_10_0_orders": n_eq_10,
        "pp_difference": round(pct_le_10 - pct_lt_10, 4),
    }

    # A3
 
    with open(os.path.join("sql", "a3_baseline.sql"), "r", encoding="utf-8") as f:
        a3_sql = f.read()
    a3_stmts = [s.strip() for s in a3_sql.split(";") if s.strip() and not all(ln.strip().startswith("--") for ln in s.strip().splitlines())]

    sql_overall = pd.read_sql(a3_stmts[0], con)
    sql_city = pd.read_sql(a3_stmts[1], con)
    sql_week = pd.read_sql(a3_stmts[2], con)
    sql_city_week = pd.read_sql(a3_stmts[3], con)

    pd_overall = {
        "delivered_orders": int(len(deliv)),
        "on_time_orders": int(deliv["is_on_time"].sum()),
        "late_orders": int(deliv["is_late"].sum()),
        "compliance_pct": round(100.0 * deliv["is_on_time"].mean(), 2),
        "avg_delivery_minutes": round(float(deliv["delivery_minutes"].mean()), 2),
    }
    pd_city = (
        deliv.groupby("city", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            on_time_orders=("is_on_time", "sum"),
            late_orders=("is_late", "sum"),
            compliance_pct=("is_on_time", lambda s: round(100.0 * s.mean(), 2)),
            avg_delivery_minutes=("delivery_minutes", lambda s: round(float(s.mean()), 2)),
        )
        .sort_values("compliance_pct", ascending=True)
        .reset_index(drop=True)
    )

    assert int(sql_overall.loc[0, "delivered_orders"]) == pd_overall["delivered_orders"]
    assert float(sql_overall.loc[0, "compliance_pct"]) == pd_overall["compliance_pct"]
    assert sql_city["compliance_pct"].tolist() == pd_city["compliance_pct"].tolist()

    # B1

    with open(os.path.join("sql", "b1_time_of_day.sql"), "r", encoding="utf-8") as f:
        b1_df = pd.read_sql(f.read(), con)

    # B2
   
    with open(os.path.join("sql", "b2_cluster_rank.sql"), "r", encoding="utf-8") as f:
        b2_df = pd.read_sql(f.read(), con)

    
    # B3

    b3_cat = (
        deliv.groupby("category", as_index=False)
        .agg(
            orders=("order_id", "count"),
            late_orders=("is_late", "sum"),
            on_time_orders=("is_on_time", "sum"),
            compliance_pct=("is_on_time", lambda s: round(100.0 * s.mean(), 2)),
            avg_minutes=("delivery_minutes", lambda s: round(float(s.mean()), 2)),
        )
        .sort_values("compliance_pct", ascending=True)
        .reset_index(drop=True)
    )
    two_weakest = b3_cat["category"].head(2).tolist()
    weak_sub = deliv[deliv["category"].isin(two_weakest)].copy()

    b3_split_city = (
        weak_sub.pivot_table(index="category", columns="city", values="is_on_time", aggfunc="mean") * 100
    ).round(2)
    b3_split_city_counts = weak_sub.pivot_table(index="category", columns="city", values="order_id", aggfunc="count")

    b3_split_ev = (
        weak_sub.assign(period=weak_sub["is_evening"].map({True: "Evening (19-21)", False: "Other Hours"}))
        .pivot_table(index="category", columns="period", values="is_on_time", aggfunc="mean") * 100
    ).round(2)

    b3_all_city_cat = (
        deliv.pivot_table(index="category", columns="city", values="is_on_time", aggfunc="mean") * 100
    ).round(2)
    b3_all_ev_cat = (
        deliv.assign(period=deliv["is_evening"].map({True: "Evening (19-21)", False: "Other Hours"}))
        .pivot_table(index="category", columns="period", values="is_on_time", aggfunc="mean") * 100
    ).round(2)


    ice_ev_share = round(100.0 * float(deliv.loc[deliv["category"] == "Ice Cream & Frozen", "is_evening"].mean()), 2)
    groc_ev_share = round(100.0 * float(deliv.loc[deliv["category"] == "Grocery & Staples", "is_evening"].mean()), 2)

    # B4

    def excess_table(col: str) -> pd.DataFrame:
        t = (
            deliv.groupby(col, as_index=False)
            .agg(
                orders=("order_id", "count"),
                late_orders=("is_late", "sum"),
                on_time_orders=("is_on_time", "sum"),
                compliance_pct=("is_on_time", lambda s: round(100.0 * s.mean(), 2)),
                avg_minutes=("delivery_minutes", lambda s: round(float(s.mean()), 2)),
                late_gmv_inr=("order_value_inr", lambda s: int(round(s[deliv.loc[s.index, "is_late"] == 1].sum()))),
            )
        )
        t["expected_late"] = (t["orders"] * overall_late_rate).round(2)
        t["excess_late_orders"] = (t["late_orders"] - t["orders"] * overall_late_rate).round(2)
        return t.sort_values("excess_late_orders", ascending=False).reset_index(drop=True)

    fam_dp = excess_table("day_part")
    fam_cl = excess_table("cluster")
    fam_cc = excess_table("city_category")

    top_dp = fam_dp.iloc[0].to_dict()
    top_cl = fam_cl.iloc[0].to_dict()
    top_cc = fam_cc.iloc[0].to_dict()

    top3 = sorted(
        [
            {"family": "Day-part", "segment": top_dp["day_part"], **top_dp},
            {"family": "Cluster", "segment": top_cl["cluster"], **top_cl},
            {"family": "City × Category", "segment": top_cc["city_category"], **top_cc},
        ],
        key=lambda x: x["excess_late_orders"],
        reverse=True,
    )
    for rank, item in enumerate(top3, start=1):
        item["rank"] = rank

    # B5
  
    ci_p1 = welch_ci(
        deliv.loc[deliv["day_part"] == "Evening (19-21)", "delivery_minutes"],
        deliv.loc[deliv["day_part"] != "Evening (19-21)", "delivery_minutes"],
        "Evening (19-21)",
        "All other day-parts (07-18, 22-23)",
    )
    ci_p2 = welch_ci(
        deliv.loc[deliv["cluster"] == "Whitefield", "delivery_minutes"],
        deliv.loc[deliv["cluster"] != "Whitefield", "delivery_minutes"],
        "Whitefield cluster",
        "All other 7 clusters",
    )
    ci_p3 = welch_ci(
        deliv.loc[(deliv["city"] == "Mumbai") & (deliv["category"] == "Fruits & Vegetables"), "delivery_minutes"],
        deliv.loc[(deliv["city"] == "Mumbai") & (deliv["category"] != "Fruits & Vegetables"), "delivery_minutes"],
        "Mumbai | Fruits & Vegetables",
        "All other categories in Mumbai",
    )
    ci_ice_all = welch_ci(
        deliv.loc[deliv["category"] == "Ice Cream & Frozen", "delivery_minutes"],
        deliv.loc[deliv["category"] == "Grocery & Staples", "delivery_minutes"],
        "Ice Cream & Frozen (All hours)",
        "Grocery & Staples (All hours)",
    )
    non_ev = deliv[~deliv["is_evening"]]
    ci_ice_off = welch_ci(
        non_ev.loc[non_ev["category"] == "Ice Cream & Frozen", "delivery_minutes"],
        non_ev.loc[non_ev["category"] == "Grocery & Staples", "delivery_minutes"],
        "Ice Cream & Frozen (Outside Evening)",
        "Grocery & Staples (Outside Evening)",
    )

    gmv_stats = {
        "total_delivered_gmv_inr": int(round(deliv["order_value_inr"].sum())),
        "late_order_gmv_inr": int(round(deliv.loc[deliv["is_late"] == 1, "order_value_inr"].sum())),
        "avg_order_value_inr": round(float(deliv["order_value_inr"].mean()), 2),
        "mumbai_late_gmv_inr": int(round(deliv.loc[(deliv["city"] == "Mumbai") & (deliv["is_late"] == 1), "order_value_inr"].sum())),
        "bengaluru_late_gmv_inr": int(round(deliv.loc[(deliv["city"] == "Bengaluru") & (deliv["is_late"] == 1), "order_value_inr"].sum())),
        "evening_late_gmv_inr": int(round(deliv.loc[deliv["is_evening"] & (deliv["is_late"] == 1), "order_value_inr"].sum())),
        "whitefield_late_gmv_inr": int(round(deliv.loc[(deliv["cluster"] == "Whitefield") & (deliv["is_late"] == 1), "order_value_inr"].sum())),
        "mumbai_fv_late_gmv_inr": int(round(deliv.loc[(deliv["city"] == "Mumbai") & (deliv["category"] == "Fruits & Vegetables") & (deliv["is_late"] == 1), "order_value_inr"].sum())),
        "orders_needed_for_90_mumbai": max(0, int(math.ceil(0.90 * len(deliv[deliv["city"] == "Mumbai"]))) - int(deliv.loc[deliv["city"] == "Mumbai", "is_on_time"].sum())),
        "orders_needed_for_90_bengaluru": max(0, int(math.ceil(0.90 * len(deliv[deliv["city"] == "Bengaluru"]))) - int(deliv.loc[deliv["city"] == "Bengaluru", "is_on_time"].sum())),
    }

    out = {
        "a2_kpi_threshold_check": a2,
        "a3_sql_overall": sql_overall.to_dict(orient="records"),
        "a3_sql_city": sql_city.to_dict(orient="records"),
        "a3_sql_week": sql_week.to_dict(orient="records"),
        "a3_sql_city_week": sql_city_week.to_dict(orient="records"),
        "a3_pandas_overall": pd_overall,
        "a3_pandas_city": pd_city.to_dict(orient="records"),
        "b1_day_parts_sql": b1_df.to_dict(orient="records"),
        "b2_clusters_sql": b2_df.to_dict(orient="records"),
        "b3_category_pandas": b3_cat.to_dict(orient="records"),
        "b3_two_weakest": two_weakest,
        "b3_weakest_split_city_pct": b3_split_city.to_dict(),
        "b3_weakest_split_evening_pct": b3_split_ev.to_dict(),
        "b3_all_city_cat_pct": b3_all_city_cat.to_dict(),
        "b3_all_ev_cat_pct": b3_all_ev_cat.to_dict(),
        "b3_ice_vs_grocery_evening_share": {"ice_cream_pct": ice_ev_share, "grocery_pct": groc_ev_share},
        "overall_late_rate": round(overall_late_rate, 6),
        "overall_late_rate_pct": round(100.0 * overall_late_rate, 4),
        "b4_family_day_parts": fam_dp.to_dict(orient="records"),
        "b4_family_clusters": fam_cl.to_dict(orient="records"),
        "b4_family_city_category": fam_cc.to_dict(orient="records"),
        "b4_top_3": top3,
        "b5_confidence_intervals": [ci_p1, ci_p2, ci_p3, ci_ice_all, ci_ice_off],
        "gmv_inr_summary": gmv_stats,
    }
    with open(os.path.join(OUT_DIR, "part_abc_results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("=== A2: <= 10 vs < 10 ===")
    print(json.dumps(a2, indent=2))
    print("\n=== A3: SQL vs PANDAS AGREEMENT ===")
    print("SQL Overall:\n", sql_overall.to_string(index=False))
    print("Pandas Overall:", pd_overall)
    print("\nSQL City:\n", sql_city.to_string(index=False))
    print("\nSQL Week:\n", sql_week.to_string(index=False))
    print("\nSQL City x Week:\n", sql_city_week.to_string(index=False))
    print("\n=== B1: DAY-PARTS (SQL) ===")
    print(b1_df.to_string(index=False))
    print("\n=== B2: CLUSTERS RANKED WITHIN CITY (SQL) ===")
    print(b2_df.to_string(index=False))
    print("\n=== B3: CATEGORIES (PANDAS) ===")
    print(b3_cat.to_string(index=False))
    print(f"\nTwo weakest categories: {two_weakest}")
    print("Split by City (%):\n", b3_split_city.to_string())
    print("Split by Evening vs Other (%):\n", b3_split_ev.to_string())
    print(f"Evening (19-21) share -> Ice Cream: {ice_ev_share:.2f}% | Grocery: {groc_ev_share:.2f}%")
    print("\n=== B4: TOP 3 EXCESS LATE ORDERS ===")
    print("Overall late rate:", f"{overall_late_rate:.6f} ({100*overall_late_rate:.2f}%)")
    print("\nDay-parts:\n", fam_dp[["day_part", "orders", "late_orders", "compliance_pct", "excess_late_orders"]].to_string(index=False))
    print("\nClusters:\n", fam_cl[["cluster", "orders", "late_orders", "compliance_pct", "excess_late_orders"]].to_string(index=False))
    print("\nTop 5 City x Category:\n", fam_cc[["city_category", "orders", "late_orders", "compliance_pct", "excess_late_orders"]].head(5).to_string(index=False))
    print("\n=== B5: WELCH 95% CIs (sample SD, ddof=1) ===")
    for r in [ci_p1, ci_p2, ci_p3, ci_ice_all, ci_ice_off]:
        print(f"{r['segment']} vs {r['comparison']}: gap={r['gap_min']:+.3f}m, SE={r['se_min']:.4f}, 95% CI=[{r['ci_95_low']:+.3f}, {r['ci_95_high']:+.3f}], includes_zero={r['includes_zero']}")
    print("\n=== GMV CONTEXT (INR) ===")
    print(json.dumps(gmv_stats, indent=2))
    con.close()


if __name__ == "__main__":
    main()
