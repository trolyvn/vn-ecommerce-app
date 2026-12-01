"""
app_pages/07_ai_advisor.py — Trang 7: AI đề xuất giải pháp dựa trên kết quả Python (Phần 6).
"""
from __future__ import annotations

import json
import os

import pandas as pd
import streamlit as st

from core.ai_advisor import (
    build_ai_payload,
    call_llm_api,
    generate_grounded_offline_report,
)
from core.analytics import compute_kpis, factor_spread_summary, reason_group_summary
from core.clustering import run_kmeans_clustering
from core.simulation import (
    SOLUTION_LIBRARY,
    generate_auto_solutions,
    simulate_cod_conversion,
    simulate_group_reduction,
)

df: pd.DataFrame = st.session_state["filtered_df"]
scope: str = st.session_state["scope_summary"]
st.caption(f"Phạm vi hiện tại: {scope}")

if df.empty or int(df["is_returned"].sum()) == 0:
    st.warning("Không có ca trả hàng trong phạm vi lọc để tổng hợp báo cáo AI.", title="Không có dữ liệu")
    st.stop()

# Tổng hợp toàn bộ kết quả đã tính từ Python
kpis = compute_kpis(df)
factor_df = factor_spread_summary(df, min_orders=30)
reason_df = reason_group_summary(df)
ret_df = df[df["is_returned"]].copy()
k_val = int(st.session_state.get("k_clusters", 4))
cl_res = run_kmeans_clustering(ret_df, n_clusters=min(k_val, max(2, len(ret_df) - 1)))
sol_res = generate_auto_solutions(df, selected_region="Tất cả", selected_category="Tất cả", min_returns=10)

e_pct = float(st.session_state.get("sim_e_pct", 20.0))
s_pct = float(st.session_state.get("sim_s_pct", 20.0))
u_pct = float(st.session_state.get("sim_u_pct", 2.5))

sim1_res = simulate_group_reduction(
    df,
    selected_groups=list(SOLUTION_LIBRARY.keys()),
    selected_regions=sorted(df["region"].dropna().unique().tolist()),
    selected_categories=sorted(df["category"].dropna().unique().tolist()),
    efficiency_pct=e_pct,
)
sim2_res = simulate_cod_conversion(df, conversion_rate_pct=s_pct, incentive_pct=u_pct)

payload = build_ai_payload(
    kpis=kpis,
    factor_df=factor_df,
    reason_df=reason_df,
    cluster_profile_df=cl_res["profile_df"],
    solutions_res=sol_res,
    sim1_res=sim1_res,
    sim2_res=sim2_res,
    scope_desc=scope,
    sim_params={"e_pct": e_pct, "s_pct": s_pct, "u_pct": u_pct},
)

# Thanh cấu hình chế độ AI
with st.container(border=True):
    st.subheader("Cấu hình diễn giải AI (chỉ đọc JSON từ Python)")
    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.4, 1], vertical_alignment="bottom")
    with c1:
        ai_mode = st.selectbox(
            "Chế độ tạo báo cáo",
            options=["Chuẩn hóa nội bộ (Offline — 0% bịa số)", "Gemini API", "OpenAI API"],
            key="ai_mode",
        )
    with c2:
        default_model = "gemini-2.5-flash" if ai_mode == "Gemini API" else "gpt-4o-mini"
        model_name = st.text_input(
            "Tên model",
            value=default_model,
            disabled=(ai_mode.startswith("Chuẩn hóa")),
            key="ai_model_name",
        )
    with c3:
        env_key = os.getenv("GEMINI_API_KEY", "") if ai_mode == "Gemini API" else os.getenv("OPENAI_API_KEY", "")
        api_key = st.text_input(
            "API Key (không lưu lại)",
            value=env_key,
            type="password",
            disabled=(ai_mode.startswith("Chuẩn hóa")),
            placeholder="Nhập API key nếu dùng chế độ Online",
            key="ai_api_key",
        )
    with c4:
        run_ai = st.button("Tạo báo cáo đề xuất", type="primary", icon=":material/smart_toy:", width="stretch")

st.space("small")

# Hiển thị 2 cột: Báo cáo AI bên trái + Số liệu gốc đối chiếu bên phải
col_report, col_evidence = st.columns([1.35, 1], gap="medium")

with col_report:
    with st.container(border=True):
        st.subheader("Báo cáo đề xuất quản trị")
        if run_ai or "last_ai_report" not in st.session_state:
            if ai_mode.startswith("Chuẩn hóa"):
                st.session_state["last_ai_report"] = generate_grounded_offline_report(payload)
                st.session_state["last_ai_source"] = "Báo cáo chuẩn hóa nội bộ từ JSON Python"
            else:
                if not api_key.strip():
                    st.warning("Chưa nhập API Key — tự động chuyển sang báo cáo chuẩn hóa nội bộ từ JSON Python.", title="Thiếu API Key")
                    st.session_state["last_ai_report"] = generate_grounded_offline_report(payload)
                    st.session_state["last_ai_source"] = "Báo cáo chuẩn hóa nội bộ (fallback)"
                else:
                    provider = "Gemini" if ai_mode == "Gemini API" else "OpenAI"
                    with st.spinner(f"Đang gửi JSON đã tổng hợp tới {provider}..."):
                        text, err = call_llm_api(provider, api_key.strip(), model_name.strip(), payload)
                    if err:
                        st.error(err, title="Lỗi gọi API")
                        st.session_state["last_ai_report"] = generate_grounded_offline_report(payload)
                        st.session_state["last_ai_source"] = "Báo cáo chuẩn hóa nội bộ (fallback sau lỗi API)"
                    else:
                        st.session_state["last_ai_report"] = text
                        st.session_state["last_ai_source"] = f"Sinh bởi {provider} ({model_name})"

        st.badge(st.session_state.get("last_ai_source", "JSON Python"), color="violet")
        st.markdown(st.session_state["last_ai_report"])

        st.download_button(
            "Tải báo cáo Markdown (.md)",
            data=st.session_state["last_ai_report"].encode("utf-8"),
            file_name="ecominsight_bao_cao_ai.md",
            mime="text/markdown",
            icon=":material/download:",
            width="content",
        )

with col_evidence:
    with st.container(border=True):
        st.subheader("Số liệu gốc đối chiếu (Python)")
        st.caption("Hiển thị cạnh báo cáo để kiểm chứng AI không tự tạo số liệu.")

        ev_kpi = pd.DataFrame(
            [
                {"Chỉ tiêu": "Đơn đã giao", "Giá trị": f"{kpis['total_orders']:,}"},
                {"Chỉ tiêu": "Đơn bị trả", "Giá trị": f"{kpis['returned_orders']:,} ({kpis['return_rate']:.1f}%)"},
                {"Chỉ tiêu": "Tổng tiền hoàn", "Giá trị": f"{kpis['total_refund'] / 1e6:,.2f} triệu VNĐ"},
                {"Chỉ tiêu": "Tỷ lệ trả COD vs Trả trước", "Giá trị": f"{kpis['cod_rate']:.1f}% vs {kpis['prepaid_rate']:.1f}%"},
                {"Chỉ tiêu": f"Tiết kiệm Mô phỏng 1 (e={e_pct:.0f}%)", "Giá trị": f"{sim1_res['saving_mil']:,.2f} triệu VNĐ"},
                {
                    "Chỉ tiêu": f"Lợi ích ròng Mô phỏng 2 (s={s_pct:.0f}%, u={u_pct:.1f}%)",
                    "Giá trị": f"{sim2_res['current']['net_benefit_mil']:,.2f} triệu VNĐ" if sim2_res.get("valid") else "N/A",
                },
            ]
        )
        st.dataframe(ev_kpi, hide_index=True, width="stretch", alt="Bảng số liệu gốc đối chiếu cho báo cáo AI")

        if not reason_df.empty:
            st.markdown("**Cơ cấu 4 nhóm nguyên nhân**")
            st.dataframe(
                reason_df[["reason_group", "pct_ca", "refund_mil", "pct_refund"]].rename(
                    columns={
                        "reason_group": "Nhóm",
                        "pct_ca": "% Ca",
                        "refund_mil": "Hoàn (tr)",
                        "pct_refund": "% Hoàn",
                    }
                ),
                hide_index=True,
                width="stretch",
                alt="Bảng đối chiếu bốn nhóm nguyên nhân",
            )

        with st.expander("Xem JSON đầu vào gửi cho AI", icon=":material/data_object:"):
            st.code(json.dumps(payload, ensure_ascii=False, indent=2), language="json")
