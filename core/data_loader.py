"""
core/data_loader.py — Tải, làm sạch và ghép 7 bảng dữ liệu EcomInsight (vn-ecommerce-data).
Áp dụng đúng quy tắc làm sạch tại Phần 3.3 thuyết minh đề tài.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "vn-ecommerce-data-main"

REASON_TO_GROUP: dict[str, str] = {
    "Không vừa kích cỡ (size)": "A. Sai lệch kỳ vọng",
    "Sản phẩm không giống mô tả": "A. Sai lệch kỳ vọng",
    "Giao sai mẫu mã hoặc màu sắc": "B. Lỗi đóng gói & kho",
    "Thiếu phụ kiện hoặc quà tặng kèm": "B. Lỗi đóng gói & kho",
    "Hư hỏng, móp méo trong quá trình vận chuyển": "C. Chất lượng & vận chuyển",
    "Sản phẩm bị lỗi kỹ thuật từ nhà sản xuất": "C. Chất lượng & vận chuyển",
    "Đổi ý không còn nhu cầu sử dụng": "D. Hành vi người mua",
}

GROUP_SHORT_CODE: dict[str, str] = {
    "A. Sai lệch kỳ vọng": "A",
    "B. Lỗi đóng gói & kho": "B",
    "C. Chất lượng & vận chuyển": "C",
    "D. Hành vi người mua": "D",
}

GROUP_DEPARTMENT: dict[str, str] = {
    "A. Sai lệch kỳ vọng": "Nội dung sản phẩm",
    "B. Lỗi đóng gói & kho": "Kho & đóng gói",
    "C. Chất lượng & vận chuyển": "QC, đóng gói & vận chuyển",
    "D. Hành vi người mua": "Chính sách thanh toán & bán hàng",
}

# Tọa độ trung tâm các tỉnh/thành Việt Nam (phục vụ bản đồ Trang 2)
PROVINCE_COORDS: dict[str, tuple[float, float]] = {
    "Hà Nội": (21.0285, 105.8542),
    "TP. Hồ Chí Minh": (10.8231, 106.6297),
    "Hồ Chí Minh": (10.8231, 106.6297),
    "Đà Nẵng": (16.0544, 108.2022),
    "Hải Phòng": (20.8449, 106.6881),
    "Cần Thơ": (10.0452, 105.7469),
    "Bình Dương": (11.1604, 106.6669),
    "Đồng Nai": (10.9574, 106.8427),
    "Bà Rịa - Vũng Tàu": (10.5417, 107.2430),
    "Quảng Ninh": (21.0064, 107.2925),
    "Bắc Ninh": (21.1861, 106.0763),
    "Hải Dương": (20.9373, 106.3146),
    "Hưng Yên": (20.6464, 106.0511),
    "Vĩnh Phúc": (21.3089, 105.6049),
    "Thái Nguyên": (21.5672, 105.8252),
    "Bắc Giang": (21.2819, 106.1975),
    "Phú Thọ": (21.3227, 105.4019),
    "Nam Định": (20.4388, 106.1621),
    "Thái Bình": (20.4463, 106.3366),
    "Ninh Bình": (20.2506, 105.9745),
    "Hà Nam": (20.5453, 105.9122),
    "Lào Cai": (22.4856, 103.9707),
    "Yên Bái": (21.7168, 104.8986),
    "Tuyên Quang": (21.8236, 105.2142),
    "Lạng Sơn": (21.8537, 106.7615),
    "Cao Bằng": (22.6657, 106.2579),
    "Bắc Kạn": (22.1470, 105.8348),
    "Hà Giang": (22.8233, 104.9836),
    "Điện Biên": (21.3860, 103.0230),
    "Lai Châu": (22.3964, 103.4582),
    "Sơn La": (21.3256, 103.9188),
    "Hòa Bình": (20.8172, 105.3376),
    "Thanh Hóa": (19.8067, 105.7852),
    "Nghệ An": (18.6796, 105.6813),
    "Hà Tĩnh": (18.3559, 105.8877),
    "Quảng Bình": (17.4689, 106.6223),
    "Quảng Trị": (16.8163, 107.1003),
    "Thừa Thiên Huế": (16.4637, 107.5909),
    "Quảng Nam": (15.5394, 108.0191),
    "Quảng Ngãi": (15.1214, 108.8044),
    "Bình Định": (13.7820, 109.2197),
    "Phú Yên": (13.0955, 109.3209),
    "Khánh Hòa": (12.2388, 109.1967),
    "Ninh Thuận": (11.5643, 108.9886),
    "Bình Thuận": (10.9289, 108.1021),
    "Kon Tum": (14.3497, 108.0005),
    "Gia Lai": (13.9833, 108.0000),
    "Đắk Lắk": (12.6667, 108.0500),
    "Đắk Nông": (12.0033, 107.6876),
    "Lâm Đồng": (11.9404, 108.4583),
    "Tây Ninh": (11.3100, 106.0983),
    "Bình Phước": (11.5350, 106.8832),
    "Long An": (10.5359, 106.4137),
    "Tiền Giang": (10.3600, 106.3600),
    "Bến Tre": (10.2434, 106.3756),
    "Vĩnh Long": (10.2537, 105.9722),
    "Trà Vinh": (9.9347, 106.3453),
    "Đồng Tháp": (10.4560, 105.6352),
    "An Giang": (10.3864, 105.4352),
    "Kiên Giang": (10.0125, 105.0809),
    "Hậu Giang": (9.7845, 105.4701),
    "Sóc Trăng": (9.6037, 105.9739),
    "Bạc Liêu": (9.2940, 105.7216),
    "Cà Mau": (9.1768, 105.1524),
}


def _match_coords(city_name: str) -> tuple[float, float]:
    """Ánh xạ tên tỉnh/thành (có hoặc không có tiền tố Tỉnh/Thành phố) sang (lat, lon)."""
    if not isinstance(city_name, str):
        return (16.0, 106.5)
    cleaned = (
        city_name.replace("Thành phố ", "")
        .replace("Tỉnh ", "")
        .replace("TP. ", "")
        .strip()
    )
    if city_name in PROVINCE_COORDS:
        return PROVINCE_COORDS[city_name]
    if cleaned in PROVINCE_COORDS:
        return PROVINCE_COORDS[cleaned]
    for key, coord in PROVINCE_COORDS.items():
        if key in cleaned or cleaned in key:
            return coord
    return (16.0, 106.5)


@st.cache_data(ttl="1h", show_spinner=False)
def load_ecom_data() -> dict[str, Any]:
    """Đọc 7 bảng CSV, làm sạch returns và trả về dataframe đã ghép kèm báo cáo kiểm tra."""
    orders = pd.read_csv(DATA_DIR / "orders.csv")
    items = pd.read_csv(DATA_DIR / "order_items.csv")
    products = pd.read_csv(DATA_DIR / "products.csv")
    geo = pd.read_csv(DATA_DIR / "geography.csv")
    customers = pd.read_csv(DATA_DIR / "customers.csv")
    shipments = pd.read_csv(DATA_DIR / "shipments.csv")
    returns_raw = pd.read_csv(DATA_DIR / "returns.csv")

    # Chuẩn hóa thời gian
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    shipments["ship_date"] = pd.to_datetime(shipments["ship_date"])
    shipments["delivery_date"] = pd.to_datetime(shipments["delivery_date"])
    returns_raw["return_date"] = pd.to_datetime(returns_raw["return_date"])

    # Ghép các bảng cốt lõi
    df = (
        orders.merge(items, on="order_id", how="left")
        .merge(products[["product_id", "product_name", "category", "segment", "price", "cogs"]], on="product_id", how="left")
        .merge(geo[["zip", "city", "region", "district"]], on="zip", how="left")
        .merge(customers[["customer_id", "gender", "age_group", "acquisition_channel"]], on="customer_id", how="left")
        .merge(shipments[["order_id", "ship_date", "delivery_date", "shipping_fee"]], on="order_id", how="left")
    )

    # Giá trị đơn thực trả (đã trừ chiết khấu)
    df["order_value"] = (df["unit_price"] * df["quantity"] - df["discount_amount"].fillna(0)).clip(lower=0)
    df["effective_unit_price"] = df["order_value"] / df["quantity"].replace(0, np.nan)
    df["shipping_days"] = (df["delivery_date"] - df["ship_date"]).dt.total_seconds() / 86400.0
    df["payment_group"] = np.where(df["payment_method"] == "COD", "COD", "Trả trước")
    df["order_month"] = df["order_date"].dt.to_period("M").astype(str)

    # Kiểm toán returns trước làm sạch
    raw_returns_rows = len(returns_raw)
    raw_refund_total = float(returns_raw["refund_amount"].sum())
    raw_per_order = returns_raw.groupby("order_id")["refund_amount"].sum().reset_index()
    raw_check = raw_per_order.merge(df[["order_id", "order_value"]], on="order_id", how="left")
    pct_exceed_before = float((raw_check["refund_amount"] > raw_check["order_value"]).mean() * 100)

    # Làm sạch returns theo Phần 3.3:
    # 1. Giữ ca trả sớm nhất cho mỗi đơn
    returns_clean = (
        returns_raw.sort_values("return_date", ascending=True)
        .drop_duplicates(subset=["order_id"], keep="first")
        .copy()
    )
    # 2. Ghép số lượng mua & đơn giá thực trả để giới hạn số lượng và tính lại tiền hoàn
    returns_clean = returns_clean.merge(
        df[["order_id", "quantity", "effective_unit_price", "order_value"]],
        on="order_id",
        how="left",
    )
    returns_clean["return_quantity"] = np.minimum(
        returns_clean["return_quantity"], returns_clean["quantity"]
    ).astype(int)
    returns_clean["refund_amount"] = (
        returns_clean["return_quantity"] * returns_clean["effective_unit_price"]
    ).round(0)
    returns_clean["reason_group"] = returns_clean["return_reason"].map(REASON_TO_GROUP).fillna("Khác")
    returns_clean["reason_code"] = returns_clean["reason_group"].map(GROUP_SHORT_CODE).fillna("Khác")

    # Ghép returns đã làm sạch vào bảng chính
    df = df.merge(
        returns_clean[
            [
                "order_id",
                "return_id",
                "return_date",
                "return_reason",
                "reason_group",
                "reason_code",
                "return_quantity",
                "refund_amount",
            ]
        ],
        on="order_id",
        how="left",
    )

    df["is_returned"] = df["return_id"].notna()
    df["refund_amount"] = df["refund_amount"].fillna(0.0)
    df["return_quantity"] = df["return_quantity"].fillna(0).astype(int)
    df["days_to_return"] = (df["return_date"] - df["delivery_date"]).dt.total_seconds() / 86400.0

    # Đếm số đơn có trả hàng nhưng trạng thái cũ vẫn là delivered
    mismatched_status_count = int((df["is_returned"] & (df["order_status"] == "delivered")).sum())

    # 3. Đặt lại trạng thái cho toàn bộ đơn có trả hàng thành returned
    df.loc[df["is_returned"], "order_status"] = "returned"

    # Lọc tập đơn đã giao (delivered + returned) theo đúng phạm vi phân tích (1.600 đơn)
    delivered_df = df[df["order_status"].isin(["delivered", "returned"])].copy()

    # Tọa độ tỉnh/thành cho bản đồ
    coords = delivered_df["city"].apply(_match_coords)
    delivered_df["lat"] = [c[0] for c in coords]
    delivered_df["lon"] = [c[1] for c in coords]

    clean_refund_total = float(delivered_df["refund_amount"].sum())
    pct_exceed_after = float(
        (
            delivered_df.loc[delivered_df["is_returned"], "refund_amount"]
            > delivered_df.loc[delivered_df["is_returned"], "order_value"] + 1
        ).mean()
        * 100
    )

    audit_stats = {
        "total_orders_all": len(df),
        "delivered_orders": len(delivered_df),
        "returned_orders": int(delivered_df["is_returned"].sum()),
        "raw_returns_rows": raw_returns_rows,
        "clean_returns_rows": int(len(returns_clean)),
        "raw_refund_total": raw_refund_total,
        "clean_refund_total": clean_refund_total,
        "pct_exceed_before": pct_exceed_before,
        "pct_exceed_after": pct_exceed_after,
        "mismatched_status_count": mismatched_status_count,
        "inflation_factor": raw_refund_total / clean_refund_total if clean_refund_total > 0 else 0.0,
    }

    return {
        "all_orders": df,
        "delivered": delivered_df,
        "returns_clean": delivered_df[delivered_df["is_returned"]].copy(),
        "audit": audit_stats,
    }


def apply_filters(
    delivered_df: pd.DataFrame,
    date_range: tuple[pd.Timestamp, pd.Timestamp],
    regions: list[str],
    cities: list[str],
    categories: list[str],
    sources: list[str],
    payments: list[str],
) -> pd.DataFrame:
    """Áp dụng bộ lọc chung từ sidebar lên dataframe đơn đã giao."""
    start_dt, end_dt = date_range
    mask = (
        (delivered_df["order_date"] >= start_dt)
        & (delivered_df["order_date"] <= end_dt)
        & (delivered_df["region"].isin(regions))
        & (delivered_df["category"].isin(categories))
        & (delivered_df["order_source"].isin(sources))
        & (delivered_df["payment_method"].isin(payments))
    )
    if cities:
        mask = mask & (delivered_df["city"].isin(cities))
    return delivered_df.loc[mask].copy()
