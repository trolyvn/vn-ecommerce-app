"""
app_pages/03_root_cause.py — Trang 3: Phân tích nguyên nhân đổi trả (Bảng 4.1–4.3 & Heatmap).
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.analytics import (
    category_reason_heatmap,
    factor_breakdown,
    factor_spread_summary,
    reason_group_summary,
)

df: pd.DataFrame = st.session_state["filtered_df"]
st.caption(f"Phạm vi hiện tại: {st.session_state['scope_summary']}")

if df.empty or int(df["is_returned"].sum()) == 0:
    st.warning("Không có ca trả hàng nào trong phạm vi lọc hiện tại.", title="Không có dữ liệu")
    st.stop()

# Phần 1: So sánh mức độ khác biệt theo từng yếu tố (Bảng 4.1)
col_a, col_b = st.columns([1.15, 1], gap="medium")

with col_a:
    with st.container(border=True):
        st.subheader("Mức chênh lệch tỷ lệ trả theo từng yếu tố")
        st.caption("Chỉ xét nhóm có từ 30 đơn trở lên (Bảng 4.1). Chênh lệch càng lớn càng đáng ưu tiên.")
        spread_df = factor_spread_summary(df, min_orders=30)
        if not spread_df.empty:
            st.dataframe(
                spread_df,
                hide_index=True,
                width="stretch",
                column_config={
                    "Chênh lệch (điểm %)": st.column_config.ProgressColumn(
                        "Chênh lệch (điểm %)",
                        format="%.1f điểm",
                        min_value=0,
                        max_value=float(max(25.0, spread_df["Chênh lệch (điểm %)"].max())),
                    )
                },
                alt="Bảng mức chênh lệch tỷ lệ trả theo các yếu tố đơn hàng",
            )
        else:
            st.info("Dữ liệu sau lọc có ít nhóm đạt ngưỡng 30 đơn.")

with col_b:
    with st.container(border=True):
        st.subheader("Chi tiết tỷ lệ trả theo yếu tố")
        factor_choice = st.segmented_control(
            "Chọn yếu tố phân tích",
            options=["Thanh toán", "Ngành hàng", "Kênh bán", "Nhóm tuổi"],
            default="Thanh toán",
            key="rc_factor_choice",
            label_visibility="collapsed",
        )
        col_map = {
            "Thanh toán": ("payment_method", "Phương thức thanh toán"),
            "Ngành hàng": ("category", "Ngành hàng"),
            "Kênh bán": ("order_source", "Kênh bán"),
            "Nhóm tuổi": ("age_group", "Nhóm tuổi"),
        }
        f_col, f_label = col_map[factor_choice or "Thanh toán"]
        bd_df = factor_breakdown(df, f_col, min_orders=1)

        bar_f = (
            alt.Chart(bd_df)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                y=alt.Y(f"{f_col}:N", sort="-x", title=f_label),
                x=alt.X("return_rate:Q", title="Tỷ lệ trả (%)"),
                tooltip=[
                    alt.Tooltip(f"{f_col}:N", title=f_label),
                    alt.Tooltip("total_orders:Q", title="Đơn giao", format=","),
                    alt.Tooltip("returned_orders:Q", title="Đơn trả", format=","),
                    alt.Tooltip("return_rate:Q", title="Tỷ lệ trả (%)", format=".1f"),
                    alt.Tooltip("refund_mil:Q", title="Tiền hoàn (tr VNĐ)", format=",.2f"),
                ],
            )
            .properties(height=270)
        )
        st.altair_chart(bar_f, alt=f"Tỷ lệ đổi trả theo {f_label}")

st.space("small")

# Phần 2: Bốn nhóm nguyên nhân A, B, C, D (Bảng 4.2)
with st.container(border=True):
    st.subheader("Bốn nhóm nguyên nhân đổi trả: Tỷ trọng số ca vs Tỷ trọng tiền hoàn")
    reasons_df = reason_group_summary(df)
    c1, c2 = st.columns([1.15, 1], gap="medium")

    with c1:
        comp_long = reasons_df.melt(
            id_vars="reason_group",
            value_vars=["pct_ca", "pct_refund"],
            var_name="Chỉ số",
            value_name="Tỷ trọng (%)",
        )
        comp_long["Chỉ số"] = comp_long["Chỉ số"].map(
            {"pct_ca": "% Số ca trả", "pct_refund": "% Tiền hoàn"}
        )
        comp_chart = (
            alt.Chart(comp_long)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("reason_group:N", title="Nhóm nguyên nhân", axis=alt.Axis(labelAngle=-10)),
                y=alt.Y("Tỷ trọng (%):Q", title="Tỷ trọng (%)"),
                xOffset="Chỉ số:N",
                color=alt.Color("Chỉ số:N", title="Chỉ số"),
                tooltip=[
                    alt.Tooltip("reason_group:N", title="Nhóm"),
                    alt.Tooltip("Chỉ số:N", title="Chỉ số"),
                    alt.Tooltip("Tỷ trọng (%):Q", title="Tỷ trọng (%)", format=".1f"),
                ],
            )
            .properties(height=280)
        )
        st.altair_chart(comp_chart, alt="So sánh tỷ trọng số ca và tỷ trọng tiền hoàn của bốn nhóm nguyên nhân")

    with c2:
        disp_r = reasons_df[["reason_group", "bo_phan", "so_ca", "pct_ca", "refund_mil", "pct_refund"]].rename(
            columns={
                "reason_group": "Nhóm nguyên nhân",
                "bo_phan": "Bộ phận phụ trách",
                "so_ca": "Số ca",
                "pct_ca": "% Ca",
                "refund_mil": "Tiền hoàn (tr)",
                "pct_refund": "% Tiền hoàn",
            }
        )
        st.dataframe(disp_r, hide_index=True, width="stretch", alt="Bảng bốn nhóm nguyên nhân đổi trả")

st.space("small")

# Phần 3: Bản đồ nhiệt Ngành hàng × Nhóm nguyên nhân (Bảng 4.3)
with st.container(border=True):
    st.subheader("Bản đồ nhiệt: Ngành hàng × Nhóm nguyên nhân (% số ca của từng ngành)")
    st.caption("Cho thấy mỗi ngành hàng mang một nhóm nguyên nhân nổi trội riêng biệt (Thời trang/Mỹ phẩm → Nhóm A; Điện tử/Nhà cửa → Nhóm C).")
    long_hm, wide_hm = category_reason_heatmap(df)

    if not long_hm.empty:
        base_hm = alt.Chart(long_hm).encode(
            x=alt.X("reason_group:N", title="Nhóm nguyên nhân", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("category:N", sort=wide_hm["category"].tolist(), title="Ngành hàng"),
        )
        rects = base_hm.mark_rect(cornerRadius=4, stroke="white", strokeWidth=1.5).encode(
            color=alt.Color("pct:Q", title="% số ca", scale=alt.Scale(scheme="blues")),
            tooltip=[
                alt.Tooltip("category:N", title="Ngành hàng"),
                alt.Tooltip("reason_group:N", title="Nhóm nguyên nhân"),
                alt.Tooltip("pct:Q", title="Tỷ trọng trong ngành (%)", format=".1f"),
                alt.Tooltip("return_rate:Q", title="Tỷ lệ trả ngành (%)", format=".1f"),
            ],
        )
        labels = base_hm.mark_text(fontWeight="bold", fontSize=12).encode(
            text=alt.Text("pct:Q", format=".1f"),
            color=alt.condition(alt.datum.pct > 38, alt.value("white"), alt.value("#0F172A")),
        )
        st.altair_chart((rects + labels).properties(height=360), alt="Bản đồ nhiệt tỷ trọng nhóm nguyên nhân theo từng ngành hàng")
