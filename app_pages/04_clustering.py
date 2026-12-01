"""
app_pages/04_clustering.py — Trang 4: Phân cụm K-Means các ca trả hàng (Phần 4.3).
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.clustering import evaluate_silhouette_range, run_kmeans_clustering

df: pd.DataFrame = st.session_state["filtered_df"]
st.caption(f"Phạm vi hiện tại: {st.session_state['scope_summary']}")

ret_df = df[df["is_returned"]].copy()
if len(ret_df) < 10:
    st.warning("Cần ít nhất 10 ca trả hàng trong phạm vi lọc để chạy phân cụm K-Means.", title="Không đủ dữ liệu phân cụm")
    st.stop()

# Thanh điều khiển chọn số cụm k + đường cong Silhouette
top_l, top_r = st.columns([1, 1.5], gap="medium")

sil_df = evaluate_silhouette_range(ret_df, k_min=3, k_max=8)
best_k = int(sil_df.loc[sil_df["silhouette"].idxmax(), "k"]) if not sil_df.empty else 4

with top_l:
    with st.container(border=True, height="stretch"):
        st.subheader("Cấu hình K-Means")
        k_val = st.slider(
            "Chọn số cụm (k)",
            min_value=3,
            max_value=min(8, len(ret_df) - 1),
            value=min(int(st.session_state.get("k_clusters", 4)), min(8, len(ret_df) - 1)),
            step=1,
            key="k_clusters",
        )
        res = run_kmeans_clustering(ret_df, n_clusters=k_val)
        st.metric(
            "Hệ số Silhouette hiện tại",
            f"{res['silhouette']:.4f}",
            delta=f"Gợi ý tối ưu: k = {best_k}",
            delta_color="off",
            border=True,
        )
        st.caption(
            "Đặc trưng đầu vào: nhóm nguyên nhân, ngành hàng, kênh bán, vùng miền, thanh toán, "
            "số lượng trả, tiền hoàn và số ngày từ lúc nhận đến lúc trả."
        )

with top_r:
    with st.container(border=True, height="stretch"):
        st.subheader("Đánh giá hệ số Silhouette theo số cụm (k = 3–8)")
        if not sil_df.empty:
            sil_chart = (
                alt.Chart(sil_df)
                .mark_line(point=alt.OverlayMarkDef(size=90), strokeWidth=2.5)
                .encode(
                    x=alt.X("k:O", title="Số cụm (k)"),
                    y=alt.Y("silhouette:Q", title="Silhouette Score", scale=alt.Scale(zero=False)),
                    tooltip=[
                        alt.Tooltip("k:O", title="Số cụm"),
                        alt.Tooltip("silhouette:Q", title="Silhouette", format=".4f"),
                    ],
                )
                .properties(height=230)
            )
            st.altair_chart(sil_chart, alt="Đường cong hệ số Silhouette theo số cụm từ 3 đến 8")

st.space("small")

profile_df: pd.DataFrame = res["profile_df"]
if profile_df.empty:
    st.info("Không thể tạo hồ sơ cụm với phạm vi hiện tại.")
    st.stop()

# Biểu đồ so sánh % số ca vs % tiền hoàn của từng cụm
col_chart, col_cards = st.columns([1.25, 1], gap="medium")

with col_chart:
    with st.container(border=True):
        st.subheader("So sánh % số ca trả và % tiền hoàn theo từng cụm")
        st.caption("Cụm có cột % Tiền hoàn cao hơn hẳn % Số ca là nhóm rủi ro giá trị cao cần ưu tiên kiểm soát.")
        melt_df = profile_df.melt(
            id_vars="cluster_name",
            value_vars=["pct_ca", "pct_refund"],
            var_name="Chỉ số",
            value_name="Tỷ trọng (%)",
        )
        melt_df["Chỉ số"] = melt_df["Chỉ số"].map({"pct_ca": "% Số ca trả", "pct_refund": "% Tiền hoàn"})
        bar_cl = (
            alt.Chart(melt_df)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("cluster_name:N", sort=profile_df["cluster_name"].tolist(), title="Cụm ca trả hàng", axis=alt.Axis(labelAngle=-12)),
                y=alt.Y("Tỷ trọng (%):Q", title="Tỷ trọng (%)"),
                xOffset="Chỉ số:N",
                color=alt.Color("Chỉ số:N", title="Chỉ số"),
                tooltip=[
                    alt.Tooltip("cluster_name:N", title="Cụm"),
                    alt.Tooltip("Chỉ số:N", title="Chỉ số"),
                    alt.Tooltip("Tỷ trọng (%):Q", title="Tỷ trọng (%)", format=".1f"),
                ],
            )
            .properties(height=340)
        )
        st.altair_chart(bar_cl, alt="So sánh tỷ trọng số ca và tỷ trọng tiền hoàn giữa các cụm K-Means")

with col_cards:
    with st.container(border=True):
        st.subheader("Điểm nhấn hồ sơ các cụm (xếp theo tiền hoàn)")
        for _, row in profile_df.iterrows():
            badge_color = "red" if row["impact_ratio"] >= 1.8 else ("orange" if row["impact_ratio"] >= 1.1 else "blue")
            with st.container(border=True):
                h_l, h_r = st.columns([3, 1], vertical_alignment="center")
                with h_l:
                    st.markdown(f"**{row['cluster_name']}**")
                with h_r:
                    st.badge(f"{row['refund_mil']:.1f} tr ({row['pct_refund']:.1f}%)", color=badge_color)
                st.caption(
                    f"{row['so_ca']} ca ({row['pct_ca']:.1f}%) · TB **{row['avg_refund_k']:,.0f}k**/ca · "
                    f"SL TB {row['avg_qty']:.1f} · Trả sau {row['avg_days']:.1f} ngày · COD {row['cod_pct']:.0f}%"
                )

st.space("small")

# Bảng hồ sơ đầy đủ (Bảng 4.4)
with st.container(border=True):
    st.subheader("Bảng hồ sơ chi tiết các cụm ca trả hàng")
    disp = profile_df[
        [
            "cluster_name",
            "so_ca",
            "pct_ca",
            "refund_mil",
            "pct_refund",
            "avg_refund_k",
            "avg_qty",
            "avg_days",
            "cod_pct",
            "top_reason",
            "top_category",
        ]
    ].rename(
        columns={
            "cluster_name": "Cụm",
            "so_ca": "Số ca",
            "pct_ca": "% Ca",
            "refund_mil": "Tiền hoàn (tr)",
            "pct_refund": "% Tiền hoàn",
            "avg_refund_k": "TB/ca (nghìn)",
            "avg_qty": "SL TB",
            "avg_days": "Ngày trả TB",
            "cod_pct": "% COD",
            "top_reason": "Nhóm nguyên nhân chính",
            "top_category": "Ngành nổi trội",
        }
    )
    st.dataframe(disp, hide_index=True, width="stretch", alt="Bảng hồ sơ chi tiết từng cụm K-Means")
