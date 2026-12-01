"""
app_pages/05_auto_solutions.py — Trang 5: Hệ thống luật giải pháp tự động (Phần 5.1).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.simulation import SOLUTION_LIBRARY, generate_auto_solutions

df: pd.DataFrame = st.session_state["filtered_df"]
st.caption(f"Phạm vi hiện tại: {st.session_state['scope_summary']}")

if df.empty:
    st.warning("Không có dữ liệu trong phạm vi lọc hiện tại.", title="Không có dữ liệu")
    st.stop()

# Thanh chọn phạm vi chạy luật (Ngành, Vùng, Ngưỡng ca trả tối thiểu)
with st.container(border=True):
    c1, c2, c3 = st.columns([1.2, 1.2, 1], vertical_alignment="bottom")
    with c1:
        reg_opts = ["Tất cả"] + sorted(df["region"].dropna().unique().tolist())
        sel_reg = st.selectbox("Phạm vi vùng áp dụng luật", options=reg_opts, key="sol_region")
    with c2:
        cat_opts = ["Tất cả"] + sorted(df["category"].dropna().unique().tolist())
        sel_cat = st.selectbox("Phạm vi ngành hàng", options=cat_opts, key="sol_category")
    with c3:
        min_ret = st.slider("Ngưỡng ca trả tối thiểu / ngành", min_value=5, max_value=30, value=10, step=1, key="sol_min_ret")

res = generate_auto_solutions(df, selected_region=sel_reg, selected_category=sel_cat, min_returns=min_ret)
sol_df: pd.DataFrame = res["solutions_df"]
cod_rule: dict | None = res["cod_rule"]

# Banner Luật COD (Luật 2)
if cod_rule:
    if cod_rule["triggered"]:
        st.warning(
            (
                f"Tỷ lệ trả đơn COD đạt **{cod_rule['p_cod']}%** so với đơn trả trước **{cod_rule['p_prepaid']}%** "
                f"(chênh **{cod_rule['gap']} điểm %**, vượt ngưỡng kích hoạt 5 điểm %). "
                f"**Đề xuất ({cod_rule['department']})**: {cod_rule['action']}. **KPI**: {cod_rule['kpi']}."
            ),
            title="Luật COD được kích hoạt trên phạm vi hiện tại",
            icon=":material/payments:",
        )
    else:
        st.info(
            f"Chênh lệch tỷ lệ trả giữa COD ({cod_rule['p_cod']}%) và Trả trước ({cod_rule['p_prepaid']}%) là {cod_rule['gap']} điểm % (< 5 điểm %).",
            title="Luật COD chưa kích hoạt",
            icon=":material/check_circle:",
        )

st.space("small")

# Danh sách giải pháp ưu tiên + nút tải CSV
head_l, head_r = st.columns([3, 1], vertical_alignment="bottom")
with head_l:
    st.subheader(f"Danh sách giải pháp tự động ({len(sol_df)} đề xuất)")
    st.caption("Luật 1: ≥ 40% số ca → Giải pháp Chính; 30%–40% → Giải pháp Phụ. Xếp ưu tiên theo tiền hoàn giảm dần.")
with head_r:
    if not sol_df.empty:
        csv_bytes = sol_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Tải báo cáo CSV",
            data=csv_bytes,
            file_name="ecominsight_giai_phap_tu_dong.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

if sol_df.empty:
    st.info("Không có ngành hàng nào đạt ngưỡng kích hoạt luật trong phạm vi đang chọn. Hãy giảm ngưỡng ca trả tối thiểu hoặc chọn 'Tất cả'.")
else:
    # Hiển thị dạng thẻ hành động trực quan (Top 6)
    for _, row in sol_df.iterrows():
        is_primary = row["Loại đề xuất"] == "Chính"
        with st.container(border=True):
            r_top_l, r_top_r = st.columns([3, 1], vertical_alignment="center")
            with r_top_l:
                st.markdown(f"**#{int(row['Ưu tiên'])} · {row['Ngành hàng']}** — {row['Nhóm nguyên nhân']}")
            with r_top_r:
                st.badge(
                    f"{row['Loại đề xuất']} · {row['Tiền hoàn nhóm (triệu VNĐ)']:.1f} tr VNĐ",
                    color="red" if is_primary else "orange",
                )
            st.markdown(row["Câu đề xuất chuẩn hóa"])
            st.caption(
                f"Tỷ trọng ca: **{row['Tỷ trọng ca (%)']:.1f}%** ({int(row['Số ca trả'])} ca) · "
                f"Bộ phận: **{row['Bộ phận phụ trách']}** · KPI: {row['KPI theo dõi']}"
            )

    st.space("small")
    with st.expander("Xem dạng bảng đầy đủ & Thư viện 4 nhóm giải pháp (Bảng 5.1)", icon=":material/table_view:"):
        st.dataframe(
            sol_df.drop(columns=["Câu đề xuất chuẩn hóa"]),
            hide_index=True,
            width="stretch",
            alt="Bảng kết quả chạy luật giải pháp tự động theo ngành hàng",
        )
        lib_df = pd.DataFrame(
            [
                {
                    "Nhóm nguyên nhân": k,
                    "Bộ phận phụ trách": v["department"],
                    "Giải pháp chuẩn": v["action"],
                    "KPI theo dõi": v["kpi"],
                }
                for k, v in SOLUTION_LIBRARY.items()
            ]
        )
        st.dataframe(lib_df, hide_index=True, width="stretch", alt="Thư viện giải pháp theo bốn nhóm nguyên nhân")
