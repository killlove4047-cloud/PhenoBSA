"""多算法 BSA-seq 交叉验证引擎（MutMap/QTL-seq SNP-index + G'-value + ED^4）。

统计方法严格遵循已发表经典文献：
1. SNP-index / ΔSNP-index：Abe et al. (2012) Nat Biotechnol; Takagi et al. (2013) Plant J; Sugihara et al. (2022) PeerJ
2. G-statistic & Tricube-smoothed G'-value + 非参数对数正态空分布 & BH-FDR：
   Magwene et al. (2011) PLoS Comput Biol; Mansfeld & Grumet (2018) Plant Genome (QTLseqr)
3. Euclidean Distance (ED & ED^4) + Tricube 平滑与 median + 3*MAD 阈值：
   Hill et al. (2013) G3: Genes|Genomes|Genetics
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import os
import warnings
from typing import Any, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

from mutmap.index import VariantFilter, natural_chrom_key
from mutmap.plotting import _smooth_monotone_curve, read_contig_lengths


def _open_vcf(path: str):
    if path.lower().endswith((".gz", ".bgz")):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def _norm_sf(z: np.ndarray) -> np.ndarray:
    """向量化标准正态分布右尾概率 1 - Phi(z)（纯 NumPy Abramowitz & Stegun 7.1.26，最大误差 < 1.5e-7，零 scipy 依赖）。"""
    z_arr = np.asarray(z, dtype=np.float64)
    scalar = z_arr.ndim == 0
    z_flat = np.atleast_1d(z_arr)
    finite = np.isfinite(z_flat)
    out = np.ones_like(z_flat, dtype=np.float64)
    if np.any(finite):
        zf = z_flat[finite]
        x = np.abs(zf) * (1.0 / math.sqrt(2.0))
        t = 1.0 / (1.0 + 0.3275911 * x)
        poly = t * (
            0.254829592
            + t * (
                -0.284496736
                + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))
            )
        )
        # 避免超大 x^2 下溢警告，超出 27^2 时 erfc(x) 为 0
        x2 = np.minimum(x * x, 740.0)
        erfc_abs = np.where(x > 27.0, 0.0, poly * np.exp(-x2))
        sf = np.where(zf >= 0.0, 0.5 * erfc_abs, 1.0 - 0.5 * erfc_abs)
        out[finite] = np.clip(sf, 0.0, 1.0)
    return out.reshape(()) if scalar else out.reshape(z_arr.shape)


def _norm_isf(p: float) -> float:
    """二分法求标准正态右尾分位点 z（满足 1 - Phi(z) = p）。"""
    lo, hi = -10.0, 10.0
    inv_sqrt2 = 1.0 / math.sqrt(2.0)
    for _ in range(64):
        mid = 0.5 * (lo + hi)
        sf = 0.5 * math.erfc(mid * inv_sqrt2)
        if sf > p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _bh_fdr(pvals: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg FDR q-value 校正。"""
    p = np.asarray(pvals, dtype=np.float64)
    n = len(p)
    if n == 0:
        return np.array([], dtype=np.float64)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q = ranked * n / np.arange(1, n + 1, dtype=np.float64)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out = np.empty(n, dtype=np.float64)
    out[order] = q
    return out


def _compute_g_stat(n1: np.ndarray, n2: np.ndarray, n3: np.ndarray, n4: np.ndarray) -> np.ndarray:
    """向量化计算 2x2 等位基因深度列联表的 G-statistic（Magwene et al. 2011）。"""
    n1 = n1.astype(np.float64)
    n2 = n2.astype(np.float64)
    n3 = n3.astype(np.float64)
    n4 = n4.astype(np.float64)
    total = n1 + n2 + n3 + n4
    safe_tot = np.where(total > 0, total, 1.0)

    r1 = n1 + n2  # ref total
    r2 = n3 + n4  # alt total
    c1 = n1 + n3  # sample 1 depth
    c2 = n2 + n4  # sample 2 depth

    e1 = (r1 * c1) / safe_tot
    e2 = (r1 * c2) / safe_tot
    e3 = (r2 * c1) / safe_tot
    e4 = (r2 * c2) / safe_tot

    def _term(obs: np.ndarray, exp: np.ndarray) -> np.ndarray:
        mask = (obs > 0) & (exp > 0)
        res = np.zeros_like(obs)
        res[mask] = obs[mask] * np.log(obs[mask] / exp[mask])
        return res

    g = 2.0 * (_term(n1, e1) + _term(n2, e2) + _term(n3, e3) + _term(n4, e4))
    return np.maximum(g, 0.0)


def _tricube_window_smooth(
    var_pos: np.ndarray,
    var_vals: np.ndarray,
    win_centers: np.ndarray,
    half_win_bp: float,
) -> np.ndarray:
    """在指定滑窗中心处计算 Tricube 核加权平均值：k(d) = (1 - |d|^3)^3。"""
    n_win = len(win_centers)
    out = np.full(n_win, np.nan, dtype=np.float64)
    if len(var_pos) == 0 or n_win == 0:
        return out

    hw = max(float(half_win_bp), 1.0)
    left_idx = np.searchsorted(var_pos, win_centers - hw, side="left")
    right_idx = np.searchsorted(var_pos, win_centers + hw, side="right")

    for i in range(n_win):
        lo = int(left_idx[i])
        hi = int(right_idx[i])
        if hi <= lo:
            continue
        d = np.abs(var_pos[lo:hi] - win_centers[i]) / hw
        w = (1.0 - np.clip(d, 0.0, 1.0) ** 3) ** 3
        w_sum = float(w.sum())
        if w_sum > 1e-12:
            out[i] = float(np.dot(w, var_vals[lo:hi]) / w_sum)
        else:
            out[i] = float(np.mean(var_vals[lo:hi]))
    return out


def _merge_significant_windows(
    win_df: pd.DataFrame,
    sig_mask: np.ndarray,
    score_col: str,
    window_bp: int,
    contig_lengths: dict[str, int],
    method_name: str,
) -> list[dict[str, Any]]:
    """将某算法连续显著滑窗合并为候选区间。"""
    regions: list[dict[str, Any]] = []
    half_w = max(1, int(window_bp // 2))
    sub = win_df.loc[sig_mask].copy()
    if sub.empty:
        return regions

    for chrom, grp in sub.groupby("CHROM", sort=False):
        grp = grp.sort_values("POSI")
        max_len = contig_lengths.get(str(chrom))
        cur_start = None
        cur_end = None
        cur_rows = []

        def _flush():
            if not cur_rows:
                return
            df_r = pd.DataFrame(cur_rows)
            peak_idx = df_r[score_col].abs().idxmax()
            peak_row = df_r.loc[peak_idx]
            s_bp = max(1, int(cur_start))
            e_bp = int(min(cur_end, max_len)) if max_len else int(cur_end)
            regions.append({
                "method": method_name,
                "chrom": str(chrom),
                "start": s_bp,
                "end": max(s_bp, e_bp),
                "span_kb": round((max(s_bp, e_bp) - s_bp + 1) / 1000.0, 2),
                "peak_pos": int(peak_row["POSI"]),
                "peak_value": round(float(peak_row[score_col]), 4),
                "n_windows": int(len(df_r)),
            })

        for _, row in grp.iterrows():
            pos = int(row["POSI"])
            w_s = max(1, pos - half_w)
            w_e = pos + half_w
            if cur_start is None:
                cur_start, cur_end = w_s, w_e
                cur_rows = [row]
            elif w_s <= cur_end + half_w:
                cur_end = max(cur_end, w_e)
                cur_rows.append(row)
            else:
                _flush()
                cur_start, cur_end = w_s, w_e
                cur_rows = [row]
        _flush()

    regions.sort(key=lambda r: (natural_chrom_key(r["chrom"]), r["start"]))
    return regions


def _compute_consensus_regions(
    win_df: pd.DataFrame,
    snp_sig_mask: np.ndarray,
    gp_sig_mask: np.ndarray,
    ed_sig_mask: np.ndarray,
    window_bp: int,
    contig_lengths: dict[str, int],
    cand_var_path: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    基于三个算法在每个滑窗的显著性投票，合并多算法交叉验证共识区间：
    - 3/3：高置信共识区（High-Confidence Consensus）
    - 2/3：中等共识区（Moderate Consensus）
    - 1/3：单算法检出区（Method-Specific）
    """
    votes = snp_sig_mask.astype(int) + gp_sig_mask.astype(int) + ed_sig_mask.astype(int)
    work = win_df.copy()
    work["_snp_sig"] = snp_sig_mask
    work["_gp_sig"] = gp_sig_mask
    work["_ed_sig"] = ed_sig_mask
    work["_votes"] = votes

    cand_vars: list[dict[str, Any]] = []
    if cand_var_path and os.path.isfile(cand_var_path):
        try:
            with open(cand_var_path, "r", encoding="utf-8", errors="replace") as fh:
                for row in csv.DictReader(fh, delimiter="\t"):
                    imp = (row.get("IMPACT") or "").upper()
                    if imp in ("HIGH", "MODERATE"):
                        cand_vars.append({
                            "chrom": str(row.get("CHROM") or ""),
                            "pos": int(float(row.get("POSI") or row.get("POS") or 0)),
                            "impact": imp,
                            "gene": row.get("GENE") or "",
                        })
        except Exception:
            pass

    half_w = max(1, int(window_bp // 2))
    consensus: list[dict[str, Any]] = []

    sub = work.loc[work["_votes"] >= 1]
    if sub.empty:
        return consensus

    for chrom, grp in sub.groupby("CHROM", sort=False):
        grp = grp.sort_values("POSI")
        max_len = contig_lengths.get(str(chrom))
        cur_s = None
        cur_e = None
        cur_rows = []

        def _flush():
            if not cur_rows:
                return
            df_r = pd.DataFrame(cur_rows)
            s_bp = max(1, int(cur_s))
            e_bp = int(min(cur_e, max_len)) if max_len else int(cur_e)
            e_bp = max(s_bp, e_bp)

            has_snp = bool(df_r["_snp_sig"].any())
            has_gp = bool(df_r["_gp_sig"].any())
            has_ed = bool(df_r["_ed_sig"].any())
            methods = []
            if has_snp:
                methods.append("SNP-index")
            if has_gp:
                methods.append("G'-value")
            if has_ed:
                methods.append("ED^4")
            n_methods = len(methods)

            # 统计交集核心区（>=2 算法或全部参与算法同时显著的窗口起止）
            max_vote = int(df_r["_votes"].max())
            core_df = df_r.loc[df_r["_votes"] == max_vote]
            core_s = max(1, int(core_df["POSI"].min()) - half_w)
            core_e = int(core_df["POSI"].max()) + half_w
            if max_len:
                core_e = min(core_e, max_len)

            in_reg_vars = [v for v in cand_vars if v["chrom"] == str(chrom) and s_bp <= v["pos"] <= e_bp]
            n_high = sum(1 for v in in_reg_vars if v["impact"] == "HIGH")
            n_mod = sum(1 for v in in_reg_vars if v["impact"] == "MODERATE")
            genes = sorted({v["gene"] for v in in_reg_vars if v["gene"]})

            peak_snp_row = df_r.loc[df_r["mean_SNPindex"].abs().idxmax()]
            peak_gp_row = df_r.loc[df_r["G_prime"].idxmax()]
            peak_ed_row = df_r.loc[df_r["ED4"].idxmax()]

            tier = "High-Confidence (3/3)" if n_methods == 3 else ("Moderate (2/3)" if n_methods == 2 else "Single-Method (1/3)")
            consensus.append({
                "CHROM": str(chrom),
                "START": s_bp,
                "END": e_bp,
                "SPAN_KB": round((e_bp - s_bp + 1) / 1000.0, 2),
                "CORE_START": core_s,
                "CORE_END": max(core_s, core_e),
                "N_METHODS": n_methods,
                "METHODS": ", ".join(methods),
                "CONFIDENCE": tier,
                "PEAK_SNPINDEX": round(float(peak_snp_row["mean_SNPindex"]), 4),
                "PEAK_SNP_POS": int(peak_snp_row["POSI"]),
                "PEAK_G_PRIME": round(float(peak_gp_row["G_prime"]), 3),
                "MIN_G_FDR": float(f"{float(df_r['G_FDR'].min()):.3e}"),
                "PEAK_ED4": round(float(peak_ed_row["ED4"]), 4),
                "N_HIGH": n_high,
                "N_MODERATE": n_mod,
                "CANDIDATE_GENES": ", ".join(genes[:8]),
            })

        for _, row in grp.iterrows():
            pos = int(row["POSI"])
            w_s = max(1, pos - half_w)
            w_e = pos + half_w
            if cur_s is None:
                cur_s, cur_e = w_s, w_e
                cur_rows = [row]
            elif w_s <= cur_e + half_w:
                cur_e = max(cur_e, w_e)
                cur_rows.append(row)
            else:
                _flush()
                cur_s, cur_e = w_s, w_e
                cur_rows = [row]
        _flush()

    consensus.sort(key=lambda r: (-r["N_METHODS"], -abs(r["PEAK_SNPINDEX"]), natural_chrom_key(r["CHROM"]), r["START"]))
    return consensus


def _render_multi_method_plot(
    out_path: str,
    win_df: pd.DataFrame,
    consensus_regions: list[dict[str, Any]],
    g_thresh_05: float,
    g_thresh_01: float,
    ed4_thresh: float,
    mutmap_plus: bool,
    dpi: int = 200,
) -> None:
    """绘制出版级 3 轨同步对齐多算法交叉验证图（Apple Swift Charts × Nature 美学）。"""
    chroms = sorted(win_df["CHROM"].unique(), key=natural_chrom_key)
    if not chroms:
        return

    grouped = {c: g.sort_values("POSI") for c, g in win_df.groupby("CHROM", sort=False)}
    spans = [max(float(grouped[c]["POSI"].max()) / 1e6, 1e-4) for c in chroms]
    total_span = sum(spans)
    gap = (total_span * 0.018 / max(1, len(chroms) - 1)) if len(chroms) > 1 else 0.0

    rc_style = {
        "font.family": "sans-serif",
        "font.sans-serif": ["SF Pro Display", "Segoe UI", "Microsoft YaHei", "Helvetica Neue", "Arial", "DejaVu Sans"],
        "mathtext.default": "regular",
        "font.size": 10.0,
        "axes.edgecolor": "#D1D1D6",
        "axes.linewidth": 0.9,
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
    }

    with warnings.catch_warnings(), plt.rc_context(rc_style):
        warnings.simplefilter("ignore", UserWarning)
        fig, axes = plt.subplots(3, 1, figsize=(13.2, 7.6), sharex=True, facecolor="#FFFFFF")
        plt.subplots_adjust(hspace=0.22)

        ylabels = [
            "$\\Delta$SNP-index" if mutmap_plus else "SNP-index",
            "$G'$-value (Tricube)",
            "Euclidean Distance ($\\mathrm{ED}^4$)",
        ]
        titles = [
            "Method 1 · MutMap+ / QTL-seq ($\\Delta$SNP-index)" if mutmap_plus else "Method 1 · MutMap (SNP-index)",
            "Method 2 · Magwene $G'$-statistic (BH-FDR)",
            "Method 3 · Euclidean Distance ($\\mathrm{ED}^4$, Hill et al.)",
        ]

        offsets: dict[str, float] = {}
        ticks = []
        cursor = 0.0
        for idx, c in enumerate(chroms):
            offsets[c] = cursor
            ticks.append(cursor + spans[idx] * 0.5)
            cursor += spans[idx] + gap
        total_x = max(cursor - gap, 1e-4)

        for ax, yl, tl in zip(axes, ylabels, titles):
            ax.set_facecolor("#FFFFFF")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["left"].set_visible(False)
            ax.spines["bottom"].set_color("#D1D1D6")
            ax.yaxis.grid(True, linestyle="-", linewidth=0.65, color="#ECECEF", zorder=0)
            ax.xaxis.grid(False)
            ax.tick_params(axis="y", length=0, pad=6, colors="#6E6E73", labelsize=9.2)
            ax.tick_params(axis="x", length=3.5, color="#C7C7CC", colors="#6E6E73", labelsize=9.8)
            ax.set_ylabel(yl, fontsize=9.8, color="#424245", labelpad=8)
            ax.set_title(tl, fontsize=11.0, fontweight="semibold", color="#1D1D1F", loc="left", pad=6)
            ax.set_axisbelow(True)

            # 奇偶染色体淡背景
            for idx, c in enumerate(chroms):
                if idx % 2 == 1:
                    ax.axvspan(offsets[c], offsets[c] + spans[idx], color="#F8F8FA", alpha=1.0, zorder=0)

            # 跨轨高亮 >=2 算法共识区
            for reg in consensus_regions:
                if reg["N_METHODS"] >= 2 and reg["CHROM"] in offsets:
                    off = offsets[reg["CHROM"]]
                    s_x = off + reg["START"] / 1e6
                    e_x = off + reg["END"] / 1e6
                    col = "#F59E0B" if reg["N_METHODS"] == 3 else "#007AFF"
                    alp = 0.14 if reg["N_METHODS"] == 3 else 0.08
                    ax.axvspan(s_x, e_x, color=col, alpha=alp, zorder=1)

        # 绘制 3 条曲线
        halo = [pe.Stroke(linewidth=3.8, foreground="#FFFFFF", alpha=0.9), pe.Normal()]
        for c in chroms:
            off = offsets[c]
            df_c = grouped[c]
            x_mb = df_c["POSI"].to_numpy(dtype=np.float64) / 1e6 + off

            # Track 1: SNP-index / ΔSNP-index
            xs1, ys1 = _smooth_monotone_curve(x_mb, df_c["mean_SNPindex"].to_numpy())
            xs95, ys95 = _smooth_monotone_curve(x_mb, df_c["mean_p95"].to_numpy())
            xs99, ys99 = _smooth_monotone_curve(x_mb, df_c["mean_p99"].to_numpy())
            base_y = 0.0 if mutmap_plus else 0.5
            axes[0].fill_between(xs1, base_y, ys1, where=np.isfinite(xs1) & np.isfinite(ys1), color="#007AFF", alpha=0.07, linewidth=0, zorder=2)
            axes[0].plot(xs99, ys99, color="#FF3B30", lw=1.25, alpha=0.82, zorder=4)
            axes[0].plot(xs95, ys95, color="#FF9500", lw=1.2, ls=(0, (4, 3)), alpha=0.82, zorder=4)
            if mutmap_plus:
                axes[0].plot(xs99, -ys99, color="#FF3B30", lw=1.25, alpha=0.82, zorder=4)
                axes[0].plot(xs95, -ys95, color="#FF9500", lw=1.2, ls=(0, (4, 3)), alpha=0.82, zorder=4)
            axes[0].plot(xs1, ys1, color="#007AFF", lw=2.3, solid_capstyle="round", path_effects=halo, zorder=6)

            # Track 2: G'-value
            xs2, ys2 = _smooth_monotone_curve(x_mb, df_c["G_prime"].to_numpy())
            axes[1].fill_between(xs2, 0.0, ys2, where=np.isfinite(xs2) & np.isfinite(ys2), color="#0F6D7A", alpha=0.10, linewidth=0, zorder=2)
            axes[1].plot(xs2, ys2, color="#0F6D7A", lw=2.2, solid_capstyle="round", path_effects=halo, zorder=6)

            # Track 3: ED^4
            xs3, ys3 = _smooth_monotone_curve(x_mb, df_c["ED4"].to_numpy())
            axes[2].fill_between(xs3, 0.0, ys3, where=np.isfinite(xs3) & np.isfinite(ys3), color="#D97706", alpha=0.10, linewidth=0, zorder=2)
            axes[2].plot(xs3, ys3, color="#D97706", lw=2.2, solid_capstyle="round", path_effects=halo, zorder=6)

        # 坐标范围与参考阈值线
        axes[0].axhline(0.0 if mutmap_plus else 0.5, ls=(0, (4, 4)), lw=0.9, color="#AEAEB2", zorder=1.5)
        axes[0].set_ylim(-1.05, 1.05) if mutmap_plus else axes[0].set_ylim(0.0, 1.05)
        axes[0].set_yticks([-1.0, -0.5, 0.0, 0.5, 1.0] if mutmap_plus else [0.0, 0.25, 0.5, 0.75, 1.0])

        if math.isfinite(g_thresh_05) and g_thresh_05 > 0:
            axes[1].axhline(g_thresh_05, ls=(0, (4, 3)), lw=1.25, color="#FF9500", alpha=0.88, zorder=4)
        if math.isfinite(g_thresh_01) and g_thresh_01 > 0:
            axes[1].axhline(g_thresh_01, ls="-", lw=1.25, color="#FF3B30", alpha=0.85, zorder=4)
        g_max = max(float(win_df["G_prime"].max()) if not win_df.empty else 1.0, g_thresh_01 if math.isfinite(g_thresh_01) else 0.0, 1.0)
        axes[1].set_ylim(0.0, g_max * 1.12)

        if math.isfinite(ed4_thresh) and ed4_thresh > 0:
            axes[2].axhline(ed4_thresh, ls=(0, (4, 3)), lw=1.3, color="#FF3B30", alpha=0.85, zorder=4)
        ed_max = max(float(win_df["ED4"].max()) if not win_df.empty else 0.1, ed4_thresh if math.isfinite(ed4_thresh) else 0.0, 0.05)
        axes[2].set_ylim(0.0, ed_max * 1.15)

        axes[2].set_xlim(-total_x * 0.008, total_x * 1.008)
        axes[2].set_xticks(ticks)
        axes[2].set_xticklabels(chroms)
        axes[2].set_xlabel("Chromosome", fontsize=10.2, color="#424245", labelpad=8)

        handles = [
            Line2D([0], [0], color="#007AFF", lw=2.3, label="SNP-index / ΔSNP-index"),
            Line2D([0], [0], color="#0F6D7A", lw=2.2, label="G'-value"),
            Line2D([0], [0], color="#D97706", lw=2.2, label="ED⁴"),
            Line2D([0], [0], color="#FF9500", lw=1.25, ls=(0, (4, 3)), label="p95 / FDR 0.05"),
            Line2D([0], [0], color="#FF3B30", lw=1.25, label="p99 / FDR 0.01 / ED⁴ Cutoff"),
            Patch(facecolor="#F59E0B", alpha=0.22, edgecolor="none", label="3/3 Consensus Region"),
        ]
        fig.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.995),
            ncol=3,
            frameon=False,
            fontsize=9.2,
            columnspacing=1.5,
        )
        fig.suptitle(
            "Multi-Method BSA Cross-Validation (SNP-index · G'-value · ED⁴)",
            fontsize=13.5,
            fontweight="semibold",
            color="#1D1D1F",
            x=0.065,
            y=1.035,
            ha="left",
        )
        fig.savefig(out_path, dpi=dpi, bbox_inches="tight", pad_inches=0.22, facecolor="#FFFFFF")
        plt.close(fig)


def run_multi_method_cross_validation(
    vcf_path: str,
    out_dir: str,
    summary: dict[str, Any],
    out_format: str = "png",
    dpi: int = 200,
) -> dict[str, Any]:
    """
    在 MutMap 主流程完成后，基于同一套过滤规则与滑窗中心坐标，并行运行
    G'-value 与 ED^4，并生成三算法共识交叉验证结果与出版级联合图。
    """
    tables_dir = os.path.join(out_dir, "tables")
    sw_path = os.path.join(tables_dir, "sliding_window.tsv")
    if not os.path.isfile(sw_path) or os.path.getsize(sw_path) == 0:
        return {"enabled": False, "reason": "无有效滑动窗口数据，跳过多算法交叉验证。"}

    params = summary.get("parameters") or {}
    res_p = summary.get("parameters_resolved") or {}
    mutmap_plus = bool(params.get("mutmap_plus", False))
    min_depth = int(res_p.get("min_depth", params.get("min_depth", 8)))
    max_depth = int(res_p.get("max_depth", params.get("max_depth", 250)))
    min_snpindex = float(params.get("min_snpindex", 0.3))
    strand_bias = int(params.get("strand_bias", 7))
    include_indel = bool(params.get("indel", False))
    window_kb = int(res_p.get("window", params.get("window", 2000)))
    window_bp = max(1000, window_kb * 1000)

    # 1. 从 VCF 按完全一致的过滤条件提取每个保留位点的精确 4 个等位基因深度 (s1_ref, s2_ref, s1_alt, s2_alt)
    vf = VariantFilter(min_depth, max_depth, min_snpindex, strand_bias, mutmap_plus=mutmap_plus)
    site_records: dict[str, list[tuple[int, int, int, int, int]]] = {}

    gt_pos = ad_pos = adf_pos = adr_pos = None
    last_fmt = None
    with _open_vcf(vcf_path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            cols = line.rstrip("\r\n").split("\t")
            if len(cols) < 11:
                continue
            if "," in cols[4]:
                continue
            is_snp = (len(cols[3]) == 1 and len(cols[4]) == 1)
            if not include_indel and not is_snp:
                continue

            fmt = cols[8]
            if fmt != last_fmt:
                fields = fmt.split(":")
                if "GT" not in fields or "AD" not in fields:
                    continue
                gt_pos = fields.index("GT")
                ad_pos = fields.index("AD")
                adf_pos = fields.index("ADF") if "ADF" in fields else None
                adr_pos = fields.index("ADR") if "ADR" in fields else None
                last_fmt = fmt

            s1_f = cols[9].split(":")
            s2_f = cols[10].split(":")
            if max(gt_pos, ad_pos) >= len(s1_f) or ad_pos >= len(s2_f):
                continue

            s1_gt = s1_f[gt_pos]
            s1_ad = s1_f[ad_pos]
            s2_ad = s2_f[ad_pos]
            adfr = None
            if adf_pos is not None and adr_pos is not None and max(adf_pos, adr_pos) < len(s1_f):
                adfr = (s1_f[adf_pos], s1_f[adr_pos])

            rec = vf.apply(s1_gt, s1_ad, s2_ad, adfr)
            if rec.get("type") != "keep":
                continue

            if mutmap_plus:
                n1 = int(rec["wt_ref_AD"])
                n3 = int(rec["wt_alt_AD"])
                n2 = int(rec["bulk_ref_AD"])
                n4 = int(rec["bulk_alt_AD"])
            else:
                c_parts = s1_ad.split(",")
                if rec.get("cultivar_GT") == "0/0":
                    n1, n3 = int(c_parts[0]), int(c_parts[1])
                else:
                    # 1/1 极化方向与 bulk_ref_AD / bulk_alt_AD 保持一致
                    n1, n3 = int(c_parts[1]), int(c_parts[0])
                n2 = int(rec["bulk_ref_AD"])
                n4 = int(rec["bulk_alt_AD"])

            chrom = cols[0]
            pos1 = int(cols[1])
            site_records.setdefault(chrom, []).append((pos1, n1, n2, n3, n4))

    # 2. 读取 MutMap 已生成的 sliding_window.tsv（兼容无表头 5 列标准格式与含表头格式）
    with open(sw_path, "r", encoding="utf-8", errors="replace") as fh:
        first_line = fh.readline().rstrip("\r\n").split("\t")
    has_sw_header = len(first_line) >= 2 and not first_line[1].replace(".", "", 1).isdigit()
    if has_sw_header:
        win_df = pd.read_csv(sw_path, sep="\t", dtype={"CHROM": str})
    else:
        sw_cols = ["CHROM", "POSI", "mean_p99", "mean_p95", "mean_SNPindex"]
        if len(first_line) > 5:
            sw_cols = sw_cols + [f"extra_{i}" for i in range(len(first_line) - 5)]
        win_df = pd.read_csv(sw_path, sep="\t", names=sw_cols[: len(first_line)], dtype={"CHROM": str})
    if win_df.empty:
        return {"enabled": False, "reason": "滑动窗口表为空。"}

    win_df["POSI"] = pd.to_numeric(win_df["POSI"], errors="coerce")
    for col in ("mean_SNPindex", "mean_p95", "mean_p99"):
        win_df[col] = pd.to_numeric(win_df[col], errors="coerce")
    # 真实基因组着丝粒/重复区可能出现空窗 NaN；dropna 后必须 reset_index(drop=True)，避免后续按位置索引 NumPy 数组越界
    win_df = win_df.dropna(subset=["POSI", "mean_SNPindex"]).reset_index(drop=True).copy()
    if win_df.empty:
        return {"enabled": False, "reason": "过滤空窗口后无有效滑动窗口数据。"}
    win_df["POSI"] = win_df["POSI"].astype(np.int64)

    gp_col = np.full(len(win_df), np.nan, dtype=np.float64)
    ed_col = np.full(len(win_df), np.nan, dtype=np.float64)
    ed4_col = np.full(len(win_df), np.nan, dtype=np.float64)
    half_win_bp = max(window_bp * 0.5, 500.0)

    for chrom, grp in win_df.groupby("CHROM", sort=False):
        recs = site_records.get(str(chrom), [])
        if not recs:
            continue
        recs.sort(key=lambda r: r[0])
        arr = np.asarray(recs, dtype=np.float64)
        pos_arr = arr[:, 0]
        n1, n2, n3, n4 = arr[:, 1], arr[:, 2], arr[:, 3], arr[:, 4]

        g_vals = _compute_g_stat(n1, n2, n3, n4)
        d1 = np.maximum(n1 + n3, 1.0)
        d2 = np.maximum(n2 + n4, 1.0)
        f1_ref, f1_alt = n1 / d1, n3 / d1
        f2_ref, f2_alt = n2 / d2, n4 / d2
        ed_vals = np.sqrt((f2_ref - f1_ref) ** 2 + (f2_alt - f1_alt) ** 2)
        ed4_vals = ed_vals ** 4

        centers = grp["POSI"].to_numpy(dtype=np.float64)
        idxs = grp.index.to_numpy()
        gp_col[idxs] = _tricube_window_smooth(pos_arr, g_vals, centers, half_win_bp)
        ed_col[idxs] = _tricube_window_smooth(pos_arr, ed_vals, centers, half_win_bp)
        ed4_col[idxs] = _tricube_window_smooth(pos_arr, ed4_vals, centers, half_win_bp)

    win_df["G_prime"] = np.nan_to_num(gp_col, nan=0.0)
    win_df["ED"] = np.nan_to_num(ed_col, nan=0.0)
    win_df["ED4"] = np.nan_to_num(ed4_col, nan=0.0)

    # 3. G'-value 非参数对数正态空分布 + Benjamini-Hochberg FDR（Magwene et al. 2011）
    pos_gp = win_df["G_prime"].to_numpy(dtype=np.float64)
    valid_gp = pos_gp[pos_gp > 1e-9]
    if len(valid_gp) >= 10:
        log_gp = np.log(valid_gp)
        mu_hat = float(np.median(log_gp))
        # 使用左尾半分布的 MAD 估计稳健标准差，避免真实显著 QTL 峰拉高背景方差
        left_dev = mu_hat - log_gp[log_gp <= mu_hat]
        mad_left = float(np.median(left_dev)) if len(left_dev) >= 3 else float(np.median(np.abs(log_gp - mu_hat)))
        sigma_hat = max(mad_left * 1.4826, 0.12)
        z_scores = np.where(pos_gp > 1e-9, (np.log(np.maximum(pos_gp, 1e-9)) - mu_hat) / sigma_hat, -5.0)
        pvals = _norm_sf(z_scores)
        fdrs = _bh_fdr(pvals)

        # 推算对应 FDR 0.05 与 0.01 的参考 G' 阈值线
        sig05 = pos_gp[fdrs <= 0.05]
        sig01 = pos_gp[fdrs <= 0.01]
        g_thresh_05 = float(sig05.min()) if len(sig05) > 0 else float(math.exp(mu_hat + _norm_isf(0.05 / max(1, len(pos_gp))) * sigma_hat))
        g_thresh_01 = float(sig01.min()) if len(sig01) > 0 else float(math.exp(mu_hat + _norm_isf(0.01 / max(1, len(pos_gp))) * sigma_hat))
    else:
        pvals = np.ones(len(win_df), dtype=np.float64)
        fdrs = np.ones(len(win_df), dtype=np.float64)
        g_thresh_05 = 0.0
        g_thresh_01 = 0.0

    win_df["G_pvalue"] = pvals
    win_df["G_FDR"] = fdrs

    # 4. ED^4 阈值（Hill et al. 2013: median + 3 * MAD，稳健抗离群值）
    ed4_arr = win_df["ED4"].to_numpy(dtype=np.float64)
    ed4_med = float(np.median(ed4_arr))
    ed4_mad = float(np.median(np.abs(ed4_arr - ed4_med))) * 1.4826
    ed4_thresh = max(ed4_med + 3.0 * ed4_mad, float(np.percentile(ed4_arr, 95)))

    # 5. 三算法显著掩码与共识区间
    if mutmap_plus:
        snp_sig = win_df["mean_SNPindex"].abs().to_numpy() >= win_df["mean_p95"].abs().to_numpy()
    else:
        snp_sig = win_df["mean_SNPindex"].to_numpy() >= win_df["mean_p95"].to_numpy()
    gp_sig = (fdrs <= 0.05) & (pos_gp > 0)
    ed_sig = (ed4_arr >= ed4_thresh) & (ed4_arr > 0)

    win_df["SIG_SNPINDEX"] = snp_sig.astype(int)
    win_df["SIG_GPRIME"] = gp_sig.astype(int)
    win_df["SIG_ED4"] = ed_sig.astype(int)
    win_df["N_METHODS_SIG"] = win_df["SIG_SNPINDEX"] + win_df["SIG_GPRIME"] + win_df["SIG_ED4"]

    contig_lengths = read_contig_lengths(vcf_path)
    cand_var_path = os.path.join(out_dir, "candidates", "candidate_variants.tsv")

    snp_regions = _merge_significant_windows(win_df, snp_sig, "mean_SNPindex", window_bp, contig_lengths, "SNP-index")
    gp_regions = _merge_significant_windows(win_df, gp_sig, "G_prime", window_bp, contig_lengths, "G'-value")
    ed_regions = _merge_significant_windows(win_df, ed_sig, "ED4", window_bp, contig_lengths, "ED^4")
    consensus_regions = _compute_consensus_regions(
        win_df, snp_sig, gp_sig, ed_sig, window_bp, contig_lengths, cand_var_path=cand_var_path
    )

    # 6. 写出 TSV、JSON 与出版级 3 轨交叉验证图
    mm_dir = os.path.join(out_dir, "multi_method")
    plots_dir = os.path.join(out_dir, "plots")
    os.makedirs(mm_dir, exist_ok=True)
    os.makedirs(plots_dir, exist_ok=True)

    mm_win_path = os.path.join(mm_dir, "multi_method_windows.tsv")
    win_df.to_csv(mm_win_path, sep="\t", index=False, float_format="%.6g")

    cons_path = os.path.join(mm_dir, "consensus_regions.tsv")
    if consensus_regions:
        pd.DataFrame(consensus_regions).to_csv(cons_path, sep="\t", index=False)
    else:
        with open(cons_path, "w", encoding="utf-8") as fh:
            fh.write("CHROM\tSTART\tEND\tSPAN_KB\tN_METHODS\tMETHODS\tCONFIDENCE\n")

    plot_ext = out_format.lower() if out_format.lower() in ("png", "svg", "pdf") else "png"
    plot_fname = f"multi_method_comparison.{plot_ext}"
    plot_abs = os.path.join(plots_dir, plot_fname)
    _render_multi_method_plot(
        out_path=plot_abs,
        win_df=win_df,
        consensus_regions=consensus_regions,
        g_thresh_05=g_thresh_05,
        g_thresh_01=g_thresh_01,
        ed4_thresh=ed4_thresh,
        mutmap_plus=mutmap_plus,
        dpi=dpi,
    )

    # 为前端轻量交互 Canvas 构造紧凑窗口数据（按染色体分组，最多每条 600 点避免冗余）
    chroms_order = sorted(win_df["CHROM"].unique(), key=natural_chrom_key)
    series_by_chr: dict[str, dict[str, Any]] = {}
    for c in chroms_order:
        g = win_df.loc[win_df["CHROM"] == c].sort_values("POSI")
        step = max(1, len(g) // 600)
        gs = g.iloc[::step]
        series_by_chr[str(c)] = {
            "length": int(contig_lengths.get(str(c), int(g["POSI"].max()))),
            "pos": [int(x) for x in gs["POSI"].tolist()],
            "snp_index": [round(float(x), 4) for x in gs["mean_SNPindex"].tolist()],
            "p95": [round(float(x), 4) for x in gs["mean_p95"].tolist()],
            "p99": [round(float(x), 4) for x in gs["mean_p99"].tolist()],
            "g_prime": [round(float(x), 4) for x in gs["G_prime"].tolist()],
            "g_fdr": [float(f"{float(x):.3e}") for x in gs["G_FDR"].tolist()],
            "ed4": [round(float(x), 5) for x in gs["ED4"].tolist()],
            "votes": [int(x) for x in gs["N_METHODS_SIG"].tolist()],
        }

    mm_summary = {
        "enabled": True,
        "mutmap_plus": mutmap_plus,
        "window_kb": window_kb,
        "n_windows": int(len(win_df)),
        "thresholds": {
            "g_prime_fdr05": round(g_thresh_05, 4),
            "g_prime_fdr01": round(g_thresh_01, 4),
            "ed4_cutoff": round(ed4_thresh, 5),
            "ed4_median": round(ed4_med, 5),
        },
        "method_counts": {
            "snp_index_regions": len(snp_regions),
            "g_prime_regions": len(gp_regions),
            "ed4_regions": len(ed_regions),
            "consensus_3_of_3": sum(1 for r in consensus_regions if r["N_METHODS"] == 3),
            "consensus_2_plus": sum(1 for r in consensus_regions if r["N_METHODS"] >= 2),
            "total_union_regions": len(consensus_regions),
        },
        "method_regions": {
            "snp_index": snp_regions,
            "g_prime": gp_regions,
            "ed4": ed_regions,
        },
        "consensus_regions": consensus_regions,
        "plot_filename": plot_fname,
        "chroms": chroms_order,
        "series_by_chr": series_by_chr,
    }

    with open(os.path.join(mm_dir, "multi_method_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(mm_summary, fh, ensure_ascii=False, indent=2)

    return mm_summary
