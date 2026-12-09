"""基于 SantaLucia (1998) 热力学模型的侧翼序列提取、Sanger/KASP 引物设计与 CAPS 酶切扫描引擎。

纯 Python 实现，零外部二进制依赖，原生支持 Windows：
1. 参考基因组 FASTA 快速索引与侧翼序列提取（兼容未压缩 FASTA 与 .gz）；
2. SantaLucia (1998) Unified Nearest-Neighbor Tm 计算 + 盐离子浓度修正；
3. Sanger PCR 测序验证引物对设计（含 3' GC-clamp、发夹、二聚体与测序安全距校验）；
4. KASP 高通量等位基因特异性引物设计（自动拼接 FAM / HEX 通用荧光接头）；
5. CAPS 限制性内切酶切位点增益/缺失（GAIN/LOSS）自动扫描与虚拟电泳片段预测。
"""

from __future__ import annotations

import gzip
import math
import os
import re
from typing import Any, Optional

_COMP = str.maketrans("ACGTNacgtn", "TGCANtgcan")

# SantaLucia (1998) PNAS 95:1460-1465 Unified Nearest-Neighbor parameters: (dH kcal/mol, dS cal/(mol·K))
_NN_PARAMS: dict[str, tuple[float, float]] = {
    "AA": (-7.9, -22.2), "TT": (-7.9, -22.2),
    "AT": (-7.2, -20.4), "TA": (-7.2, -21.3),
    "CA": (-8.5, -22.7), "TG": (-8.5, -22.7),
    "GT": (-8.4, -22.4), "AC": (-8.4, -22.4),
    "CT": (-7.8, -21.0), "AG": (-7.8, -21.0),
    "GA": (-8.2, -22.2), "TC": (-8.2, -22.2),
    "CG": (-10.6, -27.2), "GC": (-9.8, -24.4),
    "GG": (-8.0, -19.9), "CC": (-8.0, -19.9),
}

# 标准 KASP 通用荧光尾部接头序列（LGC Biosearch）
KASP_FAM_TAIL = "GAAGGTGACCAAGTTCATGCT"
KASP_HEX_TAIL = "GAAGGTCGGAGTCAACGGATT"

# 分子遗传与育种实验室常用限制性内切酶（识别序列及 5' 切割偏移）
RESTRICTION_ENZYMES: dict[str, tuple[str, int]] = {
    "EcoRI": ("GAATTC", 1),
    "BamHI": ("GGATCC", 1),
    "HindIII": ("AAGCTT", 1),
    "PstI": ("CTGCAG", 5),
    "SalI": ("GTCGAC", 1),
    "XbaI": ("TCTAGA", 1),
    "KpnI": ("GGTACC", 5),
    "SacI": ("GAGCTC", 5),
    "SmaI": ("CCCGGG", 3),
    "BglII": ("AGATCT", 1),
    "NcoI": ("CCATGG", 1),
    "NdeI": ("CATATG", 2),
    "XhoI": ("CTCGAG", 1),
    "NotI": ("GCGGCCGC", 2),
    "ApaI": ("GGGCCC", 5),
    "ClaI": ("ATCGAT", 2),
    "EcoRV": ("GATATC", 3),
    "SpeI": ("ACTAGT", 1),
    "NheI": ("GCTAGC", 1),
    "MluI": ("ACGCGT", 1),
    "SphI": ("GCATGC", 5),
    "StuI": ("AGGCCT", 3),
    "DraI": ("TTTAAA", 3),
    "HaeIII": ("GGCC", 2),
    "AluI": ("AGCT", 2),
    "TaqI": ("TCGA", 1),
    "MspI": ("CCGG", 1),
    "RsaI": ("GTAC", 2),
    "MboI": ("GATC", 0),
    "HhaI": ("GCGC", 3),
    "HinfI": ("GA[ACGT]TC", 1),
    "BstNI": ("CC[AT]GG", 2),
}

# 简单内存缓存：fasta_path -> {chrom: (length, offset, line_bases, line_width)}
_FAI_CACHE: dict[str, dict[str, tuple[int, int, int, int]]] = {}


def revcomp(seq: str) -> str:
    return seq.translate(_COMP)[::-1]


def gc_percent(seq: str) -> float:
    s = seq.upper()
    if not s:
        return 0.0
    gc = sum(1 for c in s if c in ("G", "C"))
    return 100.0 * gc / len(s)


def calc_tm_nn(seq: str, na_mM: float = 50.0, primer_nM: float = 250.0) -> float:
    """SantaLucia (1998) Nearest-Neighbor Tm（°C），含单价阳离子浓度修正。"""
    s = seq.upper()
    n = len(s)
    if n < 2:
        return 0.0
    if any(ch not in "ACGT" for ch in s):
        # 含简并碱基 N 时退回 Wallace/GC 估算
        gc = sum(1 for c in s if c in ("G", "C"))
        return round(64.9 + 41.0 * (gc - 16.4) / n, 2)

    # 起始热力学参数（SantaLucia 1998 Table 2）
    dh = 0.0
    ds = 0.0
    for term in (s[0], s[-1]):
        if term in ("G", "C"):
            dh += 0.1
            ds += -2.8
        else:
            dh += 2.3
            ds += 4.1

    for i in range(n - 1):
        pair = s[i : i + 2]
        h_i, s_i = _NN_PARAMS[pair]
        dh += h_i
        ds += s_i

    # 单价盐离子熵修正（SantaLucia 1998）
    na_M = max(na_mM, 1.0) / 1000.0
    ds_salt = ds + 0.368 * (n - 1) * math.log(na_M)

    r_const = 1.9872  # cal/(mol·K)
    ct_M = max(primer_nM, 1.0) * 1e-9
    tm_k = (dh * 1000.0) / (ds_salt + r_const * math.log(ct_M / 4.0))
    return round(tm_k - 273.15, 2)


def _max_homopolymer(seq: str) -> int:
    best = cur = 1
    for i in range(1, len(seq)):
        if seq[i] == seq[i - 1]:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 1
    return best


def _gc_clamp_3prime(seq: str, tail_len: int = 5) -> int:
    tail = seq[-tail_len:].upper()
    return sum(1 for c in tail if c in ("G", "C"))


def _max_3prime_complement(seq1: str, seq2: str, window: int = 8) -> int:
    """检查 seq1 3' 端与 seq2 任意区段的最长连续互补碱基数（评估二聚体/发夹风险）。"""
    tail = revcomp(seq1[-window:].upper())
    target = seq2.upper()
    best = 0
    for k in range(len(tail), 2, -1):
        sub = tail[:k]
        if sub in target:
            best = k
            break
    return best


def _has_hairpin_risk(seq: str, min_stem: int = 5, min_loop: int = 3) -> bool:
    s = seq.upper()
    n = len(s)
    for i in range(n - 2 * min_stem - min_loop + 1):
        stem = revcomp(s[i : i + min_stem])
        if stem in s[i + min_stem + min_loop :]:
            return True
    return False


def _get_fasta_index(fasta_path: str) -> dict[str, tuple[int, int, int, int]]:
    abs_p = os.path.abspath(fasta_path)
    if abs_p in _FAI_CACHE:
        return _FAI_CACHE[abs_p]

    fai_path = abs_p + ".fai"
    index: dict[str, tuple[int, int, int, int]] = {}
    if os.path.isfile(fai_path) and os.path.getsize(fai_path) > 0:
        with open(fai_path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                cols = line.rstrip("\r\n").split("\t")
                if len(cols) >= 5:
                    index[cols[0]] = (int(cols[1]), int(cols[2]), int(cols[3]), int(cols[4]))
        _FAI_CACHE[abs_p] = index
        return index

    cur_name = None
    cur_offset = 0
    cur_len = 0
    line_bases = 0
    line_width = 0
    with open(abs_p, "rb") as fh:
        while True:
            raw = fh.readline()
            if not raw:
                break
            if raw.startswith(b">"):
                if cur_name is not None:
                    index[cur_name] = (cur_len, cur_offset, line_bases, line_width)
                cur_name = raw[1:].decode("utf-8", errors="replace").strip().split()[0]
                cur_offset = fh.tell()
                cur_len = 0
                line_bases = 0
                line_width = 0
            elif cur_name is not None:
                stripped = raw.rstrip(b"\r\n")
                if line_bases == 0 and len(stripped) > 0:
                    line_bases = len(stripped)
                    line_width = len(raw)
                cur_len += len(stripped)
        if cur_name is not None:
            index[cur_name] = (cur_len, cur_offset, line_bases, line_width)

    _FAI_CACHE[abs_p] = index
    return index


def extract_fasta_region(fasta_path: str, chrom: str, start_1: int, end_1: int) -> tuple[str, int, int, int]:
    """
    提取参考基因组 1-based 闭区间 [start_1, end_1] 序列。
    返回: (sequence, actual_start_1, actual_end_1, chrom_length)
    """
    if not fasta_path or not os.path.isfile(fasta_path):
        raise FileNotFoundError(f"找不到参考基因组 FASTA 文件：{fasta_path}")

    if fasta_path.lower().endswith((".gz", ".bgz")):
        # 压缩 FASTA 流式扫描目标染色体
        seq_chunks = []
        in_target = False
        with gzip.open(fasta_path, "rt", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith(">"):
                    if in_target:
                        break
                    cname = line[1:].strip().split()[0]
                    if cname == chrom:
                        in_target = True
                elif in_target:
                    seq_chunks.append(line.strip().upper())
        if not in_target:
            raise ValueError(f"参考基因组中未找到染色体/Contig：{chrom}")
        full_seq = "".join(seq_chunks)
        clen = len(full_seq)
        s = max(1, int(start_1))
        e = min(clen, int(end_1))
        return full_seq[s - 1 : e], s, e, clen

    fai = _get_fasta_index(fasta_path)
    if chrom not in fai:
        raise ValueError(f"参考基因组中未找到染色体/Contig：{chrom}")
    clen, offset, line_bases, line_width = fai[chrom]
    s = max(1, int(start_1))
    e = min(clen, int(end_1))
    if e < s or line_bases <= 0:
        return "", s, e, clen

    pos0 = s - 1
    length = e - s + 1
    byte_start = offset + (pos0 // line_bases) * line_width + (pos0 % line_bases)
    end0 = pos0 + length - 1
    byte_end = offset + (end0 // line_bases) * line_width + (end0 % line_bases) + 1

    with open(fasta_path, "rb") as fh:
        fh.seek(byte_start)
        raw = fh.read(byte_end - byte_start)
    seq = raw.replace(b"\r", b"").replace(b"\n", b"").decode("ascii", errors="replace").upper()
    return seq[:length], s, e, clen


def _score_single_primer(
    seq: str,
    opt_len: int,
    opt_tm: float,
    min_tm: float,
    max_tm: float,
    min_gc: float,
    max_gc: float,
) -> Optional[dict[str, Any]]:
    if "N" in seq:
        return None
    gc = gc_percent(seq)
    if not (min_gc <= gc <= max_gc):
        return None
    if _max_homopolymer(seq) > 4:
        return None
    tm = calc_tm_nn(seq)
    if not (min_tm <= tm <= max_tm):
        return None
    clamp = _gc_clamp_3prime(seq, 5)
    if clamp == 0 or clamp > 4:
        return None
    self_dimer = _max_3prime_complement(seq, seq, 8)
    if self_dimer >= 6:
        return None
    hairpin = _has_hairpin_risk(seq, 5, 3)

    penalty = (
        abs(tm - opt_tm) * 2.2
        + abs(gc - 50.0) * 0.12
        + abs(len(seq) - opt_len) * 0.45
        + (0.0 if 1 <= clamp <= 3 else 1.5)
        + ((self_dimer - 3) * 0.9 if self_dimer > 3 else 0.0)
    )
    if hairpin:
        penalty += 3.0

    return {
        "seq": seq,
        "length": len(seq),
        "tm": tm,
        "gc": round(gc, 1),
        "gc_clamp_3p": clamp,
        "self_dimer_3p": self_dimer,
        "hairpin_risk": hairpin,
        "penalty": round(penalty, 2),
    }


def _design_sanger_pairs(
    full_seq: str,
    region_start_1: int,
    var_rel_start: int,
    var_rel_end: int,
    min_prod: int = 150,
    max_prod: int = 450,
    min_len: int = 18,
    max_len: int = 24,
    opt_len: int = 20,
    min_tm: float = 57.0,
    max_tm: float = 63.0,
    opt_tm: float = 60.0,
    min_gc: float = 40.0,
    max_gc: float = 60.0,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """在突变位点两侧设计用于 Sanger 测序验证的优选 PCR 引物对。"""
    seq_len = len(full_seq)
    safe_margin = 45  # Sanger 测序前 45 bp 易质量偏低，引物需距突变点至少 45 bp

    left_cands = []
    left_max_start = var_rel_start - safe_margin - min_len
    for pos in range(0, max(0, left_max_start + 1), 2):
        for plen in (opt_len, opt_len - 1, opt_len + 1, min_len, max_len):
            if plen < min_len or plen > max_len or pos + plen > var_rel_start - safe_margin:
                continue
            cand = _score_single_primer(
                full_seq[pos : pos + plen], opt_len, opt_tm, min_tm, max_tm, min_gc, max_gc
            )
            if cand:
                cand["rel_start"] = pos
                cand["rel_end"] = pos + plen
                cand["genomic_start"] = region_start_1 + pos
                cand["genomic_end"] = region_start_1 + pos + plen - 1
                left_cands.append(cand)
                break  # 每个位点保留最优长度

    right_cands = []
    right_min_start = var_rel_end + safe_margin
    for pos in range(right_min_start, max(right_min_start, seq_len - min_len + 1), 2):
        for plen in (opt_len, opt_len - 1, opt_len + 1, min_len, max_len):
            if plen < min_len or plen > max_len or pos + plen > seq_len:
                continue
            rc_seq = revcomp(full_seq[pos : pos + plen])
            cand = _score_single_primer(
                rc_seq, opt_len, opt_tm, min_tm, max_tm, min_gc, max_gc
            )
            if cand:
                cand["rel_start"] = pos
                cand["rel_end"] = pos + plen
                cand["genomic_start"] = region_start_1 + pos
                cand["genomic_end"] = region_start_1 + pos + plen - 1
                right_cands.append(cand)
                break

    left_cands.sort(key=lambda c: c["penalty"])
    right_cands.sort(key=lambda c: c["penalty"])
    left_top = left_cands[:35]
    right_top = right_cands[:35]

    opt_prod = 0.5 * (min_prod + max_prod)
    pairs = []
    for lp in left_top:
        for rp in right_top:
            prod_len = rp["rel_end"] - lp["rel_start"]
            if not (min_prod <= prod_len <= max_prod):
                continue
            tm_diff = abs(lp["tm"] - rp["tm"])
            if tm_diff > 3.5:
                continue
            cross_d = max(
                _max_3prime_complement(lp["seq"], rp["seq"], 8),
                _max_3prime_complement(rp["seq"], lp["seq"], 8),
            )
            if cross_d >= 6:
                continue
            pair_penalty = (
                lp["penalty"]
                + rp["penalty"]
                + tm_diff * 1.8
                + abs(prod_len - opt_prod) * 0.01
                + ((cross_d - 3) * 1.1 if cross_d > 3 else 0.0)
            )
            pairs.append({
                "forward": lp,
                "reverse": rp,
                "product_size": int(prod_len),
                "tm_diff": round(tm_diff, 2),
                "cross_dimer_3p": int(cross_d),
                "var_offset_in_product": int(var_rel_start - lp["rel_start"] + 1),
                "pair_penalty": round(pair_penalty, 2),
            })

    pairs.sort(key=lambda p: p["pair_penalty"])

    # 去重：避免返回的 Top 3 引物位置过于重叠
    selected = []
    for p in pairs:
        if all(
            abs(p["forward"]["rel_start"] - s["forward"]["rel_start"]) >= 12
            or abs(p["reverse"]["rel_end"] - s["reverse"]["rel_end"]) >= 12
            for s in selected
        ):
            selected.append(p)
            if len(selected) >= top_k:
                break
    return selected


def _design_kasp_set(
    upstream_seq: str,
    downstream_seq: str,
    ref_allele: str,
    alt_allele: str,
    region_start_1: int,
    var_rel_end: int,
    min_tm: float = 57.0,
    max_tm: float = 64.0,
    opt_tm: float = 60.0,
) -> Optional[dict[str, Any]]:
    """
    设计 KASP 竞争性等位基因特异性分型引物套装（FAM-Allele1 + HEX-Allele2 + Common Reverse）。
    适用于 SNP 及短 INDEL（<= 6 bp）。
    """
    if len(ref_allele) > 6 or len(alt_allele) > 6 or len(upstream_seq) < 25 or len(downstream_seq) < 65:
        return None

    def _pick_allele_primer(allele: str) -> dict[str, Any]:
        best = None
        for body_len in range(18, 28):
            up_need = body_len - len(allele)
            if up_need < 12 or up_need > len(upstream_seq):
                continue
            core = upstream_seq[-up_need:] + allele
            tm = calc_tm_nn(core)
            gc = gc_percent(core)
            pen = abs(tm - opt_tm) * 2.5 + abs(gc - 50.0) * 0.1 + abs(len(core) - 21) * 0.25
            cand = {
                "core_seq": core,
                "length": len(core),
                "tm": tm,
                "gc": round(gc, 1),
                "penalty": round(pen, 2),
            }
            if best is None or cand["penalty"] < best["penalty"]:
                best = cand
        assert best is not None
        return best

    a1 = _pick_allele_primer(ref_allele)
    a2 = _pick_allele_primer(alt_allele)
    a1["full_seq_with_tail"] = KASP_FAM_TAIL + a1["core_seq"]
    a1["tail_name"] = "FAM"
    a1["allele"] = ref_allele
    a2["full_seq_with_tail"] = KASP_HEX_TAIL + a2["core_seq"]
    a2["tail_name"] = "HEX"
    a2["allele"] = alt_allele

    target_tm = 0.5 * (a1["tm"] + a2["tm"])
    # 在下游 35–130 bp 内搜索最佳 Common Reverse 引物（保证总扩增产物 60–155 bp）
    best_rev = None
    max_off = min(len(downstream_seq) - 18, 130)
    for off in range(32, max(32, max_off + 1)):
        for plen in (20, 19, 21, 18, 22, 23, 24):
            if off + plen > len(downstream_seq):
                continue
            rseq = revcomp(downstream_seq[off : off + plen])
            scored = _score_single_primer(rseq, 20, target_tm, min_tm - 1.5, max_tm + 1.5, 35.0, 65.0)
            if not scored:
                continue
            prod_ref = a1["length"] + off + plen
            if not (58 <= prod_ref <= 165):
                continue
            pen = scored["penalty"] + abs(scored["tm"] - target_tm) * 2.0 + abs(prod_ref - 95) * 0.03
            if best_rev is None or pen < best_rev["total_pen"]:
                scored["total_pen"] = pen
                scored["genomic_start"] = region_start_1 + var_rel_end + off
                scored["genomic_end"] = region_start_1 + var_rel_end + off + plen - 1
                scored["product_size_ref"] = int(prod_ref)
                scored["product_size_alt"] = int(a2["length"] + off + plen)
                best_rev = scored

    if best_rev is None:
        return None

    return {
        "allele1_ref": a1,
        "allele2_alt": a2,
        "common_reverse": best_rev,
        "product_size_ref": best_rev["product_size_ref"],
        "product_size_alt": best_rev["product_size_alt"],
        "note": "Allele-1 已拼接 FAM 通用接头，Allele-2 已拼接 HEX 通用接头，可直接用于 KASP 荧光分型合成下单。",
    }


def _scan_caps_enzymes(
    upstream_seq: str,
    downstream_seq: str,
    ref_allele: str,
    alt_allele: str,
    top_sanger_pair: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    """扫描突变位点附近是否天然产生或破坏常见限制性内切酶识别位点（CAPS 标记）。"""
    pad = 12
    u_win = upstream_seq[-pad:]
    d_win = downstream_seq[:pad]
    ref_win = u_win + ref_allele + d_win
    alt_win = u_win + alt_allele + d_win

    var_l = len(u_win)
    ref_r = var_l + len(ref_allele)
    alt_r = var_l + len(alt_allele)

    hits: list[dict[str, Any]] = []
    for ename, (pattern, cut_off) in RESTRICTION_ENZYMES.items():
        rx = re.compile(f"(?=({pattern}))")
        ref_matches = [m for m in rx.finditer(ref_win) if m.start() < ref_r and (m.start() + len(m.group(1))) > var_l]
        alt_matches = [m for m in rx.finditer(alt_win) if m.start() < alt_r and (m.start() + len(m.group(1))) > var_l]

        if bool(ref_matches) == bool(alt_matches):
            continue

        change = "LOSS (野生型可切，突变型不可切)" if ref_matches else "GAIN (突变型新增切点，野生型不可切)"
        clean_site = pattern.replace("[ACGT]", "N").replace("[AT]", "W")
        entry: dict[str, Any] = {
            "enzyme": ename,
            "recognition_site": clean_site,
            "change_type": "LOSS" if ref_matches else "GAIN",
            "change_label": change,
        }
        if top_sanger_pair:
            prod = top_sanger_pair["product_size"]
            cut_pos = top_sanger_pair["var_offset_in_product"]
            frag1 = max(1, cut_pos)
            frag2 = max(1, prod - cut_pos)
            entry["sanger_product_bp"] = prod
            entry["digested_fragments_bp"] = sorted([frag1, frag2], reverse=True)
        hits.append(entry)

    hits.sort(key=lambda h: (len(h["recognition_site"]), h["enzyme"]), reverse=True)
    return hits


def design_variant_markers(
    fasta_path: str,
    chrom: str,
    pos_1: int,
    ref_allele: str,
    alt_allele: str,
    flank_bp: int = 250,
    min_prod: int = 150,
    max_prod: int = 450,
    opt_tm: float = 60.0,
    gene_name: Optional[str] = None,
    effect: Optional[str] = None,
) -> dict[str, Any]:
    """端到端提取侧翼序列并生成 Sanger、KASP、CAPS 三合一实验验证标记方案。"""
    ref_u = ref_allele.strip().upper()
    alt_u = alt_allele.strip().upper()
    flank = max(100, min(int(flank_bp), 1000))

    req_start = max(1, int(pos_1) - flank)
    req_end = int(pos_1) + len(ref_u) - 1 + flank
    full_seq, actual_start, actual_end, chrom_len = extract_fasta_region(fasta_path, chrom, req_start, req_end)

    var_rel_start = int(pos_1) - actual_start
    var_rel_end = var_rel_start + len(ref_u)
    extracted_ref = full_seq[var_rel_start:var_rel_end]
    ref_match = (extracted_ref == ref_u)

    upstream = full_seq[:var_rel_start]
    downstream = full_seq[var_rel_end:]
    bracketed_seq = f"{upstream}[{ref_u}/{alt_u}]{downstream}"

    sanger_pairs = _design_sanger_pairs(
        full_seq=full_seq,
        region_start_1=actual_start,
        var_rel_start=var_rel_start,
        var_rel_end=var_rel_end,
        min_prod=min_prod,
        max_prod=max_prod,
        opt_tm=opt_tm,
        min_tm=opt_tm - 3.5,
        max_tm=opt_tm + 3.5,
    )

    kasp_set = _design_kasp_set(
        upstream_seq=upstream,
        downstream_seq=downstream,
        ref_allele=ref_u,
        alt_allele=alt_u,
        region_start_1=actual_start,
        var_rel_end=var_rel_end,
        opt_tm=opt_tm,
    )

    caps_hits = _scan_caps_enzymes(
        upstream_seq=upstream,
        downstream_seq=downstream,
        ref_allele=ref_u,
        alt_allele=alt_u,
        top_sanger_pair=sanger_pairs[0] if sanger_pairs else None,
    )

    locus_tag = f"{chrom}_{pos_1}_{ref_u}_{alt_u}"
    if gene_name:
        locus_tag = f"{gene_name}_{locus_tag}"

    fasta_export = (
        f">{locus_tag} region={chrom}:{actual_start}-{actual_end} "
        f"variant={chrom}:{pos_1}:{ref_u}>{alt_u}"
        + (f" effect={effect}" if effect else "")
        + "\n"
        + bracketed_seq
    )

    return {
        "variant": {
            "chrom": chrom,
            "pos": int(pos_1),
            "ref": ref_u,
            "alt": alt_u,
            "gene": gene_name or "",
            "effect": effect or "",
            "locus_tag": locus_tag,
        },
        "context": {
            "fasta_name": os.path.basename(fasta_path),
            "region_start": actual_start,
            "region_end": actual_end,
            "chrom_length": chrom_len,
            "extracted_ref": extracted_ref,
            "ref_matches_fasta": ref_match,
            "upstream": upstream,
            "downstream": downstream,
            "bracketed_seq": bracketed_seq,
            "fasta_export": fasta_export,
            "gc_context": round(gc_percent(full_seq), 1),
        },
        "sanger_primers": sanger_pairs,
        "kasp_primers": kasp_set,
        "caps_enzymes": caps_hits,
    }
