"""
core/ai_advisor.py — Đóng gói JSON kết quả từ Python và sinh báo cáo đề xuất AI (Phần 6).
Nguyên tắc: AI chỉ đọc JSON đã tính sẵn từ Python, không tự tính số liệu hay bịa nguyên nhân.
"""
from __future__ import annotations

import json
from typing import Any

import pandas as pd
import requests


SYSTEM_INSTRUCTION = """Bạn là Chuyên gia Tư vấn Vận hành Thương mại Điện tử của hệ thống EcomInsight.
QUY TẮC BẮT BUỘC:
1. CHỈ sử dụng đúng số liệu trong JSON đầu vào do Python tính toán. TUYỆT ĐỐI không tự tính lại, không bịa thêm số liệu hoặc nguyên nhân không có trong JSON.
2. Không khẳng định quan hệ nhân quả tuyệt đối khi dữ liệu chỉ thể hiện sự chênh lệch/tương quan (ví dụ chênh lệch COD và Trả trước).
3. Trình bày báo cáo quản trị bằng tiếng Việt rõ ràng, súc tích gồm 4 phần:
   - Tóm tắt tình trạng đổi trả hiện tại (kèm số liệu gốc)
   - Thứ tự ưu tiên triển khai hành động (xếp theo tiền hoàn & tác động)
   - Đánh giá kịch bản mô phỏng "Nếu… thì…" và lợi ích kỳ vọng
   - Bộ KPI theo dõi và lưu ý rủi ro/giả định cần kiểm chứng thực tế
"""


def build_ai_payload(
    kpis: dict[str, Any],
    factor_df: pd.DataFrame,
    reason_df: pd.DataFrame,
    cluster_profile_df: pd.DataFrame,
    solutions_res: dict[str, Any],
    sim1_res: dict[str, Any],
    sim2_res: dict[str, Any],
    scope_desc: str,
    sim_params: dict[str, Any],
) -> dict[str, Any]:
    """Tổng hợp toàn bộ kết quả đã tính từ Python thành 1 payload JSON gọn, chuẩn xác."""
    top_solutions = []
    sol_df = solutions_res.get("solutions_df", pd.DataFrame())
    if not sol_df.empty:
        top_solutions = sol_df.head(6)[
            [
                "Ưu tiên",
                "Ngành hàng",
                "Nhóm nguyên nhân",
                "Tỷ trọng ca (%)",
                "Loại đề xuất",
                "Tiền hoàn nhóm (triệu VNĐ)",
                "Bộ phận phụ trách",
                "Giải pháp đề xuất",
                "KPI theo dõi",
            ]
        ].to_dict(orient="records")

    top_clusters = []
    if not cluster_profile_df.empty:
        top_clusters = cluster_profile_df[
            ["cluster_name", "so_ca", "pct_ca", "refund_mil", "pct_refund", "avg_refund_k", "cod_pct"]
        ].to_dict(orient="records")

    payload = {
        "pham_vi_phan_tich": scope_desc,
        "tong_quan_kpi": {
            "don_da_giao": kpis["total_orders"],
            "don_bi_tra": kpis["returned_orders"],
            "ty_le_tra_pct": round(kpis["return_rate"], 1),
            "tong_tien_hoan_trieu_vnd": round(kpis["total_refund"] / 1e6, 2),
            "ty_le_tra_cod_pct": round(kpis["cod_rate"], 1),
            "ty_le_tra_truoc_pct": round(kpis["prepaid_rate"], 1),
            "chenh_lech_cod_diem_pct": round(kpis["cod_gap"], 1),
        },
        "chenh_lech_theo_yeu_to": factor_df.to_dict(orient="records") if not factor_df.empty else [],
        "bon_nhom_nguyen_nhan": (
            reason_df[["reason_group", "bo_phan", "so_ca", "pct_ca", "refund_mil", "pct_refund"]].to_dict(orient="records")
            if not reason_df.empty
            else []
        ),
        "ho_so_phan_cum_kmeans": top_clusters,
        "giai_phap_tu_dong_uu_tien": top_solutions,
        "luat_cod": solutions_res.get("cod_rule"),
        "mo_phong_1_giam_theo_nhom": {
            "hieu_qua_e_pct": sim_params.get("e_pct", 20.0),
            "tien_hoan_pham_vi_trieu_vnd": sim1_res.get("scoped_refund_mil", 0.0),
            "tien_tiet_kiem_trieu_vnd": sim1_res.get("saving_mil", 0.0),
            "ca_tra_tranh_duoc": sim1_res.get("avoided_cases", 0.0),
        },
        "mo_phong_2_chuyen_cod": (
            {
                "ty_le_chuyen_s_pct": sim_params.get("s_pct", 20.0),
                "uu_dai_u_pct": sim_params.get("u_pct", 2.5),
                **sim2_res.get("current", {}),
            }
            if sim2_res.get("valid")
            else None
        ),
    }
    return payload


def generate_grounded_offline_report(payload: dict[str, Any]) -> str:
    """
    Sinh báo cáo quản trị hoàn toàn dựa trên JSON đã tính từ Python (không cần API key).
    Đảm bảo 100% số liệu khớp bản gốc, dùng tốt khi demo offline hoặc không nhập API key.
    """
    kpi = payload["tong_quan_kpi"]
    groups = payload["bon_nhom_nguyen_nhan"]
    clusters = payload["ho_so_phan_cum_kmeans"]
    solutions = payload["giai_phap_tu_dong_uu_tien"]
    cod_rule = payload.get("luat_cod") or {}
    sim1 = payload["mo_phong_1_giam_theo_nhom"]
    sim2 = payload.get("mo_phong_2_chuyen_cod")

    lines = [
        f"### 1. Tóm tắt hiện trạng đổi trả ({payload['pham_vi_phan_tich']})",
        (
            f"- Trong **{kpi['don_da_giao']:,}** đơn đã giao, ghi nhận **{kpi['don_bi_tra']:,}** đơn bị trả "
            f"(tỷ lệ **{kpi['ty_le_tra_pct']}%**), tổng tiền hoàn **{kpi['tong_tien_hoan_trieu_vnd']} triệu VNĐ**."
        ),
        (
            f"- Đơn thanh toán **COD** có tỷ lệ trả **{kpi['ty_le_tra_cod_pct']}%**, cao hơn nhóm **Trả trước** "
            f"(**{kpi['ty_le_tra_truoc_pct']}%**) là **{kpi['chenh_lech_cod_diem_pct']} điểm phần trăm**."
        ),
    ]

    if groups:
        top_g = groups[0]
        lines.append(
            f"- Nhóm nguyên nhân gây thất thoát tiền hoàn lớn nhất là **{top_g['reason_group']}**: "
            f"chiếm **{top_g['pct_ca']}%** số ca ({top_g['so_ca']} ca) nhưng chiếm tới **{top_g['pct_refund']}%** "
            f"tổng tiền hoàn (**{top_g['refund_mil']} triệu VNĐ**)."
        )

    if clusters:
        high_impact = max(clusters, key=lambda c: c["pct_refund"] / max(c["pct_ca"], 0.1))
        lines.append(
            f"- Phân cụm K-Means chỉ ra điểm nóng cần kiểm soát chặt: **{high_impact['cluster_name']}** "
            f"(chỉ **{high_impact['pct_ca']}%** số ca nhưng chiếm **{high_impact['pct_refund']}%** tiền hoàn, "
            f"trung bình **{high_impact['avg_refund_k']:,.0f} nghìn VNĐ/ca**)."
        )

    lines.append("\n### 2. Kế hoạch hành động theo thứ tự ưu tiên")
    if solutions:
        for item in solutions[:5]:
            lines.append(
                f"{item['Ưu tiên']}. **{item['Ngành hàng']} — {item['Nhóm nguyên nhân']}** "
                f"(`{item['Loại đề xuất']}` | {item['Tỷ trọng ca (%)']}% ca | **{item['Tiền hoàn nhóm (triệu VNĐ)']} triệu VNĐ**)\n"
                f"   - *Hành động*: {item['Giải pháp đề xuất']}\n"
                f"   - *Bộ phận phụ trách*: {item['Bộ phận phụ trách']} · *KPI*: {item['KPI theo dõi']}"
            )
    else:
        lines.append("- Phạm vi lọc hiện tại chưa có phân khúc nào đạt ngưỡng tối thiểu để kích hoạt luật ngành hàng.")

    if cod_rule.get("triggered"):
        lines.append(
            f"- **Giải pháp bổ sung toàn hệ thống (Luật COD)**: Do chênh lệch COD đạt **{cod_rule['gap']} điểm %** "
            f"(ngưỡng kích hoạt ≥ 5 điểm %), đề xuất **{cod_rule['action']}** (*Bộ phận*: {cod_rule['department']})."
        )

    lines.append("\n### 3. Đánh giá kịch bản mô phỏng \"Nếu… thì…\"")
    lines.append(
        f"- **Mô phỏng 1 (Giảm ca trả theo nhóm, hiệu quả e = {sim1['hieu_qua_e_pct']:.0f}%)**: "
        f"Trên phần tiền hoàn mục tiêu **{sim1['tien_hoan_pham_vi_trieu_vnd']} triệu VNĐ**, "
        f"ước tính ngăn được **{sim1['ca_tra_tranh_duoc']} ca trả** và tiết kiệm **{sim1['tien_tiet_kiem_trieu_vnd']} triệu VNĐ**."
    )
    if sim2:
        lines.append(
            f"- **Mô phỏng 2 (Chuyển {sim2['ty_le_chuyen_s_pct']:.0f}% đơn COD sang Trả trước, ưu đãi u = {sim2['uu_dai_u_pct']}%)**: "
            f"Chuyển đổi khoảng **{int(sim2['converted_orders'])} đơn**, tránh được **{sim2['avoided_returns']} ca trả**, "
            f"tiết kiệm **{sim2['refund_saved_mil']} triệu VNĐ** tiền hoàn trừ chi phí ưu đãi **{sim2['incentive_cost_mil']} triệu VNĐ** "
            f"→ **Lợi ích ròng: {sim2['net_benefit_mil']} triệu VNĐ** (~**{sim2['net_per_order_vnd']:,.0f} VNĐ/đơn**)."
        )

    lines.append("\n### 4. KPI theo dõi & Lưu ý kiểm chứng")
    lines.append(
        "- **KPI trọng tâm**: Tỷ lệ trả chung (%), tiền hoàn/GMV (%), tỷ lệ lỗi & hư hỏng vận chuyển, "
        "tỷ lệ trả do sai size/mô tả, và tỷ lệ đơn thanh toán trả trước."
    )
    lines.append(
        "- **Lưu ý phương pháp**: Chênh lệch giữa COD và Trả trước là quan sát tương quan từ dữ liệu lịch sử, "
        "chưa chứng minh quan hệ nhân quả tuyệt đối; không cộng dồn trực tiếp lợi ích Mô phỏng 2 vào Mô phỏng 1 do trùng một phần với Nhóm D. "
        "Nên triển khai thử nghiệm A/B quy mô nhỏ trước khi mở rộng toàn quốc."
    )

    return "\n".join(lines)


def call_llm_api(
    provider: str,
    api_key: str,
    model_name: str,
    payload: dict[str, Any],
) -> tuple[str | None, str | None]:
    """Gọi Gemini hoặc OpenAI REST API với payload JSON đã tính từ Python."""
    user_prompt = (
        "Hãy phân tích JSON kết quả từ Python dưới đây và viết báo cáo đề xuất quản trị "
        "theo đúng quy tắc hệ thống:\n\n```json\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
        + "\n```"
    )

    try:
        if provider == "Gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            resp = requests.post(
                url,
                params={"key": api_key},
                json={
                    "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.2},
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return text, None

        if provider == "OpenAI":
            url = "https://api.openai.com/v1/chat/completions"
            resp = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model_name,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTION},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return text, None

        return None, f"Nhà cung cấp không được hỗ trợ: {provider}"
    except Exception as exc:
        return None, f"Không gọi được API {provider}: {exc}"
