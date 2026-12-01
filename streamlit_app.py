"""
streamlit_app.py — Điểm khởi chạy chính của ứng dụng EcomInsight (7 trang).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.data_loader import apply_filters, load_ecom_data

st.set_page_config(
    page_title="EcomInsight — Phân tích & giảm đổi trả TMĐT",
    page_icon=":material/insights:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Tải dữ liệu (đã cache)
bundle = load_ecom_data()
full_delivered = bundle["delivered"]
audit_stats = bundle["audit"]

# Các giá trị mặc định cho bộ lọc chung
min_date = full_delivered["order_date"].min().date()
max_date = full_delivered["order_date"].max().date()
all_regions = sorted(full_delivered["region"].dropna().unique().tolist())
all_cities = sorted(full_delivered["city"].dropna().unique().tolist())
all_categories = sorted(full_delivered["category"].dropna().unique().tolist())
all_sources = sorted(full_delivered["order_source"].dropna().unique().tolist())
all_payments = sorted(full_delivered["payment_method"].dropna().unique().tolist())

# Khởi tạo session state dùng chung giữa các trang
defaults = {
    "f_date_range": (min_date, max_date),
    "f_regions": all_regions,
    "f_cities": [],
    "f_categories": all_categories,
    "f_sources": all_sources,
    "f_payments": all_payments,
    "sim_e_pct": 20.0,
    "sim_s_pct": 20.0,
    "sim_u_pct": 2.5,
    "k_clusters": 4,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


def _reset_filters() -> None:
    st.session_state["f_date_range"] = (min_date, max_date)
    st.session_state["f_regions"] = all_regions
    st.session_state["f_cities"] = []
    st.session_state["f_categories"] = all_categories
    st.session_state["f_sources"] = all_sources
    st.session_state["f_payments"] = all_payments


# Điều hướng 7 trang theo Bảng 7.1
page = st.navigation(
    {
        "Phân tích & Chẩn đoán": [
            st.Page(
                "app_pages/01_overview.py",
                title="Tổng quan",
                icon=":material/dashboard:",
                url_path="tong-quan",
                help="Các chỉ số đổi trả tổng quan, xu hướng theo tháng và báo cáo làm sạch dữ liệu.",
            ),
            st.Page(
                "app_pages/02_region.py",
                title="Khu vực",
                icon=":material/public:",
                url_path="khu-vuc",
                help="So sánh tỷ lệ trả và tiền hoàn theo vùng miền và tỉnh/thành phố (ngưỡng tối thiểu 30 đơn).",
            ),
            st.Page(
                "app_pages/03_root_cause.py",
                title="Nguyên nhân",
                icon=":material/troubleshoot:",
                url_path="nguyen-nhan",
                help="So sánh chênh lệch tỷ lệ trả theo yếu tố, 4 nhóm nguyên nhân A–D và bản đồ nhiệt ngành hàng.",
            ),
            st.Page(
                "app_pages/04_clustering.py",
                title="Phân cụm",
                icon=":material/hub:",
                url_path="phan-cum",
                help="Phân cụm K-Means các ca trả hàng với thanh trượt chọn số cụm và so sánh tỷ trọng tiền hoàn.",
            ),
        ],
        "Hành động & Quyết định": [
            st.Page(
                "app_pages/05_auto_solutions.py",
                title="Giải pháp tự động",
                icon=":material/auto_fix_high:",
                url_path="giai-phap",
                help="Hệ thống luật tự động đề xuất giải pháp theo ngành hàng, vùng miền kèm KPI và xuất CSV.",
            ),
            st.Page(
                "app_pages/06_simulation.py",
                title="Mô phỏng Nếu… thì…",
                icon=":material/tune:",
                url_path="mo-phong",
                help="Mô phỏng tiền tiết kiệm theo nhóm nguyên nhân và lợi ích ròng khi chuyển đơn COD sang trả trước.",
            ),
            st.Page(
                "app_pages/07_ai_advisor.py",
                title="AI đề xuất",
                icon=":material/smart_toy:",
                url_path="ai-de-xuat",
                help="Báo cáo đề xuất quản trị do AI diễn giải từ kết quả Python đã tính kèm số liệu gốc đối chiếu.",
            ),
        ],
    },
    position="sidebar",
)

# Sidebar: Thương hiệu + Bộ lọc chung
with st.sidebar:
    st.markdown("### :material/insights: EcomInsight")
    st.caption("Giảm đổi trả TMĐT theo khu vực & ngành hàng")
    st.divider()

    st.markdown("**:material/filter_alt: Bộ lọc chung**")

    date_val = st.date_input(
        "Khoảng thời gian",
        key="f_date_range",
        min_value=min_date,
        max_value=max_date,
        format="DD/MM/YYYY",
    )
    if isinstance(date_val, tuple) and len(date_val) == 2:
        start_ts = pd.Timestamp(date_val[0])
        end_ts = pd.Timestamp(date_val[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    else:
        start_ts = pd.Timestamp(min_date)
        end_ts = pd.Timestamp(max_date) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)

    sel_regions = st.pills(
        "Vùng miền",
        options=all_regions,
        selection_mode="multi",
        key="f_regions",
    )
    if not sel_regions:
        sel_regions = all_regions

    available_cities = sorted(
        full_delivered.loc[full_delivered["region"].isin(sel_regions), "city"].dropna().unique().tolist()
    )
    sel_cities = st.multiselect(
        "Tỉnh / Thành phố (để trống = tất cả)",
        options=available_cities,
        key="f_cities",
        placeholder="Tất cả tỉnh/thành trong vùng",
    )

    sel_categories = st.multiselect(
        "Ngành hàng",
        options=all_categories,
        key="f_categories",
    )
    if not sel_categories:
        sel_categories = all_categories

    sel_sources = st.multiselect(
        "Kênh bán",
        options=all_sources,
        key="f_sources",
    )
    if not sel_sources:
        sel_sources = all_sources

    sel_payments = st.multiselect(
        "Phương thức thanh toán",
        options=all_payments,
        key="f_payments",
    )
    if not sel_payments:
        sel_payments = all_payments

    st.button(
        "Đặt lại bộ lọc",
        icon=":material/refresh:",
        on_click=_reset_filters,
        width="stretch",
    )

# Lọc dữ liệu và lưu vào session state cho các trang con
filtered_df = apply_filters(
    full_delivered,
    date_range=(start_ts, end_ts),
    regions=sel_regions,
    cities=sel_cities,
    categories=sel_categories,
    sources=sel_sources,
    payments=sel_payments,
)

st.session_state["filtered_df"] = filtered_df
st.session_state["full_delivered"] = full_delivered
st.session_state["audit_stats"] = audit_stats
st.session_state["scope_summary"] = (
    f"{start_ts.strftime('%d/%m/%Y')} – {end_ts.strftime('%d/%m/%Y')} | "
    f"Vùng: {', '.join(sel_regions)} | "
    f"{len(sel_categories)}/{len(all_categories)} ngành hàng"
)

with st.sidebar:
    st.divider()
    st.caption(
        f"Đang hiển thị **{len(filtered_df):,} / {len(full_delivered):,}** đơn đã giao "
        f"(**{int(filtered_df['is_returned'].sum()):,}** đơn trả)."
    )

# Tiêu đề chung của trang hiện tại
st.title(page.title, icon=page.icon)
page.run()
