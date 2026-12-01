"""
app_pages/01_overview.py — Trang 1: Tổng quan tình trạng đổi trả và kiểm toán làm sạch dữ liệu.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.analytics import compute_kpis, monthly_trend, reason_group_summary

df: pd.DataFrame = st.session_state["filtered_df"]
audit: dict = st.session_state["audit_stats"]
scope: str = st.session_state["scope_summary"]

st.caption(f"Phạm vi hiện tại: {scope}")

if df.empty:
    st.warning("Không có đơn hàng nào khớp với bộ lọc hiện tại. Hãy nới rộng hoặc đặt lại bộ lọc.", title="Không có dữ liệu")
    st.stop()

kpis = compute_kpis(df)
trend = monthly_trend(df)
reasons = reason_group_summary(df)

# Hàng 4 KPI chính với sparkline
spark_orders = trend["total_orders"].tolist() if len(trend) > 1 else None
spark_returns = trend["returned_orders"].tolist() if len(trend) > 1 else None
spark_rate = trend["return_rate"].tolist() if len(trend) > 1 else None
spark_refund = trend["refund_mil"].tolist() if len(trend) > 1 else None

with st.grid(4, gap="medium"):
    st.metric(
        "Đơn hàng đã giao",
        f"{kpis['total_orders']:,}",
        delta=f"GMV {kpis['total_gmv'] / 1e6:,.1f} tr",
        delta_color="off",
        chart_data=spark_orders,
        chart_type="area",
        border=True,
        height="stretch",
    )
    st.metric(
        "Số đơn bị trả",
        f"{kpis['returned_orders']:,}",
        delta=f"TB {kpis['avg_refund'] / 1e3:,.0f}k / ca",
        delta_color="off",
        chart_data=spark_returns,
        chart_type="bar",
        border=True,
        height="stretch",
    )
    st.metric(
        "Tỷ lệ đổi trả",
        f"{kpis['return_rate']:.1f}%",
        delta=f"COD {kpis['cod_rate']:.1f}% vs TT {kpis['prepaid_rate']:.1f}%",
        delta_color="inverse" if kpis["cod_gap"] > 5 else "off",
        chart_data=spark_rate,
        chart_type="line",
        border=True,
        height="stretch",
    )
    st.metric(
        "Tổng tiền hoàn",
        f"{kpis['total_refund'] / 1e6:,.1f} tr VNĐ",
        delta=f"{kpis['refund_share_gmv']:.1f}% tổng GMV",
        delta_color="off",
        chart_data=spark_refund,
        chart_type="area",
        border=True,
        height="stretch",
    )

st.space("small")

# Biểu đồ xu hướng theo tháng + Tóm tắt 4 nhóm nguyên nhân
col_left, col_right = st.columns([3, 2], gap="medium")

with col_left:
    with st.container(border=True):
        st.subheader("Xu hướng đổi trả và tiền hoàn theo tháng")
        metric_choice = st.segmented_control(
            "Chỉ số hiển thị",
            options=["Tiền hoàn (triệu VNĐ)", "Tỷ lệ trả (%)", "Số đơn trả"],
            default="Tiền hoàn (triệu VNĐ)",
            key="overview_trend_metric",
            label_visibility="collapsed",
        )
        y_map = {
            "Tiền hoàn (triệu VNĐ)": ("refund_mil", "Tiền hoàn (triệu VNĐ)", ".1f"),
            "Tỷ lệ trả (%)": ("return_rate", "Tỷ lệ trả (%)", ".1f"),
            "Số đơn trả": ("returned_orders", "Số đơn bị trả", ",.0f"),
        }
        y_col, y_title, y_fmt = y_map[metric_choice or "Tiền hoàn (triệu VNĐ)"]

        base = alt.Chart(trend).encode(
            x=alt.X("order_month:O", title="Tháng", axis=alt.Axis(labelAngle=-45)),
            tooltip=[
                alt.Tooltip("order_month:O", title="Tháng"),
                alt.Tooltip("total_orders:Q", title="Đơn đã giao", format=","),
                alt.Tooltip("returned_orders:Q", title="Đơn trả", format=","),
                alt.Tooltip("return_rate:Q", title="Tỷ lệ trả (%)", format=".1f"),
                alt.Tooltip("refund_mil:Q", title="Tiền hoàn (tr VNĐ)", format=",.2f"),
            ],
        )
        if y_col == "return_rate":
            chart = (
                base.mark_line(point=True, strokeWidth=2.5)
                .encode(y=alt.Y(f"{y_col}:Q", title=y_title))
                .properties(height=310)
            )
        else:
            chart = (
                base.mark_area(line={"strokeWidth": 2.5}, opacity=0.22, point=True)
                .encode(y=alt.Y(f"{y_col}:Q", title=y_title))
                .properties(height=310)
            )
        st.altair_chart(chart, alt=f"Xu hướng {y_title} theo tháng")

with col_right:
    with st.container(border=True):
        st.subheader("Cơ cấu tiền hoàn theo nhóm nguyên nhân")
        if not reasons.empty:
            donut = (
                alt.Chart(reasons)
                .mark_arc(innerRadius=58, outerRadius=105, cornerRadius=4)
                .encode(
                    theta=alt.Theta("refund_mil:Q", title="Tiền hoàn (triệu VNĐ)"),
                    color=alt.Color("reason_group:N", title="Nhóm nguyên nhân", legend=alt.Legend(orient="bottom", columns=2)),
                    tooltip=[
                        alt.Tooltip("reason_group:N", title="Nhóm"),
                        alt.Tooltip("so_ca:Q", title="Số ca", format=","),
                        alt.Tooltip("pct_ca:Q", title="Tỷ trọng ca (%)", format=".1f"),
                        alt.Tooltip("refund_mil:Q", title="Tiền hoàn (tr VNĐ)", format=",.1f"),
                        alt.Tooltip("pct_refund:Q", title="Tỷ trọng tiền hoàn (%)", format=".1f"),
                    ],
                )
                .properties(height=310)
            )
            st.altair_chart(donut, alt="Tỷ trọng tiền hoàn theo bốn nhóm nguyên nhân")
        else:
            st.info("Chưa có ca trả hàng trong phạm vi lọc.")

# Bảng kiểm toán làm sạch dữ liệu (Bảng 3.2 trong thuyết minh)
with st.expander("Kiểm tra chất lượng & kết quả làm sạch dữ liệu (Bảng 3.2)", icon=":material/verified:", expanded=False):
    audit_df = pd.DataFrame(
        [
            {
                "Chỉ tiêu": "Số dòng bảng returns",
                "Trước làm sạch": f"{audit['raw_returns_rows']:,}",
                "Sau làm sạch": f"{audit['clean_returns_rows']:,} (1 dòng / đơn)",
            },
            {
                "Chỉ tiêu": "Tổng tiền hoàn",
                "Trước làm sạch": f"{audit['raw_refund_total'] / 1e6:,.1f} triệu VNĐ",
                "Sau làm sạch": f"{audit['clean_refund_total'] / 1e6:,.1f} triệu VNĐ",
            },
            {
                "Chỉ tiêu": "Đơn có tiền hoàn lớn hơn giá trị đơn",
                "Trước làm sạch": f"{audit['pct_exceed_before']:.1f}%",
                "Sau làm sạch": f"{audit['pct_exceed_after']:.1f}%",
            },
            {
                "Chỉ tiêu": "Đơn có trả hàng nhưng trạng thái cũ là delivered",
                "Trước làm sạch": f"{audit['mismatched_status_count']:,} đơn",
                "Sau làm sạch": "0 đơn (đã chuẩn hóa thành returned)",
            },
        ]
    )
    st.dataframe(audit_df, hide_index=True, width="stretch", alt="So sánh bảng returns trước và sau khi làm sạch")
    st.caption(
        f"Tiền hoàn trước khi làm sạch bị phóng đại **{audit['inflation_factor']:.1f} lần**. "
        "Toàn bộ chỉ số trong ứng dụng đều sử dụng dữ liệu đã làm sạch."
    )
