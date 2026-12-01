"""
app_pages/02_region.py — Trang 2: So sánh đổi trả và tiền hoàn theo vùng miền và tỉnh/thành phố.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.analytics import province_summary, refund_group_by_region, region_summary

df: pd.DataFrame = st.session_state["filtered_df"]
st.caption(f"Phạm vi hiện tại: {st.session_state['scope_summary']}")

if df.empty:
    st.warning("Không có dữ liệu trong phạm vi lọc hiện tại.", title="Không có dữ liệu")
    st.stop()

reg_df = region_summary(df)

# Hàng thẻ KPI 3 vùng
with st.grid(3, gap="medium"):
    for reg_name in ["Bắc", "Trung", "Nam"]:
        sub = reg_df[reg_df["region"] == reg_name]
        if not sub.empty:
            row = sub.iloc[0]
            st.metric(
                f"Miền {reg_name}",
                f"{row['refund_mil']:,.1f} tr VNĐ",
                delta=f"Tỷ lệ trả {row['return_rate']:.1f}% · {row['refund_share']:.1f}% tiền hoàn",
                delta_color="off",
                border=True,
                height="stretch",
            )
        else:
            st.metric(f"Miền {reg_name}", "0 tr VNĐ", delta="Không có trong bộ lọc", delta_color="off", border=True, height="stretch")

st.space("small")

# So sánh Vùng miền & Bản đồ Việt Nam
col1, col2 = st.columns([1.2, 1], gap="medium")

with col1:
    with st.container(border=True):
        st.subheader("Tiền hoàn theo nhóm nguyên nhân và vùng miền")
        grp_reg = refund_group_by_region(df)
        if not grp_reg.empty:
            long_reg = grp_reg.melt(
                id_vars="reason_group",
                value_vars=["Bắc", "Trung", "Nam"],
                var_name="Vùng",
                value_name="Tiền hoàn (tr VNĐ)",
            )
            chart_reg = (
                alt.Chart(long_reg)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("reason_group:N", title="Nhóm nguyên nhân", axis=alt.Axis(labelAngle=-12)),
                    y=alt.Y("Tiền hoàn (tr VNĐ):Q", title="Tiền hoàn (triệu VNĐ)"),
                    xOffset="Vùng:N",
                    color=alt.Color("Vùng:N", title="Vùng miền"),
                    tooltip=[
                        alt.Tooltip("reason_group:N", title="Nhóm"),
                        alt.Tooltip("Vùng:N", title="Vùng"),
                        alt.Tooltip("Tiền hoàn (tr VNĐ):Q", title="Tiền hoàn (tr)", format=",.2f"),
                    ],
                )
                .properties(height=320)
            )
            st.altair_chart(chart_reg, alt="So sánh tiền hoàn giữa miền Bắc, Trung, Nam theo nhóm nguyên nhân")
        else:
            st.info("Chưa có dữ liệu trả hàng để tổng hợp theo vùng.")

with col2:
    with st.container(border=True):
        st.subheader("Phân bố tiền hoàn trên bản đồ Việt Nam")
        prov_all = province_summary(df, min_orders=1)
        if not prov_all.empty:
            map_df = prov_all.copy()
            # Kích thước điểm tỉ lệ theo tiền hoàn
            map_df["size"] = (map_df["refund_mil"] * 12000).clip(lower=12000, upper=120000)
            st.map(
                map_df,
                latitude="lat",
                longitude="lon",
                size="size",
                height=320,
                alt="Bản đồ phân bố tiền hoàn đổi trả theo tỉnh thành Việt Nam",
            )
        else:
            st.info("Không có dữ liệu tọa độ tỉnh/thành.")

st.space("small")

# Phân tích cấp tỉnh/thành phố (lọc ngưỡng tối thiểu)
with st.container(border=True):
    top_bar_l, top_bar_r = st.columns([3, 1], vertical_alignment="bottom")
    with top_bar_l:
        st.subheader("Xếp hạng tỉnh/thành phố theo tỷ lệ trả và tiền hoàn")
        st.caption("Lọc theo ngưỡng số đơn tối thiểu để tránh kết luận nhiễu từ các tỉnh có quá ít đơn.")
    with top_bar_r:
        min_orders = st.slider("Ngưỡng đơn tối thiểu", min_value=5, max_value=50, value=30, step=5, key="reg_min_orders")

    prov_df = province_summary(df, min_orders=min_orders)
    if prov_df.empty:
        st.info(f"Không có tỉnh/thành nào đạt từ {min_orders} đơn trở lên trong phạm vi lọc. Hãy giảm ngưỡng.")
    else:
        c_chart, c_table = st.columns([1.2, 1], gap="medium")
        with c_chart:
            top_prov = prov_df.head(15)
            bar_prov = (
                alt.Chart(top_prov)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    y=alt.Y("city:N", sort="-x", title="Tỉnh / Thành phố"),
                    x=alt.X("return_rate:Q", title="Tỷ lệ trả (%)"),
                    color=alt.Color("region:N", title="Vùng"),
                    tooltip=[
                        alt.Tooltip("city:N", title="Tỉnh/TP"),
                        alt.Tooltip("region:N", title="Vùng"),
                        alt.Tooltip("total_orders:Q", title="Đơn giao", format=","),
                        alt.Tooltip("returned_orders:Q", title="Đơn trả", format=","),
                        alt.Tooltip("return_rate:Q", title="Tỷ lệ trả (%)", format=".1f"),
                        alt.Tooltip("refund_mil:Q", title="Tiền hoàn (tr VNĐ)", format=",.2f"),
                    ],
                )
                .properties(height=360)
            )
            st.altair_chart(bar_prov, alt="Xếp hạng tỉnh thành có tỷ lệ đổi trả cao nhất")

        with c_table:
            display_prov = prov_df[["city", "region", "total_orders", "returned_orders", "return_rate", "refund_mil"]].rename(
                columns={
                    "city": "Tỉnh / Thành phố",
                    "region": "Vùng",
                    "total_orders": "Đơn giao",
                    "returned_orders": "Đơn trả",
                    "return_rate": "Tỷ lệ trả (%)",
                    "refund_mil": "Tiền hoàn (tr)",
                }
            )
            st.dataframe(
                display_prov,
                hide_index=True,
                height=360,
                width="stretch",
                alt="Bảng thống kê đổi trả theo tỉnh thành",
            )
