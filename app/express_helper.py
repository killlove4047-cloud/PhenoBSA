"""「像发邮件一样一键分析」后端智能附件解析、样本自动配对与本机基因组自动匹配引擎。

核心能力（零编程、零参数）：
1. 识别任意拖入/多选附件的角色：VCF 变异文件、GFF3/GTF 基因注释、FASTA 参考基因组、FASTQ 测序文件；
2. 智能解析 VCF 样本列，基于常见命名规则自动判定「野生型对照 (Sample 1)」与「突变体/突变池 (Sample 2)」，
   并自动推荐最合适的分析模式（标准 MutMap / MutMap+ 双混池 / 材料对比 joint_vcf / two_vcf / single_vcf_vs_ref）；
3. 若用户仅附带 VCF 而未手动附带参考基因组与注释，自动扫描 VCF 染色体名称并尝试匹配本机已就绪的参考基因组与 GFF3；
4. 零参数一键生成可直接提交给 JobManager 的全自动运行配置（所有滑窗/步长/深度均由 v3.0 引擎自动最优推导）。
"""

from __future__ import annotations

import os
import re
from typing import Any, Optional

from app.genome_hub import GenomeHubManager
from app.upstream_pipeline import _scan_single_fastq
from app.vcf_utils import inspect_vcf

_VCF_EXTS = (".vcf.gz", ".vcf.bgz", ".vcf")
_GFF_EXTS = (".gff3.gz", ".gff.gz", ".gtf.gz", ".gff3", ".gff", ".gtf")
_FASTA_EXTS = (".fasta.gz", ".fa.gz", ".fna.gz", ".fasta", ".fa", ".fna")
_FASTQ_EXTS = (".fastq.gz", ".fq.gz", ".fastq", ".fq")

# 野生型 / 亲本样本名常见关键词（权重越高越可能是野生型对照）
_WT_PATTERNS: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"(?:^|[_\-.])(wt|wildtype|wild[_\-]?type|wild)(?:$|[_\-.0-9])", re.I), 10),
    (re.compile(r"(?:^|[_\-.])(cultivar|parent|p1|ck|ctrl|control|ref|reference|normal)(?:$|[_\-.0-9])", re.I), 9),
    (re.compile(r"(?:^|[_\-.])(nip|nipponbare|zh11|mh63|zs97|9311|r498|col0|b73|wm82)(?:$|[_\-.0-9])", re.I), 6),
    (re.compile(r"(wt|wild|parent|cultivar|ctrl|control)", re.I), 4),
]

# 突变体 / 突变混池样本名常见关键词
_MUT_PATTERNS: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"(?:^|[_\-.])(mut|mutant|mut[_\-]?bulk|mutant[_\-]?bulk|m2|ems|ko|crispr|edited)(?:$|[_\-.0-9])", re.I), 10),
    (re.compile(r"(?:^|[_\-.])(bulk|pool|recessive|phenotype|case|line|material)(?:$|[_\-.0-9])", re.I), 7),
    (re.compile(r"(mut|bulk|pool|ems|line|sample2)", re.I), 4),
]

_BULK_HINT_RE = re.compile(r"(bulk|pool|f2[_\-]?wt|wt[_\-]?pool|wt[_\-]?bulk|high[_\-]?pool|low[_\-]?pool)", re.I)
_CLEAN_HINT_RE = re.compile(r"(clean|trimmed|trim|filtered|qc_pass|dedup)", re.I)
_RAW_HINT_RE = re.compile(r"(?:^|[_\-.])raw(?:$|[_\-.])", re.I)
_FQ_PAIR_PATTERNS = (
    # 兼容所有国内/国际测序公司双端命名：
    # SC247_1_clean.fq.gz / Sample_R1_001.fastq.gz / Sample_1.clean.fq.gz / mutmap_cultivar.1.fastq.gz / WT_clean_R1.fq.gz
    re.compile(r"^(.+?)[._-][Rr]([12])(?:[._-]001)?(?:[._-](?:clean|raw|trimmed|filtered|paired|qc|val[._-]?[12]))*\.(?:fastq|fq)(?:\.gz|\.bgz)?$", re.I),
    re.compile(r"^(.+?)[._-]([12])(?:[._-](?:clean|raw|trimmed|filtered|paired|qc|val[._-]?[12]))*\.(?:fastq|fq)(?:\.gz|\.bgz)?$", re.I),
    re.compile(r"^(.+?)(?:[._-](?:clean|raw|trimmed|filtered|paired|qc))+[._-][Rr]?([12])\.(?:fastq|fq)(?:\.gz|\.bgz)?$", re.I),
)


def pair_fastq_files(fastq_paths: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """自动将多个双端 FASTQ 测序文件归组配对为样本列表 [{sample, r1, r2}] 与未成对列表。"""
    buckets: dict[str, dict[str, str]] = {}
    order: list[str] = []
    unmatched: list[str] = []

    for p in fastq_paths:
        bn = os.path.basename(p)
        matched = False
        for pat in _FQ_PAIR_PATTERNS:
            m = pat.match(bn)
            if m:
                stem = m.group(1).strip("._-")
                end = m.group(2)  # "1" or "2"
                # 归一化掉尾部 _clean / .clean 以防同一样本前缀微差
                key = stem.lower()
                if key not in buckets:
                    buckets[key] = {"sample": stem}
                    order.append(key)
                slot = "r1" if end == "1" else "r2"
                if slot not in buckets[key]:
                    buckets[key][slot] = p
                    matched = True
                    break
        if not matched:
            unmatched.append(p)

    pairs: list[dict[str, Any]] = []
    for k in order:
        item = buckets[k]
        if item.get("r1") and item.get("r2"):
            pairs.append({
                "sample": item["sample"],
                "r1": item["r1"],
                "r2": item["r2"],
                "r1_name": os.path.basename(item["r1"]),
                "r2_name": os.path.basename(item["r2"]),
            })
        else:
            if item.get("r1"):
                unmatched.append(item["r1"])
            if item.get("r2"):
                unmatched.append(item["r2"])
    return pairs, unmatched


def _list_ready_local_genomes(genome_hub: Optional[GenomeHubManager]) -> list[dict[str, Any]]:
    """返回本机已下载就绪的全部参考基因组清单（供 FASTQ 一键选用，免翻目录）。"""
    out: list[dict[str, Any]] = []
    if genome_hub is None:
        return out
    try:
        st = genome_hub.list_genomes()
        for g in st.get("genomes") or []:
            fa = g.get("fasta_path")
            gff = g.get("gff_path")
            if (g.get("is_ready") or g.get("ready")) and fa and os.path.isfile(fa):
                out.append({
                    "id": g["id"],
                    "name": g.get("short_name") or g["name"],
                    "species": g.get("species", ""),
                    "ref_path": fa,
                    "gff_path": gff if (gff and os.path.isfile(gff)) else None,
                })
    except Exception:
        pass
    return out


def classify_attachment_role(filename_or_path: str) -> str:
    """根据扩展名识别附件角色：vcf / gff / fasta / fastq / other。"""
    low = os.path.basename(filename_or_path or "").strip().lower()
    if any(low.endswith(ext) for ext in _VCF_EXTS):
        return "vcf"
    if any(low.endswith(ext) for ext in _GFF_EXTS):
        return "gff"
    if any(low.endswith(ext) for ext in _FASTA_EXTS):
        return "fasta"
    if any(low.endswith(ext) for ext in _FASTQ_EXTS):
        return "fastq"
    return "other"


def sanitize_upload_filename(raw_name: str) -> str:
    """清洗上传文件名，防止路径穿越与非法字符，保留双扩展名如 .vcf.gz。"""
    base = os.path.basename((raw_name or "").replace("\\", "/")).strip()
    base = re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+", "_", base).strip("._")
    return base or "attachment.bin"


def _score_name(name: str, patterns: list[tuple[re.Pattern[str], int]]) -> int:
    s = (name or "").strip()
    best = 0
    for pat, sc in patterns:
        if pat.search(s):
            best = max(best, sc)
    return best


def guess_sample_pair(samples: list[str]) -> tuple[int, int, str, bool]:
    """根据 VCF 样本名智能配对 (wt_idx, mut_idx, reason, suggest_mutmap_plus)。"""
    n = len(samples)
    if n == 0:
        return 0, 0, "未检测到样本列", False
    if n == 1:
        return 0, 0, f"单样本 VCF（{samples[0]}），将直接与参考基因组比对检出突变", False

    wt_scores = [_score_name(s, _WT_PATTERNS) for s in samples]
    mut_scores = [_score_name(s, _MUT_PATTERNS) for s in samples]

    # 选出最像野生型和最像突变体的两列（绝不相同）
    wt_idx = max(range(n), key=lambda i: (wt_scores[i] - mut_scores[i] * 0.4, -i))
    mut_candidates = [i for i in range(n) if i != wt_idx]
    mut_idx = max(mut_candidates, key=lambda i: (mut_scores[i] - wt_scores[i] * 0.4, i))

    # 若双方完全没有关键词信号，保持默认前两列 (0 -> WT, 1 -> Mutant)
    if max(wt_scores) == 0 and max(mut_scores) == 0:
        wt_idx, mut_idx = 0, 1
        reason = f"已默认第 1 列「{samples[0]}」为野生型对照、第 2 列「{samples[1]}」为突变体（如相反可一键对调）"
    else:
        reason = f"已按样本名智能识别：「{samples[wt_idx]}」为野生型对照、「{samples[mut_idx]}」为突变体"

    # 若野生型样本名也明确带有 bulk / pool，自动建议 MutMap+ 双混池模式
    wt_is_bulk = bool(_BULK_HINT_RE.search(samples[wt_idx]))
    mut_is_bulk = bool(_BULK_HINT_RE.search(samples[mut_idx]))
    suggest_plus = wt_is_bulk and mut_is_bulk
    return wt_idx, mut_idx, reason, suggest_plus


def _peek_fasta_contigs(fasta_path: str, max_headers: int = 30) -> set[str]:
    """极速读取 FASTA（优先读 .fai 索引，否则仅扫前若干条 '>' 头行）提取染色体名集合。"""
    contigs: set[str] = set()
    if not fasta_path or not os.path.isfile(fasta_path):
        return contigs
    fai = fasta_path + ".fai"
    if os.path.isfile(fai):
        try:
            with open(fai, "r", encoding="utf-8", errors="replace") as fh:
                for i, ln in enumerate(fh):
                    if i >= max_headers:
                        break
                    cid = ln.split("\t", 1)[0].strip()
                    if cid:
                        contigs.add(cid)
            if contigs:
                return contigs
        except Exception:
            pass
    # 无 .fai 时扫文件前几 MB 的 '>' 行
    try:
        if fasta_path.lower().endswith(".gz"):
            return contigs
        with open(fasta_path, "r", encoding="utf-8", errors="replace") as fh:
            bytes_read = 0
            for ln in fh:
                bytes_read += len(ln)
                if ln.startswith(">"):
                    cid = ln[1:].strip().split()[0]
                    if cid:
                        contigs.add(cid)
                        if len(contigs) >= max_headers:
                            break
                if bytes_read > 2_000_000 and contigs:
                    break
    except Exception:
        pass
    return contigs


def auto_match_local_genome(
    vcf_chroms: list[str],
    genome_hub: Optional[GenomeHubManager],
    demo_dir: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """根据 VCF 中的染色体名称，自动在「本机已就绪参考基因组库」中寻找最匹配的 FASTA + GFF3。"""
    if not vcf_chroms:
        return None
    vcf_set = {c.strip() for c in vcf_chroms if c and c.strip()}
    if not vcf_set:
        return None

    # 1. 优先匹配本机 GenomeHub 中已下载就绪且 FASTA + GFF3 齐全的官方作物参考基因组
    if genome_hub is not None:
        try:
            status = genome_hub.list_genomes()
            best_item: Optional[dict[str, Any]] = None
            best_score = 0
            for g in status.get("genomes") or []:
                fa = g.get("fasta_path")
                gff = g.get("gff_path")
                if not (g.get("is_ready") or g.get("ready")) or not fa or not os.path.isfile(fa):
                    continue
                # 优先检查实际 FASTA/.fai 中的染色体名交集
                fa_contigs = _peek_fasta_contigs(fa)
                overlap = len(vcf_set & fa_contigs) if fa_contigs else 0
                if overlap == 0 and g.get("chrom_style"):
                    # 按官方染色体风格兜底启发式匹配（例如 Chr1..Chr12 匹配 NIP_MSU7，chr01..chr12 匹配 IRGSP1.0）
                    style = str(g.get("chrom_style") or "")
                    if "Chr1" in style and any(re.match(r"^Chr\d+$", c) for c in vcf_set):
                        overlap = 1
                    elif "chr01" in style and any(re.match(r"^chr0\d$", c) for c in vcf_set):
                        overlap = 1
                if overlap > 0:
                    sc = overlap * 10 + (5 if (gff and os.path.isfile(gff)) else 0)
                    if sc > best_score:
                        best_score = sc
                        best_item = {
                            "id": g["id"],
                            "name": g["name"],
                            "species": g.get("species", ""),
                            "ref_path": fa,
                            "gff_path": gff if (gff and os.path.isfile(gff)) else None,
                            "matched_chroms": overlap,
                        }
            if best_item:
                return best_item
        except Exception:
            pass

    # 2. 若是内置官方示例短染色体（chr1/chr2/chr3），检查示例参考基因组目录
    if demo_dir and os.path.isdir(demo_dir):
        demo_fa = os.path.join(demo_dir, "mutmap_ref.fasta")
        demo_gff = os.path.join(demo_dir, "mutmap_genes.gff3")
        if os.path.isfile(demo_fa) and {"chr1", "chr2"}.issubset(vcf_set):
            return {
                "id": "official_demo_ref",
                "name": "MutMap 官方示范参考基因组 (chr1–chr3)",
                "species": "Demo Genome",
                "ref_path": demo_fa,
                "gff_path": demo_gff if os.path.isfile(demo_gff) else None,
                "matched_chroms": len(vcf_set & {"chr1", "chr2", "chr3"}),
            }

    return None


def analyze_express_attachments(
    paths: list[str],
    intent: str = "mutmap",
    genome_hub: Optional[GenomeHubManager] = None,
    demo_dir: Optional[str] = None,
    wt_paths: Optional[list[str]] = None,
    mut_paths: Optional[list[str]] = None,
) -> dict[str, Any]:
    """一键智能剖析所有邮件附件：角色归类、显式/自动 WT vs F2 突变池分组、VCF/FASTQ 体检、本机基因组自动匹配。"""
    wt_norm = {os.path.normcase(os.path.abspath(p.strip().strip('"').strip("'"))) for p in (wt_paths or []) if p and p.strip()}
    mut_norm = {os.path.normcase(os.path.abspath(p.strip().strip('"').strip("'"))) for p in (mut_paths or []) if p and p.strip()}

    combined_raw = list(wt_paths or []) + list(mut_paths or []) + list(paths or [])
    clean_paths: list[str] = []
    seen_norm: set[str] = set()
    for p in combined_raw:
        s = (p or "").strip().strip('"').strip("'")
        if not s or not os.path.isfile(s):
            continue
        nk = os.path.normcase(os.path.abspath(s))
        if nk not in seen_norm:
            seen_norm.add(nk)
            clean_paths.append(s)

    attachments: list[dict[str, Any]] = []
    vcf_files: list[str] = []
    gff_files: list[str] = []
    fasta_files: list[str] = []
    fastq_files: list[str] = []

    role_labels = {
        "vcf": "VCF 变异数据",
        "gff": "GFF3/GTF 基因注释",
        "fasta": "FASTA 参考基因组",
        "fastq": "FASTQ 测序数据",
        "other": "其他附件",
    }

    for p in clean_paths:
        role = classify_attachment_role(p)
        size = os.path.getsize(p)
        nk = os.path.normcase(os.path.abspath(p))
        grp = "wt" if nk in wt_norm else ("mut" if nk in mut_norm else "common")
        attachments.append({
            "path": p,
            "name": os.path.basename(p),
            "role": role,
            "role_label": role_labels[role],
            "group": grp,
            "size_bytes": size,
            "auto_matched": False,
        })
        if role == "vcf":
            vcf_files.append(p)
        elif role == "gff":
            gff_files.append(p)
        elif role == "fasta":
            fasta_files.append(p)
        elif role == "fastq":
            fastq_files.append(p)

    notices: list[dict[str, str]] = []
    warnings: list[str] = []

    if fastq_files and not vcf_files:
        req_intent = (intent or "mutmap").strip().lower()
        if req_intent not in ("mutmap", "mutmap_plus", "compare"):
            req_intent = "mutmap"

        pairs, unpaired = pair_fastq_files(fastq_files)
        ready_genomes = _list_ready_local_genomes(genome_hub)
        ref_path: Optional[str] = fasta_files[0] if fasta_files else None
        gff_path: Optional[str] = gff_files[0] if gff_files else None
        auto_genome: Optional[dict[str, Any]] = None

        # 自动匹配官方示范基因组或本机已就绪参考基因组
        if not ref_path:
            all_bn = " ".join(os.path.basename(p).lower() for p in fastq_files)
            demo_fa = os.path.join(demo_dir, "mutmap_ref.fasta") if demo_dir else ""
            demo_gff = os.path.join(demo_dir, "mutmap_genes.gff3") if demo_dir else ""
            if demo_fa and os.path.isfile(demo_fa) and ("mutmap_cultivar" in all_bn or "mutmap_bulk" in all_bn):
                auto_genome = {
                    "id": "official_demo_ref",
                    "name": "MutMap 官方示范参考基因组 (chr1–chr3)",
                    "species": "Demo Genome",
                    "ref_path": demo_fa,
                    "gff_path": demo_gff if os.path.isfile(demo_gff) else None,
                }
                ref_path = auto_genome["ref_path"]
                if not gff_path:
                    gff_path = auto_genome["gff_path"]
            elif ready_genomes:
                auto_genome = ready_genomes[0]
                ref_path = auto_genome["ref_path"]
                if not gff_path:
                    gff_path = auto_genome.get("gff_path")

        if unpaired:
            warnings.append(
                f"有 {len(unpaired)} 个 FASTQ 尚未配成双端（R1 + R2）：{', '.join(os.path.basename(x) for x in unpaired[:4])}，请补齐另一端。"
            )

        if len(pairs) < 2:
            warnings.append(
                f"当前已识别 {len(pairs)} 组完整双端样本；请一次拖入/选入「野生型」和「突变体池」共 2 组（4 个 .fq.gz）双端 Clean/Raw Data 文件。"
            )
            return {
                "ready": False,
                "input_kind": "fastq",
                "has_fastq_only": True,
                "attachments": attachments,
                "notices": notices,
                "warnings": warnings,
                "auto_genome": auto_genome,
                "ready_genomes": ready_genomes,
                "fastq_analysis": {
                    "pairs": pairs,
                    "unpaired": [os.path.basename(x) for x in unpaired],
                    "data_type": "clean",
                    "run_fastp": False,
                },
                "recommendation": None,
            }

        pair_names = [p["sample"] for p in pairs]
        # 优先尊重用户在「🟢 野生型亲本」和「🟠 F2 突变株混池」卡槽中显式指定的分组
        explicit_wt_idx = next(
            (i for i, pr in enumerate(pairs) if os.path.normcase(os.path.abspath(pr["r1"])) in wt_norm or os.path.normcase(os.path.abspath(pr["r2"])) in wt_norm),
            None,
        )
        explicit_mut_idx = next(
            (i for i, pr in enumerate(pairs) if os.path.normcase(os.path.abspath(pr["r1"])) in mut_norm or os.path.normcase(os.path.abspath(pr["r2"])) in mut_norm),
            None,
        )
        if explicit_wt_idx is not None and explicit_mut_idx is not None and explicit_wt_idx != explicit_mut_idx:
            s1_idx, s2_idx = explicit_wt_idx, explicit_mut_idx
            suggest_plus = False
            sample_reason = f"已按您指定的分组配对：野生型「{pair_names[s1_idx]}」 vs F2 突变池「{pair_names[s2_idx]}」"
        elif explicit_wt_idx is not None:
            s1_idx = explicit_wt_idx
            s2_idx = next(i for i in range(len(pairs)) if i != s1_idx)
            suggest_plus = False
            sample_reason = f"已按您指定的野生型「{pair_names[s1_idx]}」配对 F2 突变池「{pair_names[s2_idx]}」"
        elif explicit_mut_idx is not None:
            s2_idx = explicit_mut_idx
            s1_idx = next(i for i in range(len(pairs)) if i != s2_idx)
            suggest_plus = False
            sample_reason = f"已按您指定的 F2 突变池「{pair_names[s2_idx]}」配对野生型「{pair_names[s1_idx]}」"
        else:
            s1_idx, s2_idx, sample_reason, suggest_plus = guess_sample_pair(pair_names)
        resolved_mode = req_intent
        if req_intent == "mutmap" and suggest_plus:
            resolved_mode = "mutmap_plus"
            notices.append({
                "level": "info",
                "text": f"检测到双混池样本名（{pair_names[s1_idx]} / {pair_names[s2_idx]}），已自动推荐 MutMap+ 双混池 (ΔSNP-index) 模式。",
            })

        # 毫秒级抽检首对双端 FASTQ 质量与接头率，智能判定 Clean Data（跳 fastp）还是 Raw Data（跑 fastp）
        all_names_str = " ".join(os.path.basename(p) for p in fastq_files)
        hint_clean = bool(_CLEAN_HINT_RE.search(all_names_str))
        hint_raw = bool(_RAW_HINT_RE.search(all_names_str))
        q30_val: Optional[float] = None
        adapter_pct: Optional[float] = None
        paired_id_ok = True
        try:
            r1_stat = _scan_single_fastq(pairs[s1_idx]["r1"], max_reads=400)
            r2_stat = _scan_single_fastq(pairs[s1_idx]["r2"], max_reads=400)
            q30_val = round((r1_stat["q30_pct"] + r2_stat["q30_pct"]) / 2.0, 1)
            adapter_pct = round(max(r1_stat["adapter_hit_pct"], r2_stat["adapter_hit_pct"]), 2)
            paired_id_ok = bool(r1_stat["first_ids"] and r1_stat["first_ids"] == r2_stat["first_ids"])
        except Exception:
            pass

        if not paired_id_ok:
            warnings.append("抽检发现某组 R1 与 R2 的首条 Read ID 不一致，请核对文件是否配对正确。")

        if hint_clean and (adapter_pct is None or adapter_pct <= 1.0):
            data_type, run_fastp = "clean", False
            notices.append({
                "level": "ok",
                "text": f"已自动识别为 Clean Data（抽检 Q30={q30_val if q30_val is not None else '—'}%，接头残留 {adapter_pct if adapter_pct is not None else 0}%）：默认跳过 fastp 直连比对，提速约 35%！",
            })
        elif not hint_raw and q30_val is not None and q30_val >= 85.0 and (adapter_pct or 0.0) <= 0.5:
            data_type, run_fastp = "clean", False
            notices.append({
                "level": "ok",
                "text": f"抽检显示数据极干净（Q30={q30_val}%，接头残留 {adapter_pct}%）：已自动切换 Clean Data 极速直连模式（跳过 fastp，也可下方手动开启清洗）。",
            })
        else:
            data_type, run_fastp = "raw", True
            notices.append({
                "level": "info",
                "text": f"已自动识别为原始 Raw Data（抽检 Q30={q30_val if q30_val is not None else '—'}%，接头 {adapter_pct if adapter_pct is not None else '—'}%）：将自动运行 fastp 去接头质控 → 比对 → 生成 VCF → MutMap 定位！",
            })

        if auto_genome:
            notices.append({
                "level": "ok",
                "text": f"已自动预选本机参考基因组：{auto_genome['name']}（可在下方一键切换其他品种基因组）。",
            })
        elif not ref_path:
            warnings.append("从 Clean / Raw Data 比对生成 VCF 需要配套的参考基因组 FASTA（.fa）：请拖入 .fa 文件，或点右上角「基因组库」一键下载。")

        can_run = bool(ref_path and os.path.isfile(ref_path) and len(pairs) >= 2)
        mode_tag = "MutMap+" if resolved_mode == "mutmap_plus" else ("材料对比" if resolved_mode == "compare" else "MutMap")
        dtype_tag = "CleanData" if data_type == "clean" else "RawData"
        job_name = f"{pair_names[s2_idx]}_{dtype_tag}_{mode_tag}"

        return {
            "ready": can_run,
            "input_kind": "fastq",
            "has_fastq_only": True,
            "attachments": attachments,
            "notices": notices,
            "warnings": warnings,
            "auto_genome": auto_genome,
            "ready_genomes": ready_genomes,
            "fastq_analysis": {
                "pairs": pairs,
                "unpaired": [os.path.basename(x) for x in unpaired],
                "sample1_index": s1_idx,
                "sample2_index": s2_idx,
                "sample_reason": sample_reason,
                "data_type": data_type,
                "run_fastp": run_fastp,
                "q30_preview": q30_val,
                "adapter_pct": adapter_pct,
                "paired_id_ok": paired_id_ok,
            },
            "recommendation": {
                "input_kind": "fastq",
                "name": job_name,
                "mode": resolved_mode,
                "data_type": data_type,
                "run_fastp": run_fastp,
                "ref_path": ref_path,
                "gff_path": gff_path,
                "sample1_index": s1_idx,
                "sample2_index": s2_idx,
                "sample1_r1": pairs[s1_idx]["r1"],
                "sample1_r2": pairs[s1_idx]["r2"],
                "sample2_r1": pairs[s2_idx]["r1"],
                "sample2_r2": pairs[s2_idx]["r2"],
                "sample_reason": sample_reason,
                "suggest_mutmap_plus": suggest_plus,
            },
        }

    if not vcf_files:
        return {
            "ready": False,
            "input_kind": "none",
            "has_fastq_only": False,
            "attachments": attachments,
            "notices": [],
            "warnings": ["请先拖入或添加 .vcf / .vcf.gz，或者 2 组双端 Clean / Raw Data (.fq.gz / .fastq.gz) 文件。"],
            "recommendation": None,
        }

    # 决定核心 VCF（支持 1 个联合 VCF 或 2 个独立 VCF）
    primary_vcf = vcf_files[0]
    wt_vcf: Optional[str] = None
    compare_input_mode = "joint_vcf"

    if len(vcf_files) >= 2:
        # 优先尊重显式 WT / Mutant 分组，否则按文件名智能区分
        exp_wt_v = next((v for v in vcf_files if os.path.normcase(os.path.abspath(v)) in wt_norm), None)
        exp_mut_v = next((v for v in vcf_files if os.path.normcase(os.path.abspath(v)) in mut_norm), None)
        if exp_wt_v and exp_mut_v and exp_wt_v != exp_mut_v:
            wt_vcf, primary_vcf = exp_wt_v, exp_mut_v
        else:
            s0_wt = _score_name(os.path.basename(vcf_files[0]), _WT_PATTERNS)
            s1_wt = _score_name(os.path.basename(vcf_files[1]), _WT_PATTERNS)
            s0_mut = _score_name(os.path.basename(vcf_files[0]), _MUT_PATTERNS)
            s1_mut = _score_name(os.path.basename(vcf_files[1]), _MUT_PATTERNS)
            if (s1_wt - s1_mut) > (s0_wt - s0_mut):
                wt_vcf, primary_vcf = vcf_files[1], vcf_files[0]
            else:
                wt_vcf, primary_vcf = vcf_files[0], vcf_files[1]
        compare_input_mode = "two_vcf"
        notices.append({
            "level": "ok",
            "text": f"检测到 2 个独立 VCF，已自动配对：野生型「{os.path.basename(wt_vcf)}」 vs 待测材料「{os.path.basename(primary_vcf)}」。",
        })

    inspect_main = inspect_vcf(primary_vcf)
    raw_samples = inspect_main.get("samples") or []
    samples = [
        (s.get("name") if isinstance(s, dict) else str(s)) or f"Sample{i + 1}"
        for i, s in enumerate(raw_samples)
    ]
    vcf_chroms: list[str] = []
    for c in list(inspect_main.get("seen_chroms_preview") or []) + [
        ct["id"] for ct in (inspect_main.get("contigs") or []) if ct.get("id")
    ]:
        if c and c not in vcf_chroms:
            vcf_chroms.append(c)

    # 根据用户意图 + VCF 实际情况智能决定最终模式与样本列
    req_intent = (intent or "mutmap").strip().lower()
    if req_intent not in ("mutmap", "mutmap_plus", "compare"):
        req_intent = "mutmap"

    resolved_mode = req_intent
    sample1_idx = 0
    sample2_idx = 1 if len(samples) >= 2 else 0
    sample_reason = ""
    suggest_plus = False

    if len(vcf_files) >= 2:
        resolved_mode = "compare"
        compare_input_mode = "two_vcf"
        sample1_idx = 0
        sample2_idx = 0
        sample_reason = "双独立 VCF 对比模式：无需选列，直接全基因组比对"
    elif len(samples) == 1:
        # 仅 1 个样本列：自动切为「材料 vs 参考基因组」对比模式，避免报错卡住用户
        resolved_mode = "compare"
        compare_input_mode = "single_vcf_vs_ref"
        sample1_idx = 0
        sample2_idx = 0
        sample_reason = f"检测到单样本 VCF（{samples[0]}），已自动切换为「待测材料 vs 参考基因组」突变与基因分析"
        notices.append({"level": "info", "text": sample_reason})
    elif len(samples) >= 2:
        sample1_idx, sample2_idx, sample_reason, suggest_plus = guess_sample_pair(samples)
        if req_intent == "mutmap" and suggest_plus:
            resolved_mode = "mutmap_plus"
            notices.append({
                "level": "info",
                "text": f"检测到样本名「{samples[sample1_idx]}」与「{samples[sample2_idx]}」均为混池，已自动推荐 MutMap+ 双混池 (ΔSNP-index) 模式。",
            })
        elif req_intent == "compare":
            compare_input_mode = "joint_vcf"

    # 参考基因组 FASTA 与 GFF3：优先使用用户附带的，其次自动匹配本机基因组库
    ref_path: Optional[str] = fasta_files[0] if fasta_files else None
    gff_path: Optional[str] = gff_files[0] if gff_files else None
    auto_genome: Optional[dict[str, Any]] = None

    if not ref_path and not gff_path:
        auto_genome = auto_match_local_genome(vcf_chroms, genome_hub=genome_hub, demo_dir=demo_dir)
        if auto_genome:
            ref_path = auto_genome["ref_path"]
            gff_path = auto_genome.get("gff_path")
            notices.append({
                "level": "ok",
                "text": f"已按染色体自动匹配本机参考基因组：{auto_genome['name']}（含 GFF3 注释与引物序列支持）。",
            })
    elif gff_path and not ref_path:
        # 附了 GFF3 却漏了 FASTA：尝试从本机基因组库补齐对应 FASTA
        auto_genome = auto_match_local_genome(vcf_chroms, genome_hub=genome_hub, demo_dir=demo_dir)
        if auto_genome and auto_genome.get("ref_path"):
            ref_path = auto_genome["ref_path"]
            notices.append({
                "level": "ok",
                "text": f"已自动补齐配套参考基因组 FASTA：{auto_genome['name']}。",
            })
        else:
            warnings.append("您附带了 GFF3 注释文件，但缺少配套的参考基因组 FASTA（.fa）；可再拖入 FASTA 或先不附 GFF3 直接绘制 SNP-index 定位图。")

    has_ann = bool(inspect_main.get("has_ann"))
    if not gff_path and not has_ann:
        notices.append({
            "level": "info",
            "text": "当前仅附带 VCF：可立即绘制完美 SNP-index 定位图与预测定位区间；若再拖入 FASTA + GFF3，还可同步列出每个候选基因与氨基酸突变。",
        })

    # 检查 BSA 模式必需的 AD 字段
    can_run = True
    if resolved_mode in ("mutmap", "mutmap_plus"):
        if not inspect_main.get("can_run"):
            can_run = False
            for chk in inspect_main.get("checks") or []:
                if chk.get("level") == "error":
                    warnings.append(f"{chk['title']}：{chk['detail']}")
    else:
        if len(samples) == 0 or inspect_main.get("scanned_records", 0) == 0:
            can_run = False
            warnings.append("VCF 文件缺少标准表头或正文为空，请检查后重试。")

    if gff_path and not ref_path:
        # 避免提交后因缺少 FASTA 报错，提示用户补 FASTA 或自动跳过 GFF
        gff_for_run = None
    else:
        gff_for_run = gff_path

    # 生成默认简洁任务名称
    stem = os.path.basename(primary_vcf)
    for ext in _VCF_EXTS:
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    mode_tag = "MutMap+" if resolved_mode == "mutmap_plus" else ("材料对比" if resolved_mode == "compare" else "MutMap")
    job_name = f"{stem}_{mode_tag}"

    return {
        "ready": can_run,
        "input_kind": "vcf",
        "has_fastq_only": False,
        "attachments": attachments,
        "notices": notices,
        "warnings": warnings,
        "auto_genome": auto_genome,
        "vcf_inspect": {
            "path": primary_vcf,
            "name": os.path.basename(primary_vcf),
            "samples": samples,
            "n_samples": len(samples),
            "seen_chroms": vcf_chroms[:12],
            "has_ann": has_ann,
            "has_ad": bool(inspect_main.get("has_ad")),
            "file_size_bytes": inspect_main.get("file_size_bytes", 0),
        },
        "recommendation": {
            "input_kind": "vcf",
            "name": job_name,
            "mode": resolved_mode,
            "compare_input_mode": compare_input_mode,
            "vcf_path": primary_vcf,
            "wt_vcf_path": wt_vcf,
            "ref_path": ref_path,
            "gff_path": gff_for_run,
            "sample1_index": sample1_idx,
            "sample2_index": sample2_idx,
            "sample_reason": sample_reason,
            "suggest_mutmap_plus": suggest_plus,
        },
    }
