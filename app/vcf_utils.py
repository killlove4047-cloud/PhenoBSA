"""VCF 文件快速体检、多样本列流式抽取与官方标准示例数据生成工具。"""

from __future__ import annotations

import gzip
import math
import os
import random
import re
import shutil
from typing import Any, Optional

_CONTIG_ID_RE = re.compile(r"\bID=([^,>]+)")
_CONTIG_LEN_RE = re.compile(r"\blength=(\d+)")


def open_text_auto(path: str, mode: str = "rt"):
    lower = path.lower()
    if lower.endswith(".gz") or lower.endswith(".bgz"):
        return gzip.open(path, mode, encoding="utf-8", errors="replace")
    return open(path, mode, encoding="utf-8", errors="replace")


def inspect_vcf(vcf_path: str, max_scan_records: int = 250) -> dict[str, Any]:
    """快速体检 VCF / VCF.GZ：解析表头样本列、contig、FORMAT 字段及健康诊断建议。"""
    if not vcf_path or not os.path.isfile(vcf_path):
        raise FileNotFoundError(f"找不到 VCF 文件：{vcf_path}")

    file_size = os.path.getsize(vcf_path)
    contigs: list[dict[str, Any]] = []
    samples: list[str] = []
    has_ann_header = False
    has_header = False

    scanned = 0
    has_gt = False
    has_ad = False
    has_adf = False
    has_adr = False
    has_ann_in_body = False
    n_snps = 0
    n_indels = 0
    n_multiallelic = 0
    seen_chroms: list[str] = []
    seen_chrom_set: set[str] = set()
    sample_dp_preview: list[list[int]] = []

    with open_text_auto(vcf_path, "rt") as fh:
        for raw_line in fh:
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            if line.startswith("##"):
                if line.startswith("##contig="):
                    id_m = _CONTIG_ID_RE.search(line)
                    len_m = _CONTIG_LEN_RE.search(line)
                    if id_m:
                        contigs.append({
                            "id": id_m.group(1),
                            "length": int(len_m.group(1)) if len_m else None,
                        })
                elif line.startswith("##INFO=<ID=ANN,"):
                    has_ann_header = True
                continue

            if line.startswith("#CHROM"):
                has_header = True
                cols = line.split("\t")
                if len(cols) > 9:
                    samples = cols[9:]
                    sample_dp_preview = [[] for _ in samples]
                continue

            if not has_header:
                break

            cols = line.split("\t")
            if len(cols) < 10:
                continue

            scanned += 1
            chrom, _pos, _vid, ref, alt, _qual, _flt, info, fmt = cols[:9]
            if chrom not in seen_chrom_set:
                seen_chrom_set.add(chrom)
                seen_chroms.append(chrom)

            if "," in alt:
                n_multiallelic += 1
            elif len(ref) == 1 and len(alt) == 1:
                n_snps += 1
            else:
                n_indels += 1

            if "ANN=" in info:
                has_ann_in_body = True

            fmt_fields = fmt.split(":")
            if "GT" in fmt_fields:
                has_gt = True
            if "AD" in fmt_fields:
                has_ad = True
                ad_idx = fmt_fields.index("AD")
                for s_i, s_val in enumerate(cols[9 : 9 + len(samples)]):
                    parts = s_val.split(":")
                    if ad_idx < len(parts):
                        ad_nums = parts[ad_idx].split(",")
                        if len(ad_nums) >= 2 and "." not in ad_nums[:2]:
                            try:
                                dp = sum(int(x) for x in ad_nums if x.isdigit())
                                sample_dp_preview[s_i].append(dp)
                            except ValueError:
                                pass
            if "ADF" in fmt_fields:
                has_adf = True
            if "ADR" in fmt_fields:
                has_adr = True

            if scanned >= max_scan_records:
                break

    checks: list[dict[str, str]] = []
    can_run = True

    if not has_header:
        can_run = False
        checks.append({
            "level": "error",
            "title": "缺少标准 #CHROM 表头",
            "detail": "文件不是合法的 VCF 格式，或缺少 #CHROM 列头行。",
        })

    if len(samples) < 2:
        can_run = False
        checks.append({
            "level": "error",
            "title": f"样本列数量不足（当前 {len(samples)} 列）",
            "detail": "MutMap 至少需要 2 个样本列（亲本/野生型池 + 突变体池）。",
        })
    elif len(samples) == 2:
        checks.append({
            "level": "ok",
            "title": f"标准双样本 VCF（{samples[0]} / {samples[1]}）",
            "detail": "可直接确认样本顺序后运行；如果两列顺序相反，可在下方一键互换。",
        })
    else:
        checks.append({
            "level": "warn",
            "title": f"检测到多样本 VCF（共 {len(samples)} 个样本）",
            "detail": "请在下方选择“野生型亲本/WT 池”和“突变体池”对应的两列，运行前将自动提取为标准双样本 VCF。",
        })

    if scanned == 0:
        can_run = False
        checks.append({
            "level": "error",
            "title": "未检测到变异记录",
            "detail": "VCF 正文为空，无法执行分析。",
        })
    else:
        if not has_gt or not has_ad:
            can_run = False
            missing = [f for f, ok in (("GT", has_gt), ("AD", has_ad)) if not ok]
            checks.append({
                "level": "error",
                "title": f"缺少必需 FORMAT 字段：{', '.join(missing)}",
                "detail": "MutMap 计算 SNP-index 需要每个样本包含 GT（基因型）和 AD（等位基因深度）字段。",
            })
        else:
            checks.append({
                "level": "ok",
                "title": "已包含核心 FORMAT 字段（GT、AD）",
                "detail": f"抽检前 {scanned} 条记录：SNP {n_snps} 条，INDEL {n_indels} 条"
                + (f"，多等位 {n_multiallelic} 条（运行时将自动过滤）" if n_multiallelic else "")
                + "。",
            })

        if has_adf and has_adr:
            checks.append({
                "level": "ok",
                "title": "支持链偏好性过滤（含 ADF / ADR）",
                "detail": "标准 MutMap 模式下可启用 -S 链偏好性过滤以减少假阳性。",
            })
        else:
            checks.append({
                "level": "warn",
                "title": "未检测到 ADF / ADR 字段",
                "detail": "不影响运行；标准 MutMap 模式将自动跳过链偏好性过滤（MutMap+ 模式本身不使用该项）。",
            })

    if contigs:
        total_len = sum(c["length"] for c in contigs if c.get("length"))
        checks.append({
            "level": "ok",
            "title": f"已读取 {len(contigs)} 条染色体/Contig 长度信息",
            "detail": f"表头总长度约 {total_len:,} bp，可直接用于曼哈顿图与候选区间坐标定位。",
        })
    else:
        checks.append({
            "level": "warn",
            "title": "表头未声明 ##contig 长度",
            "detail": "仍可运行（将按变异最大位置估算染色体长度），建议配合参考基因组 FASTA 使用。",
        })

    if has_ann_header or has_ann_in_body:
        checks.append({
            "level": "ok",
            "title": "检测到已有功能注释（ANN 字段）",
            "detail": "可直接读取注释，或额外提供 FASTA + GFF3/GTF 重新进行内置注释。",
        })

    sample_stats = []
    for idx, name in enumerate(samples):
        dps = sample_dp_preview[idx] if idx < len(sample_dp_preview) else []
        med_dp = round(sorted(dps)[len(dps) // 2], 1) if dps else None
        sample_stats.append({
            "index": idx,
            "name": name,
            "preview_median_depth": med_dp,
        })

    # 智能猜测默认样本映射（名称里带 bulk / mut 的优先作为 sample2）
    default_s1 = 0
    default_s2 = 1 if len(samples) >= 2 else 0
    if len(samples) >= 2:
        lower_names = [s.lower() for s in samples]
        wt_candidates = [
            i for i, s in enumerate(lower_names)
            if any(k in s for k in ("cultivar", "parent", "wt", "wild", "control"))
            and "mut" not in s
        ]
        mut_candidates = [
            i for i, s in enumerate(lower_names)
            if any(k in s for k in ("mut", "bulk", "pool", "f2"))
            and i not in wt_candidates
        ]
        if wt_candidates:
            default_s1 = wt_candidates[0]
        if mut_candidates:
            default_s2 = mut_candidates[0]
        if default_s1 == default_s2:
            default_s2 = 1 if default_s1 == 0 else 0

    return {
        "path": os.path.abspath(vcf_path),
        "filename": os.path.basename(vcf_path),
        "file_size_bytes": file_size,
        "can_run": can_run,
        "samples": sample_stats,
        "default_sample1_index": default_s1,
        "default_sample2_index": default_s2,
        "contigs": contigs[:100],
        "n_contigs": len(contigs),
        "seen_chroms_preview": seen_chroms[:20],
        "has_gt": has_gt,
        "has_ad": has_ad,
        "has_adf_adr": has_adf and has_adr,
        "has_ann": has_ann_header or has_ann_in_body,
        "scanned_records": scanned,
        "checks": checks,
    }


def prepare_two_sample_vcf(
    src_vcf: str,
    sample1_idx: int,
    sample2_idx: int,
    dst_vcf_gz: str,
) -> tuple[str, bool, str]:
    """
    确保喂给 mutmap.run_plot_pipeline 的 VCF 严格为 2 个样本列：
    第 1 列 = cultivar / wt_bulk，第 2 列 = mutant bulk。

    返回: (实际使用的 VCF 路径, 是否进行了抽取重排, 说明文字)
    """
    if sample1_idx == sample2_idx:
        raise ValueError("亲本/野生型池与突变体池不能选择同一个样本列！")

    samples: list[str] = []
    with open_text_auto(src_vcf, "rt") as fh:
        for line in fh:
            if line.startswith("#CHROM"):
                cols = line.rstrip("\r\n").split("\t")
                samples = cols[9:]
                break

    if len(samples) < 2:
        raise ValueError(f"输入 VCF 仅包含 {len(samples)} 个样本列，至少需要 2 列。")
    if sample1_idx >= len(samples) or sample2_idx >= len(samples):
        raise ValueError(
            f"样本列索引超出范围：共 {len(samples)} 个样本，请求索引 ({sample1_idx}, {sample2_idx})。"
        )

    # 如果本来就是双样本且顺序完全一致，直接原样使用，避免无谓 I/O
    if len(samples) == 2 and sample1_idx == 0 and sample2_idx == 1:
        return src_vcf, False, f"输入已是标准双样本 VCF（{samples[0]} -> {samples[1]}），直接使用原文件。"

    os.makedirs(os.path.dirname(os.path.abspath(dst_vcf_gz)), exist_ok=True)
    kept_lines = 0
    col_s1 = 9 + sample1_idx
    col_s2 = 9 + sample2_idx

    with open_text_auto(src_vcf, "rt") as fin, gzip.open(dst_vcf_gz, "wt", encoding="utf-8", compresslevel=4) as fout:
        for raw_line in fin:
            if raw_line.startswith("##"):
                fout.write(raw_line)
                continue
            if raw_line.startswith("#CHROM"):
                cols = raw_line.rstrip("\r\n").split("\t")
                new_cols = cols[:9] + [cols[col_s1], cols[col_s2]]
                fout.write("\t".join(new_cols) + "\n")
                continue
            cols = raw_line.rstrip("\r\n").split("\t")
            if len(cols) <= max(col_s1, col_s2):
                continue
            new_cols = cols[:9] + [cols[col_s1], cols[col_s2]]
            fout.write("\t".join(new_cols) + "\n")
            kept_lines += 1

    msg = (
        f"已从 {len(samples)} 个样本中流式抽取并重排为标准双样本 VCF："
        f"[{samples[sample1_idx]}]（亲本/WT池）+ [{samples[sample2_idx]}]（突变体池），共 {kept_lines:,} 条变异记录。"
    )
    return dst_vcf_gz, True, msg


def _read_fasta(fasta_path: str) -> dict[str, str]:
    seqs: dict[str, list[str]] = {}
    cur: Optional[str] = None
    with open_text_auto(fasta_path, "rt") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            if s.startswith(">"):
                cur = s[1:].split()[0]
                seqs[cur] = []
            elif cur is not None:
                seqs[cur].append(s.upper())
    return {k: "".join(v) for k, v in seqs.items()}


def _split_strands(rng: random.Random, count: int) -> tuple[int, int]:
    if count <= 0:
        return 0, 0
    fwd = sum(1 for _ in range(count) if rng.random() < 0.5)
    return fwd, count - fwd


def _format_sample(rng: random.Random, ref_cnt: int, alt_cnt: int) -> str:
    tot = ref_cnt + alt_cnt
    if tot == 0:
        return "./.:0,0:0,0:0,0"
    frac = alt_cnt / tot
    if frac < 0.15:
        gt = "0/0"
    elif frac > 0.85:
        gt = "1/1"
    else:
        gt = "0/1"
    rf, rr = _split_strands(rng, ref_cnt)
    af, ar = _split_strands(rng, alt_cnt)
    return f"{gt}:{ref_cnt},{alt_cnt}:{rf},{af}:{rr},{ar}"


def ensure_demo_dataset(sample_dir: str, mutmap_example_dir: str) -> dict[str, Any]:
    """
    基于 MutMap 官方示例参考基因组与 GFF3，自动构建两份高质量演示 VCF：
    1) 标准 MutMap（特意含 3 个样本列以演示多样本自动抽取功能）
    2) MutMap+（WT_F2_Bulk vs Mutant_F2_Bulk）
    """
    os.makedirs(sample_dir, exist_ok=True)
    ref_dst = os.path.join(sample_dir, "mutmap_ref.fasta")
    gff_dst = os.path.join(sample_dir, "mutmap_genes.gff3")
    vcf_std = os.path.join(sample_dir, "demo_mutmap_3samples.vcf.gz")
    vcf_plus = os.path.join(sample_dir, "demo_mutmap_plus.vcf.gz")
    vcf_rice_pheno = os.path.join(sample_dir, "demo_rice_cloned_pheno.vcf.gz")

    ref_src = os.path.join(mutmap_example_dir, "mutmap_ref.fasta")
    gff_src = os.path.join(mutmap_example_dir, "mutmap_genes.gff3")
    if not os.path.isfile(ref_dst) and os.path.isfile(ref_src):
        shutil.copy2(ref_src, ref_dst)
    if not os.path.isfile(gff_dst) and os.path.isfile(gff_src):
        shutil.copy2(gff_src, gff_dst)

    # 额外构建水稻真实克隆基因表型示范 VCF（涵盖 MSU LOC_Os 与 RAP-DB Os03g 编号，1 秒演示 FunRiceGenes + Oryzabase 联动）
    if not os.path.isfile(vcf_rice_pheno):
        _write_rice_cloned_pheno_demo_vcf(vcf_rice_pheno)

    if os.path.isfile(vcf_std) and os.path.isfile(vcf_plus):
        return {
            "mutmap": {
                "name": "官方示例：标准 MutMap（3 样本 VCF，chr1 含 Gene01 因果突变）",
                "mode": "mutmap",
                "vcf_path": vcf_std,
                "ref_path": ref_dst,
                "gff_path": gff_dst,
                "n_bulk": 20,
                "sample1_index": 0,
                "sample2_index": 1,
                "include_indel": True,
            },
            "mutmap_plus": {
                "name": "官方示例：MutMap+ 双混池（WT 池 vs 突变池 ΔSNP-index）",
                "mode": "mutmap_plus",
                "vcf_path": vcf_plus,
                "ref_path": ref_dst,
                "gff_path": gff_dst,
                "n_bulk": 20,
                "n_wt_bulk": 20,
                "sample1_index": 0,
                "sample2_index": 1,
                "include_indel": True,
            },
            "rice_cloned_pheno": {
                "name": "水稻克隆基因型-表型示范（NIP 野生型 vs 矮秆大粒糯稻改良株系）",
                "mode": "compare",
                "compare_input_mode": "joint_vcf",
                "vcf_path": vcf_rice_pheno,
                "ref_path": "",
                "gff_path": "",
                "sample1_index": 0,
                "sample2_index": 1,
                "include_indel": True,
            },
        }

    contigs = _read_fasta(ref_dst)
    alt_map = {"A": "G", "C": "T", "G": "A", "T": "C"}
    rng = random.Random(2026)

    header_lines = [
        "##fileformat=VCFv4.2",
        "##source=MutMapVCFStudioDemo",
        '##INFO=<ID=MQ,Number=1,Type=Float,Description="RMS Mapping Quality">',
        '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
        '##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Allelic depths for the ref and alt alleles">',
        '##FORMAT=<ID=ADF,Number=R,Type=Integer,Description="Allelic depths on the forward strand">',
        '##FORMAT=<ID=ADR,Number=R,Type=Integer,Description="Allelic depths on the reverse strand">',
    ]
    for cname, seq in contigs.items():
        header_lines.append(f"##contig=<ID={cname},length={len(seq)}>")

    def _build_sites():
        records = []
        # 1) chr1 Gene01 内部植入真实因果位点（与官方 mutmap_genes.gff3 完全对齐）
        c1 = contigs["chr1"]
        # 80000: ATG -> GTG (start_lost, HIGH), Cultivar 0/0, Bulk 1.0
        records.append(("chr1", 80000, c1[79999], "G", False, 0.99, 0.02))
        # 80500: ATA -> ATG 反转位点 (Cultivar 1/1 -> Bulk 0/0, missense_variant, MODERATE)
        records.append(("chr1", 80500, c1[80499], "G", True, 0.99, 0.02))
        # 81500: 1bp deletion inside CDS (frameshift_variant, HIGH)
        del_ref = c1[81499:81501]
        del_alt = c1[81499]
        records.append(("chr1", 81500, del_ref, del_alt, False, 0.98, 0.03))

        # 2) chr1 连锁高斯峰背景 SNP（每 600 bp 一个，便于平滑曲线非常美观）
        for idx, pos1 in enumerate(range(600, len(c1) - 400, 600)):
            if 79700 <= pos1 <= 81900:
                continue
            ref_b = c1[pos1 - 1]
            if ref_b not in alt_map:
                continue
            alt_b = alt_map[ref_b]
            peak = math.exp(-0.5 * ((pos1 - 80000.0) / 18000.0) ** 2)
            p_mut = min(0.99, max(0.05, 0.48 + 0.50 * peak + rng.gauss(0, 0.06)))
            p_wt = min(0.95, max(0.05, 0.50 - 0.18 * peak + rng.gauss(0, 0.07)))
            is_rev = (idx % 5 == 0)
            records.append(("chr1", pos1, ref_b, alt_b, is_rev, p_mut, p_wt))

        # 3) chr2 与 chr3 中性分离背景 SNP（无显著连锁峰）
        for cname, step_bp in (("chr2", 700), ("chr3", 500)):
            seq = contigs[cname]
            for idx, pos1 in enumerate(range(500, len(seq) - 300, step_bp)):
                ref_b = seq[pos1 - 1]
                if ref_b not in alt_map:
                    continue
                alt_b = alt_map[ref_b]
                p_mut = min(0.92, max(0.08, rng.gauss(0.49, 0.10)))
                p_wt = min(0.92, max(0.08, rng.gauss(0.50, 0.10)))
                is_rev = (idx % 4 == 0)
                records.append((cname, pos1, ref_b, alt_b, is_rev, p_mut, p_wt))

        # 排序
        chrom_order = {c: i for i, c in enumerate(contigs.keys())}
        records.sort(key=lambda r: (chrom_order.get(r[0], 99), r[1]))
        return records

    sites = _build_sites()

    # 写出标准 MutMap 3 样本 VCF（含 1 个干扰对照组，专门展示多样本抽取能力）
    with gzip.open(vcf_std, "wt", encoding="utf-8", compresslevel=6) as fh:
        for hl in header_lines:
            fh.write(hl + "\n")
        fh.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tWT_Cultivar\tMutant_F2_Bulk\tExtra_Line_Control\n")
        for chrom, pos1, ref_s, alt_s, is_rev, p_mut, _p_wt in sites:
            dp_c = rng.randint(18, 42)
            dp_b = rng.randint(22, 50)
            dp_e = rng.randint(15, 35)
            if not is_rev:
                c_str = _format_sample(rng, dp_c, 0)
                b_alt = int(round(dp_b * p_mut))
                b_str = _format_sample(rng, dp_b - b_alt, b_alt)
            else:
                # 亲本为 1/1，突变体池携带 ref 等位基因（反转极化）
                c_str = _format_sample(rng, 0, dp_c)
                b_ref = int(round(dp_b * p_mut))
                b_str = _format_sample(rng, b_ref, dp_b - b_ref)
            e_alt = rng.randint(0, dp_e)
            e_str = _format_sample(rng, dp_e - e_alt, e_alt)
            fh.write(
                f"{chrom}\t{pos1}\t.\t{ref_s}\t{alt_s}\t99\tPASS\tMQ=60\tGT:AD:ADF:ADR\t{c_str}\t{b_str}\t{e_str}\n"
            )

    # 写出 MutMap+ 双混池 VCF（WT_F2_Bulk vs Mutant_F2_Bulk）
    with gzip.open(vcf_plus, "wt", encoding="utf-8", compresslevel=6) as fh:
        for hl in header_lines:
            fh.write(hl + "\n")
        fh.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tWT_F2_Bulk\tMutant_F2_Bulk\n")
        for chrom, pos1, ref_s, alt_s, _is_rev, p_mut, p_wt in sites:
            dp_w = rng.randint(22, 48)
            dp_m = rng.randint(22, 48)
            # 在 MutMap+ 中，突变峰处 mutant alt 频率趋近 1.0，WT 混池趋近 0.33（或更低）
            w_alt = int(round(dp_w * p_wt))
            m_alt = int(round(dp_m * p_mut))
            w_str = _format_sample(rng, dp_w - w_alt, w_alt)
            m_str = _format_sample(rng, dp_m - m_alt, m_alt)
            fh.write(
                f"{chrom}\t{pos1}\t.\t{ref_s}\t{alt_s}\t99\tPASS\tMQ=60\tGT:AD:ADF:ADR\t{w_str}\t{m_str}\n"
            )

    return ensure_demo_dataset(sample_dir, mutmap_example_dir)


def _write_rice_cloned_pheno_demo_vcf(out_vcf_gz: str) -> None:
    """生成带标准 INFO/ANN 注释的水稻明星克隆基因对比示范 VCF（无需大体积参考基因组即可秒验基因型-表型全貌）。"""
    rows = [
        # (chrom, pos, ref, alt, wt_gt, wt_ad, wt_dp, mat_gt, mat_ad, mat_dp, eff, imp, gname, gid, hgvs_c, hgvs_p)
        ("Chr1", 38383485, "C", "T", "0/0", "32,0", 32, "1/1", "0,38", 38, "stop_gained", "HIGH", "LOC_Os01g66100", "LOC_Os01g66100", "c.628C>T", "p.Gln210*"),
        ("Chr2", 8117420, "AG", "A", "0/0", "29,0", 29, "1/1", "0,34", 34, "frameshift_variant", "HIGH", "LOC_Os02g14720", "LOC_Os02g14720", "c.316delG", "p.Ala106fs"),
        ("Chr3", 16733441, "C", "A", "0/0", "35,0", 35, "1/1", "0,41", 41, "stop_gained", "HIGH", "Os03g0407400", "Os03g0407400", "c.165C>A", "p.Cys55*"),
        ("Chr6", 1765761, "G", "T", "0/0", "30,0", 30, "1/1", "0,36", 36, "splice_donor_variant", "HIGH", "LOC_Os06g04200", "LOC_Os06g04200", "c.1+1G>T", ""),
        ("Chr9", 16412055, "G", "A", "0/0", "28,0", 28, "1/1", "0,33", 33, "missense_variant", "MODERATE", "LOC_Os09g26999", "LOC_Os09g26999", "c.421G>A", "p.Gly141Arg"),
        ("Chr4", 31214280, "A", "G", "0/0", "26,0", 26, "1/1", "0,31", 31, "missense_variant", "MODERATE", "LOC_Os04g52479", "LOC_Os04g52479", "c.698A>G", "p.His233Arg"),
        ("Chr6", 9337215, "C", "T", "0/0", "31,0", 31, "0/1", "16,18", 34, "missense_variant", "MODERATE", "LOC_Os06g16370", "LOC_Os06g16370", "c.512C>T", "p.Thr171Ile"),
        ("Chr11", 21275120, "T", "C", "0/0", "27,0", 27, "1/1", "0,30", 30, "missense_variant", "MODERATE", "LOC_Os11g35500", "LOC_Os11g35500", "c.1489T>C", "p.Ser497Pro"),
        ("Chr8", 25277890, "G", "A", "0/0", "34,0", 34, "0/1", "17,15", 32, "missense_variant", "MODERATE", "LOC_Os08g39890", "LOC_Os08g39890", "c.470G>A", "p.Arg157His"),
        ("Chr6", 24367810, "C", "T", "0/0", "25,0", 25, "1/1", "0,29", 29, "synonymous_variant", "LOW", "LOC_Os06g40780", "LOC_Os06g40780", "c.294C>T", "p.Gly98Gly"),
        ("Chr7", 27721150, "G", "A", "0/0", "33,0", 33, "0/1", "15,17", 32, "missense_variant", "MODERATE", "LOC_Os07g46460", "LOC_Os07g46460", "c.902G>A", "p.Arg301Gln"),
        # 2 个野生型与材料共有背景位点（测试自动剔除共有多态性）
        ("Chr1", 1020050, "A", "G", "1/1", "0,30", 30, "1/1", "0,32", 32, "synonymous_variant", "LOW", "LOC_Os01g02600", "LOC_Os01g02600", "c.120A>G", "p.Leu40Leu"),
        ("Chr2", 5200100, "C", "T", "1/1", "0,28", 28, "1/1", "0,31", 31, "intron_variant", "MODIFIER", "LOC_Os02g09500", "LOC_Os02g09500", "c.210+45C>T", ""),
    ]
    with gzip.open(out_vcf_gz, "wt", encoding="utf-8", compresslevel=6) as fh:
        fh.write("##fileformat=VCFv4.2\n")
        fh.write("##source=MutMapStudioRiceClonedPhenoDemo\n")
        fh.write('##INFO=<ID=ANN,Number=.,Type=String,Description="Functional annotations: \'Allele | Annotation | Annotation_Impact | Gene_Name | Gene_ID | Feature_Type | Feature_ID | Transcript_BioType | Rank | HGVS.c | HGVS.p\'">\n')
        fh.write('##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">\n')
        fh.write('##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Allelic depths">\n')
        fh.write('##FORMAT=<ID=DP,Number=1,Type=Integer,Description="Read depth">\n')
        for ci in range(1, 13):
            fh.write(f"##contig=<ID=Chr{ci},length=43270923>\n")
        fh.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tNIP_WildType\tElite_Mutant_Line\n")
        for chrom, pos, ref, alt, wgt, wad, wdp, mgt, mad, mdp, eff, imp, gname, gid, hc, hp in rows:
            ann = f"{alt}|{eff}|{imp}|{gname}|{gid}|transcript|{gid}.1|protein_coding|1/3|{hc}|{hp}|||||"
            fh.write(f"{chrom}\t{pos}\t.\t{ref}\t{alt}\t99\tPASS\tANN={ann}\tGT:AD:DP\t{wgt}:{wad}:{wdp}\t{mgt}:{mad}:{mdp}\n")
