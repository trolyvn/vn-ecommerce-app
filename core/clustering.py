"""
core/clustering.py — Phân cụm K-Means các ca trả hàng và đánh giá bằng hệ số Silhouette (Phần 4.3).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import OneHotEncoder, StandardScaler


CAT_FEATURES = ["reason_group", "category", "order_source", "region", "payment_group"]
NUM_FEATURES = ["return_quantity", "refund_amount", "days_to_return"]


def _prepare_matrix(ret_df: pd.DataFrame) -> np.ndarray:
    """Chuẩn hóa đặc trưng số và mã hóa One-Hot đặc trưng phân loại."""
    work = ret_df[CAT_FEATURES + NUM_FEATURES].copy()
    for col in NUM_FEATURES:
        work[col] = work[col].fillna(work[col].median() if not work[col].dropna().empty else 0.0)
    for col in CAT_FEATURES:
        work[col] = work[col].fillna("Khác").astype(str)

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUM_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT_FEATURES),
        ]
    )
    return preprocessor.fit_transform(work)


def _auto_cluster_label(row: pd.Series, overall_avg_refund: float, overall_avg_days: float, overall_avg_qty: float) -> str:
    """Gán nhãn mô tả tiếng Việt ngắn gọn dựa trên đặc trưng nổi trội của cụm."""
    if row["avg_refund"] >= overall_avg_refund * 2.0:
        return f"{row['top_category']} giá trị cao ({row['top_reason_short']})"
    if row["avg_qty"] >= max(1.8, overall_avg_qty * 1.35):
        return f"Trả nhiều sản phẩm ({row['top_category']})"
    if row["avg_days"] >= max(3.2, overall_avg_days * 1.45):
        return f"Trả muộn — COD cao ({row['cod_pct']:.0f}%)"
    if row["avg_refund"] <= overall_avg_refund * 0.85 and row["avg_days"] <= overall_avg_days:
        return f"Trả nhanh, giá trị thấp ({row['top_category']})"
    return f"Nhóm {row['top_reason_short']} — {row['top_category']}"


@st.cache_data(ttl="30m", show_spinner=False)
def evaluate_silhouette_range(ret_df: pd.DataFrame, k_min: int = 3, k_max: int = 8) -> pd.DataFrame:
    """Tính hệ số Silhouette cho từng số cụm k để tìm số cụm tối ưu."""
    if len(ret_df) <= k_min + 1:
        return pd.DataFrame(columns=["k", "silhouette"])
    X = _prepare_matrix(ret_df)
    max_valid_k = min(k_max, len(ret_df) - 1)
    rows = []
    for k in range(k_min, max_valid_k + 1):
        km = KMeans(n_clusters=k, random_state=42, n_init=20)
        labels = km.fit_predict(X)
        score = float(silhouette_score(X, labels))
        rows.append({"k": k, "silhouette": round(score, 4)})
    return pd.DataFrame(rows)


@st.cache_data(ttl="30m", show_spinner=False)
def run_kmeans_clustering(ret_df: pd.DataFrame, n_clusters: int = 4) -> dict[str, Any]:
    """Chạy K-Means trên tập ca trả hàng và xây dựng hồ sơ từng cụm (xếp theo tiền hoàn)."""
    if len(ret_df) < max(6, n_clusters + 1):
        return {
            "clustered_df": ret_df.copy(),
            "profile_df": pd.DataFrame(),
            "silhouette": 0.0,
        }

    X = _prepare_matrix(ret_df)
    km = KMeans(n_clusters=n_clusters, random_state=42, n_init=20)
    labels = km.fit_predict(X)
    sil = float(silhouette_score(X, labels))

    clustered = ret_df.copy()
    clustered["raw_cluster"] = labels

    total_cases = len(clustered)
    total_refund = float(clustered["refund_amount"].sum())
    overall_avg_refund = float(clustered["refund_amount"].mean())
    overall_avg_days = float(clustered["days_to_return"].dropna().mean()) if clustered["days_to_return"].notna().any() else 1.5
    overall_avg_qty = float(clustered["return_quantity"].mean())

    profiles = []
    for cid, grp in clustered.groupby("raw_cluster"):
        so_ca = int(len(grp))
        refund_sum = float(grp["refund_amount"].sum())
        avg_refund = float(grp["refund_amount"].mean())
        avg_days = float(grp["days_to_return"].dropna().mean()) if grp["days_to_return"].notna().any() else 0.0
        avg_qty = float(grp["return_quantity"].mean())
        cod_pct = float((grp["payment_group"] == "COD").mean() * 100.0)

        top_reason_vc = grp["reason_group"].value_counts(normalize=True)
        top_reason = str(top_reason_vc.index[0])
        top_reason_pct = float(top_reason_vc.iloc[0] * 100.0)
        top_reason_short = top_reason.split(".")[0].strip()

        top_cat_vc = grp["category"].value_counts(normalize=True)
        top_cat = str(top_cat_vc.index[0])
        top_cat_pct = float(top_cat_vc.iloc[0] * 100.0)

        top_channel = str(grp["order_source"].value_counts().index[0])

        profiles.append({
            "raw_cluster": int(cid),
            "so_ca": so_ca,
            "pct_ca": round(so_ca / total_cases * 100.0, 1),
            "refund_mil": round(refund_sum / 1e6, 2),
            "refund_vnd": refund_sum,
            "pct_refund": round(refund_sum / total_refund * 100.0, 1) if total_refund > 0 else 0.0,
            "avg_refund": avg_refund,
            "avg_refund_k": round(avg_refund / 1e3, 0),
            "avg_days": round(avg_days, 1),
            "avg_qty": round(avg_qty, 2),
            "cod_pct": round(cod_pct, 1),
            "top_reason": top_reason,
            "top_reason_short": f"Nhóm {top_reason_short}",
            "top_reason_pct": round(top_reason_pct, 1),
            "top_category": top_cat,
            "top_category_pct": round(top_cat_pct, 1),
            "top_channel": top_channel,
        })

    profile_df = pd.DataFrame(profiles).sort_values("refund_vnd", ascending=False).reset_index(drop=True)
    profile_df["cluster_rank"] = np.arange(1, len(profile_df) + 1)
    profile_df["cluster_name"] = [
        f"Cụm {row['cluster_rank']}: {_auto_cluster_label(row, overall_avg_refund, overall_avg_days, overall_avg_qty)}"
        for _, row in profile_df.iterrows()
    ]
    profile_df["impact_ratio"] = (profile_df["pct_refund"] / profile_df["pct_ca"].replace(0, np.nan)).round(2)

    rank_map = dict(zip(profile_df["raw_cluster"], profile_df["cluster_name"]))
    clustered["cluster_name"] = clustered["raw_cluster"].map(rank_map)

    return {
        "clustered_df": clustered,
        "profile_df": profile_df,
        "silhouette": round(sil, 4),
    }
