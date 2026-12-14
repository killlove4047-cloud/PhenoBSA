"""Self-contained offline Cloning Summary HTML report generator matching PhenoBSA's Summary UI."""

from __future__ import annotations

import base64
import html
import json
import os
import re
from typing import Any

from app.compare_analyzer import query_compare_genes
from app.phenotype_linker import query_phenotype_correlations

_TRAIT_EN: dict[str, str] = {
    "yield_grain": "Yield, Grain & Fruit Size",
    "plant_arch": "Plant Architecture & Growth",
    "heading_flower": "Heading, Flowering & Maturity",
    "grain_quality": "Quality, Ripening & Metabolism",
    "biotic_stress": "Disease & Pest Resistance",
    "abiotic_stress": "Abiotic Stress Tolerance",
    "fertility_repro": "Fertility & Reproduction",
    "leaf_pigment": "Leaf, Chloroplast & Senescence",
    "leaf_chloroplast": "Leaf, Chloroplast & Senescence",
    "root_nutrient": "Nutrient Use, Nodulation & Hormones",
    "nutrient_hormone": "Nutrient Use, Nodulation & Hormones",
    "other_cloned": "Other Cloned Genes",
}

_SPECIES_EN: dict[str, str] = {
    "rice": "Rice",
    "arabidopsis": "Arabidopsis",
    "maize": "Maize",
    "tomato": "Tomato",
    "soybean": "Soybean",
    "wheat": "Wheat",
    "rapeseed": "Rapeseed",
    "cotton": "Cotton",
    "barley": "Barley",
    "sorghum": "Sorghum",
    "potato": "Potato",
    "pepper": "Pepper",
    "cucumber": "Cucumber",
    "watermelon": "Watermelon",
    "custom": "Custom Crop",
    "crop": "General Crop",
    "水稻": "Rice",
    "拟南芥": "Arabidopsis",
    "玉米": "Maize",
    "番茄": "Tomato",
    "大豆": "Soybean",
    "小麦": "Wheat",
    "油菜": "Rapeseed",
    "棉花": "Cotton",
}

_TRAIT_GROUP_MAP: dict[str, str] = {
    "plant_arch": "plant_arch",
    "yield_grain": "yield_grain",
    "leaf_pigment": "leaf_pigment",
    "leaf_chloroplast": "leaf_pigment",
    "fertility_repro": "fertility_repro",
    "heading_flower": "fertility_repro",
    "biotic_stress": "biotic_stress",
    "abiotic_stress": "biotic_stress",
}

_FUNNEL_LABELS: dict[str, tuple[str, str]] = {
    "total_vcf_records": ("输入 VCF 变异总数", "Raw VCF records"),
    "kept_variants": ("通过全部过滤（保留有效位点）", "Retained variants"),
    "kept_snps": ("  └ 保留 SNP", "  └ Retained SNPs"),
    "kept_indels": ("  └ 保留 INDEL", "  └ Retained INDELs"),
    "discard_low_qual": ("丢弃：低于最小变异质量 (QUAL)", "Discarded: low QUAL"),
    "discard_missing_gt": ("丢弃：基因型缺失 (./.)", "Discarded: missing GT"),
    "discard_low_depth": ("丢弃：低于最小测序深度 (DP)", "Discarded: low depth"),
    "discard_same_genotype": ("剔除：与野生型基因型相同", "Discarded: same genotype as WT"),
    "discard_wt_only_scope": ("剔除：野生型独有位点", "Discarded: WT-only site"),
    "discard_zygosity": ("过滤：不满足纯合/杂合限定", "Filtered: zygosity"),
    "discard_indel": ("过滤：未启用 INDEL 纳入", "Filtered: INDEL excluded"),
    "discard_low_af": ("过滤：ALT 等位基因支持率不足", "Filtered: low ALT AF"),
    "discard_non_ems": ("过滤：非经典 EMS 转换", "Filtered: non-EMS"),
    "discard_non_biallelic": ("丢弃：非双等位 / 多等位", "Discarded: non-biallelic"),
    "discard_missing_ad": ("丢弃：缺少 AD 深度字段", "Discarded: missing AD"),
    "discard_not_homozygous": ("丢弃：亲本非纯合", "Discarded: parent not homozygous"),
    "discard_monomorphic": ("丢弃：单态位点", "Discarded: monomorphic"),
    "discard_fixed_alt": ("丢弃：双池固定 ALT", "Discarded: fixed ALT"),
    "discard_depth": ("丢弃：测序深度越界 (-d/-D)", "Discarded: depth out of range"),
    "discard_min_snpindex": ("丢弃：低于最小 SNP-index (-m)", "Discarded: below min SNP-index"),
    "discard_strand_bias": ("丢弃：链偏好性过滤 (-S)", "Discarded: strand bias"),
}


def _t(lang: str, zh: str, en: str) -> str:
    return en if lang == "en" else zh


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _embed_image_data_uri(fpath: str) -> str:
    if not fpath or not os.path.isfile(fpath):
        return ""
    try:
        if os.path.getsize(fpath) > 15 * 1024 * 1024:
            return ""
        low = fpath.lower()
        if low.endswith(".svg"):
            mime = "image/svg+xml"
        elif low.endswith((".jpg", ".jpeg")):
            mime = "image/jpeg"
        elif low.endswith(".png"):
            mime = "image/png"
        else:
            return ""
        with open(fpath, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except OSError:
        return ""


def _load_pheno_map(res: dict[str, Any], out_dir: str) -> dict[str, dict[str, Any]]:
    pheno_map: dict[str, dict[str, Any]] = {}

    def _put(item: dict[str, Any]) -> None:
        for key in ("symbol", "gene_id", "locus_id", "msu_id", "rap_id"):
            val = item.get(key)
            if val:
                low = str(val).strip().lower()
                if low and low not in pheno_map:
                    pheno_map[low] = item

    ph = res.get("phenotype") or {}
    for h in ph.get("top_highlights") or []:
        if isinstance(h, dict):
            _put(h)

    if out_dir and os.path.isdir(out_dir):
        try:
            corrs = query_phenotype_correlations(out_dir=out_dir, page=1, page_size=200)
            for row in corrs.get("items") or []:
                if isinstance(row, dict):
                    merged = dict(row)
                    merged.setdefault("best_tier", row.get("correlation_tier"))
                    merged.setdefault("best_score", row.get("correlation_score"))
                    _put(merged)
        except Exception:
            pass
    return pheno_map


def _trait_label(hit: dict[str, Any], lang: str) -> str:
    cid = str(hit.get("primary_category_id") or hit.get("primary_category") or "")
    czh = str(hit.get("primary_category_zh") or cid or "")
    if lang == "en":
        return _TRAIT_EN.get(cid, _TRAIT_EN.get(czh, czh or cid))
    return czh or _TRAIT_EN.get(cid, cid)


def _species_label(hit: dict[str, Any], lang: str) -> str:
    sp = str(hit.get("species") or "").strip()
    sp_zh = str(hit.get("species_zh") or sp or "").strip()
    if lang == "en":
        return _SPECIES_EN.get(sp.lower(), _SPECIES_EN.get(sp_zh, sp or "Crop"))
    return sp_zh or sp or "作物"


def _build_candidate_gene_rows(
    res: dict[str, Any],
    out_dir: str,
    lang: str,
) -> list[dict[str, Any]]:
    job = res.get("job") or {}
    is_cmp = job.get("mode") == "compare"
    regions = res.get("candidate_regions") or []
    variants = res.get("candidate_variants") or []
    pheno_map = _load_pheno_map(res, out_dir)
    imp_order = {"HIGH": 0, "MODERATE": 1, "LOW": 2, "MODIFIER": 3, "": 4}
    rows: list[dict[str, Any]] = []

    if is_cmp:
        try:
            g_data = query_compare_genes(out_dir=out_dir, page=1, page_size=50, sort_by="impact")
            items = g_data.get("items") or []
        except Exception:
            items = []
        for g in items:
            gname = str(g.get("gene_name") or "")
            gid = str(g.get("gene_id") or "")
            hit = pheno_map.get(gname.lower()) or pheno_map.get(gid.lower())
            cat_lbl = _trait_label(hit, lang) if hit else ""
            cat_id = str((hit or {}).get("primary_category_id") or (hit or {}).get("primary_category") or "")
            trait_group = _TRAIT_GROUP_MAP.get(cat_id, "")
            label = f"{gname} ({gid})" if (gname and gid and gname != gid) else (gid or gname or "—")
            n_tot = g.get("n_total", 0)
            n_hom = g.get("n_hom", 0)
            eff = g.get("top_effect") or g.get("top_effect_zh") or "—" if lang == "en" else (g.get("top_effect_zh") or g.get("top_effect") or "—")
            rows.append({
                "gene_label": label,
                "gene_symbol": gname or gid,
                "chrom": str(g.get("chrom") or ""),
                "top_pos": int(g.get("top_pos") or 0),
                "max_impact": str(g.get("max_impact") or "MODIFIER").upper(),
                "top_effect": str(eff),
                "hgvs": str(g.get("top_hgvs") or f"{g.get('top_ref', '')}>{g.get('top_alt', '')}"),
                "signal_text": _t(lang, f"总 {n_tot} 突变 · 纯合 {n_hom}", f"{n_tot} mut · {n_hom} hom"),
                "pheno_hit": hit,
                "cat_label": cat_lbl,
                "species_label": _species_label(hit, lang) if hit else "",
                "pheno_text": str((hit or {}).get("phenotype_summary") or g.get("gene_desc") or "—"),
                "trait_group": trait_group,
                "in_region": True,
            })
        return rows

    def _in_mapped_region(chrom: str, pos: int) -> bool:
        for r in regions:
            rc = str(r.get("CHROM") or r.get("chrom") or "")
            st = int(float(r.get("START") or r.get("start") or 0))
            ed = int(float(r.get("END") or r.get("end") or 0))
            if rc == str(chrom) and st <= pos <= ed:
                return True
        return False

    by_gene: dict[str, dict[str, Any]] = {}
    for v in variants:
        raw_g = str(v.get("GENE") or v.get("GENE_ID") or "").strip()
        if not raw_g or raw_g in (".", "-") or "intergenic" in raw_g.lower():
            continue
        imp = str(v.get("IMPACT") or v.get("impact") or "MODIFIER").upper()
        raw_idx = v.get("SNPINDEX") or v.get("DELTA_SNPINDEX") or v.get("SNP_INDEX") or v.get("DELTA_SNP_INDEX") or v.get("snp_index") or 0
        try:
            idx_val = float(raw_idx)
        except (TypeError, ValueError):
            idx_val = 0.0
        eff = str(v.get("EFFECT") or v.get("effect") or "—")
        hgvs = str(v.get("HGVS_P") or v.get("HGVS_C") or f"{v.get('REF', '')}>{v.get('ALT', '')}")
        v_chr = str(v.get("CHROM") or v.get("chrom") or "")
        v_pos = int(float(v.get("POSI") or v.get("POS") or 0))
        sig = str(v.get("SIGNIFICANCE") or v.get("significance") or "")

        cur = by_gene.get(raw_g)
        if not cur:
            by_gene[raw_g] = {
                "gene_symbol": raw_g,
                "chrom": v_chr,
                "top_pos": v_pos,
                "max_impact": imp,
                "top_effect": eff,
                "hgvs": hgvs,
                "max_idx": idx_val,
                "sig": sig,
                "in_region": _in_mapped_region(v_chr, v_pos),
                "n_variants": 1,
            }
        else:
            cur["n_variants"] += 1
            if _in_mapped_region(v_chr, v_pos):
                cur["in_region"] = True
            better = (imp_order.get(imp, 9) < imp_order.get(cur["max_impact"], 9)) or (
                imp_order.get(imp, 9) == imp_order.get(cur["max_impact"], 9) and abs(idx_val) > abs(cur["max_idx"])
            )
            if better:
                cur.update({
                    "max_impact": imp,
                    "top_effect": eff,
                    "hgvs": hgvs,
                    "top_pos": v_pos,
                    "max_idx": idx_val,
                    "sig": sig or cur["sig"],
                })

    enriched: list[dict[str, Any]] = []
    for g in by_gene.values():
        hit = pheno_map.get(g["gene_symbol"].lower())
        ph_score = float((hit or {}).get("best_score") or (hit or {}).get("correlation_score") or 0)
        sym = str((hit or {}).get("symbol") or "")
        sym_extra = f" ({sym})" if sym and sym.lower() != g["gene_symbol"].lower() else ""
        cat_lbl = _trait_label(hit, lang) if hit else ""
        cat_id = str((hit or {}).get("primary_category_id") or (hit or {}).get("primary_category") or "")
        sig_pfx = f"{g['sig']} · " if g["sig"] else ""
        n_v = g["n_variants"]
        sig_txt = _t(
            lang,
            f"{sig_pfx}SNP-index {g['max_idx']:.3f}（共 {n_v} 个位点）",
            f"{sig_pfx}SNP-index {g['max_idx']:.3f} ({n_v} {'site' if n_v == 1 else 'sites'})",
        )
        ph_desc = str((hit or {}).get("phenotype_summary") or "")
        if lang == "en":
            ph_desc = re.sub(r"性状关键词[：:]", "Keywords:", ph_desc)
        enriched.append({
            **g,
            "gene_label": f"{g['gene_symbol']}{sym_extra}",
            "ph_score": ph_score,
            "pheno_hit": hit,
            "cat_label": cat_lbl,
            "species_label": _species_label(hit, lang) if hit else "",
            "signal_text": sig_txt,
            "pheno_text": ph_desc or _t(
                lang,
                "未命中内置克隆库（可在表型页查看或导入自定义库）",
                "Not in built-in cloned-gene KB (import custom CSV in Phenotype tab)",
            ),
            "trait_group": _TRAIT_GROUP_MAP.get(cat_id, ""),
        })

    enriched.sort(
        key=lambda x: (
            0 if x["in_region"] else 1,
            0 if x["max_impact"] in ("HIGH", "MODERATE") else 1,
            -x["ph_score"],
            imp_order.get(x["max_impact"], 9),
            -abs(x["max_idx"]),
        )
    )
    return enriched[:50]


def _collect_plots(res: dict[str, Any], out_dir: str, is_cmp: bool) -> list[dict[str, str]]:
    plots_dir = os.path.join(out_dir, "plots") if out_dir else ""
    raw_plots = res.get("plots") or []
    candidates: list[tuple[str, str, str]] = []

    if plots_dir and os.path.isdir(plots_dir):
        for p in raw_plots:
            fn = str(p.get("filename") or "")
            if not fn or not fn.lower().endswith((".png", ".jpg", ".jpeg", ".svg")):
                continue
            fp = os.path.join(plots_dir, fn)
            if os.path.isfile(fp):
                candidates.append((fn, str(p.get("title") or fn), fp))
        if not candidates:
            for fn in sorted(os.listdir(plots_dir)):
                if fn.lower().endswith((".png", ".jpg", ".jpeg", ".svg")):
                    candidates.append((fn, fn, os.path.join(plots_dir, fn)))

    def _priority(item: tuple[str, str, str]) -> tuple[int, str]:
        low = item[0].lower()
        if is_cmp:
            if "compare_chrom" in low or "compare_overview" in low:
                return (0, low)
            if "genotype_phenotype" in low:
                return (1, low)
            if "compare_spectrum" in low:
                return (2, low)
            return (3, low)
        if "snp_index_manhattan" in low:
            return (0, low)
        if ("snp_index" in low or "mutmap" in low) and "multi_method" not in low:
            return (1, low)
        if "multi_method" in low:
            return (2, low)
        if "genotype_phenotype" in low:
            return (3, low)
        return (4, low)

    candidates.sort(key=_priority)
    out: list[dict[str, str]] = []
    for fn, title, fp in candidates:
        uri = _embed_image_data_uri(fp)
        if uri:
            out.append({"filename": fn, "title": title, "data_uri": uri})
    return out


def _format_runtime(sec: Any) -> str:
    try:
        s = float(sec)
    except (TypeError, ValueError):
        return ""
    if s >= 3600:
        return f"{s / 3600:.2f} h"
    if s >= 60:
        return f"{s / 60:.1f} min"
    return f"{s:.2f} s"


def build_cloning_summary_report_html(
    res: dict[str, Any],
    out_dir: str,
    lang: str = "zh",
) -> str:
    """生成与 PhenoBSA「一站式克隆结论」视觉一致的独立离线 HTML 报告。"""
    lang = "en" if str(lang).lower() == "en" else "zh"
    job = res.get("job") or {}
    summary = res.get("summary") or {}
    qc = res.get("qc") or {}
    fs = res.get("filter_summary") or {}
    regions = res.get("candidate_regions") or []
    variants = res.get("candidate_variants") or []
    mm = res.get("multi_method") or {}
    ph = res.get("phenotype") or {}
    mode = str(job.get("mode") or "mutmap")
    is_cmp = mode == "compare"

    job_name = str(job.get("name") or job.get("id") or "PhenoBSA Analysis")
    created_at = str(job.get("finished_at") or job.get("created_at") or "").replace("T", " ")[:19]
    runtime_str = _format_runtime(job.get("duration_sec") or summary.get("runtime_sec"))
    mode_badge = (
        _t(lang, "材料对比模式", "Compare Mode")
        if is_cmp
        else (_t(lang, "MutMap+ 双混池", "MutMap+ (ΔSNP-index)") if mode == "mutmap_plus" else _t(lang, "标准 MutMap", "Standard MutMap"))
    )

    gene_rows = _build_candidate_gene_rows(res, out_dir, lang)
    plots = _collect_plots(res, out_dir, is_cmp)

    # 1. KPI cards
    if is_cmp:
        ck = (res.get("compare") or {}).get("kpi") or {}
        kpis = [
            (_t(lang, "差异突变位点", "Differential Variants"), f"{int(ck.get('n_variants') or 0):,}",
             f"SNP {int(ck.get('n_snps') or 0):,} · INDEL {int(ck.get('n_indels') or 0):,}", "", "#sec-genes"),
            (_t(lang, "存在突变的基因", "Mutated Genes"), f"{int(ck.get('n_mutated_genes') or 0):,}",
             _t(lang, f"含 HIGH/MODERATE 编码基因 {int(ck.get('n_coding_genes') or 0):,} 个", f"{int(ck.get('n_coding_genes') or 0):,} coding genes"), "teal", "#sec-genes"),
            (_t(lang, "高影响破坏性突变 (HIGH)", "High-Impact Variants (HIGH)"), f"{int(ck.get('n_high_variants') or 0):,}",
             _t(lang, f"涉及 {int(ck.get('n_high_genes') or 0):,} 个基因", f"{int(ck.get('n_high_genes') or 0):,} genes"), "red", "#sec-genes"),
            (_t(lang, "中等影响错义突变 (MODERATE)", "Moderate Missense (MODERATE)"), f"{int(ck.get('n_moderate_variants') or 0):,}",
             _t(lang, f"纯合 {int(ck.get('n_hom') or 0):,} · 杂合 {int(ck.get('n_het') or 0):,}", f"Hom {int(ck.get('n_hom') or 0):,} · Het {int(ck.get('n_het') or 0):,}"), "", "#sec-qc"),
        ]
    else:
        kept = int(summary.get("n_variants_kept") or (fs.get("kept_variants") if isinstance(fs, dict) else 0) or 0)
        snps = int((fs.get("kept_snps") if isinstance(fs, dict) else 0) or 0)
        indels = int((fs.get("kept_indels") if isinstance(fs, dict) else 0) or 0)
        total_raw = int((fs.get("total_vcf_records") if isinstance(fs, dict) else 0) or 0)
        if isinstance(fs, list):
            for r in fs:
                if r.get("stage") == "kept_variants":
                    kept = kept or int(r.get("count") or 0)
                elif r.get("stage") == "kept_snps":
                    snps = int(r.get("count") or 0)
                elif r.get("stage") == "kept_indels":
                    indels = int(r.get("count") or 0)
                elif r.get("stage") == "total_vcf_records":
                    total_raw = int(r.get("count") or 0)
        p99_cnt = sum(1 for r in regions if "99" in str(r.get("SIGNIFICANCE") or r.get("significance") or ""))
        high_cnt = sum(1 for v in variants if str(v.get("IMPACT") or v.get("impact") or "").upper() == "HIGH")
        mod_cnt = sum(1 for v in variants if str(v.get("IMPACT") or v.get("impact") or "").upper() == "MODERATE")
        n_win = int(summary.get("n_windows") or 0)
        kpis = [
            (_t(lang, "保留有效变异", "Retained variants"), f"{kept:,}", f"SNP {snps:,} · INDEL {indels:,}", "", "#sec-qc"),
            (_t(lang, "显著候选区间", "Candidate intervals"), f"{len(regions):,}",
             _t(lang, f"其中 {p99_cnt} 个达 p99 极显著", f"{p99_cnt} above the 99th percentile") if p99_cnt else _t(lang, "超过 p95 / p99 阈值区间", "Intervals exceeding p95 / p99"),
             "teal", "#sec-intervals"),
            (_t(lang, "高影响候选变异 (HIGH)", "High-Impact Variants (HIGH)"), f"{high_cnt:,}",
             _t(lang, f"MODERATE 中等影响 {mod_cnt} 个", f"{mod_cnt} MODERATE missense variants"), "red", "#sec-genes"),
            (_t(lang, "滑动窗口数", "Sliding Windows"), f"{n_win:,}",
             _t(lang, f"输入总记录 {total_raw:,} 条", f"{total_raw:,} raw VCF records"), "", "#sec-plot"),
        ]

    kpi_html = "\n".join(
        f'<a class="kpi-card" href="{_esc(href)}">'
        f'<div class="kpi-label">{_esc(lbl)}</div>'
        f'<div class="kpi-value {cls}">{_esc(val)}</div>'
        f'<div class="kpi-sub">{_esc(sub)}</div></a>'
        for lbl, val, sub, cls, href in kpis
    )

    # 2. Verdict banner
    if is_cmp:
        ck = (res.get("compare") or {}).get("kpi") or {}
        top_ph = ph.get("top_candidate") or {}
        verdict_title = _t(
            lang,
            f"已完成全基因组差异分析：共发现 {int(ck.get('n_mutated_genes') or 0):,} 个突变基因（其中 {int(ck.get('n_coding_genes') or 0):,} 个含编码区 HIGH/MODERATE 突变）",
            f"Genome-wide comparison · {int(ck.get('n_mutated_genes') or 0):,} genes with variants ({int(ck.get('n_coding_genes') or 0):,} with HIGH/MODERATE coding mutations)",
        )
        verdict_sub = (
            _t(
                lang,
                f"五物种克隆基因库命中 {ph.get('kpi', {}).get('n_cloned_genes', 0)} 个已克隆功能基因；最高优先靶点为 {top_ph.get('symbol')}。",
                f"Matched {ph.get('kpi', {}).get('n_cloned_genes', 0)} characterized genes; top candidate · {top_ph.get('symbol')}.",
            )
            if top_ph.get("symbol")
            else _t(lang, f"共检出 {int(ck.get('n_variants') or 0):,} 个差异位点，详见下方优先候选突变基因清单。", f"{int(ck.get('n_variants') or 0):,} differential variants called; prioritized genes listed below.")
        )
    elif regions:
        r0 = regions[0]
        chr0 = r0.get("CHROM") or r0.get("chrom") or ""
        st0 = float(r0.get("START") or r0.get("start") or 0) / 1e6
        ed0 = float(r0.get("END") or r0.get("end") or 0) / 1e6
        pk0 = r0.get("PEAK_SNPINDEX") or r0.get("PEAK_DELTA_SNPINDEX") or r0.get("PEAK_VALUE") or "—"
        sig0 = r0.get("SIGNIFICANCE") or r0.get("significance") or "p95"
        coding_genes = [g for g in gene_rows if g["max_impact"] in ("HIGH", "MODERATE")]
        top_names = (", " if lang == "en" else "、").join(g["gene_label"] for g in (coding_genes or gene_rows)[:4])
        verdict_title = _t(
            lang,
            f"已锁定 {len(regions)} 个显著定位区间（首选 {chr0}: {st0:.2f}–{ed0:.2f} Mb，峰值 {pk0}，{sig0}）",
            f"Identified {len(regions)} significant mapping {'interval' if len(regions) == 1 else 'intervals'} (leading interval · {chr0}: {st0:.2f}–{ed0:.2f} Mb, peak {pk0}, {sig0})",
        )
        verdict_sub = (
            _t(
                lang,
                f"定位区间内共梳理出 {len(gene_rows)} 个候选基因（含 {len(coding_genes)} 个 HIGH/MODERATE 编码突变基因{('：' + top_names) if top_names else ''}）。",
                f"Prioritized {len(gene_rows)} candidate genes inside mapped intervals ({len(coding_genes)} with HIGH/MODERATE coding mutations{(': ' + top_names) if top_names else ''}).",
            )
            if gene_rows
            else _t(lang, f"共检出 {len(variants)} 个区间候选位点（未附带 GFF3 注释或均为基因间区）。", f"{len(variants)} interval candidate sites called (no GFF3 annotation or intergenic only).")
        )
    else:
        verdict_title = _t(lang, "全基因组 SNP-index 图谱与统计表已生成（未检出超过 p95 的尖锐峰区）", "Genome-wide SNP-index plot & statistics generated (no sharp peak above p95)")
        verdict_sub = _t(lang, "请结合下方全基因组分布图与质控详情检查峰值趋势。", "Inspect genome-wide peak trends and QC details below.")

    sba = qc.get("single_bulk_audit") or {}
    bg_warn_html = ""
    if sba.get("high_background_warning"):
        wtxt = sba.get("warning_en") if lang == "en" else sba.get("warning_zh")
        bg_warn_html = f'<div class="warn-banner"><strong>{_esc(_t(lang, "无亲本单混池背景失配预警", "WT-Free Single-Bulk Background Warning"))}</strong><div>{_esc(wtxt or "")}</div></div>'

    # 3. Plot section
    plot_tabs_html = ""
    if len(plots) > 1:
        plot_tabs_html = '<div class="plot-tabs">' + "".join(
            f'<button type="button" class="pill-btn{" active" if i == 0 else ""}" data-plot-idx="{i}">{_esc(p["filename"])}</button>'
            for i, p in enumerate(plots)
        ) + "</div>"
    hero_plot_html = (
        f'<img id="hero-img" src="{plots[0]["data_uri"]}" alt="{_esc(plots[0]["filename"])}" title="{_esc(_t(lang, "点击放大查看原图", "Click to zoom"))}" />'
        if plots
        else f'<div class="empty-note">{_esc(_t(lang, "未生成静态图预览。", "No static plot generated."))}</div>'
    )
    hero_sub = plots[0]["filename"] if plots else ""

    # 4. Intervals section (BSA only)
    intervals_html = ""
    if not is_cmp:
        cons_list = mm.get("consensus_regions") or []
        cards = []
        for idx, r in enumerate(regions[:12]):
            chr_n = str(r.get("CHROM") or r.get("chrom") or "")
            st = int(float(r.get("START") or r.get("start") or 0))
            ed = int(float(r.get("END") or r.get("end") or 0))
            span_kb = max(1, round((ed - st) / 1000))
            span_txt = f"{span_kb / 1000:.2f} Mb" if span_kb >= 1000 else f"{span_kb} kb"
            sig = str(r.get("SIGNIFICANCE") or r.get("significance") or "p95")
            is99 = "99" in sig
            peak = r.get("PEAK_SNPINDEX") or r.get("PEAK_DELTA_SNPINDEX") or r.get("PEAK_VALUE") or "—"
            n_var = r.get("N_P95_SNPS") or r.get("N_P99_SNPS") or r.get("N_VARIANTS") or r.get("N_SNPS") or "—"
            hit3 = any(
                int(c.get("N_METHODS") or c.get("n_methods") or 3) >= 3
                and str(c.get("CHROM") or c.get("chrom") or "") == chr_n
                and not (int(float(c.get("END") or 0)) < st or int(float(c.get("START") or 0)) > ed)
                for c in cons_list
            )
            cons_badge = f'<span class="badge ok">{_esc(_t(lang, "✓ 三算法共识", "✓ 3/3 Consensus"))}</span>' if hit3 else ""
            cards.append(
                f'<button type="button" class="region-card{" p99" if is99 else ""}" data-chr="{_esc(chr_n)}" data-st="{st}" data-ed="{ed}">'
                f'<div class="region-head"><span class="region-coord">{_esc(chr_n)}: {st / 1e6:.2f}–{ed / 1e6:.2f} Mb</span>'
                f'<span class="badge {"high" if is99 else "moderate"}">{_esc(sig)}</span></div>'
                f'<div class="region-metrics">'
                f'<span>{_esc(_t(lang, "宽度", "Span"))} <strong>{_esc(span_txt)}</strong></span>'
                f'<span>{_esc(_t(lang, "峰值", "Peak"))} <strong>{_esc(peak)}</strong></span>'
                f'<span>{_esc(_t(lang, "显著位点", "Sig. Sites"))} <strong>{_esc(n_var)}</strong></span>'
                f'{cons_badge}</div></button>'
            )
        cards_body = "\n".join(cards) if cards else f'<div class="empty-note">{_esc(_t(lang, "未检出超过 p95 阈值的显著区间。", "No significant intervals exceeded p95."))}</div>'
        intervals_html = (
            f'<section id="sec-intervals" class="card">'
            f'<div class="card-head"><div><h2>{_esc(_t(lang, "2. 预测定位区间（显著峰区）", "2. Predicted Mapping Intervals (Significant Peaks)"))}</h2>'
            f'<div class="muted">{_esc(_t(lang, "点击区间卡片可筛选下方候选基因表（再次点击取消）", "Click any interval card to filter candidate genes below"))}</div></div>'
            f'<span class="muted">{_esc(_t(lang, "含 G\'-value & ED⁴ 三算法共识标记", "Includes G\'-value & ED⁴ consensus badges"))}</span></div>'
            f'<div class="region-grid">{cards_body}</div></section>'
        )

    # 5. Candidate genes table
    table_rows_html = []
    export_rows_data: list[dict[str, Any]] = []
    for idx, g in enumerate(gene_rows, start=1):
        imp = g["max_impact"]
        imp_cls = "high" if imp == "HIGH" else ("moderate" if imp == "MODERATE" else ("low" if imp == "LOW" else "muted-badge"))
        hit = g.get("pheno_hit")
        if hit:
            tier = str(hit.get("best_tier") or hit.get("correlation_tier") or "B").upper()
            tier_cls = "tier-s" if tier == "S" else ("tier-a" if tier == "A" else "tier-b")
            kb_badges = (
                f'<span class="badge {tier_cls}">Tier {_esc(tier)}</span> '
                f'<span class="badge sp">{_esc(g["species_label"])}</span> '
                f'<span class="badge cat">{_esc(g["cat_label"])}</span>'
            )
            kb_html = f'<div class="kb-badges">{kb_badges}</div><div class="kb-desc">{_esc(g["pheno_text"])}</div>'
        else:
            kb_html = f'<div class="muted">{_esc(g["pheno_text"])}</div>'

        loc_str = f"{g['chrom']}:{g['top_pos']:,}" if g["top_pos"] else g["chrom"]
        search_blob = " ".join([g["gene_label"], loc_str, imp, g["top_effect"], g["hgvs"], g["cat_label"], g["pheno_text"]]).lower()
        table_rows_html.append(
            f'<tr data-trait="{_esc(g["trait_group"])}" data-chr="{_esc(g["chrom"])}" data-pos="{g["top_pos"]}" data-search="{_esc(search_blob)}">'
            f'<td class="rank-cell">#{idx}</td>'
            f'<td><div class="gene-main">{_esc(g["gene_label"])}</div><div class="muted small">{_esc(loc_str)}</div></td>'
            f'<td><span class="badge {imp_cls}">{_esc(imp)}</span><div class="muted small" style="margin-top:3px;">{_esc(g["top_effect"])}</div></td>'
            f'<td><code class="hgvs">{_esc(g["hgvs"])}</code></td>'
            f'<td class="small">{_esc(g["signal_text"])}</td>'
            f'<td class="kb-cell">{kb_html}</td></tr>'
        )
        export_rows_data.append({
            "rank": idx,
            "gene": g["gene_label"],
            "locus": loc_str,
            "impact": imp,
            "effect": g["top_effect"],
            "hgvs": g["hgvs"],
            "signal": g["signal_text"],
            "phenotype": g["pheno_text"],
        })

    genes_body = (
        "\n".join(table_rows_html)
        if table_rows_html
        else f'<tr><td colspan="6" class="empty-note">{_esc(_t(lang, "暂无编码区候选基因记录。", "No candidate gene rows available."))}</td></tr>'
    )

    # 6. QC & Filter Funnel collapsible section
    funnel_items = fs if isinstance(fs, list) else []
    total_rec = max([int(r.get("count") or 0) for r in funnel_items if r.get("stage") == "total_vcf_records"] or [1])
    funnel_html = ""
    if funnel_items:
        bars = []
        for r in funnel_items:
            cnt = int(r.get("count") or 0)
            if cnt <= 0 and r.get("stage") not in ("kept_variants", "total_vcf_records"):
                continue
            pct = float(r.get("percent") or 0)
            zh_l, en_l = _FUNNEL_LABELS.get(str(r.get("stage")), (str(r.get("stage")), str(r.get("stage"))))
            w = min(100.0, max(0.8, (cnt / max(1, total_rec)) * 100.0))
            cls = "kept" if "kept" in str(r.get("stage")) else ("total" if r.get("stage") == "total_vcf_records" else "discard")
            bars.append(
                f'<div class="funnel-row"><div class="funnel-lbl">{_esc(_t(lang, zh_l, en_l))}</div>'
                f'<div class="funnel-track"><div class="funnel-fill {cls}" style="width:{w:.1f}%"></div></div>'
                f'<div class="funnel-num">{cnt:,} ({pct:.1f}%)</div></div>'
            )
        funnel_html = f'<div class="funnel-box"><h4>{_esc(_t(lang, "变异过滤漏斗统计", "Variant Filter Funnel"))}</h4>' + "\n".join(bars) + "</div>"

    res_p = summary.get("parameters_resolved") or ((res.get("compare") or {}).get("filters") if is_cmp else {}) or {}
    params_html = ""
    if res_p:
        kv = "".join(
            f'<div class="param-pill"><span>{_esc(k)}</span><code>{_esc(v)}</code></div>'
            for k, v in list(res_p.items())[:12]
        )
        params_html = f'<div class="params-box"><h4>{_esc(_t(lang, "运行参数快照", "Resolved Parameters"))}</h4><div class="param-grid">{kv}</div></div>'

    repro_cmd = str(summary.get("reproducible_command") or "")
    cmd_html = f'<div class="cmd-box"><h4>{_esc(_t(lang, "可复现命令", "Reproducible Command"))}</h4><pre>{_esc(repro_cmd)}</pre></div>' if repro_cmd else ""

    safe_plots_json = json.dumps(plots, ensure_ascii=False).replace("</", "<\\/")
    safe_csv_json = json.dumps(export_rows_data, ensure_ascii=False).replace("</", "<\\/")

    sec_genes_title = _t(
        lang,
        "2. 优先受累突变基因列表" if is_cmp else "3. 定位区间核心候选突变基因列表",
        "2. Prioritized Mutated Genes" if is_cmp else "3. Candidate genes in mapped intervals",
    )
    sec_plot_title = _t(
        lang,
        "1. 全染色体差异突变与碱基替换谱总览图" if is_cmp else ("1. 全基因组 ΔSNP-index 定位图（MutMap+）" if mode == "mutmap_plus" else "1. 全基因组 SNP-index 定位图（MutMap）"),
        "1. Genome-wide variant and substitution profiles" if is_cmp else ("1. Genome-wide ΔSNP-index (MutMap+)" if mode == "mutmap_plus" else "1. Genome-wide SNP-index (MutMap)"),
    )

    trait_chips = [
        ("ALL", _t(lang, "全部基因", "All")),
        ("plant_arch", _t(lang, "株型/矮化", "Plant Arch / Dwarf")),
        ("yield_grain", _t(lang, "产量/粒型", "Yield / Grain")),
        ("leaf_pigment", _t(lang, "叶色/叶绿体", "Leaf / Chlorophyll")),
        ("fertility_repro", _t(lang, "育性/抽穗", "Fertility / Heading")),
        ("biotic_stress", _t(lang, "抗病/抗逆", "Stress / Disease")),
    ]
    trait_chips_html = "".join(
        f'<button type="button" class="pill-btn{" active" if k == "ALL" else ""}" data-trait-filter="{_esc(k)}">{_esc(lbl)}</button>'
        for k, lbl in trait_chips
    )

    return f"""<!DOCTYPE html>
<html lang="{"en" if lang == "en" else "zh-CN"}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{_esc(job_name)} · PhenoBSA Cloning Summary</title>
<style>
  :root {{
    --bg: #f5f6f8;
    --surface: #ffffff;
    --text: #1d1d1f;
    --muted: #6e6e73;
    --border: rgba(15, 23, 42, 0.08);
    --teal: #0f766e;
    --blue: #007aff;
    --red: #dc2626;
    --amber: #d97706;
    --green: #15803d;
    --shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  .page {{ max-width: 1240px; margin: 0 auto; padding: 24px 20px 44px; }}
  .topbar {{
    display: flex; align-items: flex-start; justify-content: space-between; gap: 16px;
    flex-wrap: wrap; margin-bottom: 18px;
  }}
  .brand-row {{ display: flex; align-items: center; gap: 10px; margin-bottom: 4px; }}
  .brand-badge {{
    display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px;
    background: #0f766e; color: #fff; font-size: 12px; font-weight: 700; letter-spacing: 0.02em;
  }}
  .mode-pill {{
    display: inline-flex; padding: 2px 9px; border-radius: 999px;
    background: #e6f4f1; color: #0f766e; font-size: 12px; font-weight: 600;
  }}
  h1 {{ margin: 0; font-size: 23px; font-weight: 700; letter-spacing: -0.02em; }}
  .meta-line {{ color: var(--muted); font-size: 12.5px; margin-top: 3px; }}
  .top-actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .btn {{
    border: 1px solid var(--border); background: var(--surface); color: var(--text);
    padding: 8px 14px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
    cursor: pointer; transition: all 0.16s ease;
  }}
  .btn:hover {{ border-color: rgba(15, 23, 42, 0.22); transform: translateY(-1px); }}
  .btn-primary {{ background: #0f766e; color: #fff; border-color: #0f766e; }}
  .btn-primary:hover {{ background: #0d625b; }}
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px;
  }}
  .kpi-card {{
    display: block; text-decoration: none; color: inherit;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 15px 18px; box-shadow: var(--shadow); transition: transform 0.16s ease, border-color 0.16s ease;
  }}
  .kpi-card:hover {{ transform: translateY(-2px); border-color: rgba(0, 122, 255, 0.35); }}
  .kpi-label {{ font-size: 12px; color: var(--muted); font-weight: 500; }}
  .kpi-value {{ font-size: 28px; font-weight: 700; letter-spacing: -0.03em; margin: 3px 0 2px; font-variant-numeric: tabular-nums; }}
  .kpi-value.teal {{ color: var(--teal); }}
  .kpi-value.red {{ color: var(--red); }}
  .kpi-sub {{ font-size: 12px; color: var(--muted); }}
  .verdict-banner {{
    display: flex; align-items: center; gap: 14px; padding: 15px 18px; border-radius: 14px;
    background: linear-gradient(135deg, #f0f9fa 0%, #ffffff 80%);
    border: 1px solid rgba(15, 118, 110, 0.22); margin-bottom: 16px; box-shadow: var(--shadow);
  }}
  .verdict-icon {{
    width: 38px; height: 38px; border-radius: 11px; flex-shrink: 0;
    background: #e6f4f1; color: var(--teal); display: flex; align-items: center; justify-content: center; font-size: 18px;
  }}
  .verdict-title {{ font-size: 15px; font-weight: 700; color: #134e4a; }}
  .verdict-sub {{ font-size: 12.5px; color: var(--muted); margin-top: 2px; }}
  .warn-banner {{
    background: #fffbeb; border: 1px solid #fcd34d; color: #92400e;
    border-radius: 12px; padding: 12px 16px; margin-bottom: 16px; font-size: 12.5px;
  }}
  .card {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
    padding: 18px 20px; box-shadow: var(--shadow); margin-bottom: 16px;
  }}
  .card-head {{
    display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
    flex-wrap: wrap; margin-bottom: 12px;
  }}
  .card-head h2 {{ margin: 0; font-size: 16px; font-weight: 700; }}
  .muted {{ color: var(--muted); }}
  .small {{ font-size: 12px; }}
  .plot-tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .pill-btn {{
    border: 1px solid var(--border); background: #f3f4f6; color: var(--text);
    padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 500; cursor: pointer;
  }}
  .pill-btn.active {{ background: #0f766e; color: #fff; border-color: #0f766e; }}
  .plot-stage {{
    border: 1px solid var(--border); border-radius: 12px; overflow: hidden; background: #fff; text-align: center;
  }}
  .plot-stage img {{ display: block; width: 100%; height: auto; max-height: 540px; object-fit: contain; cursor: zoom-in; }}
  .region-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 10px; }}
  .region-card {{
    text-align: left; background: #fff; border: 1px solid var(--border); border-radius: 12px;
    padding: 12px 14px; cursor: pointer; transition: all 0.15s ease;
  }}
  .region-card.p99 {{ border-color: rgba(220, 38, 38, 0.25); background: linear-gradient(180deg, #fffafa 0%, #fff 60%); }}
  .region-card.selected {{ border-color: var(--blue); box-shadow: 0 0 0 2px rgba(0, 122, 255, 0.18); }}
  .region-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .region-coord {{ font-weight: 700; font-size: 13.5px; }}
  .region-metrics {{ display: flex; flex-wrap: wrap; gap: 10px; font-size: 12px; color: var(--muted); }}
  .region-metrics strong {{ color: var(--text); }}
  .filter-bar {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    flex-wrap: wrap; margin-bottom: 12px;
  }}
  .trait-pills {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .search-input {{
    min-width: 240px; flex: 1; max-width: 340px; padding: 7px 12px;
    border-radius: 999px; border: 1px solid var(--border); font-size: 12.5px; outline: none;
  }}
  .search-input:focus {{ border-color: var(--blue); }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.8px; }}
  th {{
    text-align: left; padding: 10px 10px; font-size: 11.5px; color: var(--muted);
    border-bottom: 1px solid var(--border); background: #fafafa; white-space: nowrap;
  }}
  td {{ padding: 11px 10px; border-bottom: 1px solid rgba(15, 23, 42, 0.05); vertical-align: top; }}
  tr:hover td {{ background: #f9fafb; }}
  .rank-cell {{ font-weight: 700; color: var(--amber); white-space: nowrap; }}
  .gene-main {{ font-weight: 700; color: var(--text); }}
  .hgvs {{ background: #f3f4f6; padding: 2px 6px; border-radius: 6px; font-size: 11.5px; }}
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700;
  }}
  .badge.high {{ background: #fee2e2; color: #b91c1c; }}
  .badge.moderate {{ background: #fef3c7; color: #b45309; }}
  .badge.low {{ background: #e0f2fe; color: #0369a1; }}
  .badge.muted-badge {{ background: #f3f4f6; color: #4b5563; }}
  .badge.ok {{ background: #dcfce7; color: #15803d; }}
  .badge.tier-s {{ background: #fef3c7; color: #92400e; }}
  .badge.tier-a {{ background: #dbeafe; color: #1d4ed8; }}
  .badge.tier-b {{ background: #f3f4f6; color: #374151; }}
  .badge.sp {{ background: #e6f4f1; color: #0f766e; }}
  .badge.cat {{ background: #f3e8ff; color: #6b21a8; }}
  .kb-badges {{ margin-bottom: 4px; display: flex; flex-wrap: wrap; gap: 4px; }}
  .kb-desc {{ font-size: 12px; color: #374151; max-width: 420px; }}
  .empty-note {{ padding: 20px; text-align: center; color: var(--muted); }}
  details.qc-details summary {{ cursor: pointer; font-weight: 700; font-size: 14.5px; }}
  .qc-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; margin-top: 14px; }}
  .funnel-row {{ display: grid; grid-template-columns: 180px 1fr 110px; gap: 8px; align-items: center; margin-bottom: 6px; font-size: 12px; }}
  .funnel-track {{ height: 8px; background: #f1f5f9; border-radius: 999px; overflow: hidden; }}
  .funnel-fill {{ height: 100%; border-radius: 999px; background: #94a3b8; }}
  .funnel-fill.kept {{ background: #0f766e; }}
  .funnel-fill.total {{ background: #007aff; }}
  .funnel-num {{ text-align: right; font-variant-numeric: tabular-nums; color: var(--muted); }}
  .param-grid {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .param-pill {{ background: #f8fafc; border: 1px solid var(--border); border-radius: 8px; padding: 5px 9px; font-size: 12px; display: flex; gap: 6px; }}
  .cmd-box pre {{ background: #0f172a; color: #e2e8f0; padding: 10px 12px; border-radius: 10px; overflow-x: auto; font-size: 11.5px; }}
  .footer {{ text-align: center; color: var(--muted); font-size: 12px; margin-top: 20px; }}
  .lightbox {{
    position: fixed; inset: 0; background: rgba(15, 23, 42, 0.85); display: none;
    align-items: center; justify-content: center; padding: 20px; z-index: 9999; cursor: zoom-out;
  }}
  .lightbox.open {{ display: flex; }}
  .lightbox img {{ max-width: 96vw; max-height: 92vh; border-radius: 10px; background: #fff; }}
  @media (max-width: 820px) {{ .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
  @media print {{
    body {{ background: #fff; }}
    .top-actions, .plot-tabs, .filter-bar {{ display: none !important; }}
    .card, .kpi-card, .verdict-banner {{ box-shadow: none; break-inside: avoid; }}
  }}
</style>
</head>
<body>
<div class="page">
  <header class="topbar">
    <div>
      <div class="brand-row">
        <span class="brand-badge">PhenoBSA</span>
        <span class="mode-pill">{_esc(mode_badge)}</span>
      </div>
      <h1>{_esc(job_name)}</h1>
      <div class="meta-line">{_esc(created_at)}{(" · " + _esc(_t(lang, "耗时 ", "Runtime ")) + _esc(runtime_str)) if runtime_str else ""}</div>
    </div>
    <div class="top-actions">
      <button type="button" class="btn btn-primary" id="btn-export-csv">⬇ {_esc(_t(lang, "导出候选基因 (CSV)", "Export Candidate Genes (CSV)"))}</button>
      <button type="button" class="btn" onclick="window.print()">🖨 {_esc(_t(lang, "打印 / 另存为 PDF", "Print / Save PDF"))}</button>
    </div>
  </header>

  <section class="kpi-grid">{kpi_html}</section>

  <section class="verdict-banner">
    <div class="verdict-icon">🎯</div>
    <div>
      <div class="verdict-title">{_esc(verdict_title)}</div>
      <div class="verdict-sub">{_esc(verdict_sub)}</div>
    </div>
  </section>
  {bg_warn_html}

  <section id="sec-plot" class="card">
    <div class="card-head">
      <div>
        <h2>{_esc(sec_plot_title)}</h2>
        <div id="hero-sub" class="muted small">{_esc(hero_sub)}</div>
      </div>
      {plot_tabs_html}
    </div>
    <div class="plot-stage">{hero_plot_html}</div>
  </section>

  {intervals_html}

  <section id="sec-genes" class="card">
    <div class="card-head">
      <div>
        <h2>{_esc(sec_genes_title)}</h2>
        <div class="muted small">{_esc(_t(lang, "按变异影响程度 (HIGH → MODERATE) 与五物种克隆表型证据综合排序", "Ranked by predicted functional severity (HIGH → MODERATE) and 5-species cloned-gene evidence"))}</div>
      </div>
      <span id="genes-shown-count" class="muted small"></span>
    </div>
    <div class="filter-bar">
      <div class="trait-pills">{trait_chips_html}</div>
      <input id="gene-search" class="search-input" type="search" placeholder="{_esc(_t(lang, "按性状、基因名或位点关键词筛选…", "Filter by trait or gene keyword…"))}" />
    </div>
    <div class="table-wrap">
      <table id="genes-table">
        <thead>
          <tr>
            <th>{_esc(_t(lang, "排名", "Rank"))}</th>
            <th>{_esc(_t(lang, "候选基因与位置", "Candidate Gene & Locus"))}</th>
            <th>{_esc(_t(lang, "影响与效应", "Impact & Consequence"))}</th>
            <th>{_esc(_t(lang, "编码改变", "HGVS / Coding Change"))}</th>
            <th>{_esc(_t(lang, "遗传信号", "Genetic Signal"))}</th>
            <th>{_esc(_t(lang, "已克隆基因功能与表型（五物种库）", "Cloned Gene Function & Phenotype (5-Species KB)"))}</th>
          </tr>
        </thead>
        <tbody>{genes_body}</tbody>
      </table>
    </div>
  </section>

  <section id="sec-qc" class="card">
    <details class="qc-details">
      <summary>{_esc(_t(lang, "质控过滤漏斗、运行参数与可复现信息（点击展开）", "QC Filter Funnel, Resolved Parameters & Reproducibility (click to expand)"))}</summary>
      <div class="qc-grid">
        {funnel_html}
        {params_html}
      </div>
      {cmd_html}
    </details>
  </section>

  <footer class="footer">
    PhenoBSA · {_esc(_t(lang, "开发单位：四川农业大学水稻研究所 · 联系人：孙昌辉 (sunhui0307@163.com)", "Developed by Rice Research Institute, Sichuan Agricultural University · Contact: Changhui Sun (sunhui0307@163.com)"))}
  </footer>
</div>

<div id="lightbox" class="lightbox" onclick="this.classList.remove('open')">
  <img id="lightbox-img" src="" alt="" />
</div>

<script>
(function() {{
  var PLOTS = {safe_plots_json};
  var CSV_ROWS = {safe_csv_json};
  var activeTrait = "ALL";
  var activeRegion = null;

  var heroImg = document.getElementById("hero-img");
  var heroSub = document.getElementById("hero-sub");
  if (heroImg) {{
    heroImg.addEventListener("click", function() {{
      var lb = document.getElementById("lightbox");
      var lbi = document.getElementById("lightbox-img");
      lbi.src = heroImg.src;
      lb.classList.add("open");
    }});
  }}
  document.querySelectorAll("[data-plot-idx]").forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      var p = PLOTS[parseInt(btn.dataset.plotIdx, 10)];
      if (!p || !heroImg) return;
      heroImg.src = p.data_uri;
      heroImg.alt = p.filename;
      if (heroSub) heroSub.textContent = p.filename;
      document.querySelectorAll("[data-plot-idx]").forEach(function(b) {{
        b.classList.toggle("active", b === btn);
      }});
    }});
  }});

  function applyGeneFilters() {{
    var q = (document.getElementById("gene-search").value || "").trim().toLowerCase();
    var rows = document.querySelectorAll("#genes-table tbody tr[data-trait]");
    var shown = 0;
    rows.forEach(function(tr) {{
      var okTrait = activeTrait === "ALL" || tr.dataset.trait === activeTrait;
      var okReg = true;
      if (activeRegion) {{
        var p = parseInt(tr.dataset.pos || "0", 10);
        okReg = tr.dataset.chr === activeRegion.chr && p >= activeRegion.st && p <= activeRegion.ed;
      }}
      var okQ = !q || (tr.dataset.search || "").indexOf(q) !== -1;
      var show = okTrait && okReg && okQ;
      tr.style.display = show ? "" : "none";
      if (show) shown++;
    }});
    var cntEl = document.getElementById("genes-shown-count");
    if (cntEl && rows.length) cntEl.textContent = shown + " / " + rows.length;
  }}

  document.querySelectorAll("[data-trait-filter]").forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      activeTrait = btn.dataset.traitFilter || "ALL";
      document.querySelectorAll("[data-trait-filter]").forEach(function(b) {{
        b.classList.toggle("active", b === btn);
      }});
      applyGeneFilters();
    }});
  }});

  document.querySelectorAll(".region-card").forEach(function(card) {{
    card.addEventListener("click", function() {{
      var chr = card.dataset.chr;
      var st = parseInt(card.dataset.st || "0", 10);
      var ed = parseInt(card.dataset.ed || "0", 10);
      if (activeRegion && activeRegion.chr === chr && activeRegion.st === st && activeRegion.ed === ed) {{
        activeRegion = null;
        card.classList.remove("selected");
      }} else {{
        activeRegion = {{ chr: chr, st: st, ed: ed }};
        document.querySelectorAll(".region-card").forEach(function(c) {{
          c.classList.toggle("selected", c === card);
        }});
      }}
      applyGeneFilters();
    }});
  }});

  var searchEl = document.getElementById("gene-search");
  if (searchEl) searchEl.addEventListener("input", applyGeneFilters);
  applyGeneFilters();

  var csvBtn = document.getElementById("btn-export-csv");
  if (csvBtn) {{
    csvBtn.addEventListener("click", function() {{
      var cols = ["rank", "gene", "locus", "impact", "effect", "hgvs", "signal", "phenotype"];
      var esc = function(v) {{ return '"' + String(v == null ? "" : v).replace(/"/g, '""') + '"'; }};
      var lines = [cols.join(",")];
      CSV_ROWS.forEach(function(r) {{
        lines.push(cols.map(function(c) {{ return esc(r[c]); }}).join(","));
      }});
      var blob = new Blob(["\\uFEFF" + lines.join("\\n")], {{ type: "text/csv;charset=utf-8;" }});
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = "phenobsa_candidate_genes.csv";
      a.click();
      URL.revokeObjectURL(url);
    }});
  }}
}})();
</script>
</body>
</html>"""


def write_cloning_summary_report(
    res: dict[str, Any],
    out_dir: str,
    lang: str = "zh",
) -> str:
    """将克隆总结 HTML 报告写入任务输出目录中的 cloning_report.html。"""
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "cloning_report.html")
    html_text = build_cloning_summary_report_html(res, out_dir, lang=lang)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html_text)
    return out_path
