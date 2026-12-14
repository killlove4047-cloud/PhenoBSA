"""按染色体统计 SNP-index / ΔSNP-index 汇总表、全位点明细解析与 Excel 友好导出引擎。"""

from __future__ import annotations

import csv
import gzip
import io
import json
import os
import re
from typing import Any, Optional

import numpy as np


def _natural_chrom_key(name: str) -> tuple:
    parts = re.split(r"(\d+)", str(name))
    return tuple(int(p) if p.isdigit() else p.lower() for p in parts)


def _open_maybe_gz(path: str):
    if path.lower().endswith((".gz", ".bgz")):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def _extract_vcf_site_meta(vcf_path: Optional[str]) -> dict[tuple[str, int], dict[str, str]]:
    """流式扫描 VCF，提取每个位点的 REF/ALT 以及 ANN/EFF 基因注释信息。"""
    meta: dict[tuple[str, int], dict[str, str]] = {}
    if not vcf_path or not os.path.isfile(vcf_path):
        return meta
    try:
        with _open_maybe_gz(vcf_path) as fh:
            for line in fh:
                if not line or line.startswith("#"):
                    continue
                parts = line.rstrip("\r\n").split("\t", 8)
                if len(parts) < 8:
                    continue
                chrom = parts[0]
                try:
                    pos = int(parts[1])
                except ValueError:
                    continue
                ref = parts[3]
                alt = parts[4].split(",")[0]
                info = parts[7]
                gene = ""
                effect = ""
                impact = ""
                hgvs_p = ""
                # 解析 SnpEff / MutMap 内置 GFF3 的 ANN= 字段
                for item in info.split(";"):
                    if item.startswith("ANN="):
                        ann_first = item[4:].split(",")[0]
                        fields = ann_first.split("|")
                        if len(fields) >= 4:
                            effect = fields[1]
                            impact = fields[2]
                            gene = fields[3]
                            if len(fields) >= 11:
                                hgvs_p = fields[10]
                        break
                key = (chrom, pos)
                if key not in meta:
                    meta[key] = {
                        "ref": ref,
                        "alt": alt,
                        "gene": gene,
                        "effect": effect,
                        "impact": impact,
                        "hgvs_p": hgvs_p,
                    }
    except Exception:
        pass
    return meta


def _parse_snp_index_tsv(snp_path: str) -> list[dict[str, Any]]:
    """解析 MutMap v3.0.0 输出的无表头 tables/snp_index.tsv（自动兼容 7 列无注释与 8 列有注释）。"""
    rows: list[dict[str, Any]] = []
    if not os.path.isfile(snp_path):
        return rows

    with open(snp_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            parts = s.split("\t")
            # 跳过可能的表头行
            if parts[0].upper() in ("CHROM", "#CHROM"):
                continue
            if len(parts) >= 8:
                chrom = parts[0]
                try:
                    pos = int(float(parts[1]))
                    depth = int(float(parts[4]))
                    p99 = float(parts[5])
                    p95 = float(parts[6])
                    idx_val = float(parts[7])
                except ValueError:
                    continue
                vtype = parts[2].lower()
                impact = parts[3].upper()
            elif len(parts) == 7:
                chrom = parts[0]
                try:
                    pos = int(float(parts[1]))
                    depth = int(float(parts[3]))
                    p99 = float(parts[4])
                    p95 = float(parts[5])
                    idx_val = float(parts[6])
                except ValueError:
                    continue
                vtype = parts[2].lower()
                impact = ""
            else:
                continue

            rows.append({
                "chrom": chrom,
                "pos": pos,
                "variant": vtype,
                "impact": impact,
                "depth": depth,
                "p99": round(p99, 4),
                "p95": round(p95, 4),
                "snp_index": round(idx_val, 4),
            })
    return rows


def _parse_peak_windows(win_path: str) -> dict[str, tuple[int, float]]:
    """从 tables/sliding_window.tsv 提取每条染色体的最高滑窗峰值位置与均值。"""
    peaks: dict[str, tuple[int, float]] = {}
    if not os.path.isfile(win_path):
        return peaks
    with open(win_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            parts = s.split("\t")
            if len(parts) < 5 or parts[0].upper() in ("CHROM", "#CHROM"):
                continue
            try:
                chrom = parts[0]
                pos = int(float(parts[1]))
                val = float(parts[4])
                if np.isnan(val):
                    continue
            except ValueError:
                continue
            cur = peaks.get(chrom)
            if cur is None or val > cur[1]:
                peaks[chrom] = (pos, round(val, 4))
    return peaks


def _parse_candidate_region_counts(reg_path: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    if not os.path.isfile(reg_path):
        return counts
    try:
        with open(reg_path, "r", encoding="utf-8", errors="replace") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            for row in reader:
                c = (row.get("CHROM") or "").strip()
                if c:
                    counts[c] = counts.get(c, 0) + 1
    except Exception:
        pass
    return counts


def _bin_labels(is_plus: bool) -> list[dict[str, str]]:
    if is_plus:
        return [
            {"key": "b0", "label": "≤ -0.5"},
            {"key": "b1", "label": "-0.5 ~ -0.2"},
            {"key": "b2", "label": "-0.2 ~ 0.2"},
            {"key": "b3", "label": "0.2 ~ 0.5"},
            {"key": "b4", "label": "≥ 0.5"},
        ]
    return [
        {"key": "b0", "label": "< 0.3"},
        {"key": "b1", "label": "0.3 ~ 0.5"},
        {"key": "b2", "label": "0.5 ~ 0.7"},
        {"key": "b3", "label": "0.7 ~ 0.9"},
        {"key": "b4", "label": "≥ 0.9"},
    ]


def _compute_bins(vals: np.ndarray, is_plus: bool) -> dict[str, int]:
    if vals.size == 0:
        return {"b0": 0, "b1": 0, "b2": 0, "b3": 0, "b4": 0}
    if is_plus:
        return {
            "b0": int(np.sum(vals <= -0.5)),
            "b1": int(np.sum((vals > -0.5) & (vals <= -0.2))),
            "b2": int(np.sum((vals > -0.2) & (vals < 0.2))),
            "b3": int(np.sum((vals >= 0.2) & (vals < 0.5))),
            "b4": int(np.sum(vals >= 0.5)),
        }
    return {
        "b0": int(np.sum(vals < 0.3)),
        "b1": int(np.sum((vals >= 0.3) & (vals < 0.5))),
        "b2": int(np.sum((vals >= 0.5) & (vals < 0.7))),
        "b3": int(np.sum((vals >= 0.7) & (vals < 0.9))),
        "b4": int(np.sum(vals >= 0.9)),
    }


def _summarize_group(
    chrom_label: str,
    group_rows: list[dict[str, Any]],
    is_plus: bool,
    peak_win: Optional[tuple[int, float]],
    n_regions: int,
) -> dict[str, Any]:
    n_sites = len(group_rows)
    n_snps = sum(1 for r in group_rows if r["variant"] == "snp")
    n_indels = n_sites - n_snps
    depths = np.array([r["depth"] for r in group_rows], dtype=np.float64) if n_sites else np.array([])
    vals = np.array([r["snp_index"] for r in group_rows], dtype=np.float64) if n_sites else np.array([])

    n_p99 = sum(1 for r in group_rows if r["sig"] == "p99")
    n_p95_only = sum(1 for r in group_rows if r["sig"] == "p95")
    n_p95_total = n_p99 + n_p95_only
    n_high_mod = sum(1 for r in group_rows if r["impact"] in ("HIGH", "MODERATE"))
    n_high = sum(1 for r in group_rows if r["impact"] == "HIGH")

    bins = _compute_bins(vals, is_plus)
    return {
        "chrom": chrom_label,
        "n_sites": n_sites,
        "n_snps": n_snps,
        "n_indels": n_indels,
        "mean_depth": round(float(np.mean(depths)), 1) if n_sites else 0.0,
        "median_depth": round(float(np.median(depths)), 1) if n_sites else 0.0,
        "mean_index": round(float(np.mean(vals)), 4) if n_sites else 0.0,
        "median_index": round(float(np.median(vals)), 4) if n_sites else 0.0,
        "min_index": round(float(np.min(vals)), 4) if n_sites else 0.0,
        "max_index": round(float(np.max(vals)), 4) if n_sites else 0.0,
        "n_p95": n_p95_total,
        "pct_p95": round(100.0 * n_p95_total / n_sites, 2) if n_sites else 0.0,
        "n_p99": n_p99,
        "pct_p99": round(100.0 * n_p99 / n_sites, 2) if n_sites else 0.0,
        "bins": bins,
        "peak_win_pos": peak_win[0] if peak_win else None,
        "peak_win_index": peak_win[1] if peak_win else None,
        "n_candidate_regions": n_regions,
        "n_high_mod": n_high_mod,
        "n_high": n_high,
    }


def build_chrom_snp_index_stats(
    out_dir: str,
    mode: str = "mutmap",
    vcf_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    从 MutMap 输出目录计算按染色体 SNP-index / ΔSNP-index 统计汇总表与全位点明细表，
    并自动持久化为 Excel 友好的 UTF-8 BOM CSV、TSV 与 JSON 文件。
    """
    is_plus = mode == "mutmap_plus"
    tables_dir = os.path.join(out_dir, "tables")
    os.makedirs(tables_dir, exist_ok=True)

    snp_path = os.path.join(tables_dir, "snp_index.tsv")
    win_path = os.path.join(tables_dir, "sliding_window.tsv")
    reg_path = os.path.join(out_dir, "candidates", "candidate_regions.tsv")

    # 优先使用注释后的 VCF，其次回退到显式传入的 VCF 或上级目录中的 prepared_input.vcf.gz
    cand_vcfs = [
        os.path.join(out_dir, "vcf", "mutmap.annotated.vcf.gz"),
        vcf_path or "",
        os.path.join(os.path.dirname(out_dir), "prepared_input.vcf.gz"),
    ]
    active_vcf = next((p for p in cand_vcfs if p and os.path.isfile(p)), None)

    raw_sites = _parse_snp_index_tsv(snp_path)
    vcf_meta = _extract_vcf_site_meta(active_vcf) if raw_sites else {}
    peak_windows = _parse_peak_windows(win_path)
    region_counts = _parse_candidate_region_counts(reg_path)

    enriched_sites: list[dict[str, Any]] = []
    grouped: dict[str, list[dict[str, Any]]] = {}

    for r in raw_sites:
        idx_val = r["snp_index"]
        p95 = r["p95"]
        p99 = r["p99"]
        # 与 MutMap v3.0.0 window.py 保持完全一致的显著性判定规则
        if idx_val > (abs(p99) + 1e-12):
            sig = "p99"
        elif idx_val > (abs(p95) + 1e-12):
            sig = "p95"
        else:
            sig = "ns"

        m = vcf_meta.get((r["chrom"], r["pos"])) or {}
        impact = r["impact"] or m.get("impact", "")
        site = {
            "chrom": r["chrom"],
            "pos": r["pos"],
            "ref": m.get("ref", ""),
            "alt": m.get("alt", ""),
            "variant": r["variant"],
            "depth": r["depth"],
            "snp_index": idx_val,
            "p95": p95,
            "p99": p99,
            "sig": sig,
            "impact": impact,
            "gene": m.get("gene", ""),
            "effect": m.get("effect", ""),
            "hgvs_p": m.get("hgvs_p", ""),
        }
        enriched_sites.append(site)
        grouped.setdefault(site["chrom"], []).append(site)

    chrom_order = sorted(grouped.keys(), key=_natural_chrom_key)
    chrom_rows = [
        _summarize_group(
            chrom_label=c,
            group_rows=grouped[c],
            is_plus=is_plus,
            peak_win=peak_windows.get(c),
            n_regions=region_counts.get(c, 0),
        )
        for c in chrom_order
    ]

    # 全基因组总计行
    global_peak: Optional[tuple[int, float]] = None
    if peak_windows:
        best_c = max(peak_windows.keys(), key=lambda c: peak_windows[c][1])
        global_peak = peak_windows[best_c]
    total_row = _summarize_group(
        chrom_label="全基因组总计",
        group_rows=enriched_sites,
        is_plus=is_plus,
        peak_win=global_peak,
        n_regions=sum(region_counts.values()),
    )

    bin_defs = _bin_labels(is_plus)
    metric_name = "ΔSNP-index" if is_plus else "SNP-index"

    # 1. 导出按染色体汇总表（UTF-8 BOM CSV + TSV，Excel 双击打开不乱码）
    summary_headers = [
        "CHROM",
        "Total_Sites",
        "SNPs",
        "INDELs",
        "Mean_Depth",
        "Median_Depth",
        f"Mean_{metric_name}",
        f"Median_{metric_name}",
        f"Min_{metric_name}",
        f"Max_{metric_name}",
        "Sig_p95_Sites",
        "Sig_p95_Pct(%)",
        "Sig_p99_Sites",
        "Sig_p99_Pct(%)",
        *[f"Bin_{b['label']}" for b in bin_defs],
        "Peak_Window_Pos",
        f"Peak_Window_{metric_name}",
        "Candidate_Regions",
        "HIGH_MOD_Variants",
    ]

    def _row_to_export_vals(r: dict[str, Any]) -> list[Any]:
        return [
            r["chrom"],
            r["n_sites"],
            r["n_snps"],
            r["n_indels"],
            r["mean_depth"],
            r["median_depth"],
            r["mean_index"],
            r["median_index"],
            r["min_index"],
            r["max_index"],
            r["n_p95"],
            r["pct_p95"],
            r["n_p99"],
            r["pct_p99"],
            r["bins"]["b0"],
            r["bins"]["b1"],
            r["bins"]["b2"],
            r["bins"]["b3"],
            r["bins"]["b4"],
            r["peak_win_pos"] if r["peak_win_pos"] is not None else "",
            r["peak_win_index"] if r["peak_win_index"] is not None else "",
            r["n_candidate_regions"],
            r["n_high_mod"],
        ]

    summary_csv_path = os.path.join(tables_dir, "chrom_snp_index_summary.csv")
    summary_tsv_path = os.path.join(tables_dir, "chrom_snp_index_summary.tsv")
    export_rows = [*chrom_rows, total_row] if chrom_rows else []

    with open(summary_csv_path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(summary_headers)
        for r in export_rows:
            w.writerow(_row_to_export_vals(r))

    with open(summary_tsv_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(summary_headers)
        for r in export_rows:
            w.writerow(_row_to_export_vals(r))

    # 2. 导出全基因组（按染色体排序）所有 SNP 系数位点明细表（UTF-8 BOM CSV）
    sites_csv_path = os.path.join(tables_dir, "snp_index_sites_by_chrom.csv")
    site_headers = [
        "CHROM",
        "POS",
        "REF",
        "ALT",
        "VARIANT",
        "DEPTH",
        metric_name,
        "P95",
        "P99",
        "SIGNIFICANCE",
        "IMPACT",
        "GENE",
        "EFFECT",
        "HGVS_P",
    ]
    ordered_sites: list[dict[str, Any]] = []
    for c in chrom_order:
        c_sites = sorted(grouped[c], key=lambda x: x["pos"])
        ordered_sites.extend(c_sites)

    with open(sites_csv_path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(site_headers)
        for s in ordered_sites:
            w.writerow([
                s["chrom"],
                s["pos"],
                s["ref"],
                s["alt"],
                s["variant"],
                s["depth"],
                s["snp_index"],
                s["p95"],
                s["p99"],
                s["sig"],
                s["impact"],
                s["gene"],
                s["effect"],
                s["hgvs_p"],
            ])

    payload = {
        "enabled": bool(chrom_rows),
        "mode": mode,
        "metric_name": metric_name,
        "bin_defs": bin_defs,
        "chroms": chrom_rows,
        "total": total_row,
        "summary_csv_rel": "tables/chrom_snp_index_summary.csv",
        "summary_tsv_rel": "tables/chrom_snp_index_summary.tsv",
        "sites_csv_rel": "tables/snp_index_sites_by_chrom.csv",
    }

    stats_json_path = os.path.join(tables_dir, "chrom_snp_index_stats.json")
    with open(stats_json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    return payload


def load_or_build_chrom_stats(out_dir: str, mode: str = "mutmap") -> Optional[dict[str, Any]]:
    """读取缓存的染色体 SNP 系数统计；如为历史旧任务尚未生成，则按需即时补算。"""
    stats_json = os.path.join(out_dir, "tables", "chrom_snp_index_stats.json")
    sites_csv = os.path.join(out_dir, "tables", "snp_index_sites_by_chrom.csv")
    snp_tsv = os.path.join(out_dir, "tables", "snp_index.tsv")
    if os.path.isfile(stats_json) and os.path.isfile(sites_csv):
        try:
            with open(stats_json, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            pass
    if os.path.isfile(snp_tsv):
        try:
            return build_chrom_snp_index_stats(out_dir, mode=mode)
        except Exception:
            return None
    return None


def query_chrom_sites(
    out_dir: str,
    mode: str = "mutmap",
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: Optional[float] = None,
    search: str = "",
    sort_by: str = "pos",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """按染色体、显著性、最小 SNP 系数阈值、关键词与排序方式快速分页检索位点明细。"""
    stats = load_or_build_chrom_stats(out_dir, mode=mode)
    sites_csv = os.path.join(out_dir, "tables", "snp_index_sites_by_chrom.csv")
    if not stats or not os.path.isfile(sites_csv):
        return {"total": 0, "page": 1, "page_size": page_size, "total_pages": 1, "items": []}

    chrom_f = (chrom or "ALL").strip()
    sig_f = (sig or "ALL").strip().lower()
    q = (search or "").strip().lower()

    matched: list[dict[str, Any]] = []
    with open(sites_csv, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if not header:
            return {"total": 0, "page": 1, "page_size": page_size, "total_pages": 1, "items": []}
        for row in reader:
            if len(row) < 14:
                continue
            r_chrom = row[0]
            if chrom_f and chrom_f.upper() != "ALL" and r_chrom != chrom_f:
                continue
            r_sig = row[9].lower()
            if sig_f == "p99" and r_sig != "p99":
                continue
            if sig_f == "p95" and r_sig not in ("p95", "p99"):
                continue
            try:
                r_pos = int(row[1])
                r_depth = int(row[5])
                r_idx = float(row[6])
                r_p95 = float(row[7])
                r_p99 = float(row[8])
            except ValueError:
                continue
            if min_index is not None and r_idx < min_index:
                continue
            if q:
                hay = f"{r_chrom} {r_pos} {row[11]} {row[12]} {row[13]} {row[10]}".lower()
                if q not in hay:
                    continue
            matched.append({
                "chrom": r_chrom,
                "pos": r_pos,
                "ref": row[2],
                "alt": row[3],
                "variant": row[4],
                "depth": r_depth,
                "snp_index": r_idx,
                "p95": r_p95,
                "p99": r_p99,
                "sig": r_sig,
                "impact": row[10],
                "gene": row[11],
                "effect": row[12],
                "hgvs_p": row[13],
            })

    reverse = (sort_dir or "asc").lower() == "desc"
    sb = (sort_by or "pos").lower()
    if sb == "snp_index":
        matched.sort(key=lambda x: (x["snp_index"], x["depth"]), reverse=reverse)
    elif sb == "depth":
        matched.sort(key=lambda x: (x["depth"], x["snp_index"]), reverse=reverse)
    elif sb == "sig":
        rank = {"p99": 0, "p95": 1, "ns": 2}
        matched.sort(key=lambda x: (rank.get(x["sig"], 9), -x["snp_index"]), reverse=reverse)
    else:
        matched.sort(key=lambda x: (_natural_chrom_key(x["chrom"]), x["pos"]), reverse=reverse)

    total = len(matched)
    ps = max(10, min(500, int(page_size)))
    total_pages = max(1, (total + ps - 1) // ps)
    pg = max(1, min(total_pages, int(page)))
    start = (pg - 1) * ps
    end = start + ps

    return {
        "total": total,
        "page": pg,
        "page_size": ps,
        "total_pages": total_pages,
        "metric_name": stats.get("metric_name", "SNP-index"),
        "items": matched[start:end],
    }


def export_filtered_chrom_sites_csv(
    out_dir: str,
    mode: str = "mutmap",
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: Optional[float] = None,
    search: str = "",
) -> tuple[str, bytes]:
    """按当前筛选条件（如单条染色体或全部染色体）生成 UTF-8 BOM CSV 字节流供下载。"""
    stats = load_or_build_chrom_stats(out_dir, mode=mode)
    sites_csv = os.path.join(out_dir, "tables", "snp_index_sites_by_chrom.csv")
    metric_name = (stats or {}).get("metric_name", "SNP-index")
    chrom_f = (chrom or "ALL").strip()
    sig_f = (sig or "ALL").strip().lower()
    q = (search or "").strip().lower()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "CHROM", "POS", "REF", "ALT", "VARIANT", "DEPTH",
        metric_name, "P95", "P99", "SIGNIFICANCE", "IMPACT", "GENE", "EFFECT", "HGVS_P",
    ])
    if os.path.isfile(sites_csv):
        with open(sites_csv, "r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.reader(fh)
            next(reader, None)
            for row in reader:
                if len(row) < 14:
                    continue
                if chrom_f and chrom_f.upper() != "ALL" and row[0] != chrom_f:
                    continue
                r_sig = row[9].lower()
                if sig_f == "p99" and r_sig != "p99":
                    continue
                if sig_f == "p95" and r_sig not in ("p95", "p99"):
                    continue
                if min_index is not None:
                    try:
                        if float(row[6]) < min_index:
                            continue
                    except ValueError:
                        continue
                if q:
                    hay = f"{row[0]} {row[1]} {row[11]} {row[12]} {row[13]} {row[10]}".lower()
                    if q not in hay:
                        continue
                w.writerow(row[:14])

    tag = chrom_f if (chrom_f and chrom_f.upper() != "ALL") else "all_chroms"
    filename = f"snp_index_sites_{tag}.csv"
    return filename, ("\ufeff" + buf.getvalue()).encode("utf-8")


def _load_window_params(out_dir: str) -> tuple[Optional[float], Optional[float]]:
    """从 summary.json 读取解析后的滑窗大小 (kb) 与步长 (kb)。"""
    summary_path = os.path.join(out_dir, "summary.json")
    if not os.path.isfile(summary_path):
        return None, None
    try:
        with open(summary_path, "r", encoding="utf-8") as fh:
            summary = json.load(fh)
        resolved = summary.get("parameters_resolved") or {}
        requested = summary.get("parameters_requested") or {}
        w = resolved.get("window", requested.get("window"))
        s = resolved.get("step", requested.get("step"))
        w_kb = float(w) if w is not None and str(w).lower() != "auto" else None
        s_kb = float(s) if s is not None and str(s).lower() != "auto" else None
        return w_kb, s_kb
    except Exception:
        return None, None


def _parse_sliding_windows(
    out_dir: str,
    mode: str = "mutmap",
) -> tuple[list[dict[str, Any]], str, Optional[float], Optional[float]]:
    """读取 tables/sliding_window.tsv 并判定每个窗口的显著性等级。"""
    is_plus = mode == "mutmap_plus"
    metric_name = "ΔSNP-index" if is_plus else "SNP-index"
    win_path = os.path.join(out_dir, "tables", "sliding_window.tsv")
    window_kb, step_kb = _load_window_params(out_dir)
    half_bp = int(round(window_kb * 500)) if window_kb and window_kb > 0 else None

    rows: list[dict[str, Any]] = []
    if not os.path.isfile(win_path):
        return rows, metric_name, window_kb, step_kb

    with open(win_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            parts = s.split("\t")
            if len(parts) < 5 or parts[0].upper() in ("CHROM", "#CHROM"):
                continue
            try:
                chrom = parts[0]
                pos = int(float(parts[1]))
                p99 = float(parts[2])
                p95 = float(parts[3])
                val = float(parts[4])
                if np.isnan(val) or np.isnan(p95) or np.isnan(p99):
                    continue
            except ValueError:
                continue

            cmp_val = abs(val) if is_plus else val
            if cmp_val > (abs(p99) + 1e-12):
                sig = "p99"
            elif cmp_val > (abs(p95) + 1e-12):
                sig = "p95"
            else:
                sig = "ns"

            start_bp = max(1, pos - half_bp) if half_bp is not None else pos
            end_bp = (pos + half_bp) if half_bp is not None else pos
            rows.append({
                "chrom": chrom,
                "pos": pos,
                "start": start_bp,
                "end": end_bp,
                "snp_index": round(val, 4),
                "p95": round(p95, 4),
                "p99": round(p99, 4),
                "sig": sig,
            })

    return rows, metric_name, window_kb, step_kb


def _filter_sliding_windows(
    rows: list[dict[str, Any]],
    is_plus: bool,
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: Optional[float] = None,
    search: str = "",
) -> list[dict[str, Any]]:
    chrom_f = (chrom or "ALL").strip()
    sig_f = (sig or "ALL").strip().lower()
    q = (search or "").strip().lower()

    matched: list[dict[str, Any]] = []
    for r in rows:
        if chrom_f and chrom_f.upper() != "ALL" and r["chrom"] != chrom_f:
            continue
        r_sig = r["sig"]
        if sig_f == "p99" and r_sig != "p99":
            continue
        if sig_f == "p95" and r_sig not in ("p95", "p99"):
            continue
        if min_index is not None:
            cmp_val = abs(r["snp_index"]) if is_plus else r["snp_index"]
            if cmp_val < min_index:
                continue
        if q:
            hay = f"{r['chrom']} {r['pos']} {r['start']} {r['end']} {r_sig}".lower()
            if q not in hay:
                continue
        matched.append(r)
    return matched


def query_sliding_windows(
    out_dir: str,
    mode: str = "mutmap",
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: Optional[float] = None,
    search: str = "",
    sort_by: str = "snp_index",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """按染色体、显著性、最小窗口均值、关键词与排序方式分页检索滑动窗口明细。"""
    is_plus = mode == "mutmap_plus"
    all_rows, metric_name, window_kb, step_kb = _parse_sliding_windows(out_dir, mode=mode)

    chrom_map: dict[str, dict[str, Any]] = {}
    n_p95 = 0
    n_p99 = 0
    for r in all_rows:
        c = r["chrom"]
        entry = chrom_map.setdefault(c, {"chrom": c, "n_windows": 0, "n_p95": 0, "n_p99": 0})
        entry["n_windows"] += 1
        if r["sig"] in ("p95", "p99"):
            entry["n_p95"] += 1
            n_p95 += 1
        if r["sig"] == "p99":
            entry["n_p99"] += 1
            n_p99 += 1

    chroms = sorted(chrom_map.values(), key=lambda x: _natural_chrom_key(x["chrom"]))
    matched = _filter_sliding_windows(
        all_rows, is_plus=is_plus, chrom=chrom, sig=sig, min_index=min_index, search=search
    )

    reverse = (sort_dir or "desc").lower() == "desc"
    sb = (sort_by or "snp_index").lower()
    if sb == "snp_index":
        matched.sort(
            key=lambda x: (abs(x["snp_index"]) if is_plus else x["snp_index"], x["pos"]),
            reverse=reverse,
        )
    elif sb == "sig":
        rank = {"p99": 0, "p95": 1, "ns": 2}
        matched.sort(
            key=lambda x: (rank.get(x["sig"], 9), -(abs(x["snp_index"]) if is_plus else x["snp_index"])),
            reverse=reverse,
        )
    else:
        matched.sort(key=lambda x: (_natural_chrom_key(x["chrom"]), x["pos"]), reverse=reverse)

    total = len(matched)
    ps = max(10, min(500, int(page_size)))
    total_pages = max(1, (total + ps - 1) // ps)
    pg = max(1, min(total_pages, int(page)))
    start = (pg - 1) * ps
    end = start + ps

    return {
        "total": total,
        "total_all": len(all_rows),
        "n_p95": n_p95,
        "n_p99": n_p99,
        "chroms": chroms,
        "page": pg,
        "page_size": ps,
        "total_pages": total_pages,
        "metric_name": metric_name,
        "window_kb": window_kb,
        "step_kb": step_kb,
        "items": matched[start:end],
    }


def export_filtered_sliding_windows_csv(
    out_dir: str,
    mode: str = "mutmap",
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: Optional[float] = None,
    search: str = "",
) -> tuple[str, bytes]:
    """按当前筛选条件生成 UTF-8 BOM 滑动窗口 CSV 字节流供下载。"""
    is_plus = mode == "mutmap_plus"
    all_rows, metric_name, _, _ = _parse_sliding_windows(out_dir, mode=mode)
    matched = _filter_sliding_windows(
        all_rows, is_plus=is_plus, chrom=chrom, sig=sig, min_index=min_index, search=search
    )

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["CHROM", "POS", "WINDOW_START", "WINDOW_END", metric_name, "P95", "P99", "SIGNIFICANCE"])
    for r in matched:
        w.writerow([
            r["chrom"],
            r["pos"],
            r["start"],
            r["end"],
            r["snp_index"],
            r["p95"],
            r["p99"],
            r["sig"],
        ])

    chrom_f = (chrom or "ALL").strip()
    tag = chrom_f if (chrom_f and chrom_f.upper() != "ALL") else "all_chroms"
    filename = f"sliding_windows_{tag}.csv"
    return filename, ("\ufeff" + buf.getvalue()).encode("utf-8")
