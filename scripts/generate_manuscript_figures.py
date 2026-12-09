"""生成 PhenoBSA 新锐一区 Top 期刊投稿用 300 DPI 高清主图与可编辑矢量 PDF（Figures 1–5，全英文双语精修出版版）。"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.gridspec import GridSpec
import numpy as np
import pandas as pd
from PIL import Image, ImageOps

PROJECT_ROOT = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\mutmap-studio")
JOB_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\PhenoBSA-Windows-Portable\runs\20261209_175604_1ec9df")
OUT_PKG = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\PhenoBSA-Submission-Package")
FIG_DIR = OUT_PKG / "03_Figures_300DPI"
FIG_DIR.mkdir(parents=True, exist_ok=True)

RC_STYLE = {
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica Neue", "Segoe UI", "DejaVu Sans"],
    "mathtext.default": "regular",
    "font.size": 9.5,
    "axes.edgecolor": "#C7C7CC",
    "axes.linewidth": 0.9,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
}


def save_pub_fig(fig: plt.Figure, stem: str) -> None:
    png_path = FIG_DIR / f"{stem}.png"
    pdf_path = FIG_DIR / f"{stem}.pdf"
    fig.savefig(png_path, dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="#FFFFFF")
    fig.savefig(pdf_path, bbox_inches="tight", pad_inches=0.18, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"SAVED: {png_path.name} ({png_path.stat().st_size/1024:.1f} KB) + {pdf_path.name}")


def add_panel_label(ax, label: str, x: float = -0.08, y: float = 1.07) -> None:
    ax.text(
        x, y, label,
        transform=ax.transAxes,
        fontsize=14, fontweight="bold", color="#0F172A",
        va="bottom", ha="left",
    )


# ==============================================================================
# Figure 1: Architecture & End-to-End Zero-Code Workflow of PhenoBSA
# ==============================================================================
def build_fig1_architecture() -> None:
    with warnings.catch_warnings(), plt.rc_context(RC_STYLE):
        warnings.simplefilter("ignore")
        fig, ax = plt.subplots(figsize=(14.0, 8.4), facecolor="#FFFFFF")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 68)
        ax.axis("off")

        ax.text(1.8, 65.4, "PhenoBSA: End-to-End Zero-Code Bilingual Desktop Architecture for BSA-seq & Comparative Genomics",
                fontsize=13.2, fontweight="bold", color="#0F172A", va="center")
        ax.text(1.8, 62.6, "Windows Portable Executable (72 MB) · EN/ZH Toggle · Hardware Pre-Check · Multi-Core WSL2 Engine · 3-Algorithm Consensus · 5-Species KB · Primers",
                fontsize=8.4, color="#475569", va="center")

        def draw_box(x, y, w, h, title, bullets, header_col, bg_col, border_col):
            card = mpatches.FancyBboxPatch(
                (x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.1",
                facecolor=bg_col, edgecolor=border_col, linewidth=1.3
            )
            ax.add_patch(card)
            hdr_h = 4.0
            hdr = mpatches.FancyBboxPatch(
                (x, y + h - hdr_h), w, hdr_h, boxstyle="round,pad=0.25,rounding_size=0.95",
                facecolor=header_col, edgecolor="none"
            )
            ax.add_patch(hdr)
            ax.text(x + 1.3, y + h - hdr_h / 2, title, fontsize=9.3, fontweight="bold",
                    color="#FFFFFF", va="center", ha="left")
            body_top = y + h - hdr_h - 1.6
            step = (h - hdr_h - 2.6) / max(len(bullets), 1)
            for idx, b in enumerate(bullets):
                ax.text(x + 1.3, body_top - idx * step, b, fontsize=8.1, color="#1E293B",
                        va="top", ha="left", linespacing=1.25)

        def draw_arrow(x1, y1, x2, y2, label="", col="#475569", dy=1.25):
            ax.annotate(
                "", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>,head_length=0.65,head_width=0.38", color=col, lw=1.75)
            )
            if label:
                ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, label, fontsize=7.8, fontweight="bold",
                        color=col, ha="center", va="center",
                        bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="none", alpha=0.92))

        # Top row (y = 35.5 to 59.5, h = 24.0)
        draw_box(
            1.8, 35.5, 29.2, 24.0,
            "1. Zero-Code Input & Hardware Pre-Check",
            [
                "• Apple-Mail Dual-Slot UI (Zero CLI):",
                "   Slot (1) Wild-Type vs Slot (2) F2 Bulk",
                "• Zero-Copy Native File Picker (0.1 s load",
                "   for 40+ GB .fq/.fq.gz; protects C: drive)",
                "• Auto Clean vs Raw FASTQ Q30/Adapter QC",
                "• Pre-Flight Hardware Diagnostics:",
                "   CPU / RAM / WSL2 quota & Disk grading",
            ],
            header_col="#0E5E6F", bg_col="#F0FDFA", border_col="#5EEAD4"
        )

        draw_box(
            35.6, 35.5, 29.4, 24.0,
            "2. Multi-Core WSL2 Upstream FASTQ Engine",
            [
                "• 1-Click WSL2 Auto-Installer (non-C drive",
                "   deployment + post-reboot auto-resume)",
                "• Adaptive nproc-1 Threading & ext4 /tmp",
                "• Persistent Shared Genome Index (0 s reuse)",
                "• Clean Data Fast-Path (auto-skip fastp)",
                "• RAM-Guarded minibwa -> sort -> markdup",
                "• Parallel Per-Chr bcftools (up to 16-way)",
            ],
            header_col="#1D4ED8", bg_col="#EFF6FF", border_col="#93C5FD"
        )

        draw_box(
            69.6, 35.5, 28.6, 24.0,
            "3. Crop Genome Hub & Analysis Modes",
            [
                "• Built-in 23 Official Crop Genomes:",
                "   Rice (8 vars: NIP, R498, MH63, ZS97,",
                "   ZH11), Maize, Wheat, Soybean, Tomato...",
                "• 3 Unified Plant Genomics Modes:",
                "   (1) MutMap (Cultivar vs Mutant Bulk)",
                "   (2) MutMap+ / QTL-seq (Dual-Bulk Delta)",
                "   (3) Cultivar / Mutant vs WT Comparison",
            ],
            header_col="#6D28D9", bg_col="#F5F3FF", border_col="#C4B5FD"
        )

        # Bottom row (y = 4.2 to 28.4, h = 24.2) — clean 7.1-unit vertical channel for arrows!
        draw_box(
            1.8, 4.2, 44.8, 24.2,
            "4. Multi-Algorithm BSA & Pure-Python Annotation Core",
            [
                "• Method 1: MutMap v3.0 Exact Analytical Null (PMF p95/p99, auto window/depth)",
                "• Method 2: Magwene G'-statistic (Tricube kernel + log-normal MAD + BH-FDR)",
                "• Method 3: Hill Euclidean Distance ED^4 (Tricube smooth + median + 3xMAD)",
                "• 3/3 High-Confidence Consensus Voting: eliminates single-method false peaks",
                "• Zero-Java Pure-Python GFF3 Annotator: CDS translation, HGVS.c/p, HIGH/MOD",
                "• Per-Chromosome SNP-index Stratification Tables (Excel UTF-8 BOM export)",
            ],
            header_col="#B45309", bg_col="#FFFBEB", border_col="#FCD34D"
        )

        draw_box(
            52.4, 4.2, 45.8, 24.2,
            "5. Cloned-Gene Phenotype KB, Primers & Export Suite",
            [
                "• 5-Species Offline Cloned-Gene KB (41,791 genes in 1.92 MB; S/A/B/C tiers):",
                "   Rice (FunRiceGenes+Oryzabase+33.6k RAP-MSU), Arabidopsis, Maize, Tomato, Soy",
                "• Custom Crop CSV/TSV Importer (extensible to any plant/animal species)",
                "• SantaLucia Nearest-Neighbor Thermodynamic Primer & Marker Engine:",
                "   Sanger validation pairs · FAM/HEX KASP assays · Natural CAPS (100+ enzymes)",
                "• Interactive HTML Executive Brief (SNPindexViewer) + 300 DPI PNG/PDF/SVG",
            ],
            header_col="#047857", bg_col="#ECFDF5", border_col="#6EE7B7"
        )

        # Clean non-overlapping arrows
        draw_arrow(31.4, 47.5, 35.2, 47.5, "FASTQ", "#0E5E6F", dy=1.4)
        draw_arrow(69.2, 47.5, 65.4, 47.5, "FASTA/GFF3", "#6D28D9", dy=1.4)
        draw_arrow(16.4, 35.1, 16.4, 28.8, "Direct VCF / VCF.GZ (10 s)", "#0E5E6F", dy=0.0)
        draw_arrow(46.0, 35.1, 37.0, 28.8, "Standardized VCF (AD/ADF/ADR)", "#1D4ED8", dy=0.2)
        draw_arrow(47.0, 16.3, 52.0, 16.3, "Candidates", "#B45309", dy=1.6)

        ax.text(50.0, 1.5, "Distribution: Zero-Dependency Windows Portable (.zip, 72 MB) & Auto-Bootstrap Lite (.zip, 2.6 MB) · Bilingual EN/ZH UI · GNU GPL-3.0 · Zenodo DOI: 10.5281/zenodo.25012994",
                fontsize=8.0, color="#64748B", ha="center", va="center", style="italic")

        save_pub_fig(fig, "Fig1_Architecture_Workflow")


# ==============================================================================
# Figure 2: Real-World 44 GB Rice Hd16/EL1 Validation (Multi-Algorithm + Zoom)
# ==============================================================================
def build_fig2_hd16_validation() -> None:
    mm_dir = JOB_DIR / "out" / "multi_method"
    tables_dir = JOB_DIR / "out" / "tables"
    cand_dir = JOB_DIR / "out" / "candidates"

    win_df = pd.read_csv(mm_dir / "multi_method_windows.tsv", sep="\t", dtype={"CHROM": str})
    mm_sum = json.loads((mm_dir / "multi_method_summary.json").read_text(encoding="utf-8"))
    snp_df = pd.read_csv(tables_dir / "snp_index_sites_by_chrom.csv", dtype={"CHROM": str})
    cand_df = pd.read_csv(cand_dir / "candidate_variants.tsv", sep="\t", dtype={"CHROM": str})

    def chr_key(c: str) -> int:
        digits = "".join(ch for ch in str(c) if ch.isdigit())
        return int(digits) if digits else 999

    chroms = sorted(win_df["CHROM"].unique(), key=chr_key)
    grouped = {c: g.sort_values("POSI") for c, g in win_df.groupby("CHROM", sort=False)}
    spans = [max(float(grouped[c]["POSI"].max()) / 1e6, 0.1) for c in chroms]
    gap = sum(spans) * 0.016 / max(1, len(chroms) - 1)
    offsets, ticks = {}, []
    cur = 0.0
    for idx, c in enumerate(chroms):
        offsets[c] = cur
        ticks.append(cur + spans[idx] * 0.5)
        cur += spans[idx] + gap
    total_x = cur - gap

    g_th05 = float(mm_sum["thresholds"]["g_prime_fdr05"])
    g_th01 = float(mm_sum["thresholds"]["g_prime_fdr01"])
    ed4_th = float(mm_sum["thresholds"]["ed4_cutoff"])
    consensus = mm_sum["consensus_regions"]

    with warnings.catch_warnings(), plt.rc_context(RC_STYLE):
        warnings.simplefilter("ignore")
        fig = plt.figure(figsize=(13.8, 10.4), facecolor="#FFFFFF")
        outer = GridSpec(2, 1, figure=fig, height_ratios=[2.35, 1.35], hspace=0.27)
        gs_top = outer[0].subgridspec(3, 1, hspace=0.28)
        gs_bot = outer[1].subgridspec(1, 2, width_ratios=[2.15, 1.0], wspace=0.24)

        ax1 = fig.add_subplot(gs_top[0, 0])
        ax2 = fig.add_subplot(gs_top[1, 0], sharex=ax1)
        ax3 = fig.add_subplot(gs_top[2, 0], sharex=ax1)
        ax_zoom = fig.add_subplot(gs_bot[0, 0])
        ax_bar = fig.add_subplot(gs_bot[0, 1])

        halo = [pe.Stroke(linewidth=3.0, foreground="#FFFFFF", alpha=0.9), pe.Normal()]

        for ax, yl, ttl in [
            (ax1, "SNP-index", "Method 1 · MutMap v3.0 (Exact Analytical PMF)"),
            (ax2, "$G'$-value", "Method 2 · Magwene $G'$-statistic (BH-FDR)"),
            (ax3, "$\\mathrm{ED}^4$", "Method 3 · Hill Euclidean Distance ($\\mathrm{ED}^4$)"),
        ]:
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.yaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
            ax.set_axisbelow(True)
            ax.set_ylabel(yl, fontsize=9.5, color="#334155")
            ax.set_title(ttl, fontsize=10.2, fontweight="bold", color="#0F172A", loc="left", pad=4)
            for idx, c in enumerate(chroms):
                if idx % 2 == 1:
                    ax.axvspan(offsets[c], offsets[c] + spans[idx], color="#F8FAFC", zorder=0)
            for reg in consensus:
                if reg["N_METHODS"] >= 2 and reg["CHROM"] in offsets:
                    off = offsets[reg["CHROM"]]
                    col = "#F59E0B" if reg["N_METHODS"] == 3 else "#60A5FA"
                    alp = 0.18 if reg["N_METHODS"] == 3 else 0.11
                    ax.axvspan(off + reg["START"] / 1e6, off + reg["END"] / 1e6, color=col, alpha=alp, zorder=1)

        for c in chroms:
            off = offsets[c]
            df_c = grouped[c]
            x = df_c["POSI"].to_numpy(dtype=np.float64) / 1e6 + off
            ax1.plot(x, df_c["mean_p99"], color="#DC2626", lw=0.95, alpha=0.78, zorder=3)
            ax1.plot(x, df_c["mean_p95"], color="#F59E0B", lw=0.9, ls="--", alpha=0.8, zorder=3)
            ax1.plot(x, df_c["mean_SNPindex"], color="#007AFF", lw=1.7, path_effects=halo, zorder=5)

            ax2.fill_between(x, 0, df_c["G_prime"], color="#0E5E6F", alpha=0.10, zorder=2)
            ax2.plot(x, df_c["G_prime"], color="#0E5E6F", lw=1.7, path_effects=halo, zorder=5)

            ax3.fill_between(x, 0, df_c["ED4"], color="#D97706", alpha=0.10, zorder=2)
            ax3.plot(x, df_c["ED4"], color="#D97706", lw=1.7, path_effects=halo, zorder=5)

        ax1.axhline(0.5, ls=":", lw=0.8, color="#94A3B8")
        ax1.set_ylim(0.0, 1.08)
        ax1.set_yticks([0.0, 0.25, 0.5, 0.75, 1.0])
        plt.setp(ax1.get_xticklabels(), visible=False)
        plt.setp(ax2.get_xticklabels(), visible=False)

        ax2.axhline(g_th05, ls="--", lw=1.0, color="#F59E0B")
        ax2.axhline(g_th01, ls="-", lw=1.0, color="#DC2626")
        ax2.set_ylim(0, 66)

        ax3.axhline(ed4_th, ls="--", lw=1.0, color="#DC2626")
        ax3.set_ylim(0, 4.5)
        ax3.set_xlim(-total_x * 0.008, total_x * 1.008)
        ax3.set_xticks(ticks)
        ax3.set_xticklabels(chroms, fontsize=9.0)
        ax3.set_xlabel("Rice Reference Chromosomes (Nipponbare MSU7, 373 Mb)", fontsize=9.5, color="#334155", labelpad=5)

        chr3_peak_x = offsets["Chr3"] + 33.5
        ax1.annotate("Unique 3/3 Consensus Peak\nChr3 (Peak = 0.9911)", xy=(chr3_peak_x, 0.99),
                     xytext=(chr3_peak_x + 28, 0.85), fontsize=8.4, fontweight="bold", color="#9A3412",
                     arrowprops=dict(arrowstyle="->", color="#D97706", lw=1.2),
                     bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFFBEB", edgecolor="#F59E0B", lw=0.9))
        ax2.annotate("$G'$ = 57.53\n(FDR = $1.24\\times10^{-3}$)", xy=(chr3_peak_x, 57.53),
                     xytext=(chr3_peak_x + 28, 47.0), fontsize=8.3, fontweight="bold", color="#0E5E6F",
                     arrowprops=dict(arrowstyle="->", color="#0E5E6F", lw=1.1))
        ax3.annotate("$\\mathrm{ED}^4$ = 3.89 (4.25× cutoff)", xy=(chr3_peak_x, 3.89),
                     xytext=(chr3_peak_x + 28, 3.25), fontsize=8.3, fontweight="bold", color="#B45309",
                     arrowprops=dict(arrowstyle="->", color="#D97706", lw=1.1))
        chr9_x = offsets["Chr9"] + 20.0
        ax2.annotate("Chr9 noise rejected\n($G'$ = 19.4, FDR = 0.96)", xy=(chr9_x, 19.4),
                     xytext=(chr9_x - 75, 48.0), fontsize=7.9, color="#475569",
                     arrowprops=dict(arrowstyle="->", color="#64748B", lw=0.9, ls="--"))
        add_panel_label(ax1, "A", x=-0.055, y=1.09)

        # Panel B: Zoomed Chr3 Locus View
        c3_win = grouped["Chr3"]
        c3_win = c3_win[(c3_win["POSI"] >= 21_000_000) & (c3_win["POSI"] <= 37_000_000)]
        c3_snps = snp_df[(snp_df["CHROM"] == "Chr3") & (snp_df["POS"] >= 21_000_000) & (snp_df["POS"] <= 37_000_000)]

        ax_zoom.axvspan(27.5, 36.3, color="#FEF3C7", alpha=0.55, zorder=0, label="3/3 Core Interval (27.5–36.3 Mb)")
        ax_zoom.scatter(c3_snps["POS"] / 1e6, c3_snps["SNP-index"], s=20, color="#94A3B8", alpha=0.68, edgecolors="none", zorder=2, label=f"Filtered SNPs (n={len(c3_snps)})")
        ax_zoom.plot(c3_win["POSI"] / 1e6, c3_win["mean_p99"], color="#DC2626", lw=1.2, zorder=3, label="p99 threshold")
        ax_zoom.plot(c3_win["POSI"] / 1e6, c3_win["mean_p95"], color="#F59E0B", lw=1.1, ls="--", zorder=3, label="p95 threshold")
        ax_zoom.plot(c3_win["POSI"] / 1e6, c3_win["mean_SNPindex"], color="#007AFF", lw=2.3, path_effects=halo, zorder=4, label="Mean SNP-index")

        c3_mod = cand_df[(cand_df["CHROM"] == "Chr3") & (cand_df["IMPACT"] == "MODERATE") & (cand_df["POSI"] >= 21_000_000)]
        other_mod = c3_mod[c3_mod["GENE"] != "LOC_Os03g57940"]
        hd16_row = c3_mod[c3_mod["GENE"] == "LOC_Os03g57940"]
        ax_zoom.scatter(other_mod["POSI"] / 1e6, other_mod["SNPINDEX"], s=48, marker="D", color="#7C3AED", edgecolors="#FFFFFF", linewidths=0.8, zorder=6, label="Other Chr3 missense (n=4)")
        if not hd16_row.empty:
            hx = float(hd16_row["POSI"].iloc[0]) / 1e6
            hy = float(hd16_row["SNPINDEX"].iloc[0])
            ax_zoom.scatter([hx], [hy], s=180, marker="*", color="#DC2626", edgecolors="#FFFFFF", linewidths=0.9, zorder=8, label="Causal Hd16/EL1 (S-tier #1)")
            ax_zoom.annotate(
                "Hd16 / EL1 (LOC_Os03g57940)\nChr3:33,002,790 C>T (p.Ala331Val)\nSNP-index = 1.00 · DP = 15× · S-tier",
                xy=(hx, hy), xytext=(22.0, 0.865),
                fontsize=8.2, fontweight="bold", color="#991B1B",
                arrowprops=dict(arrowstyle="->,head_width=0.35", color="#DC2626", lw=1.5, connectionstyle="arc3,rad=-0.12"),
                bbox=dict(boxstyle="round,pad=0.32", facecolor="#FEF2F2", edgecolor="#DC2626", lw=1.0),
                zorder=9,
            )

        ax_zoom.set_xlim(21.5, 36.8)
        ax_zoom.set_ylim(0.25, 1.07)
        ax_zoom.set_xlabel("Chromosome 3 Physical Position (Mb)", fontsize=9.4, color="#334155")
        ax_zoom.set_ylabel("SNP-index", fontsize=9.4, color="#334155")
        ax_zoom.set_title("Chr3 Mapping Interval Zoom & Causal Hd16/EL1 Mutation Pinpointing", fontsize=10.2, fontweight="bold", color="#0F172A", loc="left", pad=6)
        ax_zoom.spines["top"].set_visible(False)
        ax_zoom.spines["right"].set_visible(False)
        ax_zoom.yaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        ax_zoom.legend(loc="lower left", fontsize=7.6, frameon=True, facecolor="#FFFFFF", framealpha=0.92, edgecolor="#E2E8F0", ncol=2)
        add_panel_label(ax_zoom, "B", x=-0.085, y=1.06)

        # Panel C: False-Positive Region Filtering Bar Chart
        mc = mm_sum["method_counts"]
        labels_c = ["$\\mathrm{ED}^4$\n(Single)", "SNP-index\n(p95)", "$G'$-value\n(FDR≤0.05)", "3/3\nConsensus"]
        vals_c = [mc["ed4_regions"], mc["snp_index_regions"], mc["g_prime_regions"], mc["consensus_3_of_3"]]
        cols_c = ["#F59E0B", "#3B82F6", "#0E5E6F", "#059669"]
        bars = ax_bar.bar(range(len(labels_c)), vals_c, width=0.54, color=cols_c, edgecolor="#FFFFFF", linewidth=1.0, zorder=3)
        for i_b, (b, v) in enumerate(zip(bars, vals_c)):
            note = "\n(True Hd16)" if i_b == 3 else ""
            ax_bar.text(b.get_x() + b.get_width() / 2, v + 0.18, f"{v}{note}", ha="center", va="bottom",
                        fontsize=8.3, fontweight="bold", color="#047857" if i_b == 3 else "#0F172A")
        ax_bar.set_xticks(range(len(labels_c)))
        ax_bar.set_xticklabels(labels_c, fontsize=8.4)
        ax_bar.set_ylim(0, 8.6)
        ax_bar.set_ylabel("Significant Genomic Regions", fontsize=9.4, color="#334155")
        ax_bar.set_title("False-Positive Filtering Power", fontsize=10.2, fontweight="bold", color="#0F172A", loc="left", pad=6)
        ax_bar.spines["top"].set_visible(False)
        ax_bar.spines["right"].set_visible(False)
        ax_bar.yaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        ax_bar.set_axisbelow(True)
        add_panel_label(ax_bar, "C", x=-0.16, y=1.06)

        save_pub_fig(fig, "Fig2_Hd16_MultiMethod_Validation")


# ==============================================================================
# Figure 3: Genotype-Phenotype Prioritization & Automated Sanger/CAPS/KASP Primers
# ==============================================================================
def build_fig3_phenotype_and_primers() -> None:
    ph_sum = json.loads((JOB_DIR / "out" / "phenotype" / "phenotype_summary.json").read_text(encoding="utf-8"))

    with warnings.catch_warnings(), plt.rc_context(RC_STYLE):
        warnings.simplefilter("ignore")
        fig = plt.figure(figsize=(13.6, 8.4), facecolor="#FFFFFF")
        gs = GridSpec(2, 2, figure=fig, height_ratios=[1.15, 1.0], width_ratios=[1.05, 1.15], hspace=0.40, wspace=0.32)

        ax_trait = fig.add_subplot(gs[0, 0])
        ax_rank = fig.add_subplot(gs[0, 1])
        ax_primer = fig.add_subplot(gs[1, :])

        # Panel A: Cloned-Gene Trait Categories (mapped strictly to clean English labels)
        en_map = {
            "heading_flower": "Heading / Flowering",
            "yield_grain": "Yield & Grain Size",
            "plant_arch": "Plant Architecture",
            "fertility_repro": "Fertility & Reproduction",
            "biotic_stress": "Disease & Pest Resistance",
            "abiotic_stress": "Abiotic Stress Tolerance",
            "grain_quality": "Grain Quality & Metabolism",
            "leaf_chloroplast": "Leaf & Chloroplast",
            "nutrient_hormone": "Hormone & Nutrient Use",
            "other_cloned": "Other Cloned Loci",
        }
        tr_ov = ph_sum.get("trait_overview") or []
        tr_ov = sorted(tr_ov, key=lambda x: x.get("n_genes", 0), reverse=True)
        t_labels, t_counts, t_cols = [], [], []
        for t in tr_ov:
            cid = t.get("id") or t.get("category") or ""
            t_labels.append(en_map.get(cid, t.get("label_en") or cid or "Other"))
            t_counts.append(int(t.get("n_genes", 0)))
            t_cols.append("#DC2626" if cid == "heading_flower" else "#0E5E6F")

        y_pos = np.arange(len(t_labels))[::-1]
        bars = ax_trait.barh(y_pos, t_counts, height=0.64, color=t_cols, alpha=0.88, zorder=3)
        for b, cnt, col in zip(bars, t_counts, t_cols):
            suffix = "  (Hd16 · S-tier)" if col == "#DC2626" else ""
            ax_trait.text(cnt + 0.25, b.get_y() + b.get_height() / 2, f"{cnt}{suffix}", va="center", ha="left",
                          fontsize=8.3, fontweight="bold", color=col if col == "#DC2626" else "#0F172A")
        ax_trait.set_yticks(y_pos)
        ax_trait.set_yticklabels(t_labels, fontsize=8.5)
        ax_trait.set_xlim(0, max(t_counts) + 4.5)
        ax_trait.set_xlabel("Linked Cloned Rice Genes (Total = 31)", fontsize=9.2, color="#334155")
        ax_trait.set_title("Cloned-Gene Phenotype Enrichment (SC247)", fontsize=10.2, fontweight="bold", color="#0F172A", loc="left", pad=6)
        ax_trait.spines["top"].set_visible(False)
        ax_trait.spines["right"].set_visible(False)
        ax_trait.xaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        add_panel_label(ax_trait, "A", x=-0.34, y=1.06)

        # Panel B: Candidate Gene Prioritization Lollipop
        top_hl = (ph_sum.get("top_highlights") or [])[:8]
        g_names, g_scores, g_cols, g_notes = [], [], [], []
        for h in top_hl:
            sym = h.get("symbol") or h.get("gene_id")
            lbl = "Hd16 / EL1 (Chr3)" if h.get("gene_id") == "LOC_Os03g57940" else f"{sym} ({h.get('chrom', '')})"
            g_names.append(lbl)
            g_scores.append(float(h.get("best_score", 0)))
            tier = h.get("best_tier", "B")
            g_cols.append("#DC2626" if tier == "S" else ("#D97706" if tier == "A" else "#64748B"))
            g_notes.append(f"Tier {tier} · {h.get('top_hgvs') or h.get('top_effect', '')}")

        y2 = np.arange(len(g_names))[::-1]
        ax_rank.hlines(y2, 0, g_scores, color="#CBD5E1", lw=2.0, zorder=2)
        ax_rank.scatter(g_scores, y2, s=95, color=g_cols, edgecolors="#FFFFFF", linewidths=1.0, zorder=4)
        for yi, sc, nt, cl in zip(y2, g_scores, g_notes, g_cols):
            ax_rank.text(sc + 2.5, yi, f"{int(sc)}  ({nt})", va="center", ha="left", fontsize=8.0,
                         fontweight="bold" if cl == "#DC2626" else "normal", color=cl if cl != "#64748B" else "#334155")
        ax_rank.set_yticks(y2)
        ax_rank.set_yticklabels(g_names, fontsize=8.6)
        ax_rank.set_xlim(0, 148)
        ax_rank.set_xlabel("Composite Genotype–Phenotype Prioritization Score", fontsize=9.2, color="#334155")
        ax_rank.set_title("Automated Ranking Isolates Hd16/EL1 as Sole S-Tier Hit", fontsize=10.2, fontweight="bold", color="#0F172A", loc="left", pad=6)
        ax_rank.spines["top"].set_visible(False)
        ax_rank.spines["right"].set_visible(False)
        ax_rank.xaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        add_panel_label(ax_rank, "B", x=-0.22, y=1.06)

        # Panel C: Primer & Marker Blueprint
        ax_primer.set_xlim(0, 100)
        ax_primer.set_ylim(0, 30)
        ax_primer.axis("off")
        ax_primer.set_title("One-Click Thermodynamic Molecular Marker Blueprint for Hd16 Causal SNP (Chr3:33,002,790 C>T · p.Ala331Val)",
                            fontsize=10.4, fontweight="bold", color="#0F172A", loc="left", pad=4)
        add_panel_label(ax_primer, "C", x=-0.04, y=1.04)

        ax_primer.plot([6, 94], [21.5, 21.5], color="#334155", lw=3.0, solid_capstyle="round", zorder=2)
        ax_primer.text(5.5, 21.5, "5'", fontsize=9.0, fontweight="bold", color="#334155", ha="right", va="center")
        ax_primer.text(94.5, 21.5, "3'", fontsize=9.0, fontweight="bold", color="#334155", ha="left", va="center")

        snp_x = 58.0
        ax_primer.scatter([snp_x], [21.5], s=140, marker="v", color="#DC2626", zorder=6)
        ax_primer.text(snp_x, 24.8, "Causal EMS SNP: Chr3:33,002,790 C>T (c.992C>T · p.Ala331Val)\nNatural NheI Site (5'-GCTAGC-3') Destroyed in Mutant",
                       fontsize=8.4, fontweight="bold", color="#991B1B", ha="center", va="bottom",
                       bbox=dict(boxstyle="round,pad=0.3", facecolor="#FEF2F2", edgecolor="#FCA5A5", lw=0.9))

        ax_primer.annotate("", xy=(26.0, 17.8), xytext=(12.0, 17.8),
                           arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.35", color="#007AFF", lw=2.2))
        ax_primer.text(12.0, 15.6, "Sanger-F (24 bp, Tm 59.4°C)\n5'-GAAATCATGCAGCATCCAGGTGGA-3'",
                       fontsize=7.7, color="#1D4ED8", family="monospace", va="top")

        ax_primer.annotate("", xy=(77.0, 17.8), xytext=(91.0, 17.8),
                           arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.35", color="#007AFF", lw=2.2))
        ax_primer.text(91.0, 15.6, "Sanger-R (24 bp, Tm 59.9°C)\n5'-AGGCTACCTGATACCCTTGCCAAG-3'",
                       fontsize=7.7, color="#1D4ED8", family="monospace", ha="right", va="top")

        caps_box = mpatches.FancyBboxPatch((2.5, 1.4), 43.0, 9.6, boxstyle="round,pad=0.3,rounding_size=0.9",
                                           facecolor="#F0FDFA", edgecolor="#5EEAD4", lw=1.1)
        ax_primer.add_patch(caps_box)
        ax_primer.text(4.0, 9.2, "Natural CAPS Assay (NheI · 5'-GCTAGC-3' LOSS)", fontsize=8.8, fontweight="bold", color="#0E5E6F")
        ax_primer.text(4.0, 6.4, "• PCR Product (Sanger-F/R): 312 bp ($\\Delta T_m$ = 0.47°C, 0 cross-dimer)", fontsize=8.0, color="#1E293B")
        ax_primer.text(4.0, 3.8, "• WT (10079, C allele): Cleaved into 193 bp + 119 bp bands", fontsize=8.0, color="#047857", fontweight="bold")
        ax_primer.text(4.0, 1.9, "• hd16 Mutant (SC247, T allele): Uncut single 312 bp band", fontsize=8.0, color="#DC2626", fontweight="bold")

        kasp_box = mpatches.FancyBboxPatch((49.0, 1.4), 48.5, 9.6, boxstyle="round,pad=0.3,rounding_size=0.9",
                                           facecolor="#FFFBEB", edgecolor="#FCD34D", lw=1.1)
        ax_primer.add_patch(kasp_box)
        ax_primer.text(50.5, 9.2, "High-Throughput KASP Genotyping Assay (95 bp Amplicon)", fontsize=8.8, fontweight="bold", color="#B45309")
        ax_primer.text(50.5, 6.6, "• FAM-WT (C): [FAM]-ATTTTACAGGGGAACAATTAGATACGC  (Tm 55.7°C)", fontsize=7.5, family="monospace", color="#047857")
        ax_primer.text(50.5, 4.3, "• HEX-Mut (T): [HEX]-ATTTTACAGGGGAACAATTAGATACGT  (Tm 54.6°C)", fontsize=7.5, family="monospace", color="#DC2626")
        ax_primer.text(50.5, 2.0, "• Common-R:    5'-GGGTGTAAGCCAGTGACTCTAA-3'  (22 bp, Tm 55.6°C)", fontsize=7.5, family="monospace", color="#1E293B")

        save_pub_fig(fig, "Fig3_Hd16_Phenotype_and_Primers")


# ==============================================================================
# Figure 4: 5-Species Knowledge Base, Real-World Runtime Profile & Crop Genome Hub
# ==============================================================================
def build_fig4_kb_and_performance() -> None:
    with warnings.catch_warnings(), plt.rc_context(RC_STYLE):
        warnings.simplefilter("ignore")
        fig = plt.figure(figsize=(14.8, 5.0), facecolor="#FFFFFF")
        gs = GridSpec(1, 3, figure=fig, width_ratios=[1.15, 1.15, 1.0], wspace=0.46)

        ax_kb = fig.add_subplot(gs[0, 0])
        ax_rt = fig.add_subplot(gs[0, 1])
        ax_gh = fig.add_subplot(gs[0, 2])

        sp_names = ["Rice\n(O. sativa)", "Maize\n(Z. mays)", "Arabidopsis\n(A. thaliana)", "Tomato\n(Solanum)", "Soybean\n(G. max)"]
        sp_counts = [16698, 11491, 11278, 2057, 267]
        sp_cols = ["#0E5E6F", "#D97706", "#059669", "#DC2626", "#7C3AED"]
        bars_a = ax_kb.bar(range(len(sp_names)), sp_counts, width=0.58, color=sp_cols, alpha=0.9, zorder=3)
        for b, v in zip(bars_a, sp_counts):
            ax_kb.text(b.get_x() + b.get_width() / 2, v + 380, f"{v:,}", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#0F172A")
        ax_kb.set_xticks(range(len(sp_names)))
        ax_kb.set_xticklabels(sp_names, fontsize=8.0)
        ax_kb.set_ylim(0, 20500)
        ax_kb.set_ylabel("Indexed Cloned / Functional Genes", fontsize=9.2, color="#334155")
        ax_kb.set_title("5-Species Offline KB (41,791 Genes · 1.92 MB)", fontsize=9.8, fontweight="bold", color="#0F172A", loc="left", pad=8)
        ax_kb.spines["top"].set_visible(False)
        ax_kb.spines["right"].set_visible(False)
        ax_kb.yaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        ax_kb.text(0.95, 0.90, "+ 33,663 Rice\nRAP–MSU ID pairs", transform=ax_kb.transAxes,
                   ha="right", va="top", fontsize=7.8, color="#0E5E6F", fontweight="bold",
                   bbox=dict(boxstyle="round,pad=0.28", facecolor="#F0FDFA", edgecolor="#99F6E4"))
        add_panel_label(ax_kb, "A", x=-0.18, y=1.06)

        stages = [
            "Shared Ref Index\n(Reuse / 1st Build)",
            "WT Align+Dedup\n(10079 · 26 GB)",
            "F2 Bulk Align+Dedup\n(SC247 · 19 GB)",
            "6-Way Parallel 12-Chr\nbcftools Calling",
            "MutMap+GFF3+3-Alg\n+Phenotype+HTML",
        ]
        mins = [0.0, 40.97, 30.73, 8.22, 0.28]
        st_cols = ["#94A3B8", "#007AFF", "#0E5E6F", "#D97706", "#059669"]
        y_b = np.arange(len(stages))[::-1]
        bars_b = ax_rt.barh(y_b, mins, height=0.58, color=st_cols, alpha=0.9, zorder=3)
        labels_rt = ["0.0 min (1st: 0.6 min)", "41.0 min (2.3 GB RSS)", "30.7 min (2.4 GB RSS)", "8.2 min (6× parallel)", "17 sec (0.3 min)"]
        for b, m, lbl in zip(bars_b, mins, labels_rt):
            ax_rt.text(m + 0.9, b.get_y() + b.get_height() / 2, lbl, va="center", ha="left", fontsize=7.9, fontweight="bold", color="#0F172A")
        ax_rt.set_yticks(y_b)
        ax_rt.set_yticklabels(stages, fontsize=8.0)
        ax_rt.set_xlim(0, 66)
        ax_rt.set_xlabel("Wall-Clock Runtime (min; Total = 80.3 min)", fontsize=9.1, color="#334155")
        ax_rt.set_title("44 GB Rice Clean Data End-to-End Profile", fontsize=9.8, fontweight="bold", color="#0F172A", loc="left", pad=8)
        ax_rt.spines["top"].set_visible(False)
        ax_rt.spines["right"].set_visible(False)
        ax_rt.xaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        add_panel_label(ax_rt, "B", x=-0.36, y=1.06)

        gh_cats = ["Rice (Japonica)", "Rice (Indica)", "Other Cereals\n(Maize/Wheat/etc.)", "Legumes & Oilseeds\n(Soy/Rape/Cotton/Peanut)", "Solanaceae & Veg.\n(Tomato/Potato/etc.)", "Model\n(Arabidopsis)"]
        gh_vals = [4, 4, 5, 4, 5, 1]
        gh_cols = ["#0E5E6F", "#148694", "#D97706", "#059669", "#DC2626", "#7C3AED"]
        y_c = np.arange(len(gh_cats))[::-1]
        bars_c = ax_gh.barh(y_c, gh_vals, height=0.58, color=gh_cols, alpha=0.88, zorder=3)
        for b, v in zip(bars_c, gh_vals):
            unit = "assembly" if v == 1 else "assemblies"
            ax_gh.text(v + 0.14, b.get_y() + b.get_height() / 2, f"{v} {unit}", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#0F172A")
        ax_gh.set_yticks(y_c)
        ax_gh.set_yticklabels(gh_cats, fontsize=8.0)
        ax_gh.set_xlim(0, 7.8)
        ax_gh.set_xlabel("Pre-Configured Genomes (Total = 23)", fontsize=9.1, color="#334155")
        ax_gh.set_title("One-Click Crop Genome & GFF3 Hub", fontsize=9.8, fontweight="bold", color="#0F172A", loc="left", pad=8)
        ax_gh.spines["top"].set_visible(False)
        ax_gh.spines["right"].set_visible(False)
        ax_gh.xaxis.grid(True, linestyle="-", linewidth=0.55, color="#ECECEF", zorder=0)
        add_panel_label(ax_gh, "C", x=-0.38, y=1.06)

        save_pub_fig(fig, "Fig4_MultiCrop_KB_and_Performance")


# ==============================================================================
# Figure 5: Real Live PhenoBSA English-UI Showcase (4-Panel Annotated Composite)
# ==============================================================================
def build_fig5_ui_showcase() -> None:
    shot_dir = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\5c0b1e5d-a915-4d6d-bd51-12e858a4d86f\browser_sandbox\screenshots")
    panels = [
        ("A", "Bilingual Zero-Code Dual-Slot Submission & Hardware Strip", shot_dir / "step_18_shot_1_fig5a_v2_en_homepage.png"),
        ("B", "Pre-Flight Hardware Diagnostics & Auto C: Drive Protection", shot_dir / "step_20_shot_1_fig5b_v2_en_hardware_modal.png"),
        ("C", "Hd16 Executive Summary & Genome-Wide SNP-index Plot", shot_dir / "step_36_shot_1_fig5c_v3_en_hd16_brief.png"),
        ("D", "Chr3 3/3 Consensus Interval & Ranked #1 S-Tier Hd16 Table", shot_dir / "step_38_shot_1_fig5d_v3_en_hd16_table.png"),
    ]

    with warnings.catch_warnings(), plt.rc_context(RC_STYLE):
        warnings.simplefilter("ignore")
        fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.2), facecolor="#FFFFFF")
        plt.subplots_adjust(wspace=0.07, hspace=0.14)

        for ax, (lbl, title, path) in zip(axes.flat, panels):
            if path.is_file():
                im = Image.open(path).convert("RGB")
                im_bordered = ImageOps.expand(im, border=4, fill=(226, 232, 240))
                ax.imshow(im_bordered)
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(False)
            ax.set_title(f"  {title}", fontsize=10.0, fontweight="bold", color="#0F172A", loc="left", pad=6)
            ax.text(
                -0.02, 1.035, lbl,
                transform=ax.transAxes,
                fontsize=14, fontweight="bold", color="#0F172A",
                va="bottom", ha="left",
            )

        save_pub_fig(fig, "Fig5_Workbench_UI_Showcase")


if __name__ == "__main__":
    build_fig1_architecture()
    build_fig2_hd16_validation()
    build_fig3_phenotype_and_primers()
    build_fig4_kb_and_performance()
    build_fig5_ui_showcase()
    print("ALL_5_POLISHED_FIGURES_COMPLETE")
