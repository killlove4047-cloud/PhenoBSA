"""任意材料 / 品种 vs 野生型比较突变分析与受累基因汇总引擎（纯 Python 原生）。

支持三种常见实验对比场景：
1. joint_vcf: 单个多样本 VCF 中选择「野生型对照 (WT)」与「待测材料 / 品种 / 突变体」两列对比；
2. two_vcf: 分别提供「野生型 VCF」与「待测材料 VCF」两个独立文件对比；
3. single_vcf_vs_ref: 仅提供单个「待测材料 VCF」，直接以参考基因组作为野生型对照。

自动复用 MutMap v3.0.0 内置纯 Python GFF3/GTF + FASTA 编码区效应注释器（VariantAnnotator），
额外解析 GFF3 基因功能描述（Note / description / product），输出受累突变基因总表、
全基因组差异位点明细、按染色体汇总统计、碱基替换谱（含 Ti/Tv 与 EMS G>A/C>T 特征）
以及出版级高分辨率统计图与 Excel 友好 CSV 文件。
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import gzip
import io
import json
import math
import os
import re
from typing import Any, Callable, Optional
from urllib.parse import unquote

from app.vcf_utils import open_text_auto

IMPACT_ORDER = {"HIGH": 0, "MODERATE": 1, "LOW": 2, "MODIFIER": 3, "": 4}

DIFF_TYPE_LABELS = {
    "hom_novel": "纯合新突变 (0/0→1/1)",
    "het_novel": "杂合新突变 (0/0→0/1)",
    "het_to_hom": "杂合转纯合 (0/1→1/1)",
    "alt_switch": "多等位切换",
    "wt_only_hom": "野生型独有 (1/1→0/0)",
    "wt_only_het": "野生型差异 (偏向参考)",
}

EFFECT_ZH_MAP = {
    "stop_gained": "无义突变(提前终止)",
    "stop_lost": "终止密码子丢失",
    "start_lost": "起始密码子丢失",
    "frameshift_variant": "移码突变",
    "splice_donor_variant": "剪接供体破坏",
    "splice_acceptor_variant": "剪接受体破坏",
    "missense_variant": "错义突变",
    "inframe_insertion": "框内插入",
    "inframe_deletion": "框内缺失",
    "disruptive_inframe_insertion": "破坏性框内插入",
    "disruptive_inframe_deletion": "破坏性框内缺失",
    "synonymous_variant": "同义突变",
    "splice_region_variant": "剪接区附近变异",
    "5_prime_UTR_variant": "5' UTR 变异",
    "3_prime_UTR_variant": "3' UTR 变异",
    "intron_variant": "内含子变异",
    "upstream_gene_variant": "基因上游 2kb 调控区",
    "downstream_gene_variant": "基因下游 2kb 调控区",
    "non_coding_transcript_exon_variant": "非编码外显子变异",
    "intergenic_region": "基因间区",
}

_FLANK_ONLY_EFFECTS = frozenset({"upstream_gene_variant", "downstream_gene_variant", "intergenic_region"})

# 6 类标准化单碱基替换谱（按嘧啶参考碱基折叠）
_SUB_FOLD = {
    ("C", "T"): "C>T / G>A",
    ("G", "A"): "C>T / G>A",
    ("T", "C"): "T>C / A>G",
    ("A", "G"): "T>C / A>G",
    ("C", "A"): "C>A / G>T",
    ("G", "T"): "C>A / G>T",
    ("C", "G"): "C>G / G>C",
    ("G", "C"): "C>G / G>C",
    ("T", "A"): "T>A / A>T",
    ("A", "T"): "T>A / A>T",
    ("T", "G"): "T>G / A>C",
    ("A", "C"): "T>G / A>C",
}
_SUB_ORDER = [
    "C>T / G>A",
    "T>C / A>G",
    "C>A / G>T",
    "C>G / G>C",
    "T>A / A>T",
    "T>G / A>C",
]
_TRANSITIONS = frozenset({("A", "G"), ("G", "A"), ("C", "T"), ("T", "C")})
_EMS_CHANGES = frozenset({("G", "A"), ("C", "T")})

_NATURAL_RE = re.compile(r"(\d+)")
_GTF_ATTR_RE = re.compile(r'([A-Za-z_][A-Za-z0-9_.-]*)\s+(?:"([^"]*)"|([^;\s"]+))')


def _chrom_sort_key(chrom: str) -> tuple[Any, ...]:
    parts = _NATURAL_RE.split(str(chrom))
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in parts)


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(float(val))
    except Exception:
        return default


def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None or val == "" or val == ".":
        return default
    try:
        return float(val)
    except Exception:
        return default


def _parse_sample_call(fmt_fields: list[str], sample_raw: str) -> dict[str, Any]:
    """解析单个样本列的 GT / DP / AD / GQ，兼容 bcftools、GATK、FreeBayes 等各类 VCF。"""
    vals = sample_raw.split(":")
    kv = {k: vals[i] for i, k in enumerate(fmt_fields) if i < len(vals)}

    gt_raw = kv.get("GT", "./.")
    if not gt_raw or gt_raw in (".", "./.", ".|."):
        alleles: Optional[list[int]] = None
    else:
        sep = "|" if "|" in gt_raw else "/"
        parts = gt_raw.split(sep)
        if any(p == "." or p == "" for p in parts):
            alleles = None
        else:
            try:
                alleles = [int(p) for p in parts]
            except ValueError:
                alleles = None

    ad_counts: Optional[list[int]] = None
    ad_str = kv.get("AD")
    if ad_str and ad_str != ".":
        try:
            ad_counts = [int(x) for x in ad_str.split(",") if x != "."]
        except ValueError:
            ad_counts = None

    dp: Optional[int] = None
    dp_str = kv.get("DP")
    if dp_str and dp_str != ".":
        try:
            dp = int(dp_str)
        except ValueError:
            dp = None
    if dp is None and ad_counts:
        dp = sum(ad_counts)

    gq = _safe_float(kv.get("GQ"), None)

    return {
        "gt_raw": gt_raw,
        "alleles": alleles,
        "dp": dp,
        "ad": ad_counts,
        "gq": gq,
    }


def _allele_af(call: dict[str, Any], allele_idx: int) -> Optional[float]:
    ad = call.get("ad")
    if not ad or allele_idx < 0 or allele_idx >= len(ad):
        return None
    total = sum(ad)
    if total <= 0:
        return None
    return ad[allele_idx] / total


def _gt_display(alleles: Optional[list[int]], fallback: str = "./.") -> str:
    if not alleles:
        return fallback
    return "/".join(str(a) for a in sorted(alleles))


def _zygosity(alleles: Optional[list[int]]) -> str:
    """判定基因型纯杂合状态：ref_hom / alt_hom / het / missing。"""
    if not alleles:
        return "missing"
    s = set(alleles)
    if s == {0}:
        return "ref_hom"
    if len(s) == 1:
        return "alt_hom"
    return "het"


def _classify_pair(
    wt_alleles: list[int],
    mat_alleles: list[int],
    alts: list[str],
) -> Optional[tuple[str, int, str, str]]:
    """比较野生型与待测材料基因型。

    返回 (diff_type, chosen_alt_idx_1based, alt_seq, mat_zygosity) 或 None（无差异）。
    """
    wt_sorted = sorted(wt_alleles)
    mat_sorted = sorted(mat_alleles)
    if wt_sorted == mat_sorted:
        return None

    wt_set = set(wt_sorted)
    mat_set = set(mat_sorted)
    wt_zyg = _zygosity(wt_sorted)
    mat_zyg = _zygosity(mat_sorted)

    # 优先选待测材料中相对野生型新增的非参考等位基因
    mat_non_ref = [a for a in mat_sorted if a > 0]
    wt_non_ref = [a for a in wt_sorted if a > 0]
    novel_in_mat = [a for a in mat_non_ref if a not in wt_set]

    if wt_zyg == "ref_hom" and mat_non_ref:
        alt_idx = novel_in_mat[0] if novel_in_mat else mat_non_ref[0]
        if alt_idx < 1 or alt_idx > len(alts):
            return None
        diff_type = "hom_novel" if mat_zyg == "alt_hom" else "het_novel"
        return diff_type, alt_idx, alts[alt_idx - 1], ("hom" if mat_zyg == "alt_hom" else "het")

    if wt_zyg == "het" and mat_zyg == "alt_hom" and mat_non_ref:
        alt_idx = mat_non_ref[0]
        if alt_idx < 1 or alt_idx > len(alts):
            return None
        diff_type = "het_to_hom" if alt_idx in wt_set else "alt_switch"
        return diff_type, alt_idx, alts[alt_idx - 1], "hom"

    if novel_in_mat:
        alt_idx = novel_in_mat[0]
        if alt_idx < 1 or alt_idx > len(alts):
            return None
        return "alt_switch", alt_idx, alts[alt_idx - 1], ("hom" if mat_zyg == "alt_hom" else "het")

    # 其余为野生型携带 ALT 而待测材料回复为参考（或由纯合变为杂合）
    if wt_non_ref:
        alt_idx = wt_non_ref[0]
        if alt_idx < 1 or alt_idx > len(alts):
            return None
        if wt_zyg == "alt_hom" and mat_zyg == "ref_hom":
            return "wt_only_hom", alt_idx, alts[alt_idx - 1], "ref"
        return "wt_only_het", alt_idx, alts[alt_idx - 1], ("ref" if mat_zyg == "ref_hom" else "het")

    return None


def _parse_existing_ann(info_str: str, chosen_alt: str) -> Optional[dict[str, str]]:
    """若输入 VCF 已自带 SnpEff / MutMap 格式 INFO/ANN= 字段，直接提取最高影响注释。"""
    if not info_str or "ANN=" not in info_str:
        return None
    ann_val = ""
    for part in info_str.split(";"):
        if part.startswith("ANN="):
            ann_val = part[4:]
            break
    if not ann_val:
        return None

    best: Optional[tuple[int, dict[str, str]]] = None
    for entry in ann_val.split(","):
        fields = entry.split("|")
        if len(fields) < 5:
            continue
        allele = fields[0]
        if chosen_alt and allele and allele != chosen_alt and best is not None:
            continue
        effect = (fields[1] or "").split("&")[0]
        impact = (fields[2] or "MODIFIER").upper()
        gene_name = fields[3] or fields[4] or ""
        gene_id = fields[4] or fields[3] or ""
        tx_id = fields[6] if len(fields) > 6 else ""
        hgvs_c = fields[9] if len(fields) > 9 else ""
        hgvs_p = fields[10] if len(fields) > 10 else ""
        rank = IMPACT_ORDER.get(impact, 4)
        cand = {
            "effect": effect,
            "impact": impact,
            "gene_name": gene_name,
            "gene_id": gene_id,
            "transcript_id": tx_id,
            "hgvs_c": hgvs_c,
            "hgvs_p": hgvs_p,
        }
        if best is None or rank < best[0]:
            best = (rank, cand)
    return best[1] if best else None


def _parse_ann_string(ann_val: str) -> dict[str, str]:
    """解析 VariantAnnotator.annotate_variant 返回的 ANN 字符串（已按影响严重度排好序）。"""
    first = ann_val.split(",", 1)[0]
    fields = first.split("|")
    effect = (fields[1] if len(fields) > 1 else "").split("&")[0] or "sequence_variant"
    impact = (fields[2] if len(fields) > 2 else "MODIFIER").upper() or "MODIFIER"
    gene_name = fields[3] if len(fields) > 3 else ""
    gene_id = fields[4] if len(fields) > 4 else ""
    tx_id = fields[6] if len(fields) > 6 else ""
    hgvs_c = fields[9] if len(fields) > 9 else ""
    hgvs_p = fields[10] if len(fields) > 10 else ""
    return {
        "effect": effect,
        "impact": impact,
        "gene_name": gene_name or gene_id,
        "gene_id": gene_id or gene_name,
        "transcript_id": tx_id,
        "hgvs_c": hgvs_c,
        "hgvs_p": hgvs_p,
    }


def _parse_gff_gene_metadata(gff_path: str) -> tuple[dict[str, dict[str, Any]], set[str]]:
    """轻量单遍扫描 GFF3/GTF，提取基因坐标与功能描述（Note / description / product）及染色体集合。"""
    meta: dict[str, dict[str, Any]] = {}
    gff_chroms: set[str] = set()
    is_gtf_default = gff_path.lower().endswith((".gtf", ".gtf.gz"))

    with open_text_auto(gff_path, "rt") as fh:
        for raw in fh:
            if not raw or raw.startswith("#"):
                continue
            cols = raw.rstrip("\r\n").split("\t")
            if len(cols) < 9:
                continue
            chrom = cols[0]
            gff_chroms.add(chrom)
            ftype = cols[2].lower()
            if ftype not in ("gene", "mrna", "transcript", "protein_coding_gene", "ncrna_gene", "pseudogene"):
                continue
            start = _safe_int(cols[3], 0)
            end = _safe_int(cols[4], 0)
            strand = cols[6] if cols[6] in ("+", "-") else "+"
            attr_str = cols[8]

            attrs: dict[str, str] = {}
            is_gtf = is_gtf_default and "=" not in attr_str.split(";", 1)[0]
            if is_gtf:
                for m in _GTF_ATTR_RE.finditer(attr_str):
                    attrs[m.group(1)] = m.group(2) if m.group(2) is not None else (m.group(3) or "")
            else:
                for p in attr_str.split(";"):
                    p = p.strip()
                    if not p or "=" not in p:
                        continue
                    k, v = p.split("=", 1)
                    attrs[k.strip()] = unquote(v.strip())

            desc = (
                attrs.get("Note")
                or attrs.get("note")
                or attrs.get("description")
                or attrs.get("Description")
                or attrs.get("product")
                or attrs.get("gene_biotype")
                or ""
            ).strip()
            # 清理 Ensembl 常见的 [Source:...] 尾部冗长引用，使表格简洁可读
            if "[Source:" in desc:
                desc = desc.split("[Source:", 1)[0].strip()

            gid = (
                attrs.get("gene_id")
                or attrs.get("Parent")
                or attrs.get("ID")
                or attrs.get("Locus_id")
                or ""
            )
            if "," in gid:
                gid = gid.split(",", 1)[0]
            # 兼容 Ensembl Plants 的 "gene:Zm00001eb..." 前缀
            gid_clean = gid.split(":", 1)[1] if ":" in gid and gid.split(":", 1)[0].lower() in ("gene", "transcript", "mrna") else gid
            gname = attrs.get("gene_name") or attrs.get("Name") or attrs.get("symbol") or attrs.get("Alias") or gid_clean

            info = {
                "gene_id": gid_clean or gid,
                "gene_name": gname or gid_clean,
                "chrom": chrom,
                "start": start,
                "end": end,
                "strand": strand,
                "description": desc,
            }

            keys_to_register = {k for k in (gid, gid_clean, attrs.get("ID", ""), gname) if k}
            for k in keys_to_register:
                prev = meta.get(k)
                if prev is None:
                    meta[k] = dict(info)
                else:
                    if not prev.get("description") and desc:
                        prev["description"] = desc
                    if ftype in ("gene", "protein_coding_gene"):
                        prev["start"] = start
                        prev["end"] = end
                        prev["strand"] = strand

    return meta, gff_chroms


def _load_wt_vcf_index(
    wt_vcf_path: str,
    wt_sample_index: int,
    min_depth: int,
    min_qual: float,
) -> tuple[dict[tuple[str, int, str], dict[str, Any]], str, int]:
    """在 two_vcf 模式下读取野生型 VCF，建立按 (chrom, pos, ref) 索引的轻量字典。"""
    wt_map: dict[tuple[str, int, str], dict[str, Any]] = {}
    wt_name = os.path.basename(wt_vcf_path)
    total_wt = 0

    with open_text_auto(wt_vcf_path, "rt") as fh:
        for raw in fh:
            if not raw or raw.startswith("##"):
                continue
            if raw.startswith("#CHROM"):
                cols = raw.rstrip("\r\n").split("\t")
                samples = cols[9:]
                if samples and 0 <= wt_sample_index < len(samples):
                    wt_name = samples[wt_sample_index]
                continue
            cols = raw.rstrip("\r\n").split("\t")
            if len(cols) < 10:
                continue
            total_wt += 1
            chrom = cols[0]
            pos = _safe_int(cols[1], 0)
            ref = cols[3].upper()
            alts = [a.upper() for a in cols[4].split(",") if a and a != "."]
            if not alts:
                continue
            qual = _safe_float(cols[5], None)
            if min_qual > 0 and qual is not None and qual < min_qual:
                continue
            fmt = cols[8].split(":")
            col_idx = 9 + wt_sample_index
            if col_idx >= len(cols):
                continue
            call = _parse_sample_call(fmt, cols[col_idx])
            alleles = call["alleles"]
            if not alleles:
                continue
            dp = call["dp"]
            if min_depth > 0 and dp is not None and dp < min_depth:
                continue
            # 存储实际出现的碱基集合及其纯杂合，便于跨 VCF 精准比对
            allele_seqs = []
            for a in alleles:
                if a == 0:
                    allele_seqs.append(ref)
                elif 1 <= a <= len(alts):
                    allele_seqs.append(alts[a - 1])
            wt_map[(chrom, pos, ref)] = {
                "alleles": alleles,
                "allele_seqs": sorted(allele_seqs),
                "alts": alts,
                "gt_raw": _gt_display(alleles, call["gt_raw"]),
                "dp": dp,
                "ad": call["ad"],
            }

    return wt_map, wt_name, total_wt


def _write_csv_bom(path: str, headers: list[str], rows: list[dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def _write_tsv(path: str, headers: list[str], rows: list[dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=headers, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def _generate_compare_plots(
    out_dir: str,
    chrom_rows: list[dict[str, Any]],
    variants: list[dict[str, Any]],
    spectrum: dict[str, int],
    effect_counts: Counter,
    ti_tv: Optional[float],
    ems_pct: float,
    out_format: str = "png",
    dpi: int = 200,
) -> list[str]:
    """生成两张 Apple / 出版级静态统计图：分染色体突变分布图 + 功能分类与碱基替换谱双联图。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Microsoft YaHei", "DejaVu Sans", "Arial"],
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.85,
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.65,
        "axes.axisbelow": True,
        "xtick.color": "#334155",
        "ytick.color": "#334155",
        "text.color": "#0F172A",
    })

    plots_dir = os.path.join(out_dir, "plots")
    os.makedirs(plots_dir, exist_ok=True)
    saved: list[str] = []

    # ---- 图 1：按染色体差异突变堆叠分布 + 受累编码基因数 ----
    top_chroms = chrom_rows[:24]
    if top_chroms:
        fig, (ax1, ax2) = plt.subplots(
            2, 1, figsize=(max(8.8, min(14.5, 0.72 * len(top_chroms) + 3.0)), 7.2),
            gridspec_kw={"height_ratios": [1.25, 1.0]},
        )
        fig.patch.set_facecolor("#FFFFFF")
        labels = [r["chrom"] for r in top_chroms]
        x = np.arange(len(labels))
        hi = np.array([r["n_high"] for r in top_chroms], dtype=float)
        md = np.array([r["n_moderate"] for r in top_chroms], dtype=float)
        lo = np.array([r["n_low"] for r in top_chroms], dtype=float)
        mf = np.array([r["n_modifier"] for r in top_chroms], dtype=float)
        totals = hi + md + lo + mf

        w = 0.58
        ax1.bar(x, hi, width=w, label="HIGH (Loss-of-Function)", color="#FF3B30", edgecolor="none")
        ax1.bar(x, md, width=w, bottom=hi, label="MODERATE (Missense/Inframe)", color="#FF9500", edgecolor="none")
        ax1.bar(x, lo, width=w, bottom=hi + md, label="LOW (Synonymous/Splice)", color="#007AFF", edgecolor="none")
        ax1.bar(x, mf, width=w, bottom=hi + md + lo, label="MODIFIER (Non-coding)", color="#94A3B8", edgecolor="none")
        for xi, tot in zip(x, totals):
            if tot > 0:
                ax1.text(xi, tot + max(totals) * 0.02, f"{int(tot):,}", ha="center", va="bottom", fontsize=8.5, color="#334155")
        ax1.set_title("Per-Chromosome Differential Variants by Functional Impact", fontsize=12.5, fontweight="bold", pad=10, loc="left")
        ax1.set_ylabel("Differential Variants", fontsize=10)
        ax1.set_xticks(x)
        ax1.set_xticklabels(labels, rotation=28 if len(labels) > 10 else 0, ha="right" if len(labels) > 10 else "center", fontsize=9)
        ax1.set_ylim(0, max(1.0, float(np.max(totals)) * 1.18))
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", ncol=4, fontsize=8.5, loc="upper right")

        # 下图：每条染色体受累基因总数 vs 含破坏性/错义突变（HIGH+MODERATE）基因数
        g_all = np.array([r["n_mutated_genes"] for r in top_chroms], dtype=float)
        g_cod = np.array([r["n_coding_genes"] for r in top_chroms], dtype=float)
        bw = 0.34
        ax2.bar(x - bw / 2, g_all, width=bw, label="All Mutated Genes", color="#0F6D7A", alpha=0.88)
        ax2.bar(x + bw / 2, g_cod, width=bw, label="HIGH / MODERATE Coding Genes", color="#D97706", alpha=0.92)
        for xi, gv, cv in zip(x, g_all, g_cod):
            if cv > 0:
                ax2.text(xi + bw / 2, cv + max(1.0, float(np.max(g_all))) * 0.02, f"{int(cv)}", ha="center", va="bottom", fontsize=8, color="#B45309", fontweight="bold")
        ax2.set_title("Mutated Genes per Chromosome (Total vs HIGH/MODERATE Coding)", fontsize=12.5, fontweight="bold", pad=10, loc="left")
        ax2.set_ylabel("Mutated Genes", fontsize=10)
        ax2.set_xticks(x)
        ax2.set_xticklabels(labels, rotation=28 if len(labels) > 10 else 0, ha="right" if len(labels) > 10 else "center", fontsize=9)
        ax2.set_ylim(0, max(1.0, float(np.max(g_all)) * 1.22))
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)
        ax2.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", ncol=2, fontsize=8.5, loc="upper right")

        fig.tight_layout(pad=1.8)
        p1 = os.path.join(plots_dir, f"compare_chrom_distribution.{out_format}")
        fig.savefig(p1, dpi=dpi, facecolor="#FFFFFF")
        plt.close(fig)
        saved.append(p1)

    # ---- 图 2：变异功能类型 Top 10 + 碱基替换谱（Ti/Tv 与 EMS 特征高亮） ----
    fig, (ax_eff, ax_sub) = plt.subplots(1, 2, figsize=(12.2, 4.9))
    fig.patch.set_facecolor("#FFFFFF")

    top_effs = effect_counts.most_common(10)
    if top_effs:
        eff_labels = [k for k, _ in reversed(top_effs)]
        eff_vals = [v for _, v in reversed(top_effs)]
        eff_colors = []
        for eff_name in eff_labels:
            if eff_name in ("stop_gained", "stop_lost", "start_lost", "frameshift_variant", "splice_donor_variant", "splice_acceptor_variant"):
                eff_colors.append("#FF3B30")
            elif eff_name in ("missense_variant", "inframe_insertion", "inframe_deletion", "disruptive_inframe_insertion", "disruptive_inframe_deletion"):
                eff_colors.append("#FF9500")
            elif eff_name in ("synonymous_variant", "splice_region_variant"):
                eff_colors.append("#007AFF")
            else:
                eff_colors.append("#64748B")
        y_pos = np.arange(len(eff_labels))
        ax_eff.barh(y_pos, eff_vals, height=0.62, color=eff_colors, alpha=0.92)
        for yi, val in zip(y_pos, eff_vals):
            ax_eff.text(val + max(eff_vals) * 0.02, yi, f"{val:,}", va="center", ha="left", fontsize=8.5, color="#334155")
        ax_eff.set_yticks(y_pos)
        ax_eff.set_yticklabels(eff_labels, fontsize=8.8)
        ax_eff.set_xlim(0, max(1.0, max(eff_vals) * 1.18))
        ax_eff.set_xlabel("Variant Count", fontsize=9.5)
    else:
        ax_eff.text(0.5, 0.5, "No annotated effects", ha="center", va="center", color="#64748B")
    ax_eff.set_title("Top Functional Consequences", fontsize=12, fontweight="bold", pad=10, loc="left")
    ax_eff.spines["top"].set_visible(False)
    ax_eff.spines["right"].set_visible(False)

    sub_vals = [spectrum.get(k, 0) for k in _SUB_ORDER]
    sub_colors = ["#0F6D7A", "#007AFF", "#94A3B8", "#94A3B8", "#94A3B8", "#94A3B8"]
    sx = np.arange(len(_SUB_ORDER))
    ax_sub.bar(sx, sub_vals, width=0.58, color=sub_colors, alpha=0.92)
    max_sub = max(sub_vals) if sub_vals else 1
    for xi, val in zip(sx, sub_vals):
        if val > 0:
            ax_sub.text(xi, val + max(1.0, max_sub) * 0.02, f"{val:,}", ha="center", va="bottom", fontsize=8.5, color="#334155")
    ax_sub.set_xticks(sx)
    ax_sub.set_xticklabels(_SUB_ORDER, rotation=20, ha="right", fontsize=8.8)
    ax_sub.set_ylabel("SNP Count", fontsize=9.5)
    ax_sub.set_ylim(0, max(1.0, max_sub * 1.24))
    ti_str = f"{ti_tv:.2f}" if ti_tv is not None else "N/A"
    ax_sub.set_title(f"SNP Substitution Spectrum  (Ti/Tv = {ti_str} · G>A/C>T = {ems_pct:.1f}%)", fontsize=11.2, fontweight="bold", pad=10, loc="left")
    ax_sub.spines["top"].set_visible(False)
    ax_sub.spines["right"].set_visible(False)

    fig.tight_layout(pad=1.8)
    p2 = os.path.join(plots_dir, f"compare_spectrum_and_impact.{out_format}")
    fig.savefig(p2, dpi=dpi, facecolor="#FFFFFF")
    plt.close(fig)
    saved.append(p2)

    return saved


def run_compare_pipeline(
    cfg: dict[str, Any],
    out_dir: str,
    stage_cb: Optional[Callable[[str, str], None]] = None,
) -> dict[str, Any]:
    """执行完整「材料 / 品种 vs 野生型」比较突变分析与受累基因汇总流水线。"""
    def _emit(stage: str, msg: str) -> None:
        if stage_cb:
            stage_cb(stage, msg)
        else:
            print(f"[{stage}] {msg}", flush=True)

    os.makedirs(out_dir, exist_ok=True)
    tables_dir = os.path.join(out_dir, "tables")
    compare_dir = os.path.join(out_dir, "compare")
    os.makedirs(tables_dir, exist_ok=True)
    os.makedirs(compare_dir, exist_ok=True)

    input_mode = str(cfg.get("compare_input_mode") or "joint_vcf")
    vcf_path = str(cfg.get("vcf_path") or "").strip()
    wt_vcf_path = str(cfg.get("wt_vcf_path") or "").strip()
    sample1_idx = int(cfg.get("sample1_index", 0))
    sample2_idx = int(cfg.get("sample2_index", 1))
    min_depth = max(0, int(cfg.get("compare_min_depth", 5)))
    min_qual = max(0.0, float(cfg.get("compare_min_qual", 20.0)))
    min_alt_af = max(0.0, min(1.0, float(cfg.get("compare_min_alt_af", 0.2))))
    wt_max_alt_af = max(0.0, min(1.0, float(cfg.get("compare_wt_max_alt_af", 0.1))))
    zygosity_filter = str(cfg.get("compare_zygosity") or "all")  # all / hom_only / het_only
    diff_scope = str(cfg.get("compare_diff_scope") or "target_mutations")  # target_mutations / all_diff
    include_indel = bool(cfg.get("include_indel", True))
    ems_only = bool(cfg.get("compare_ems_only", False))
    gff_path = (cfg.get("gff_path") or "").strip() or None
    ref_path = (cfg.get("ref_path") or "").strip() or None
    out_format = str(cfg.get("out_format") or "png")
    dpi = int(cfg.get("dpi") or 200)

    if not vcf_path or not os.path.isfile(vcf_path):
        raise FileNotFoundError(f"找不到输入 VCF 文件：{vcf_path}")
    if input_mode == "two_vcf" and (not wt_vcf_path or not os.path.isfile(wt_vcf_path)):
        raise FileNotFoundError(f"找不到野生型对照 VCF 文件：{wt_vcf_path}")
    if gff_path and not os.path.isfile(gff_path):
        raise FileNotFoundError(f"找不到 GFF3/GTF 文件：{gff_path}")
    if gff_path and (not ref_path or not os.path.isfile(ref_path)):
        raise ValueError("启用 GFF3/GTF 基因注释时，必须同时指定参考基因组 FASTA 文件。")

    # ---- 阶段 1：加载野生型对照索引（仅 two_vcf 模式）与解析输入 ----
    _emit("prepare", f"正在初始化比较分析（模式：{input_mode}，最小深度 {min_depth}×，最小 QUAL {min_qual}）...")
    wt_index: dict[tuple[str, int, str], dict[str, Any]] = {}
    wt_sample_name = cfg.get("sample1_name") or "Wild-Type"
    target_sample_name = cfg.get("sample2_name") or "Target Material"
    wt_vcf_records = 0

    if input_mode == "two_vcf":
        _emit("prepare", f"正在读取野生型对照 VCF：{os.path.basename(wt_vcf_path)}...")
        wt_index, detected_wt, wt_vcf_records = _load_wt_vcf_index(wt_vcf_path, sample1_idx, min_depth, min_qual)
        if not cfg.get("sample1_name"):
            wt_sample_name = detected_wt
        print(f"[野生型 VCF] 读取 {wt_vcf_records:,} 条记录，建立 {len(wt_index):,} 个变异索引位点。", flush=True)
    elif input_mode == "single_vcf_vs_ref":
        wt_sample_name = "参考基因组 (REF)"

    # ---- 阶段 2：流式扫描待测 VCF，精确筛选材料 vs 野生型差异位点 ----
    _emit("compare", f"正在比对基因型并检出差异突变位点：{os.path.basename(vcf_path)}...")
    funnel = {
        "total_vcf_records": 0,
        "discard_low_qual": 0,
        "discard_missing_gt": 0,
        "discard_low_depth": 0,
        "discard_same_genotype": 0,
        "discard_wt_only_scope": 0,
        "discard_zygosity": 0,
        "discard_indel": 0,
        "discard_low_af": 0,
        "discard_non_ems": 0,
        "kept_variants": 0,
        "kept_snps": 0,
        "kept_indels": 0,
    }

    raw_diffs: list[dict[str, Any]] = []
    vcf_header_lines: list[str] = []
    vcf_chrom_header = ""
    vcf_chroms_seen: set[str] = set()
    has_existing_ann = False

    with open_text_auto(vcf_path, "rt") as fh:
        for raw_line in fh:
            if not raw_line:
                continue
            if raw_line.startswith("##"):
                vcf_header_lines.append(raw_line)
                if raw_line.startswith("##INFO=<ID=ANN,"):
                    has_existing_ann = True
                continue
            if raw_line.startswith("#CHROM"):
                vcf_chrom_header = raw_line.rstrip("\r\n")
                cols = vcf_chrom_header.split("\t")
                samples = cols[9:]
                if input_mode == "joint_vcf":
                    if len(samples) < 2:
                        raise ValueError("双样本对比模式要求输入 VCF 至少包含 2 列样本；若仅含单样本，请切换至「单样本对比参考基因组」模式。")
                    if sample1_idx >= len(samples) or sample2_idx >= len(samples):
                        raise ValueError(f"选择的样本列索引超出范围（VCF 共 {len(samples)} 列样本）。")
                    if not cfg.get("sample1_name"):
                        wt_sample_name = samples[sample1_idx]
                    if not cfg.get("sample2_name"):
                        target_sample_name = samples[sample2_idx]
                else:
                    if not samples:
                        raise ValueError("输入 VCF 不包含任何样本基因型列。")
                    idx_t = sample2_idx if sample2_idx < len(samples) else 0
                    sample2_idx = idx_t
                    if not cfg.get("sample2_name"):
                        target_sample_name = samples[idx_t]
                continue

            cols = raw_line.rstrip("\r\n").split("\t")
            if len(cols) < 10:
                continue
            funnel["total_vcf_records"] += 1

            chrom = cols[0]
            vcf_chroms_seen.add(chrom)
            pos = _safe_int(cols[1], 0)
            ref = cols[3].upper()
            alts = [a.upper() for a in cols[4].split(",") if a and a != "."]
            if not alts:
                funnel["discard_missing_gt"] += 1
                continue

            qual = _safe_float(cols[5], None)
            if min_qual > 0 and qual is not None and qual < min_qual:
                funnel["discard_low_qual"] += 1
                continue

            info_str = cols[7]
            if "ANN=" in info_str:
                has_existing_ann = True
            fmt_fields = cols[8].split(":")

            # 解析 WT 与待测材料基因型
            if input_mode == "joint_vcf":
                wt_call = _parse_sample_call(fmt_fields, cols[9 + sample1_idx])
                mat_call = _parse_sample_call(fmt_fields, cols[9 + sample2_idx])
                if not wt_call["alleles"] or not mat_call["alleles"]:
                    funnel["discard_missing_gt"] += 1
                    continue
                if min_depth > 0:
                    if (wt_call["dp"] is not None and wt_call["dp"] < min_depth) or (
                        mat_call["dp"] is not None and mat_call["dp"] < min_depth
                    ):
                        funnel["discard_low_depth"] += 1
                        continue
                wt_alleles = wt_call["alleles"]
                mat_alleles = mat_call["alleles"]
            elif input_mode == "single_vcf_vs_ref":
                mat_call = _parse_sample_call(fmt_fields, cols[9 + sample2_idx])
                if not mat_call["alleles"]:
                    funnel["discard_missing_gt"] += 1
                    continue
                if min_depth > 0 and mat_call["dp"] is not None and mat_call["dp"] < min_depth:
                    funnel["discard_low_depth"] += 1
                    continue
                wt_call = {"gt_raw": "0/0", "alleles": [0, 0], "dp": None, "ad": None, "gq": None}
                wt_alleles = [0, 0]
                mat_alleles = mat_call["alleles"]
            else:
                # two_vcf 模式：将 WT 索引的碱基映射到当前记录的 REF/ALT 空间
                mat_call = _parse_sample_call(fmt_fields, cols[9 + sample2_idx])
                if not mat_call["alleles"]:
                    funnel["discard_missing_gt"] += 1
                    continue
                if min_depth > 0 and mat_call["dp"] is not None and mat_call["dp"] < min_depth:
                    funnel["discard_low_depth"] += 1
                    continue
                mat_alleles = mat_call["alleles"]
                wt_rec = wt_index.get((chrom, pos, ref))
                if wt_rec is None:
                    wt_alleles = [0, 0]
                    wt_call = {"gt_raw": "0/0 (WT未检出)", "alleles": [0, 0], "dp": None, "ad": None, "gq": None}
                else:
                    # 将 WT 的实际等位基因序列映射到当前 record 的 [ref, *alts] 索引中
                    allele_lookup = {ref: 0}
                    for i_a, a_seq in enumerate(alts, start=1):
                        allele_lookup[a_seq] = i_a
                    mapped_wt: list[int] = []
                    extra_alts = list(alts)
                    for seq in wt_rec["allele_seqs"]:
                        if seq in allele_lookup:
                            mapped_wt.append(allele_lookup[seq])
                        else:
                            extra_alts.append(seq)
                            allele_lookup[seq] = len(extra_alts)
                            mapped_wt.append(len(extra_alts))
                    alts = extra_alts
                    wt_alleles = mapped_wt or [0, 0]
                    wt_call = {
                        "gt_raw": wt_rec["gt_raw"],
                        "alleles": wt_alleles,
                        "dp": wt_rec["dp"],
                        "ad": wt_rec["ad"],
                        "gq": None,
                    }

            pair_res = _classify_pair(wt_alleles, mat_alleles, alts)
            if pair_res is None:
                funnel["discard_same_genotype"] += 1
                continue

            diff_type, alt_idx, chosen_alt, mat_zyg = pair_res
            if diff_scope == "target_mutations" and diff_type in ("wt_only_hom", "wt_only_het"):
                funnel["discard_wt_only_scope"] += 1
                continue

            if zygosity_filter == "hom_only" and mat_zyg != "hom":
                funnel["discard_zygosity"] += 1
                continue
            if zygosity_filter == "het_only" and mat_zyg != "het":
                funnel["discard_zygosity"] += 1
                continue

            is_snp = len(ref) == 1 and len(chosen_alt) == 1
            if not include_indel and not is_snp:
                funnel["discard_indel"] += 1
                continue

            if ems_only and (not is_snp or (ref, chosen_alt) not in _EMS_CHANGES):
                funnel["discard_non_ems"] += 1
                continue

            mat_af = _allele_af(mat_call, alt_idx)
            wt_af = _allele_af(wt_call, alt_idx)
            if diff_type in ("hom_novel", "het_novel", "het_to_hom", "alt_switch"):
                if mat_af is not None and mat_af < min_alt_af:
                    funnel["discard_low_af"] += 1
                    continue
            if diff_type in ("hom_novel", "het_novel") and input_mode == "joint_vcf":
                if wt_af is not None and wt_af > wt_max_alt_af:
                    funnel["discard_low_af"] += 1
                    continue

            funnel["kept_variants"] += 1
            if is_snp:
                funnel["kept_snps"] += 1
            else:
                funnel["kept_indels"] += 1

            raw_diffs.append({
                "chrom": chrom,
                "pos": pos,
                "ref": ref,
                "alt": chosen_alt,
                "var_type": "SNP" if is_snp else "INDEL",
                "qual": round(qual, 1) if qual is not None else "",
                "wt_gt": _gt_display(wt_alleles, wt_call["gt_raw"]),
                "wt_dp": wt_call["dp"] if wt_call["dp"] is not None else "",
                "wt_af": round(wt_af, 3) if wt_af is not None else "",
                "mat_gt": _gt_display(mat_alleles, mat_call["gt_raw"]),
                "mat_dp": mat_call["dp"] if mat_call["dp"] is not None else "",
                "mat_af": round(mat_af, 3) if mat_af is not None else "",
                "mat_zyg": mat_zyg,
                "diff_type": diff_type,
                "diff_label": DIFF_TYPE_LABELS.get(diff_type, diff_type),
                "info_str": info_str,
                "raw_cols": cols,
            })

    print(
        f"[差异检出] 扫描 {funnel['total_vcf_records']:,} 条 VCF 记录 → 保留 {funnel['kept_variants']:,} 个差异位点"
        f"（SNP {funnel['kept_snps']:,} · INDEL {funnel['kept_indels']:,}）。",
        flush=True,
    )

    # ---- 阶段 3：纯 Python GFF3 基因注释与功能描述映射 ----
    diagnostics: list[dict[str, str]] = []
    gene_meta: dict[str, dict[str, Any]] = {}
    gff_chroms: set[str] = set()
    annotation_source = "none"
    annotation_stats: dict[str, Any] = {}

    if gff_path and ref_path:
        _emit("annotate", f"正在加载参考基因组与 GFF3 注释并推算编码区氨基酸变化（{os.path.basename(gff_path)}）...")
        from mutmap.annotate import ANN_HEADER, VariantAnnotator

        gene_meta, gff_chroms = _parse_gff_gene_metadata(gff_path)
        annotator = VariantAnnotator(ref_path, gff_path)
        annotation_source = "gff3_builtin"
        annotation_stats = {
            "gff_file": os.path.basename(gff_path),
            "ref_file": os.path.basename(ref_path),
            "loaded_transcripts": int(getattr(annotator, "loaded_transcripts", 0)),
            "loaded_coding_transcripts": int(getattr(annotator, "loaded_coding_transcripts", 0)),
        }

        if raw_diffs and gff_chroms and not (vcf_chroms_seen & gff_chroms):
            sample_v = ", ".join(sorted(vcf_chroms_seen, key=_chrom_sort_key)[:5])
            sample_g = ", ".join(sorted(gff_chroms, key=_chrom_sort_key)[:5])
            diagnostics.append({
                "severity": "error",
                "code": "CHROM_MISMATCH",
                "message": f"VCF 染色体命名（如 {sample_v}）与 GFF3 染色体命名（如 {sample_g}）完全不重合，无法关联到具体基因！",
                "suggestion": "请检查并选用与测序比对一致的参考基因组版本（例如 MSU7 使用 Chr1~Chr12，RAP-DB 使用 chr01~chr12，Ensembl 使用 1~12）。",
            })

        # 同步输出带 ANN= 的差异位点 VCF.GZ 供用户归档或导入 IGV
        ann_vcf_path = os.path.join(compare_dir, "differential_annotated.vcf.gz")
        with gzip.open(ann_vcf_path, "wt", encoding="utf-8") as vfh:
            ann_hdr_present = False
            for h in vcf_header_lines:
                if h.startswith("##INFO=<ID=ANN,"):
                    ann_hdr_present = True
                vfh.write(h)
            if not ann_hdr_present:
                vfh.write(ANN_HEADER + "\n")
            if vcf_chrom_header:
                vfh.write(vcf_chrom_header + "\n")
            for item in raw_diffs:
                ann_str = annotator.annotate_variant(item["chrom"], item["pos"], item["ref"], item["alt"])
                parsed = _parse_ann_string(ann_str)
                item.update(parsed)
                c = list(item["raw_cols"])
                info_parts = [p for p in c[7].split(";") if p and p != "." and not p.startswith("ANN=")]
                info_parts.append("ANN=" + ann_str)
                c[7] = ";".join(info_parts)
                vfh.write("\t".join(c) + "\n")
        print(
            f"[GFF3 注释] 完成 {len(raw_diffs):,} 个差异位点的编码区与剪接位点注释（转录本 {annotation_stats['loaded_transcripts']:,} 条）。",
            flush=True,
        )
    elif has_existing_ann:
        _emit("annotate", "检测到输入 VCF 已包含 INFO/ANN 功能注释，正在自动解析基因与效应...")
        annotation_source = "vcf_ann"
        for item in raw_diffs:
            parsed = _parse_existing_ann(item["info_str"], item["alt"])
            if parsed:
                item.update(parsed)
            else:
                item.update({
                    "effect": "intergenic_region",
                    "impact": "MODIFIER",
                    "gene_name": "",
                    "gene_id": "",
                    "transcript_id": "",
                    "hgvs_c": "",
                    "hgvs_p": "",
                })
    else:
        _emit("annotate_skip", "未提供 GFF3/GTF 且 VCF 无内置 ANN 注释，跳过基因功能注释步骤。")
        diagnostics.append({
            "severity": "warn",
            "code": "NO_GFF_ANNOTATION",
            "message": "本次分析未挂载 GFF3/GTF 与参考基因组 FASTA，因此无法汇总受累突变基因及氨基酸变化。",
            "suggestion": "可在分析配置页点击「参考基因组快选」一键填入内置 23 套常用作物参考库后重新运行，即可完整列出全部存在突变的基因。",
        })
        for item in raw_diffs:
            item.update({
                "effect": "unannotated",
                "impact": "MODIFIER",
                "gene_name": "",
                "gene_id": "",
                "transcript_id": "",
                "hgvs_c": "",
                "hgvs_p": "",
            })

    if input_mode == "two_vcf":
        diagnostics.append({
            "severity": "info",
            "code": "TWO_VCF_ASSUMPTION",
            "message": "当前使用「两个独立 VCF 文件」对比模式：未在野生型 VCF 中出现的位点默认视作与参考基因组一致 (0/0)。",
            "suggestion": "若需要严格校验野生型在该位点的测序覆盖深度，推荐使用上游 bcftools/GATK 联合检出的双样本 VCF。",
        })
    elif input_mode == "single_vcf_vs_ref":
        diagnostics.append({
            "severity": "info",
            "code": "SINGLE_VS_REF",
            "message": "当前为「单样本对比参考基因组」模式：所有检出的变异均为待测材料相对参考基因组序列的差异位点。",
            "suggestion": "若要剔除同背景品种共有的背景多态性，可选择同一亲本/野生型对照进行双样本比较。",
        })

    # ---- 阶段 4：按基因与按染色体汇总统计 ----
    _emit("genes", "正在汇总存在突变的基因清单、染色体分布与碱基替换谱...")

    gene_buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    chrom_var_buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    spectrum_counter: Counter = Counter()
    effect_counter: Counter = Counter()
    impact_counter: Counter = Counter()
    diff_type_counter: Counter = Counter()
    n_ti = 0
    n_tv = 0
    n_ems = 0
    n_snp_total = 0

    clean_variants: list[dict[str, Any]] = []
    for item in raw_diffs:
        eff = item.get("effect") or "unannotated"
        imp = (item.get("impact") or "MODIFIER").upper()
        gid = (item.get("gene_id") or "").strip()
        gname = (item.get("gene_name") or gid).strip()
        eff_zh = EFFECT_ZH_MAP.get(eff, eff)
        in_body = eff not in _FLANK_ONLY_EFFECTS and bool(gid)

        meta = gene_meta.get(gid) or gene_meta.get(gname) or {}
        gdesc = meta.get("description") or ""

        v_row = {
            "chrom": item["chrom"],
            "pos": item["pos"],
            "ref": item["ref"],
            "alt": item["alt"],
            "var_type": item["var_type"],
            "qual": item["qual"],
            "wt_gt": item["wt_gt"],
            "wt_dp": item["wt_dp"],
            "wt_af": item["wt_af"],
            "mat_gt": item["mat_gt"],
            "mat_dp": item["mat_dp"],
            "mat_af": item["mat_af"],
            "mat_zyg": item["mat_zyg"],
            "diff_type": item["diff_type"],
            "diff_label": item["diff_label"],
            "impact": imp,
            "effect": eff,
            "effect_zh": eff_zh,
            "gene_id": gid,
            "gene_name": gname,
            "transcript_id": item.get("transcript_id") or "",
            "hgvs_c": item.get("hgvs_c") or "",
            "hgvs_p": item.get("hgvs_p") or "",
            "gene_desc": gdesc,
            "in_gene_body": in_body,
        }
        clean_variants.append(v_row)
        chrom_var_buckets[v_row["chrom"]].append(v_row)
        effect_counter[eff] += 1
        impact_counter[imp] += 1
        diff_type_counter[v_row["diff_type"]] += 1

        if v_row["var_type"] == "SNP":
            n_snp_total += 1
            pair = (v_row["ref"], v_row["alt"])
            folded = _SUB_FOLD.get(pair)
            if folded:
                spectrum_counter[folded] += 1
            if pair in _TRANSITIONS:
                n_ti += 1
            elif len(v_row["ref"]) == 1 and len(v_row["alt"]) == 1:
                n_tv += 1
            if pair in _EMS_CHANGES:
                n_ems += 1

        if gid and eff != "intergenic_region":
            gene_buckets[gid].append(v_row)

    # 汇总受累突变基因总表
    mutated_genes: list[dict[str, Any]] = []
    chrom_genes_all: dict[str, set[str]] = defaultdict(set)
    chrom_genes_coding: dict[str, set[str]] = defaultdict(set)

    for gid, vlist in gene_buckets.items():
        vlist.sort(key=lambda v: (IMPACT_ORDER.get(v["impact"], 4), 0 if v["mat_zyg"] == "hom" else 1, v["pos"]))
        top_v = vlist[0]
        gname = top_v["gene_name"] or gid
        chrom = top_v["chrom"]
        meta = gene_meta.get(gid) or gene_meta.get(gname) or {}

        n_high = sum(1 for v in vlist if v["impact"] == "HIGH")
        n_mod = sum(1 for v in vlist if v["impact"] == "MODERATE")
        n_low = sum(1 for v in vlist if v["impact"] == "LOW")
        n_modif = sum(1 for v in vlist if v["impact"] == "MODIFIER")
        n_hom = sum(1 for v in vlist if v["mat_zyg"] == "hom")
        n_het = sum(1 for v in vlist if v["mat_zyg"] == "het")
        n_snp = sum(1 for v in vlist if v["var_type"] == "SNP")
        n_indel = sum(1 for v in vlist if v["var_type"] == "INDEL")
        has_body = any(v["in_gene_body"] for v in vlist)
        max_imp = top_v["impact"]

        eff_cnt = Counter(v["effect"] for v in vlist)
        effects_summary = "; ".join(f"{e} ({c})" for e, c in eff_cnt.most_common(4))

        top_muts_parts = []
        for mv in vlist[:3]:
            chg = mv["hgvs_p"] or mv["hgvs_c"] or f"{mv['ref']}>{mv['alt']}"
            zyg_tag = "纯合" if mv["mat_zyg"] == "hom" else ("杂合" if mv["mat_zyg"] == "het" else "对照")
            top_muts_parts.append(f"{mv['pos']:,} {mv['effect']} [{chg}, {zyg_tag}]")
        top_mutations = " ; ".join(top_muts_parts)

        chrom_genes_all[chrom].add(gid)
        if n_high + n_mod > 0:
            chrom_genes_coding[chrom].add(gid)

        mutated_genes.append({
            "gene_id": gid,
            "gene_name": gname,
            "chrom": chrom,
            "gene_start": meta.get("start") or min(v["pos"] for v in vlist),
            "gene_end": meta.get("end") or max(v["pos"] for v in vlist),
            "strand": meta.get("strand") or ".",
            "description": meta.get("description") or "",
            "max_impact": max_imp,
            "n_total": len(vlist),
            "n_high": n_high,
            "n_moderate": n_mod,
            "n_low": n_low,
            "n_modifier": n_modif,
            "n_coding": n_high + n_mod,
            "n_hom": n_hom,
            "n_het": n_het,
            "n_snp": n_snp,
            "n_indel": n_indel,
            "in_gene_body": has_body,
            "effects_summary": effects_summary,
            "top_mutations": top_mutations,
            "top_pos": top_v["pos"],
            "top_ref": top_v["ref"],
            "top_alt": top_v["alt"],
            "top_effect": top_v["effect"],
            "top_hgvs_p": top_v["hgvs_p"],
        })

    mutated_genes.sort(
        key=lambda g: (
            IMPACT_ORDER.get(g["max_impact"], 4),
            -g["n_high"],
            -g["n_moderate"],
            -g["n_hom"],
            -g["n_total"],
            _chrom_sort_key(g["chrom"]),
            g["gene_start"],
        )
    )

    # 按染色体统计总表
    chrom_rows: list[dict[str, Any]] = []
    for chrom in sorted(chrom_var_buckets.keys(), key=_chrom_sort_key):
        vlist = chrom_var_buckets[chrom]
        chrom_rows.append({
            "chrom": chrom,
            "n_total": len(vlist),
            "n_snp": sum(1 for v in vlist if v["var_type"] == "SNP"),
            "n_indel": sum(1 for v in vlist if v["var_type"] == "INDEL"),
            "n_hom": sum(1 for v in vlist if v["mat_zyg"] == "hom"),
            "n_het": sum(1 for v in vlist if v["mat_zyg"] == "het"),
            "n_high": sum(1 for v in vlist if v["impact"] == "HIGH"),
            "n_moderate": sum(1 for v in vlist if v["impact"] == "MODERATE"),
            "n_low": sum(1 for v in vlist if v["impact"] == "LOW"),
            "n_modifier": sum(1 for v in vlist if v["impact"] == "MODIFIER"),
            "n_mutated_genes": len(chrom_genes_all.get(chrom, set())),
            "n_coding_genes": len(chrom_genes_coding.get(chrom, set())),
        })

    chrom_total = {
        "chrom": "全基因组总计",
        "n_total": len(clean_variants),
        "n_snp": sum(r["n_snp"] for r in chrom_rows),
        "n_indel": sum(r["n_indel"] for r in chrom_rows),
        "n_hom": sum(r["n_hom"] for r in chrom_rows),
        "n_het": sum(r["n_het"] for r in chrom_rows),
        "n_high": sum(r["n_high"] for r in chrom_rows),
        "n_moderate": sum(r["n_moderate"] for r in chrom_rows),
        "n_low": sum(r["n_low"] for r in chrom_rows),
        "n_modifier": sum(r["n_modifier"] for r in chrom_rows),
        "n_mutated_genes": len(mutated_genes),
        "n_coding_genes": sum(1 for g in mutated_genes if g["n_coding"] > 0),
    }

    ti_tv = round(n_ti / n_tv, 3) if n_tv > 0 else None
    ems_pct = round((n_ems / n_snp_total) * 100.0, 2) if n_snp_total > 0 else 0.0
    spectrum_dict = {k: int(spectrum_counter.get(k, 0)) for k in _SUB_ORDER}

    # ---- 导出表格文件（UTF-8 BOM CSV + TSV，Excel 双击无乱码） ----
    gene_headers = [
        "gene_id", "gene_name", "chrom", "gene_start", "gene_end", "strand",
        "max_impact", "n_total", "n_high", "n_moderate", "n_low", "n_modifier",
        "n_hom", "n_het", "n_snp", "n_indel", "effects_summary", "top_mutations", "description",
    ]
    var_headers = [
        "chrom", "pos", "ref", "alt", "var_type", "qual",
        "wt_gt", "wt_dp", "wt_af", "mat_gt", "mat_dp", "mat_af", "mat_zyg",
        "diff_type", "diff_label", "impact", "effect", "effect_zh",
        "gene_id", "gene_name", "transcript_id", "hgvs_c", "hgvs_p", "gene_desc",
    ]
    chrom_headers = [
        "chrom", "n_total", "n_snp", "n_indel", "n_hom", "n_het",
        "n_high", "n_moderate", "n_low", "n_modifier", "n_mutated_genes", "n_coding_genes",
    ]

    genes_csv_rel = "compare/mutated_genes_summary.csv"
    genes_tsv_rel = "compare/mutated_genes.tsv"
    vars_csv_rel = "compare/differential_variants.csv"
    vars_tsv_rel = "compare/differential_variants.tsv"
    chrom_csv_rel = "compare/chrom_compare_summary.csv"

    _write_csv_bom(os.path.join(out_dir, genes_csv_rel), gene_headers, mutated_genes)
    _write_tsv(os.path.join(out_dir, genes_tsv_rel), gene_headers, mutated_genes)
    _write_csv_bom(os.path.join(out_dir, vars_csv_rel), var_headers, clean_variants)
    _write_tsv(os.path.join(out_dir, vars_tsv_rel), var_headers, clean_variants)
    _write_csv_bom(os.path.join(out_dir, chrom_csv_rel), chrom_headers, chrom_rows + [chrom_total])

    # 写入兼容 filter_summary.tsv（复用结果中心的过滤漏斗可视化）
    total_rec = max(1, funnel["total_vcf_records"])
    funnel_rows = [
        {"stage": k, "count": str(v), "percent": f"{(v / total_rec) * 100.0:.2f}"}
        for k, v in funnel.items()
    ]
    _write_tsv(os.path.join(tables_dir, "filter_summary.tsv"), ["stage", "count", "percent"], funnel_rows)

    # 写入兼容 candidate_variants.tsv（供引物设计下拉框自动读取 Top HIGH/MODERATE 变异！）
    cand_dir = os.path.join(out_dir, "candidates")
    os.makedirs(cand_dir, exist_ok=True)
    priority_vars = sorted(
        clean_variants,
        key=lambda v: (IMPACT_ORDER.get(v["impact"], 4), 0 if v["mat_zyg"] == "hom" else 1, _chrom_sort_key(v["chrom"]), v["pos"]),
    )[:2000]
    cand_rows = [
        {
            "CHROM": v["chrom"],
            "POSI": v["pos"],
            "REF": v["ref"],
            "ALT": v["alt"],
            "WT_GT": v["wt_gt"],
            "MAT_GT": v["mat_gt"],
            "DIFF_TYPE": v["diff_label"],
            "IMPACT": v["impact"],
            "EFFECT": v["effect"],
            "GENE": v["gene_name"] or v["gene_id"],
            "HGVS_P": v["hgvs_p"] or v["hgvs_c"],
        }
        for v in priority_vars
    ]
    _write_tsv(
        os.path.join(cand_dir, "candidate_variants.tsv"),
        ["CHROM", "POSI", "REF", "ALT", "WT_GT", "MAT_GT", "DIFF_TYPE", "IMPACT", "EFFECT", "GENE", "HGVS_P"],
        cand_rows,
    )

    # ---- 阶段 5：出版级静态绘图 ----
    _emit("plot", "正在绘制分染色体突变统计图与碱基替换谱（Ti/Tv · EMS 特征）...")
    try:
        _generate_compare_plots(
            out_dir=out_dir,
            chrom_rows=chrom_rows,
            variants=clean_variants,
            spectrum=spectrum_dict,
            effect_counts=effect_counter,
            ti_tv=ti_tv,
            ems_pct=ems_pct,
            out_format=out_format,
            dpi=dpi,
        )
    except Exception as exc:
        print(f"[对比绘图] 非致命警告：{exc}", flush=True)

    # 汇总 JSON 存档（供前端极速渲染与后续分页查询）
    compare_payload = {
        "input_mode": input_mode,
        "wt_sample_name": wt_sample_name,
        "target_sample_name": target_sample_name,
        "annotation_source": annotation_source,
        "annotation_stats": annotation_stats,
        "filters": {
            "min_depth": min_depth,
            "min_qual": min_qual,
            "min_alt_af": min_alt_af,
            "wt_max_alt_af": wt_max_alt_af,
            "zygosity_filter": zygosity_filter,
            "diff_scope": diff_scope,
            "include_indel": include_indel,
            "ems_only": ems_only,
        },
        "kpi": {
            "n_variants": len(clean_variants),
            "n_snps": funnel["kept_snps"],
            "n_indels": funnel["kept_indels"],
            "n_hom": chrom_total["n_hom"],
            "n_het": chrom_total["n_het"],
            "n_mutated_genes": len(mutated_genes),
            "n_coding_genes": chrom_total["n_coding_genes"],
            "n_high_genes": sum(1 for g in mutated_genes if g["n_high"] > 0),
            "n_high_variants": int(impact_counter.get("HIGH", 0)),
            "n_moderate_variants": int(impact_counter.get("MODERATE", 0)),
            "n_low_variants": int(impact_counter.get("LOW", 0)),
            "n_modifier_variants": int(impact_counter.get("MODIFIER", 0)),
            "ti_tv": ti_tv,
            "n_ti": n_ti,
            "n_tv": n_tv,
            "ems_pct": ems_pct,
            "n_ems": n_ems,
        },
        "diff_type_counts": dict(diff_type_counter),
        "effect_counts": [{"effect": k, "effect_zh": EFFECT_ZH_MAP.get(k, k), "count": v} for k, v in effect_counter.most_common(15)],
        "spectrum": spectrum_dict,
        "chroms": chrom_rows,
        "chrom_total": chrom_total,
        "diagnostics": diagnostics,
        "genes_csv_rel": genes_csv_rel,
        "genes_tsv_rel": genes_tsv_rel,
        "vars_csv_rel": vars_csv_rel,
        "vars_tsv_rel": vars_tsv_rel,
        "chrom_csv_rel": chrom_csv_rel,
        "top_genes_preview": mutated_genes[:100],
    }

    with open(os.path.join(compare_dir, "compare_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(compare_payload, fh, ensure_ascii=False, indent=2)

    # 同步保存完整基因与变异列表的紧凑 JSONL 供毫秒级后端分页检索
    with open(os.path.join(compare_dir, "mutated_genes.json"), "w", encoding="utf-8") as fh:
        json.dump(mutated_genes, fh, ensure_ascii=False)
    with open(os.path.join(compare_dir, "differential_variants.json"), "w", encoding="utf-8") as fh:
        json.dump(clean_variants, fh, ensure_ascii=False)

    # 同步写入标准 summary.json 供 JobManager 统计总览与历史记录兼容展示
    summary_std = {
        "mode": "compare",
        "compare_input_mode": input_mode,
        "wt_sample_name": wt_sample_name,
        "target_sample_name": target_sample_name,
        "n_variants_kept": len(clean_variants),
        "n_mutated_genes": len(mutated_genes),
        "n_coding_genes": chrom_total["n_coding_genes"],
        "n_high_impact": int(impact_counter.get("HIGH", 0)),
        "filter_summary": funnel,
        "annotation_stats": annotation_stats,
        "qc": {"diagnostics": {"warnings": diagnostics}},
    }
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary_std, fh, ensure_ascii=False, indent=2)

    print(
        f"[受累突变基因汇总] 完成：共发现 {len(mutated_genes):,} 个存在突变的基因"
        f"（其中含 HIGH/MODERATE 破坏性或错义突变基因 {chrom_total['n_coding_genes']:,} 个，"
        f"HIGH 位点 {impact_counter.get('HIGH', 0):,} 个）。",
        flush=True,
    )
    return compare_payload


# ==================== 后端分页检索与按条件导出（支撑万级基因与十万级位点秒开） ====================

def _filter_genes_list(
    genes: list[dict[str, Any]],
    impact: str = "ALL",
    chrom: str = "ALL",
    hom_only: bool = False,
    gene_body_only: bool = False,
    search: str = "",
) -> list[dict[str, Any]]:
    imp = (impact or "ALL").upper()
    kw = (search or "").strip().lower()
    out: list[dict[str, Any]] = []
    for g in genes:
        if chrom and chrom != "ALL" and g.get("chrom") != chrom:
            continue
        if imp == "CODING":
            if g.get("n_coding", 0) <= 0:
                continue
        elif imp in ("HIGH", "MODERATE", "LOW", "MODIFIER"):
            if g.get("max_impact") != imp:
                continue
        if hom_only and g.get("n_hom", 0) <= 0:
            continue
        if gene_body_only and not g.get("in_gene_body", True):
            continue
        if kw:
            hay = " ".join([
                str(g.get("gene_id") or ""),
                str(g.get("gene_name") or ""),
                str(g.get("chrom") or ""),
                str(g.get("description") or ""),
                str(g.get("effects_summary") or ""),
                str(g.get("top_mutations") or ""),
            ]).lower()
            if kw not in hay:
                continue
        out.append(g)
    return out


def query_compare_genes(
    out_dir: str,
    impact: str = "ALL",
    chrom: str = "ALL",
    hom_only: bool = False,
    gene_body_only: bool = False,
    search: str = "",
    sort_by: str = "impact",
    page: int = 1,
    page_size: int = 50,
) -> dict[str, Any]:
    path = os.path.join(out_dir, "compare", "mutated_genes.json")
    if not os.path.isfile(path):
        return {"total": 0, "page": 1, "page_size": page_size, "total_pages": 1, "items": []}
    with open(path, "r", encoding="utf-8") as fh:
        genes = json.load(fh)

    filtered = _filter_genes_list(genes, impact, chrom, hom_only, gene_body_only, search)

    if sort_by == "n_total":
        filtered.sort(key=lambda g: (-g.get("n_total", 0), IMPACT_ORDER.get(g.get("max_impact", ""), 4)))
    elif sort_by == "n_coding":
        filtered.sort(key=lambda g: (-g.get("n_coding", 0), -g.get("n_high", 0), -g.get("n_total", 0)))
    elif sort_by == "pos":
        filtered.sort(key=lambda g: (_chrom_sort_key(g.get("chrom", "")), g.get("gene_start", 0)))

    total = len(filtered)
    page_size = max(10, min(200, int(page_size)))
    total_pages = max(1, math.ceil(total / page_size))
    page = max(1, min(total_pages, int(page)))
    start = (page - 1) * page_size
    return {
        "total": total,
        "total_all": len(genes),
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": filtered[start:start + page_size],
    }


def export_compare_genes_csv(
    out_dir: str,
    impact: str = "ALL",
    chrom: str = "ALL",
    hom_only: bool = False,
    gene_body_only: bool = False,
    search: str = "",
) -> tuple[str, bytes]:
    path = os.path.join(out_dir, "compare", "mutated_genes.json")
    genes = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as fh:
            genes = json.load(fh)
    filtered = _filter_genes_list(genes, impact, chrom, hom_only, gene_body_only, search)
    headers = [
        "gene_id", "gene_name", "chrom", "gene_start", "gene_end", "strand",
        "max_impact", "n_total", "n_high", "n_moderate", "n_low", "n_modifier",
        "n_hom", "n_het", "n_snp", "n_indel", "effects_summary", "top_mutations", "description",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for g in filtered:
        writer.writerow(g)
    tag = f"{chrom}_{impact}".replace("/", "_")
    return f"mutated_genes_{tag}.csv", ("\ufeff" + buf.getvalue()).encode("utf-8")


def _filter_variants_list(
    variants: list[dict[str, Any]],
    chrom: str = "ALL",
    impact: str = "ALL",
    diff_type: str = "ALL",
    var_type: str = "ALL",
    gene: str = "",
    search: str = "",
) -> list[dict[str, Any]]:
    imp = (impact or "ALL").upper()
    dt = diff_type or "ALL"
    vt = (var_type or "ALL").upper()
    g_exact = (gene or "").strip().lower()
    kw = (search or "").strip().lower()

    out: list[dict[str, Any]] = []
    for v in variants:
        if chrom and chrom != "ALL" and v.get("chrom") != chrom:
            continue
        if imp == "CODING":
            if v.get("impact") not in ("HIGH", "MODERATE"):
                continue
        elif imp in ("HIGH", "MODERATE", "LOW", "MODIFIER"):
            if v.get("impact") != imp:
                continue
        if dt != "ALL" and v.get("diff_type") != dt:
            continue
        if vt in ("SNP", "INDEL") and v.get("var_type") != vt:
            continue
        if g_exact:
            if (v.get("gene_id") or "").lower() != g_exact and (v.get("gene_name") or "").lower() != g_exact:
                continue
        if kw:
            hay = " ".join([
                str(v.get("chrom") or ""),
                str(v.get("pos") or ""),
                str(v.get("gene_id") or ""),
                str(v.get("gene_name") or ""),
                str(v.get("effect") or ""),
                str(v.get("effect_zh") or ""),
                str(v.get("hgvs_c") or ""),
                str(v.get("hgvs_p") or ""),
                str(v.get("gene_desc") or ""),
            ]).lower()
            if kw not in hay:
                continue
        out.append(v)
    return out


def query_compare_variants(
    out_dir: str,
    chrom: str = "ALL",
    impact: str = "ALL",
    diff_type: str = "ALL",
    var_type: str = "ALL",
    gene: str = "",
    search: str = "",
    sort_by: str = "impact",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 80,
) -> dict[str, Any]:
    path = os.path.join(out_dir, "compare", "differential_variants.json")
    if not os.path.isfile(path):
        return {"total": 0, "page": 1, "page_size": page_size, "total_pages": 1, "items": []}
    with open(path, "r", encoding="utf-8") as fh:
        variants = json.load(fh)

    filtered = _filter_variants_list(variants, chrom, impact, diff_type, var_type, gene, search)
    rev = (sort_dir or "asc").lower() == "desc"
    if sort_by == "pos":
        filtered.sort(key=lambda v: (_chrom_sort_key(v.get("chrom", "")), v.get("pos", 0)), reverse=rev)
    elif sort_by == "mat_dp":
        filtered.sort(key=lambda v: _safe_int(v.get("mat_dp"), 0), reverse=rev)
    else:
        filtered.sort(
            key=lambda v: (
                IMPACT_ORDER.get(v.get("impact", ""), 4),
                0 if v.get("mat_zyg") == "hom" else 1,
                _chrom_sort_key(v.get("chrom", "")),
                v.get("pos", 0),
            ),
            reverse=rev,
        )

    total = len(filtered)
    page_size = max(10, min(200, int(page_size)))
    total_pages = max(1, math.ceil(total / page_size))
    page = max(1, min(total_pages, int(page)))
    start = (page - 1) * page_size
    return {
        "total": total,
        "total_all": len(variants),
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": filtered[start:start + page_size],
    }


def export_compare_variants_csv(
    out_dir: str,
    chrom: str = "ALL",
    impact: str = "ALL",
    diff_type: str = "ALL",
    var_type: str = "ALL",
    gene: str = "",
    search: str = "",
) -> tuple[str, bytes]:
    path = os.path.join(out_dir, "compare", "differential_variants.json")
    variants = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as fh:
            variants = json.load(fh)
    filtered = _filter_variants_list(variants, chrom, impact, diff_type, var_type, gene, search)
    headers = [
        "chrom", "pos", "ref", "alt", "var_type", "qual",
        "wt_gt", "wt_dp", "wt_af", "mat_gt", "mat_dp", "mat_af", "mat_zyg",
        "diff_type", "diff_label", "impact", "effect", "effect_zh",
        "gene_id", "gene_name", "transcript_id", "hgvs_c", "hgvs_p", "gene_desc",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for v in filtered:
        writer.writerow(v)
    tag = f"{chrom}_{impact}".replace("/", "_")
    return f"differential_variants_{tag}.csv", ("\ufeff" + buf.getvalue()).encode("utf-8")
