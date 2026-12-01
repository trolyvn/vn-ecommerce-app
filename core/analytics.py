"""
core/analytics.py — Các hàm tính chỉ số KPI, xu hướng theo tháng, so sánh khu vực,
phân tích yếu tố đổi trả và cơ cấu 4 nhóm nguyên nhân (Phần 4 thuyết minh).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.data_loader import GROUP_DEPARTMENT


def compute_kpis(df: pd.DataFrame) -> dict[str, float | int]:
    """Tính 4 chỉ số tổng quan + các chỉ số phụ."""
    total_orders = int(len(df))
    returned_orders = int(df["is_returned"].sum())
    return_rate = (returned_orders / total_orders * 100.0) if total_orders > 0 else 0.0
    total_refund = float(df["refund_amount"].sum())
    avg_refund = (total_refund / returned_orders) if returned_orders > 0 else 0.0
    total_gmv = float(df["order_value"].sum())
    refund_share_gmv = (total_refund / total_gmv * 100.0) if total_gmv > 0 else 0.0

    cod_df = df[df["payment_group"] == "COD"]
    prepaid_df = df[df["payment_group"] == "Trả trước"]
    cod_rate = float(cod_df["is_returned"].mean() * 100.0) if len(cod_df) > 0 else 0.0
    prepaid_rate = float(prepaid_df["is_returned"].mean() * 100.0) if len(prepaid_df) > 0 else 0.0

    return {
        "total_orders": total_orders,
        "returned_orders": returned_orders,
        "return_rate": return_rate,
        "total_refund": total_refund,
        "avg_refund": avg_refund,
        "total_gmv": total_gmv,
        "refund_share_gmv": refund_share_gmv,
        "cod_rate": cod_rate,
        "prepaid_rate": prepaid_rate,
        "cod_gap": cod_rate - prepaid_rate,
    }


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Tổng hợp số đơn giao, số đơn trả, tỷ lệ trả (%) và tiền hoàn (triệu VNĐ) theo tháng."""
    if df.empty:
        return pd.DataFrame(columns=["order_month", "total_orders", "returned_orders", "return_rate", "refund_mil"])
    grouped = (
        df.groupby("order_month", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            returned_orders=("is_returned", "sum"),
            refund_amount=("refund_amount", "sum"),
        )
        .sort_values("order_month")
    )
    grouped["return_rate"] = (grouped["returned_orders"] / grouped["total_orders"] * 100.0).round(2)
    grouped["refund_mil"] = (grouped["refund_amount"] / 1e6).round(2)
    return grouped


def region_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Thống kê đổi trả theo 3 vùng miền Bắc / Trung / Nam."""
    if df.empty:
        return pd.DataFrame()
    total_refund = df["refund_amount"].sum()
    res = (
        df.groupby("region", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            returned_orders=("is_returned", "sum"),
            refund_amount=("refund_amount", "sum"),
        )
    )
    res["return_rate"] = (res["returned_orders"] / res["total_orders"] * 100.0).round(2)
    res["refund_mil"] = (res["refund_amount"] / 1e6).round(2)
    res["refund_share"] = (res["refund_amount"] / total_refund * 100.0).round(1) if total_refund > 0 else 0.0
    return res.sort_values("refund_amount", ascending=False)


def province_summary(df: pd.DataFrame, min_orders: int = 30) -> pd.DataFrame:
    """Thống kê đổi trả cấp tỉnh/thành (lọc theo ngưỡng tối thiểu để tránh nhiễu)."""
    if df.empty:
        return pd.DataFrame()
    res = (
        df.groupby(["city", "region"], as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            returned_orders=("is_returned", "sum"),
            refund_amount=("refund_amount", "sum"),
            lat=("lat", "first"),
            lon=("lon", "first"),
        )
    )
    res = res[res["total_orders"] >= min_orders].copy()
    if res.empty:
        return res
    res["return_rate"] = (res["returned_orders"] / res["total_orders"] * 100.0).round(2)
    res["refund_mil"] = (res["refund_amount"] / 1e6).round(2)
    return res.sort_values("return_rate", ascending=False)


def factor_spread_summary(df: pd.DataFrame, min_orders: int = 30) -> pd.DataFrame:
    """Bảng 4.1: So sánh mức chênh lệch tỷ lệ trả giữa nhóm cao nhất và thấp nhất của từng yếu tố."""
    factors = [
        ("payment_method", "Phương thức thanh toán"),
        ("category", "Ngành hàng"),
        ("order_source", "Kênh bán"),
        ("region", "Vùng miền"),
        ("age_group", "Nhóm tuổi"),
        ("gender", "Giới tính"),
    ]
    rows = []
    for col, label in factors:
        grp = (
            df.groupby(col, as_index=False)
            .agg(total_orders=("order_id", "count"), returned_orders=("is_returned", "sum"))
        )
        grp = grp[grp["total_orders"] >= min_orders]
        if len(grp) < 2:
            continue
        grp["return_rate"] = grp["returned_orders"] / grp["total_orders"] * 100.0
        top = grp.loc[grp["return_rate"].idxmax()]
        low = grp.loc[grp["return_rate"].idxmin()]
        spread = float(top["return_rate"] - low["return_rate"])
        level = "Lớn nhất" if spread >= 18 else ("Lớn" if spread >= 10 else ("Nhỏ" if spread >= 5 else "Rất nhỏ"))
        rows.append({
            "Yếu tố": label,
            "Nhóm cao nhất": f"{top[col]} ({top['return_rate']:.1f}%)",
            "Nhóm thấp nhất": f"{low[col]} ({low['return_rate']:.1f}%)",
            "Chênh lệch (điểm %)": round(spread, 1),
            "Mức ảnh hưởng": level,
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("Chênh lệch (điểm %)", ascending=False).reset_index(drop=True)


def factor_breakdown(df: pd.DataFrame, col: str, min_orders: int = 1) -> pd.DataFrame:
    """Tính tỷ lệ trả và tiền hoàn chi tiết theo 1 cột phân loại."""
    grp = (
        df.groupby(col, as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            returned_orders=("is_returned", "sum"),
            refund_amount=("refund_amount", "sum"),
        )
    )
    grp = grp[grp["total_orders"] >= min_orders].copy()
    grp["return_rate"] = (grp["returned_orders"] / grp["total_orders"] * 100.0).round(2)
    grp["refund_mil"] = (grp["refund_amount"] / 1e6).round(2)
    return grp.sort_values("return_rate", ascending=False)


def reason_group_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Bảng 4.2: Thống kê 4 nhóm nguyên nhân A, B, C, D theo số ca và tiền hoàn."""
    ret = df[df["is_returned"]].copy()
    if ret.empty:
        return pd.DataFrame()
    total_cases = len(ret)
    total_refund = float(ret["refund_amount"].sum())

    res = (
        ret.groupby(["reason_code", "reason_group"], as_index=False)
        .agg(
            so_ca=("order_id", "count"),
            refund_amount=("refund_amount", "sum"),
        )
    )
    res["bo_phan"] = res["reason_group"].map(GROUP_DEPARTMENT)
    res["pct_ca"] = (res["so_ca"] / total_cases * 100.0).round(1)
    res["pct_refund"] = (res["refund_amount"] / total_refund * 100.0).round(1) if total_refund > 0 else 0.0
    res["refund_mil"] = (res["refund_amount"] / 1e6).round(2)
    return res.sort_values("refund_amount", ascending=False).reset_index(drop=True)


def category_reason_heatmap(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bảng 4.3: Ma trận Ngành hàng × Nhóm nguyên nhân (% số ca của từng ngành)."""
    ret = df[df["is_returned"]].copy()
    if ret.empty:
        return pd.DataFrame(), pd.DataFrame()

    # Tỷ lệ trả theo ngành
    cat_rate = (
        df.groupby("category", as_index=False)
        .agg(total_orders=("order_id", "count"), returned_orders=("is_returned", "sum"))
    )
    cat_rate["return_rate"] = (cat_rate["returned_orders"] / cat_rate["total_orders"] * 100.0).round(1)

    ct = pd.crosstab(ret["category"], ret["reason_group"], normalize="index") * 100.0
    ct = ct.round(1)

    # Dạng long cho Altair heatmap
    long_df = ct.reset_index().melt(id_vars="category", var_name="reason_group", value_name="pct")
    long_df = long_df.merge(cat_rate[["category", "return_rate"]], on="category", how="left")

    # Dạng wide cho bảng hiển thị
    wide_df = cat_rate[["category", "return_rate", "returned_orders"]].merge(ct.reset_index(), on="category", how="inner")
    wide_df = wide_df.sort_values("return_rate", ascending=False).reset_index(drop=True)
    return long_df, wide_df


def refund_group_by_region(df: pd.DataFrame) -> pd.DataFrame:
    """Bảng 5.3 phần gốc: Tiền hoàn (triệu VNĐ) theo Nhóm nguyên nhân × Vùng miền."""
    ret = df[df["is_returned"]].copy()
    if ret.empty:
        return pd.DataFrame()
    piv = (
        ret.pivot_table(
            index="reason_group",
            columns="region",
            values="refund_amount",
            aggfunc="sum",
            fill_value=0.0,
        )
        / 1e6
    )
    for col in ["Bắc", "Trung", "Nam"]:
        if col not in piv.columns:
            piv[col] = 0.0
    piv = piv[["Bắc", "Trung", "Nam"]]
    piv["Cả nước"] = piv.sum(axis=1)
    piv = piv.sort_values("Cả nước", ascending=False).round(2).reset_index()
    return piv
