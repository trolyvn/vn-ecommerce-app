"""
core/simulation.py — Luật giải pháp tự động (Phần 5.1) và 2 mô phỏng "Nếu… thì…" (Phần 5.2–5.3).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

# Bảng 5.1: Thư viện giải pháp theo 4 nhóm nguyên nhân
SOLUTION_LIBRARY: dict[str, dict[str, str]] = {
    "A. Sai lệch kỳ vọng": {
        "short": "A",
        "department": "Nội dung sản phẩm",
        "action": "Chuẩn hóa bảng size theo số đo thực tế; bổ sung ảnh thật & video cận chất liệu; tích hợp gợi ý size khi đặt hàng",
        "kpi": "Tỷ lệ trả do sai size và không giống mô tả",
    },
    "B. Lỗi đóng gói & kho": {
        "short": "B",
        "department": "Kho & đóng gói",
        "action": "Áp dụng quét mã vạch đối chiếu SKU trước khi đóng gói; quay video đóng gói để kiểm soát giao đúng mẫu và đủ phụ kiện",
        "kpi": "Tỷ lệ giao sai mẫu/màu và thiếu phụ kiện",
    },
    "C. Chất lượng & vận chuyển": {
        "short": "C",
        "department": "QC, đóng gói & vận chuyển",
        "action": "Siết chặt QC đầu vào; bọc chống sốc 2 lớp; kiểm tra bắt buộc hàng giá trị trên 2 triệu VNĐ trước khi bàn giao vận chuyển",
        "kpi": "Tỷ lệ lỗi kỹ thuật và hư hỏng khi vận chuyển",
    },
    "D. Hành vi người mua": {
        "short": "D",
        "department": "Chính sách thanh toán & bán hàng",
        "action": "Gọi/nhắn xác nhận đơn COD giá trị cao; áp dụng ưu đãi 2–3% hoặc freeship khi khách chọn thanh toán trả trước",
        "kpi": "Tỷ lệ đơn trả trước và tỷ lệ hủy/trả đơn COD",
    },
}


def generate_auto_solutions(
    df: pd.DataFrame,
    selected_region: str = "Tất cả",
    selected_category: str = "Tất cả",
    min_returns: int = 10,
) -> dict[str, Any]:
    """
    Chạy 4 luật giải pháp tự động (Phần 5.1):
    - Luật 1: Nhóm nguyên nhân >= 40% ca -> Chính; 30%..40% -> Phụ (chỉ xét phân khúc >= min_returns ca trả).
    - Luật 2: Nếu tỷ lệ trả COD cao hơn Trả trước >= 5 điểm % -> kích hoạt giải pháp nhóm D.
    - Luật 3: Xếp ưu tiên theo tiền hoàn của nhóm nguyên nhân trong phân khúc.
    - Luật 4: Xuất câu đề xuất chuẩn hóa kèm số liệu và KPI.
    """
    scoped = df.copy()
    if selected_region != "Tất cả":
        scoped = scoped[scoped["region"] == selected_region]
    if selected_category != "Tất cả":
        scoped = scoped[scoped["category"] == selected_category]

    ret_scoped = scoped[scoped["is_returned"]].copy()
    if ret_scoped.empty:
        return {"solutions_df": pd.DataFrame(), "cod_rule": None}

    rows = []
    for cat, cat_ret in ret_scoped.groupby("category"):
        n_cat_ret = len(cat_ret)
        if n_cat_ret < min_returns:
            continue

        grp_stats = (
            cat_ret.groupby("reason_group", as_index=False)
            .agg(so_ca=("order_id", "count"), refund_vnd=("refund_amount", "sum"))
        )
        grp_stats["pct_ca"] = grp_stats["so_ca"] / n_cat_ret * 100.0

        for _, g in grp_stats.iterrows():
            pct = float(g["pct_ca"])
            if pct >= 40.0:
                rule_type = "Chính"
            elif pct >= 30.0:
                rule_type = "Phụ"
            else:
                continue

            rgroup = str(g["reason_group"])
            lib = SOLUTION_LIBRARY.get(rgroup)
            if not lib:
                continue

            refund_mil = float(g["refund_vnd"]) / 1e6
            scope_text = f"{cat}" if selected_region == "Tất cả" else f"{cat} ({selected_region})"
            recommendation = (
                f"{scope_text}: {pct:.1f}% ca trả do {rgroup} ({refund_mil:.1f} triệu VNĐ). "
                f"Đề xuất: {lib['action']}. KPI: {lib['kpi']}."
            )
            rows.append({
                "Ngành hàng": cat,
                "Phạm vi vùng": selected_region,
                "Nhóm nguyên nhân": rgroup,
                "Tỷ trọng ca (%)": round(pct, 1),
                "Số ca trả": int(g["so_ca"]),
                "Loại đề xuất": rule_type,
                "Tiền hoàn nhóm (triệu VNĐ)": round(refund_mil, 2),
                "Bộ phận phụ trách": lib["department"],
                "Giải pháp đề xuất": lib["action"],
                "KPI theo dõi": lib["kpi"],
                "Câu đề xuất chuẩn hóa": recommendation,
            })

    solutions_df = pd.DataFrame(rows)
    if not solutions_df.empty:
        solutions_df = solutions_df.sort_values("Tiền hoàn nhóm (triệu VNĐ)", ascending=False).reset_index(drop=True)
        solutions_df.insert(0, "Ưu tiên", range(1, len(solutions_df) + 1))

    # Luật 2: Kiểm tra chênh lệch COD vs Trả trước trên phạm vi đang chọn
    cod_df = scoped[scoped["payment_group"] == "COD"]
    pre_df = scoped[scoped["payment_group"] == "Trả trước"]
    p_cod = float(cod_df["is_returned"].mean() * 100.0) if len(cod_df) > 0 else 0.0
    p_pre = float(pre_df["is_returned"].mean() * 100.0) if len(pre_df) > 0 else 0.0
    gap = p_cod - p_pre

    cod_rule = {
        "triggered": gap >= 5.0 and len(cod_df) >= 10,
        "p_cod": round(p_cod, 1),
        "p_prepaid": round(p_pre, 1),
        "gap": round(gap, 1),
        "n_cod": int(len(cod_df)),
        "cod_refund_mil": round(float(cod_df["refund_amount"].sum()) / 1e6, 2),
        "department": SOLUTION_LIBRARY["D. Hành vi người mua"]["department"],
        "action": SOLUTION_LIBRARY["D. Hành vi người mua"]["action"],
        "kpi": SOLUTION_LIBRARY["D. Hành vi người mua"]["kpi"],
    }

    return {"solutions_df": solutions_df, "cod_rule": cod_rule}


def simulate_group_reduction(
    df: pd.DataFrame,
    selected_groups: list[str],
    selected_regions: list[str],
    selected_categories: list[str],
    efficiency_pct: float = 20.0,
) -> dict[str, Any]:
    """
    Mô phỏng 1 (Phần 5.2): TK = R(phạm vi, nhóm) * e
    Trả về tổng tiền hoàn phạm vi, tiền tiết kiệm ở mức e và bảng so sánh 10% / 20% / 30%.
    """
    ret = df[df["is_returned"]].copy()
    scoped = ret[
        ret["reason_group"].isin(selected_groups)
        & ret["region"].isin(selected_regions)
        & ret["category"].isin(selected_categories)
    ].copy()

    total_refund_all = float(ret["refund_amount"].sum())
    scoped_refund = float(scoped["refund_amount"].sum())
    scoped_cases = int(len(scoped))
    e = efficiency_pct / 100.0
    saving_vnd = scoped_refund * e
    avoided_cases = scoped_cases * e

    if scoped.empty:
        breakdown = pd.DataFrame()
    else:
        breakdown = (
            scoped.pivot_table(
                index="reason_group",
                columns="region",
                values="refund_amount",
                aggfunc="sum",
                fill_value=0.0,
            )
            / 1e6
        )
        for reg in ["Bắc", "Trung", "Nam"]:
            if reg not in breakdown.columns:
                breakdown[reg] = 0.0
        breakdown = breakdown[["Bắc", "Trung", "Nam"]]
        breakdown["Tổng phạm vi"] = breakdown.sum(axis=1)
        breakdown["Tiết kiệm (10%)"] = breakdown["Tổng phạm vi"] * 0.10
        breakdown["Tiết kiệm (20%)"] = breakdown["Tổng phạm vi"] * 0.20
        breakdown["Tiết kiệm (30%)"] = breakdown["Tổng phạm vi"] * 0.30
        breakdown[f"Kịch bản chọn ({efficiency_pct:.0f}%)"] = breakdown["Tổng phạm vi"] * e
        breakdown = breakdown.sort_values("Tổng phạm vi", ascending=False).round(2).reset_index()

    return {
        "scoped_cases": scoped_cases,
        "avoided_cases": round(avoided_cases, 1),
        "scoped_refund_mil": round(scoped_refund / 1e6, 2),
        "saving_mil": round(saving_vnd / 1e6, 2),
        "saving_pct_of_total": round(saving_vnd / total_refund_all * 100.0, 1) if total_refund_all > 0 else 0.0,
        "breakdown_df": breakdown,
    }


def simulate_cod_conversion(
    df: pd.DataFrame,
    conversion_rate_pct: float = 20.0,
    incentive_pct: float = 2.5,
) -> dict[str, Any]:
    """
    Mô phỏng 2 (Phần 5.3): Chuyển đơn COD sang trả trước.
    Lợi ích ròng = N_COD * s * [(p_COD - p_TT) * R_bar_COD - u * V_bar_COD]
    """
    cod_df = df[df["payment_group"] == "COD"]
    pre_df = df[df["payment_group"] == "Trả trước"]

    n_cod = int(len(cod_df))
    if n_cod == 0:
        return {"valid": False, "scenarios_df": pd.DataFrame()}

    p_cod = float(cod_df["is_returned"].mean())
    p_tt = float(pre_df["is_returned"].mean()) if len(pre_df) > 0 else 0.0
    cod_ret = cod_df[cod_df["is_returned"]]
    r_bar_cod = float(cod_ret["refund_amount"].mean()) if len(cod_ret) > 0 else 0.0
    v_bar_cod = float(cod_df["order_value"].mean())

    def _calc(s_pct: float, u_pct: float) -> dict[str, float]:
        s = s_pct / 100.0
        u = u_pct / 100.0
        converted = n_cod * s
        avoided = converted * max(0.0, p_cod - p_tt)
        refund_saved = avoided * r_bar_cod
        incentive_cost = converted * u * v_bar_cod
        net_benefit = refund_saved - incentive_cost
        per_order = (net_benefit / converted) if converted > 0 else 0.0
        return {
            "s_pct": s_pct,
            "converted_orders": round(converted, 0),
            "avoided_returns": round(avoided, 1),
            "refund_saved_mil": round(refund_saved / 1e6, 2),
            "incentive_cost_mil": round(incentive_cost / 1e6, 2),
            "net_benefit_mil": round(net_benefit / 1e6, 2),
            "net_per_order_vnd": round(per_order, 0),
        }

    current = _calc(conversion_rate_pct, incentive_pct)
    scenarios = pd.DataFrame([_calc(s, incentive_pct) for s in [10.0, 20.0, 30.0]])
    scenarios = scenarios.rename(
        columns={
            "s_pct": "Tỷ lệ chuyển (%)",
            "converted_orders": "Đơn chuyển đổi",
            "avoided_returns": "Ca trả tránh được",
            "refund_saved_mil": "Tiền hoàn tiết kiệm (tr)",
            "incentive_cost_mil": "Chi phí ưu đãi (tr)",
            "net_benefit_mil": "Lợi ích ròng (tr)",
            "net_per_order_vnd": "Lợi ích/đơn (VNĐ)",
        }
    )

    return {
        "valid": True,
        "n_cod": n_cod,
        "p_cod_pct": round(p_cod * 100.0, 1),
        "p_tt_pct": round(p_tt * 100.0, 1),
        "r_bar_cod_mil": round(r_bar_cod / 1e6, 3),
        "v_bar_cod_mil": round(v_bar_cod / 1e6, 3),
        "current": current,
        "scenarios_df": scenarios,
    }
