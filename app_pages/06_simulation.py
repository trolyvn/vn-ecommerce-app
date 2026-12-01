"""
app_pages/06_simulation.py — Trang 6: Mô phỏng "Nếu… thì…" (Phần 5.2 & 5.3).
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.simulation import SOLUTION_LIBRARY, simulate_cod_conversion, simulate_group_reduction

df: pd.DataFrame = st.session_state["filtered_df"]
st.caption(f"Phạm vi hiện tại: {st.session_state['scope_summary']}")

if df.empty or int(df["is_returned"].sum()) == 0:
    st.warning("Không có ca trả hàng trong phạm vi lọc để chạy mô phỏng.", title="Không có dữ liệu")
    st.stop()

sim_mode = st.segmented_control(
    "Chọn kịch bản mô phỏng",
    options=[
        "Mô phỏng 1 — Giảm tiền hoàn theo nhóm & khu vực",
        "Mô phỏng 2 — Chuyển đơn COD sang trả trước",
    ],
    default="Mô phỏng 1 — Giảm tiền hoàn theo nhóm & khu vực",
    key="sim_tab_mode",
    label_visibility="collapsed",
)

st.space("small")

if sim_mode == "Mô phỏng 1 — Giảm tiền hoàn theo nhóm & khu vực":
    all_groups = list(SOLUTION_LIBRARY.keys())
    all_regions = sorted(df["region"].dropna().unique().tolist())
    all_cats = sorted(df["category"].dropna().unique().tolist())

    with st.container(border=True):
        st.subheader("Thiết lập tham số Mô phỏng 1")
        st.caption("Công thức: Tiền tiết kiệm = R(phạm vi, nhóm) × e")
        c1, c2 = st.columns([1.4, 1], gap="medium")
        with c1:
            sel_groups = st.pills(
                "Nhóm nguyên nhân can thiệp",
                options=all_groups,
                default=all_groups,
                selection_mode="multi",
                key="sim1_groups",
            )
            sel_regions = st.pills(
                "Vùng miền triển khai",
                options=all_regions,
                default=all_regions,
                selection_mode="multi",
                key="sim1_regions",
            )
        with c2:
            sel_cats = st.multiselect(
                "Ngành hàng áp dụng",
                options=all_cats,
                default=all_cats,
                key="sim1_cats",
            )
            e_pct = st.slider(
                "Mức hiệu quả giải pháp e (%)",
                min_value=5.0,
                max_value=50.0,
                value=float(st.session_state.get("sim_e_pct", 20.0)),
                step=5.0,
                key="sim_e_pct",
            )

    if not sel_groups or not sel_regions or not sel_cats:
        st.info("Hãy chọn ít nhất 1 nhóm nguyên nhân, 1 vùng và 1 ngành hàng.")
        st.stop()

    sim1 = simulate_group_reduction(df, sel_groups, sel_regions, sel_cats, efficiency_pct=e_pct)

    with st.grid(4, gap="medium"):
        st.metric("Tiền hoàn trong phạm vi", f"{sim1['scoped_refund_mil']:,.1f} tr", delta=f"{sim1['scoped_cases']} ca trả", delta_color="off", border=True, height="stretch")
        st.metric("Hiệu quả kỳ vọng (e)", f"{e_pct:.0f}%", delta="Tỷ lệ ca ngăn được", delta_color="off", border=True, height="stretch")
        st.metric("Ca trả tránh được", f"{sim1['avoided_cases']:,.1f} ca", delta=f"Trên {sim1['scoped_cases']} ca", delta_color="off", border=True, height="stretch")
        st.metric("Tiền hoàn tiết kiệm", f"{sim1['saving_mil']:,.1f} tr VNĐ", delta=f"Giảm {sim1['saving_pct_of_total']:.1f}% tổng tiền hoàn", border=True, height="stretch")

    st.space("small")

    bd = sim1["breakdown_df"]
    if not bd.empty:
        col_l, col_r = st.columns([1.15, 1], gap="medium")
        with col_l:
            with st.container(border=True):
                st.subheader("So sánh tiền tiết kiệm theo kịch bản 10% / 20% / 30%")
                scen_long = bd.melt(
                    id_vars="reason_group",
                    value_vars=["Tiết kiệm (10%)", "Tiết kiệm (20%)", "Tiết kiệm (30%)"],
                    var_name="Kịch bản",
                    value_name="Tiết kiệm (tr VNĐ)",
                )
                ch = (
                    alt.Chart(scen_long)
                    .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                    .encode(
                        x=alt.X("reason_group:N", title="Nhóm nguyên nhân", axis=alt.Axis(labelAngle=-10)),
                        y=alt.Y("Tiết kiệm (tr VNĐ):Q", title="Tiền tiết kiệm (triệu VNĐ)"),
                        xOffset="Kịch bản:N",
                        color=alt.Color("Kịch bản:N", title="Kịch bản"),
                        tooltip=[
                            alt.Tooltip("reason_group:N", title="Nhóm"),
                            alt.Tooltip("Kịch bản:N", title="Kịch bản"),
                            alt.Tooltip("Tiết kiệm (tr VNĐ):Q", title="Tiết kiệm (tr)", format=",.2f"),
                        ],
                    )
                    .properties(height=300)
                )
                st.altair_chart(ch, alt="So sánh tiền hoàn tiết kiệm theo ba kịch bản 10%, 20%, 30%")

        with col_r:
            with st.container(border=True):
                st.subheader("Bảng chi tiết theo vùng & kịch bản (triệu VNĐ)")
                st.dataframe(bd, hide_index=True, width="stretch", alt="Bảng mô phỏng tiết kiệm theo nhóm nguyên nhân và vùng miền")

else:
    with st.container(border=True):
        st.subheader("Thiết lập tham số Mô phỏng 2 (COD → Trả trước)")
        st.caption("Công thức: Lợi ích ròng = N_COD × s × [(p_COD − p_TT) × R̄_COD − u × V̄_COD]")
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            s_pct = st.slider(
                "Tỷ lệ đơn COD chuyển sang trả trước s (%)",
                min_value=5.0,
                max_value=50.0,
                value=float(st.session_state.get("sim_s_pct", 20.0)),
                step=5.0,
                key="sim_s_pct",
            )
        with c2:
            u_pct = st.slider(
                "Mức ưu đãi khuyến khích trả trước u (%)",
                min_value=0.5,
                max_value=6.0,
                value=float(st.session_state.get("sim_u_pct", 2.5)),
                step=0.5,
                key="sim_u_pct",
            )

    sim2 = simulate_cod_conversion(df, conversion_rate_pct=s_pct, incentive_pct=u_pct)
    if not sim2.get("valid"):
        st.info("Phạm vi lọc hiện tại không có đơn COD để mô phỏng.")
        st.stop()

    cur = sim2["current"]
    with st.grid(4, gap="medium"):
        st.metric("Đơn COD chuyển đổi", f"{int(cur['converted_orders']):,} đơn", delta=f"Trên {sim2['n_cod']:,} đơn COD", delta_color="off", border=True, height="stretch")
        st.metric("Tiền hoàn tiết kiệm", f"{cur['refund_saved_mil']:,.2f} tr", delta=f"Tránh ~{cur['avoided_returns']:.1f} ca trả", delta_color="off", border=True, height="stretch")
        st.metric("Chi phí ưu đãi", f"{cur['incentive_cost_mil']:,.2f} tr", delta=f"Ưu đãi {u_pct:.1f}% / đơn", delta_color="off", border=True, height="stretch")
        st.metric(
            "Lợi ích ròng",
            f"{cur['net_benefit_mil']:,.2f} tr VNĐ",
            delta=f"{cur['net_per_order_vnd']:+,.0f} VNĐ / đơn chuyển",
            delta_color="normal" if cur["net_benefit_mil"] >= 0 else "inverse",
            border=True,
            height="stretch",
        )

    st.space("small")

    col_l, col_r = st.columns([1.1, 1], gap="medium")
    with col_l:
        with st.container(border=True):
            st.subheader("Cơ cấu Lợi ích ròng ở các mức chuyển đổi 10% / 20% / 30%")
            sc_df = sim2["scenarios_df"]
            sc_long = sc_df.melt(
                id_vars="Tỷ lệ chuyển (%)",
                value_vars=["Tiền hoàn tiết kiệm (tr)", "Chi phí ưu đãi (tr)", "Lợi ích ròng (tr)"],
                var_name="Thành phần",
                value_name="Giá trị (tr VNĐ)",
            )
            ch2 = (
                alt.Chart(sc_long)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Tỷ lệ chuyển (%):O", title="Tỷ lệ chuyển đổi s (%)"),
                    y=alt.Y("Giá trị (tr VNĐ):Q", title="Triệu VNĐ"),
                    xOffset="Thành phần:N",
                    color=alt.Color("Thành phần:N", title="Thành phần"),
                    tooltip=[
                        alt.Tooltip("Tỷ lệ chuyển (%):O", title="Tỷ lệ s (%)"),
                        alt.Tooltip("Thành phần:N", title="Thành phần"),
                        alt.Tooltip("Giá trị (tr VNĐ):Q", title="Triệu VNĐ", format=",.2f"),
                    ],
                )
                .properties(height=290)
            )
            st.altair_chart(ch2, alt="So sánh tiền tiết kiệm, chi phí ưu đãi và lợi ích ròng khi chuyển đơn COD")

    with col_r:
        with st.container(border=True):
            st.subheader("Bảng kịch bản COD → Trả trước (Bảng 5.4)")
            st.dataframe(sim2["scenarios_df"], hide_index=True, width="stretch", alt="Bảng mô phỏng chuyển đổi COD sang trả trước")
            st.caption(
                f"Tham số đo từ dữ liệu: p_COD = **{sim2['p_cod_pct']}%**, p_TT = **{sim2['p_tt_pct']}%**, "
                f"R̄_COD = **{sim2['r_bar_cod_mil']:.3f} tr**, V̄_COD = **{sim2['v_bar_cod_mil']:.3f} tr**. "
                "Lưu ý: không cộng dồn trực tiếp lợi ích này vào Mô phỏng 1 do trùng một phần với Nhóm D."
            )
