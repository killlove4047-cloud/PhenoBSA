"""基因型-表型关联分析引擎与五物种克隆基因功能知识库管理器。

核心能力：
1. 内置离线五大物种权威克隆/经典基因知识库（共 41,000+ 官方功能基因）：
   - 水稻 Rice: FunRiceGenes + Oryzabase + RAP-DB 2025 双向编号映射 (LOC_Os / Os01g / Os01t)
   - 拟南芥 Arabidopsis: TAIR / Araport11 (AT1G...)
   - 玉米 Maize: MaizeGDB B73 NAM-5.0 + NCBI Maize + Ensembl v5/v4/v3 跨版本映射 (Zm00001eb / Zm00001d / GRMZM2G)
   - 番茄 Tomato: Sol Genomics Network SGN Curated Loci (SolycXXgXXXXXX)
   - 大豆 Soybean: SoyBase Curated Gene Functions + Wm82/Ensembl/ZH13 跨编号映射 (Glyma.XXG / GLYMA_XXG / GlymaXXg)
2. 支持「在线一键同步官方五物种克隆基因库」以及「导入任意作物/实验室自定义克隆基因表 (CSV/TSV)」；
3. 同时兼容 MutMap / MutMap+ BSA-seq 与「材料 vs 野生型对比」两类任务，输出：
   - 基因型-表型分析结果总览（9 大农艺表型大类富集、S/A/B/C 四级关联评分、Top 靶点亮点、200 DPI 出版图）；
   - 详细变异表型-基因相关性列表（支持后端分页、物种/数据库多维组合筛选、直达官方外链、Excel CSV 导出）。
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime
import gzip
import io
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
from typing import Any, Optional
from urllib.parse import quote

from app.kb_builder import (
    SPECIES_LABELS,
    TRAIT_CATEGORY_RULES,
    build_kb_from_raw,
    classify_trait_categories,
)

TRAIT_CATEGORIES: list[dict[str, str]] = [
    {"id": cid, "label_zh": zh, "label_en": en}
    for cid, zh, en, _kws in TRAIT_CATEGORY_RULES
] + [
    {"id": "other_cloned", "label_zh": "其他已克隆功能基因", "label_en": "Other Cloned Genes"},
]

TRAIT_CAT_MAP: dict[str, dict[str, str]] = {c["id"]: c for c in TRAIT_CATEGORIES}

BUILTIN_SOURCES = {
    "FunRiceGenes",
    "Oryzabase",
    "TAIR/Araport11",
    "MaizeGDB",
    "NCBI Maize",
    "SGN Tomato",
    "SoyBase",
}
VERIFIED_CLONED_SOURCES = {
    "FunRiceGenes",
    "TAIR/Araport11",
    "MaizeGDB",
    "SGN Tomato",
    "SoyBase",
}

SPECIES_ORDER = ("rice", "arabidopsis", "maize", "tomato", "soybean")

TIER_ORDER = {"S": 0, "A": 1, "B": 2, "C": 3}
TIER_LABELS = {
    "S": "S 级 · 极强关联",
    "A": "A 级 · 强关联",
    "B": "B 级 · 中等关联",
    "C": "C 级 · 参考关联",
}

IMPACT_SCORE = {"HIGH": 40, "MODERATE": 28, "LOW": 10, "MODIFIER": 5}
IMPACT_RANK = {"HIGH": 0, "MODERATE": 1, "LOW": 2, "MODIFIER": 3, "": 4}

CUSTOM_TEMPLATE_CSV = (
    "\ufeffgene_id,symbol,species,trait_category,phenotype,reference\n"
    "TraesCS4B02G043100,Rht-B1,wheat,plant_arch,绿色革命小麦矮秆基因（DELLA蛋白），调控赤霉素信号与株高,Peng et al. Nature 1999\n"
    "TraesCS5A02G473800,Vrn-A1,wheat,heading_flower,小麦春化作用核心基因，决定冬春性与抽穗开花期,Yan et al. PNAS 2003\n"
    "BnaA09g55980D,ARF18,rapeseed,yield_grain,油菜角果长度与千粒重主效 QTL 基因,Liu et al. PNAS 2015\n"
    "CA02g19260,Pun1,pepper,grain_quality,控制辣椒素合成与辛辣品质的关键酰基转移酶基因,Stewart et al. Plant J 2005\n"
)

_RAP_TX_RE = re.compile(r"^(Os\d{2})[tTgG](\d{7})(?:[-.]\d+)?$", re.IGNORECASE)
_MSU_RE = re.compile(r"^(LOC_Os\d{2}g\d{5})(?:\.\d+)?$", re.IGNORECASE)
_AT_RE = re.compile(r"^(AT[1-5CM]G\d{5})(?:\.\d+)?$", re.IGNORECASE)
_ZM_EB_RE = re.compile(r"^(Zm00001eb\d+)(?:_[TtPp]\d+)?$", re.IGNORECASE)
_ZM_V4_RE = re.compile(r"^(?:ZEAMMB73_)?(Zm00001d\d+)(?:_[TtPp]\d+)?$", re.IGNORECASE)
_ZM_V3_RE = re.compile(r"^(GRMZM[0-9A-Z]+)(?:_[TtPp]\d+)?$", re.IGNORECASE)
_SOLYC_RE = re.compile(r"^(Solyc\d{2}g\d{6})(?:\.\d+)*$", re.IGNORECASE)
_GLYMA_DOT_RE = re.compile(r"^(?:glyma\.Wm82\.gnm\d+\.ann\d+\.)?Glyma[._](\d{2}G\d{6})(?:\.\d+)*$", re.IGNORECASE)
_GLYMA_V1_RE = re.compile(r"^(Glyma\d{2}g\d{4,6})(?:\.\d+)*$", re.IGNORECASE)
_SOYZH_RE = re.compile(r"^(SoyZH13_\d{2}G\d{6})(?:\.\d+)*$", re.IGNORECASE)
_NATURAL_RE = re.compile(r"(\d+)")


def _chrom_sort_key(chrom: str) -> tuple[Any, ...]:
    parts = _NATURAL_RE.split(str(chrom))
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in parts)


def _species_label_zh(species: str) -> str:
    sp = (species or "").strip().lower()
    if sp in SPECIES_LABELS:
        return SPECIES_LABELS[sp]["zh"]
    extra = {
        "wheat": "小麦",
        "rapeseed": "油菜",
        "cotton": "棉花",
        "barley": "大麦",
        "sorghum": "高粱",
        "potato": "马铃薯",
        "pepper": "辣椒",
        "cucumber": "黄瓜",
        "watermelon": "西瓜",
        "custom": "自定义作物",
        "crop": "通用作物",
    }
    return extra.get(sp, sp or "通用作物")


def _infer_species_from_id(token: str) -> str:
    """根据标准基因组编号前缀推断物种，防止跨物种短符号碰撞。"""
    t = (token or "").strip()
    if not t:
        return ""
    if _MSU_RE.match(t) or _RAP_TX_RE.match(t) or t.upper().startswith("OSR498"):
        return "rice"
    if _AT_RE.match(t):
        return "arabidopsis"
    if _ZM_EB_RE.match(t) or _ZM_V4_RE.match(t) or _ZM_V3_RE.match(t):
        return "maize"
    if _SOLYC_RE.match(t):
        return "tomato"
    if _GLYMA_DOT_RE.match(t) or _GLYMA_V1_RE.match(t) or _SOYZH_RE.match(t):
        return "soybean"
    return ""


def _normalize_gene_token(raw: str) -> tuple[str, str, str]:
    """将五大物种及通用基因/转录本 ID 归一化，返回 (clean_upper, msu_upper, rap_upper)。"""
    s = (raw or "").strip()
    if not s or s in (".", "-", "intergenic", "intergenic_region"):
        return "", "", ""
    # 剥离 Ensembl / GFF 常见前缀 gene: / transcript: / mRNA:
    if ":" in s and s.split(":", 1)[0].lower() in ("gene", "transcript", "mrna", "cds", "tair", "araport", "ensembl"):
        s = s.split(":", 1)[1].strip()
    # 兼容逗号/分号拼接多基因场景，取首个主基因
    s = re.split(r"[,;\s]+", s)[0].strip()

    m_msu = _MSU_RE.match(s)
    if m_msu:
        msu = m_msu.group(1)
        return msu.upper(), msu.upper(), ""

    m_rap = _RAP_TX_RE.match(s)
    if m_rap:
        rap = f"{m_rap.group(1).capitalize()}g{m_rap.group(2)}"
        return rap.upper(), "", rap.upper()

    m_at = _AT_RE.match(s)
    if m_at:
        return m_at.group(1).upper(), "", ""

    m_zm_eb = _ZM_EB_RE.match(s)
    if m_zm_eb:
        return m_zm_eb.group(1).upper(), "", ""

    m_zm_v4 = _ZM_V4_RE.match(s)
    if m_zm_v4:
        return m_zm_v4.group(1).upper(), "", ""

    m_zm_v3 = _ZM_V3_RE.match(s)
    if m_zm_v3:
        return m_zm_v3.group(1).upper(), "", ""

    m_solyc = _SOLYC_RE.match(s)
    if m_solyc:
        return m_solyc.group(1).upper(), "", ""

    # 大豆：将 Ensembl GLYMA_18G273600 与 Phytozome/SoyBase Glyma.18G273600 统一归一化为 GLYMA.18G273600
    m_glyma = _GLYMA_DOT_RE.match(s)
    if m_glyma:
        return f"GLYMA.{m_glyma.group(1).upper()}", "", ""

    m_g1 = _GLYMA_V1_RE.match(s)
    if m_g1:
        return m_g1.group(1).upper(), "", ""

    m_sz = _SOYZH_RE.match(s)
    if m_sz:
        return m_sz.group(1).upper(), "", ""

    # 通用转录本版本号剥离（如 TraesCS4B02G043100.1 / gene-1）
    base = re.sub(r"(_[TtPp]\d+|(?:\.\d+)+|-\d+)$", "", s)
    return base.upper(), "", ""


def _build_external_links(
    gene_id: str,
    symbol: str,
    msu_id: str,
    rap_id: str,
    species: str = "rice",
    locus_id: str = "",
) -> list[dict[str, str]]:
    """根据物种与标准基因编号生成权威克隆基因数据库直达外链。"""
    links: list[dict[str, str]] = []
    gid = (locus_id or gene_id or "").strip()
    sym = (symbol or "").strip()
    sp = (species or "").strip().lower()
    if not sp or sp == "crop":
        sp = _infer_species_from_id(gid) or ("rice" if (msu_id or rap_id) else "crop")

    if sp == "rice" or bool(msu_id or rap_id):
        if rap_id:
            links.append({"name": "RAP-DB", "url": f"https://rapdb.dna.naro.go.jp/locus/?name={quote(rap_id)}"})
        if msu_id:
            links.append({"name": "MSU RGAP", "url": f"https://rice.uga.edu/cgi-bin/ORF_infopage.cgi?orf={quote(msu_id)}"})
        q_rice = sym or msu_id or rap_id or gid
        if q_rice:
            links.append({"name": "Oryzabase", "url": f"https://shigen.nig.ac.jp/rice/oryzabase/gene/list?keyword={quote(q_rice)}"})
            links.append({"name": "FunRiceGenes", "url": "https://venyao.xyz/funRiceGenes/"})
            links.append({"name": "Ricedata", "url": "https://www.ricedata.cn/gene/"})
            links.append({"name": "PubMed", "url": f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(q_rice + ' rice')}"})
        return links

    if sp == "arabidopsis":
        q_id = gid or sym
        if q_id:
            links.append({"name": "TAIR", "url": f"https://www.arabidopsis.org/locus?name={quote(q_id)}"})
            links.append({"name": "Ensembl Plants", "url": f"https://plants.ensembl.org/Arabidopsis_thaliana/Gene/Summary?g={quote(q_id)}"})
        q_pub = sym or gid
        if q_pub:
            links.append({"name": "PubMed", "url": f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(q_pub + ' arabidopsis')}"})
        return links

    if sp == "maize":
        q_id = gid or sym
        if q_id:
            links.append({"name": "MaizeGDB", "url": f"https://www.maizegdb.org/gene_center/gene/{quote(q_id)}"})
            links.append({"name": "Ensembl Plants", "url": f"https://plants.ensembl.org/Zea_mays/Gene/Summary?g={quote(q_id)}"})
        q_pub = sym or gid
        if q_pub:
            links.append({"name": "PubMed", "url": f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(q_pub + ' maize')}"})
        return links

    if sp == "tomato":
        q_id = gid or sym
        if q_id:
            links.append({"name": "Sol Genomics", "url": f"https://solgenomics.net/search/quick?term={quote(q_id)}"})
            links.append({"name": "Ensembl Plants", "url": f"https://plants.ensembl.org/Solanum_lycopersicum/Gene/Summary?g={quote(q_id)}"})
        q_pub = sym or gid
        if q_pub:
            links.append({"name": "PubMed", "url": f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(q_pub + ' tomato')}"})
        return links

    if sp == "soybean":
        q_id = gid or sym
        if q_id:
            links.append({"name": "SoyBase", "url": f"https://www.soybase.org/search/index.php?searchterm={quote(q_id)}"})
            ens_q = ("GLYMA_" + q_id.split(".", 1)[1]) if q_id.upper().startswith("GLYMA.") else q_id
            links.append({"name": "Ensembl Plants", "url": f"https://plants.ensembl.org/Glycine_max/Gene/Summary?g={quote(ens_q)}"})
        q_pub = sym or gid
        if q_pub:
            links.append({"name": "PubMed", "url": f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(q_pub + ' soybean')}"})
        return links

    links.append({"name": "Ensembl Plants", "url": f"https://plants.ensembl.org/Multi/Search/Results?q={quote(gid or sym)}"})
    q_pub = sym or gid
    if q_pub:
        links.append({"name": "PubMed", "url": f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(q_pub + ' plant')}"})
    return links


class PhenotypeKnowledgeBase:
    """线程安全的五物种克隆基因功能知识库管理器（内置离线库 + 在线同步 + 自定义表导入）。"""

    def __init__(self, project_root: str, runs_dir: str):
        self.project_root = project_root
        self.runs_dir = runs_dir
        self.builtin_kb_path = os.path.join(project_root, "app", "data", "cloned_genes_kb.json.gz")
        self.user_kb_dir = os.path.join(runs_dir, "pheno_kb")
        self.live_kb_path = os.path.join(self.user_kb_dir, "cloned_genes_kb_live.json.gz")
        self.custom_kb_path = os.path.join(self.user_kb_dir, "custom_cloned_genes.json")

        self._lock = threading.Lock()
        self._loaded = False
        self._syncing = False
        self._sync_status: dict[str, Any] = {"state": "idle", "message": "", "error": None}

        self._meta: dict[str, Any] = {}
        self._rap_to_msu: dict[str, str] = {}
        self._msu_to_rap: dict[str, str] = {}
        self._by_locus: dict[str, dict[str, Any]] = {}
        self._by_msu: dict[str, dict[str, Any]] = {}
        self._by_rap: dict[str, dict[str, Any]] = {}
        self._by_species_symbol: dict[tuple[str, str], dict[str, Any]] = {}
        self._by_symbol_any: dict[str, dict[str, Any]] = {}
        self._by_custom_id: dict[str, dict[str, Any]] = {}
        self._custom_records: list[dict[str, Any]] = []

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if not self._loaded:
                self._reload_unlocked()

    @staticmethod
    def _record_priority(rec: dict[str, Any]) -> int:
        srcs = set(rec.get("src") or [])
        if "FunRiceGenes" in srcs:
            return 5
        if "SoyBase" in srcs:
            return 5
        if "SGN Tomato" in srcs:
            return 4
        if "TAIR/Araport11" in srcs:
            return 4
        if "MaizeGDB" in srcs:
            return 4
        if "Oryzabase" in srcs:
            return 2
        return 1

    def _reload_unlocked(self) -> None:
        self._rap_to_msu.clear()
        self._msu_to_rap.clear()
        self._by_locus.clear()
        self._by_msu.clear()
        self._by_rap.clear()
        self._by_species_symbol.clear()
        self._by_symbol_any.clear()
        self._by_custom_id.clear()
        self._custom_records = []

        kb_path = self.live_kb_path if os.path.isfile(self.live_kb_path) else self.builtin_kb_path
        kb_origin = "online_synced" if kb_path == self.live_kb_path else "builtin_offline"

        if os.path.isfile(kb_path):
            with gzip.open(kb_path, "rt", encoding="utf-8") as fh:
                payload = json.load(fh)
            genes_list = payload.get("genes") or []
            sp_counts = payload.get("species_counts")
            if not isinstance(sp_counts, dict) or not sp_counts:
                sp_counts = dict(Counter(g.get("sp", "rice") for g in genes_list))
            self._meta = {
                "version": payload.get("version", "2026"),
                "origin": kb_origin,
                "sources": payload.get("sources", []),
                "species_counts": sp_counts,
                "total_builtin_genes": int(payload.get("total_genes", len(genes_list))),
                "category_counts": payload.get("category_counts", {}),
            }
            for rap, msu in (payload.get("rap_to_msu") or {}).items():
                ru = rap.upper()
                mu = msu.upper()
                self._rap_to_msu[ru] = msu
                self._msu_to_rap.setdefault(mu, rap)

            for g in genes_list:
                sp = g.get("sp") or "rice"
                msu = g.get("m") or ""
                rap = g.get("r") or ""
                prim_id = g.get("id") or ""
                if msu:
                    mu = msu.upper()
                    self._by_msu[mu] = g
                    self._by_locus[mu] = g
                if rap:
                    ru = rap.upper()
                    self._by_rap[ru] = g
                    self._by_locus[ru] = g
                if prim_id:
                    cu, _, _ = _normalize_gene_token(prim_id)
                    if cu:
                        self._by_locus[cu] = g
                    self._by_locus[prim_id.upper()] = g
                for alt_id in g.get("x") or []:
                    if not alt_id:
                        continue
                    acu, _, _ = _normalize_gene_token(alt_id)
                    if acu:
                        self._by_locus.setdefault(acu, g)
                    self._by_locus.setdefault(str(alt_id).upper(), g)

                prio = self._record_priority(g)
                sym = (g.get("s") or "").strip()
                if sym and len(sym) >= 2 and not _infer_species_from_id(sym):
                    su = sym.upper()
                    sk = (sp, su)
                    prev_sp = self._by_species_symbol.get(sk)
                    if prev_sp is None or prio > self._record_priority(prev_sp):
                        self._by_species_symbol[sk] = g
                    prev_any = self._by_symbol_any.get(su)
                    if prev_any is None or prio > self._record_priority(prev_any):
                        self._by_symbol_any[su] = g

            # 第二遍索引别名，保证同物种内主基因符号永远优先于别名
            for g in genes_list:
                sp = g.get("sp") or "rice"
                for alias in g.get("a") or []:
                    al = alias.strip()
                    if al and 2 <= len(al) <= 24 and " " not in al and not _infer_species_from_id(al):
                        au = al.upper()
                        self._by_species_symbol.setdefault((sp, au), g)
                        self._by_symbol_any.setdefault(au, g)
        else:
            self._meta = {
                "version": "empty",
                "origin": "none",
                "sources": [],
                "species_counts": {},
                "total_builtin_genes": 0,
                "category_counts": {},
            }

        # 加载用户自定义克隆基因表（支持任意作物或实验室私有库，优先级高于内置默认）
        if os.path.isfile(self.custom_kb_path):
            try:
                with open(self.custom_kb_path, "r", encoding="utf-8") as fh:
                    custom_list = json.load(fh)
                if isinstance(custom_list, list):
                    self._custom_records = custom_list
                    for rec in custom_list:
                        self._index_custom_record(rec)
            except Exception:
                self._custom_records = []

        self._loaded = True

    def _index_custom_record(self, rec: dict[str, Any]) -> None:
        gid = (rec.get("gene_id") or "").strip()
        sym = (rec.get("symbol") or "").strip()
        if gid:
            clean_u, msu_u, rap_u = _normalize_gene_token(gid)
            if clean_u:
                self._by_custom_id[clean_u] = rec
            if msu_u:
                self._by_custom_id[msu_u] = rec
            if rap_u:
                self._by_custom_id[rap_u] = rec
            self._by_custom_id[gid.upper()] = rec
        if sym and len(sym) >= 2:
            self._by_custom_id[f"SYM:{sym.upper()}"] = rec

    def get_status(self) -> dict[str, Any]:
        self._ensure_loaded()
        with self._lock:
            sp_counts = dict(self._meta.get("species_counts") or {})
            species_breakdown = [
                {
                    "id": sp,
                    "label_zh": SPECIES_LABELS[sp]["zh"],
                    "label_en": SPECIES_LABELS[sp]["en"],
                    "count": int(sp_counts.get(sp, 0)),
                }
                for sp in SPECIES_ORDER
                if int(sp_counts.get(sp, 0)) > 0
            ]
            return {
                "version": self._meta.get("version", "unknown"),
                "origin": self._meta.get("origin", "builtin_offline"),
                "sources": self._meta.get("sources", []),
                "species_counts": sp_counts,
                "species_breakdown": species_breakdown,
                "total_builtin_genes": self._meta.get("total_builtin_genes", 0),
                "custom_genes_count": len(self._custom_records),
                "total_indexed_genes": self._meta.get("total_builtin_genes", 0) + len(self._custom_records),
                "rap_msu_pairs": len(self._rap_to_msu),
                "trait_categories": TRAIT_CATEGORIES,
                "sync_status": dict(self._sync_status),
            }

    def lookup(
        self,
        gene_id: str,
        gene_name: str = "",
        gene_desc: str = "",
        preferred_species: str = "",
    ) -> Optional[dict[str, Any]]:
        """多层精准匹配五物种克隆基因库：自定义库 → 五物种标准/跨版本位点编号 → 物种安全基因符号 → GFF3 功能推断。"""
        self._ensure_loaded()
        raw_id_up = (gene_id or "").strip().upper()
        clean_id, msu_u, rap_u = _normalize_gene_token(gene_id)
        clean_nm, nm_msu, nm_rap = _normalize_gene_token(gene_name)
        pref_sp = (preferred_species or "").strip().lower()
        inferred_sp = _infer_species_from_id(clean_id) or _infer_species_from_id(clean_nm) or pref_sp

        # 1. 优先查用户自定义克隆基因库
        custom_hit = None
        for probe in (
            raw_id_up,
            clean_id,
            msu_u,
            rap_u,
            clean_nm,
            f"SYM:{clean_nm}" if clean_nm else "",
            f"SYM:{clean_id}" if clean_id else "",
        ):
            if probe and probe in self._by_custom_id:
                custom_hit = self._by_custom_id[probe]
                break

        # 2. 查内置五大物种精确位点编号索引（支持水稻 MSU/RAP、拟南芥 ATxG、玉米 v5/v4/v3、番茄 Solyc、大豆 Glyma/GLYMA_/Wm82v1/ZH13）
        builtin_hit = None
        for loc_probe in (clean_id, raw_id_up, msu_u, rap_u, clean_nm, nm_msu, nm_rap):
            if loc_probe and loc_probe in self._by_locus:
                builtin_hit = self._by_locus[loc_probe]
                break

        # 2b. 若水稻未直接命中，经官方 RAP-MSU 2025 表跨编号体系桥接再查
        if builtin_hit is None and rap_u and rap_u in self._rap_to_msu:
            mapped_msu = self._rap_to_msu[rap_u].upper()
            builtin_hit = self._by_msu.get(mapped_msu)
        if builtin_hit is None and msu_u and msu_u in self._msu_to_rap:
            mapped_rap = self._msu_to_rap[msu_u].upper()
            builtin_hit = self._by_rap.get(mapped_rap)

        # 2c. 物种安全基因符号匹配（若带有明确物种前缀，仅在同物种内查符号，避免跨物种重名误连）
        if builtin_hit is None:
            sym_probes = [p for p in (clean_nm, clean_id) if p and len(p) >= 2 and not _infer_species_from_id(p)]
            for sp_probe in sym_probes:
                if inferred_sp:
                    cand = self._by_species_symbol.get((inferred_sp, sp_probe))
                    if cand is not None:
                        builtin_hit = cand
                        break
                else:
                    cand = self._by_symbol_any.get(sp_probe)
                    if cand is not None:
                        builtin_hit = cand
                        break

        if custom_hit or builtin_hit:
            sources: list[str] = []
            cats: list[str] = []
            keywords: list[str] = []
            symbol = ""
            full_name = ""
            trait_class = ""
            phenotype = ""
            paper_title = ""
            msu_id = ""
            rap_id = ""
            locus_id = ""
            species = inferred_sp or "rice"

            if builtin_hit:
                sources.extend(builtin_hit.get("src") or [])
                cats.extend(builtin_hit.get("c") or [])
                keywords.extend(builtin_hit.get("k") or [])
                symbol = builtin_hit.get("s") or ""
                full_name = builtin_hit.get("n") or ""
                trait_class = builtin_hit.get("tc") or ""
                phenotype = builtin_hit.get("p") or ""
                paper_title = builtin_hit.get("ref") or ""
                msu_id = builtin_hit.get("m") or ""
                rap_id = builtin_hit.get("r") or ""
                locus_id = builtin_hit.get("id") or msu_id or rap_id or ""
                species = builtin_hit.get("sp") or "rice"

            if custom_hit:
                db_lbl = custom_hit.get("db_name") or "自定义克隆库"
                if db_lbl not in sources:
                    sources.insert(0, db_lbl)
                if custom_hit.get("symbol"):
                    symbol = custom_hit["symbol"]
                if custom_hit.get("phenotype"):
                    phenotype = custom_hit["phenotype"]
                if custom_hit.get("reference"):
                    paper_title = custom_hit["reference"]
                if custom_hit.get("species"):
                    species = custom_hit["species"]
                if not locus_id and custom_hit.get("gene_id"):
                    locus_id = custom_hit["gene_id"]
                for cc in custom_hit.get("categories") or []:
                    if cc not in cats:
                        cats.insert(0, cc)

            if not cats:
                cats = ["other_cloned"]

            is_cloned_verified = bool(custom_hit) or any(s in VERIFIED_CLONED_SOURCES for s in sources)
            match_type = "cloned_verified" if is_cloned_verified else "oryzabase_trait"

            # 组合简洁直观的表型摘要
            summary_parts = []
            if keywords:
                summary_parts.append("性状关键词: " + ", ".join(keywords[:4]))
            if trait_class:
                summary_parts.append(trait_class)
            if phenotype:
                summary_parts.append(phenotype)
            elif full_name:
                summary_parts.append(full_name)
            pheno_summary = " | ".join(summary_parts)[:240]

            return {
                "matched": True,
                "match_type": match_type,
                "symbol": symbol or gene_name or gene_id,
                "aliases": (builtin_hit.get("a") or [])[:4] if builtin_hit else [],
                "msu_id": msu_id,
                "rap_id": rap_id,
                "locus_id": locus_id or gene_id,
                "species": species,
                "species_zh": _species_label_zh(species),
                "full_name": full_name,
                "trait_categories": cats[:3],
                "primary_category": cats[0],
                "primary_category_zh": TRAIT_CAT_MAP.get(cats[0], {}).get("label_zh", "其他已克隆功能基因"),
                "keywords": keywords[:5],
                "trait_class": trait_class,
                "phenotype_summary": pheno_summary or gene_desc or "已收录克隆功能基因",
                "paper_title": paper_title,
                "sources": sources,
                "external_links": _build_external_links(gene_id, symbol, msu_id, rap_id, species, locus_id=locus_id),
            }

        # 3. 回退层：若未命中克隆基因库，但 GFF3 带有明确功能描述，做透明的「功能注释推断」归类
        desc_clean = (gene_desc or "").strip()
        if desc_clean and len(desc_clean) >= 4:
            low_d = desc_clean.lower()
            if not any(x in low_d for x in ("hypothetical protein", "expressed protein", "unknown protein", "uncharacterized protein")):
                inferred_cats = classify_trait_categories(desc_clean)
                if inferred_cats and inferred_cats[0] != "other_cloned":
                    sp = inferred_sp or "crop"
                    return {
                        "matched": True,
                        "match_type": "gff_inferred",
                        "symbol": gene_name or gene_id,
                        "aliases": [],
                        "msu_id": msu_u if msu_u else "",
                        "rap_id": rap_u if rap_u else "",
                        "locus_id": gene_id,
                        "species": sp,
                        "species_zh": _species_label_zh(sp),
                        "full_name": desc_clean[:120],
                        "trait_categories": inferred_cats[:2],
                        "primary_category": inferred_cats[0],
                        "primary_category_zh": TRAIT_CAT_MAP.get(inferred_cats[0], {}).get("label_zh", "其他功能基因"),
                        "keywords": [],
                        "trait_class": "GFF3 功能注释推断",
                        "phenotype_summary": desc_clean[:200],
                        "paper_title": "",
                        "sources": ["GFF3注释推断"],
                        "external_links": _build_external_links(gene_id, gene_name, "", "", sp, locus_id=gene_id),
                    }
        return None

    def import_custom_csv(self, file_path: Optional[str] = None, csv_text: Optional[str] = None, db_name: str = "自定义克隆库", replace: bool = False) -> dict[str, Any]:
        """导入用户自定义克隆基因表（支持 CSV / TSV，UTF-8 或 GBK，兼容任意作物）。"""
        self._ensure_loaded()
        if file_path:
            if not os.path.isfile(file_path):
                raise FileNotFoundError(f"找不到自定义克隆基因表：{file_path}")
            raw_bytes = open(file_path, "rb").read()
            try:
                text = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw_bytes.decode("gb18030", errors="replace")
        elif csv_text:
            text = csv_text.lstrip("\ufeff")
        else:
            raise ValueError("请提供 CSV/TSV 文件路径或文本内容。")

        lines = [ln for ln in text.splitlines() if ln.strip()]
        if len(lines) < 2:
            raise ValueError("表格至少需要包含 1 行表头与 1 行基因数据。")

        delimiter = "\t" if lines[0].count("\t") >= lines[0].count(",") else ","
        reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delimiter)

        def _pick(row: dict[str, Any], candidates: tuple[str, ...]) -> str:
            lower_map = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
            for c in candidates:
                if c.lower() in lower_map and lower_map[c.lower()]:
                    return lower_map[c.lower()]
            return ""

        imported: list[dict[str, Any]] = []
        valid_cat_ids = set(TRAIT_CAT_MAP.keys())
        zh_to_cat = {v["label_zh"]: k for k, v in TRAIT_CAT_MAP.items()}

        for row in reader:
            gid = _pick(row, ("gene_id", "geneid", "locus", "id", "msu", "rap", "基因编号", "基因id"))
            sym = _pick(row, ("symbol", "gene_name", "name", "基因名", "基因符号"))
            pheno = _pick(row, ("phenotype", "trait", "description", "function", "note", "表型描述", "功能描述", "表型"))
            raw_cat = _pick(row, ("trait_category", "category", "trait_class", "表型大类", "性状分类"))
            ref = _pick(row, ("reference", "paper", "pmid", "doi", "title", "参考文献", "文献"))
            sp = _pick(row, ("species", "crop", "物种", "作物")) or _infer_species_from_id(gid) or "custom"
            if not gid and not sym:
                continue

            cats: list[str] = []
            if raw_cat in valid_cat_ids:
                cats = [raw_cat]
            elif raw_cat in zh_to_cat:
                cats = [zh_to_cat[raw_cat]]
            else:
                cats = classify_trait_categories(f"{raw_cat} {pheno} {ref}")

            imported.append({
                "gene_id": gid,
                "symbol": sym or gid,
                "species": sp.lower(),
                "categories": cats,
                "phenotype": pheno or raw_cat or "自定义克隆基因",
                "reference": ref,
                "db_name": (db_name or "自定义克隆库").strip(),
            })

        if not imported:
            raise ValueError("未能解析出有效基因记录，请确认表头包含 gene_id（或 symbol）与 phenotype 列。")

        os.makedirs(self.user_kb_dir, exist_ok=True)
        with self._lock:
            if replace:
                merged = imported
            else:
                existing = {f"{r.get('gene_id','')}|{r.get('symbol','')}".upper(): r for r in self._custom_records}
                for rec in imported:
                    existing[f"{rec.get('gene_id','')}|{rec.get('symbol','')}".upper()] = rec
                merged = list(existing.values())
            with open(self.custom_kb_path, "w", encoding="utf-8") as fh:
                json.dump(merged, fh, ensure_ascii=False, indent=2)
            self._reload_unlocked()

        return {
            "imported_count": len(imported),
            "total_custom_count": len(self._custom_records),
            "status": self.get_status(),
        }

    def clear_custom_db(self) -> dict[str, Any]:
        with self._lock:
            if os.path.isfile(self.custom_kb_path):
                os.remove(self.custom_kb_path)
            self._reload_unlocked()
        return self.get_status()

    def start_online_sync(self) -> dict[str, Any]:
        """后台异步从水稻/拟南芥/玉米/番茄/大豆官方数据源同步最新克隆基因库。"""
        with self._lock:
            if self._syncing:
                return dict(self._sync_status)
            self._syncing = True
            self._sync_status = {"state": "running", "message": "正在连接五大物种官方数据库（FunRiceGenes / TAIR / MaizeGDB / SGN / SoyBase）…", "error": None}

        t = threading.Thread(target=self._sync_worker, daemon=True)
        t.start()
        return dict(self._sync_status)

    def _sync_worker(self) -> None:
        curl_exe = shutil.which("curl.exe") or shutil.which("curl")
        if not curl_exe:
            with self._lock:
                self._syncing = False
                self._sync_status = {"state": "error", "message": "系统缺少 curl.exe，无法在线同步。", "error": "curl not found"}
            return

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        targets = [
            # 水稻
            ("水稻 FunRiceGenes 基因列表", "https://funricegenes.github.io/geneInfo.table.txt", "funrice_geneInfo.txt"),
            ("水稻 FunRiceGenes 性状文献", "https://funricegenes.github.io/geneKeyword.table.txt", "funrice_geneKeyword.txt"),
            ("水稻 RAP-MSU 双向映射", "https://rapdb.dna.naro.go.jp/download/archive/RAP-MSU_2025-03-19.txt.gz", "RAP-MSU_2025-03-19.txt.gz"),
            ("水稻 Oryzabase 表型基因", "https://shigen.nig.ac.jp/rice/oryzabase/gene/download?classtag=GENE_EN_LIST", "oryzabase_genes.txt"),
            # 拟南芥
            ("拟南芥 TAIR / Araport11", "https://ftp.ncbi.nih.gov/gene/DATA/GENE_INFO/Plants/Arabidopsis_thaliana.gene_info.gz", "tair_ncbi_gene_info.gz"),
            # 玉米
            ("玉米 MaizeGDB B73 v5 经典基因", "https://download.maizegdb.org/Zm-B73-REFERENCE-NAM-5.0/Zm-B73-REFERENCE-NAM-5.0_Zm00001eb.1.genemodel_locus.txt.gz", "maize_b73_locus.txt.gz"),
            ("玉米 NCBI Gene (v4/v3 编号)", "https://ftp.ncbi.nih.gov/gene/DATA/GENE_INFO/Plants/Zea_mays.gene_info.gz", "maize_ncbi_gene_info.gz"),
            ("玉米 Ensembl Entrez 映射", "https://ftp.ebi.ac.uk/ensemblgenomes/pub/release-60/plants/tsv/zea_mays/Zea_mays.Zm-B73-REFERENCE-NAM-5.0.60.entrez.tsv.gz", "maize_ensembl_entrez.tsv.gz"),
            # 番茄
            ("番茄 Sol Genomics (SGN)", "https://solgenomics.net/ftp/loci/sgn_tomato_loci.txt", "sgn_tomato_loci.txt"),
            # 大豆
            ("大豆 SoyBase 审校性状表", "https://data.soybase.org/Glycine/max/gene_functions/glyma.traits.yml", "soybase_traits.yml"),
            ("大豆 SoyBase 参考文献库", "https://data.soybase.org/Glycine/max/gene_functions/glyma.citations.txt", "soybase_citations.txt"),
            ("大豆 Wm82 同义编号映射", "https://data.soybase.org/Glycine/max/annotations/Wm82.gnm2.ann1.RVB6/glyma.Wm82.gnm2.ann1.RVB6.gene_models_main.synonym.txt.gz", "soy_wm82a2_syn.txt.gz"),
        ]
        failed_sources: list[str] = []
        ok_count = 0
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for idx, (lbl, url, fname) in enumerate(targets, start=1):
                    with self._lock:
                        self._sync_status = {"state": "running", "message": f"[{idx}/{len(targets)}] 正在同步 {lbl}…", "error": None}
                    out_fp = os.path.join(tmp, fname)
                    res = subprocess.run(
                        [curl_exe, "-fL", "--retry", "2", "--connect-timeout", "20", "--max-time", "90", "-sS", url, "-o", out_fp],
                        capture_output=True,
                        creationflags=creationflags,
                    )
                    if res.returncode == 0 and os.path.isfile(out_fp) and os.path.getsize(out_fp) > 100:
                        ok_count += 1
                    else:
                        if os.path.isfile(out_fp):
                            try:
                                os.remove(out_fp)
                            except OSError:
                                pass
                        failed_sources.append(lbl)

                if ok_count == 0:
                    raise RuntimeError("所有官方数据源均未能连通，请检查网络环境或稍后重试。")

                with self._lock:
                    self._sync_status = {"state": "running", "message": "正在编译并热加载最新五物种克隆基因知识库…", "error": None}
                os.makedirs(self.user_kb_dir, exist_ok=True)
                tmp_out = self.live_kb_path + ".tmp"
                kb_data = build_kb_from_raw(tmp, tmp_out)
                if kb_data.get("total_genes", 0) < 5000:
                    raise RuntimeError("同步后编译基因数异常偏少，已自动保留原离线知识库。")
                os.replace(tmp_out, self.live_kb_path)

            warn_tail = f"（{len(failed_sources)} 项镜像超时已跳过）" if failed_sources else ""
            with self._lock:
                self._reload_unlocked()
                self._syncing = False
                self._sync_status = {
                    "state": "done",
                    "message": f"在线同步完成（{kb_data.get('version')}），已收录 {kb_data.get('total_genes', 0):,} 个五大物种克隆/经典基因{warn_tail}！",
                    "error": None,
                }
        except Exception as exc:
            with self._lock:
                self._syncing = False
                self._sync_status = {"state": "error", "message": f"在线同步失败：{exc}", "error": str(exc)}


# ==================== 基因型-表型关联计算、打分、可视化与导出 ====================

def _score_correlation(
    impact: str,
    mode: str,
    genetic_ctx: dict[str, Any],
    match_type: str,
    sources: list[str],
) -> tuple[int, str, str]:
    """计算透明可解释的基因型-表型综合关联分（0–100）与 S/A/B/C 分级。"""
    imp = (impact or "MODIFIER").upper()
    s_imp = IMPACT_SCORE.get(imp, 5)
    reasons: list[str] = []

    if imp == "HIGH":
        reasons.append("HIGH 级破坏性突变")
    elif imp == "MODERATE":
        reasons.append("MODERATE 错义/框内变异")
    elif imp == "LOW":
        reasons.append("LOW 同义/剪接区变异")
    else:
        reasons.append("非编码/调控区变异")

    # 2. 遗传学信号得分 (0–30)
    if mode == "compare":
        dt = genetic_ctx.get("diff_type") or ""
        zyg = genetic_ctx.get("mat_zyg") or ""
        if dt in ("hom_novel", "het_to_hom") or zyg == "hom":
            s_gen = 30
            reasons.append("纯合突变基因型")
        elif dt == "alt_switch":
            s_gen = 22
            reasons.append("多等位基因型切换")
        elif dt == "het_novel" or zyg == "het":
            s_gen = 16
            reasons.append("杂合新突变")
        else:
            s_gen = 8
            reasons.append("对照差异位点")
    else:
        sig = str(genetic_ctx.get("significance") or "").lower()
        idx_val = genetic_ctx.get("snp_index")
        if "99" in sig:
            s_gen = 30
            reasons.append("BSA p99 极显著峰区")
        elif "95" in sig:
            s_gen = 22
            reasons.append("BSA p95 显著峰区")
        elif idx_val is not None and abs(float(idx_val)) >= 0.75:
            s_gen = 16
            reasons.append(f"高 SNP-index ({idx_val})")
        else:
            s_gen = 10
            reasons.append("BSA 候选变异")

    # 3. 克隆基因数据库实证得分 (0–30)
    src_set = set(sources)
    real_dbs = [s for s in sources if s != "GFF3注释推断"]
    has_verified = any(s in VERIFIED_CLONED_SOURCES for s in src_set)
    has_custom = any(s not in BUILTIN_SOURCES and s != "GFF3注释推断" for s in src_set)

    if len(real_dbs) >= 2 and (has_verified or has_custom):
        s_db = 30
        reasons.append("双权威克隆库实证")
    elif has_verified or has_custom:
        s_db = 26
        reasons.append("权威克隆/功能基因库实证")
    elif match_type == "oryzabase_trait":
        s_db = 20
        reasons.append("Oryzabase 性状基因库匹配")
    else:
        s_db = 10
        reasons.append("GFF3 功能注释推断")

    total = min(100, s_imp + s_gen + s_db)
    # 生物学合理性约束：同义突变 (LOW) 与非编码区 (MODIFIER) 不直接改变蛋白序列，评级上限分别设为 B/C 级
    if imp == "LOW":
        total = min(total, 55)
    elif imp == "MODIFIER":
        total = min(total, 45)

    if total >= 85:
        tier = "S"
    elif total >= 65:
        tier = "A"
    elif total >= 40:
        tier = "B"
    else:
        tier = "C"

    return total, tier, " + ".join(reasons)


def _load_variants_for_phenotype(out_dir: str, mode: str) -> list[dict[str, Any]]:
    """统一读取 Compare 或 MutMap / MutMap+ 任务产出变异，标准化为一致记录结构。"""
    records: list[dict[str, Any]] = []
    if mode == "compare":
        vpath = os.path.join(out_dir, "compare", "differential_variants.json")
        if not os.path.isfile(vpath):
            return []
        with open(vpath, "r", encoding="utf-8") as fh:
            raw_list = json.load(fh)
        for v in raw_list:
            wt_dp = v.get("wt_dp")
            mat_dp = v.get("mat_dp")
            mat_af = v.get("mat_af")
            geno_txt = f"WT {v.get('wt_gt', '0/0')} → 材料 {v.get('mat_gt', './.')}"
            if mat_dp not in ("", None):
                geno_txt += f" ({mat_dp}×"
                if mat_af not in ("", None):
                    geno_txt += f", AF {float(mat_af) * 100:.0f}%"
                geno_txt += ")"
            records.append({
                "chrom": v.get("chrom", ""),
                "pos": int(v.get("pos", 0)),
                "ref": v.get("ref", ""),
                "alt": v.get("alt", ""),
                "var_type": v.get("var_type", "SNP"),
                "impact": (v.get("impact") or "MODIFIER").upper(),
                "effect": v.get("effect", ""),
                "effect_zh": v.get("effect_zh") or v.get("effect", ""),
                "gene_id": v.get("gene_id", ""),
                "gene_name": v.get("gene_name", ""),
                "hgvs_c": v.get("hgvs_c", ""),
                "hgvs_p": v.get("hgvs_p", ""),
                "gene_desc": v.get("gene_desc", ""),
                "genotype_summary": geno_txt,
                "genetic_tag": v.get("diff_label") or v.get("diff_type") or "",
                "genetic_ctx": {
                    "diff_type": v.get("diff_type", ""),
                    "mat_zyg": v.get("mat_zyg", ""),
                    "wt_gt": v.get("wt_gt", ""),
                    "mat_gt": v.get("mat_gt", ""),
                    "wt_dp": wt_dp,
                    "mat_dp": mat_dp,
                    "mat_af": mat_af,
                },
            })
        return records

    # MutMap / MutMap+ 模式：优先读取 candidate_variants.tsv，并补充 chrom_snp_index_sites.json 中全部带基因注释的位点
    seen_keys: set[tuple[str, int, str, str]] = set()
    cand_tsv = os.path.join(out_dir, "candidates", "candidate_variants.tsv")
    if os.path.isfile(cand_tsv):
        with open(cand_tsv, "r", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                chrom = row.get("CHROM") or row.get("chrom") or ""
                pos = int(float(row.get("POSI") or row.get("POS") or 0))
                ref = row.get("REF") or ""
                alt = row.get("ALT") or ""
                sig = row.get("SIGNIFICANCE") or row.get("significance") or ""
                idx_s = row.get("SNP_INDEX") or row.get("DELTA_SNP_INDEX") or row.get("snp_index") or ""
                idx_val = None
                try:
                    idx_val = round(float(idx_s), 3) if idx_s not in ("", ".") else None
                except ValueError:
                    idx_val = None
                dp_s = row.get("DEPTH") or row.get("DP") or ""
                geno_txt = f"SNP-index {idx_val}" if idx_val is not None else "BSA 候选位点"
                if dp_s:
                    geno_txt += f" · DP {dp_s}×"
                gid = row.get("GENE_ID") or row.get("GENE") or ""
                gname = row.get("GENE") or gid
                k = (chrom, pos, ref, alt)
                seen_keys.add(k)
                records.append({
                    "chrom": chrom,
                    "pos": pos,
                    "ref": ref,
                    "alt": alt,
                    "var_type": "SNP" if len(ref) == 1 and len(alt) == 1 else "INDEL",
                    "impact": (row.get("IMPACT") or row.get("impact") or "MODIFIER").upper(),
                    "effect": row.get("EFFECT") or row.get("effect") or "",
                    "effect_zh": row.get("EFFECT") or row.get("effect") or "",
                    "gene_id": gid,
                    "gene_name": gname,
                    "hgvs_c": row.get("HGVS_C") or "",
                    "hgvs_p": row.get("HGVS_P") or "",
                    "gene_desc": "",
                    "genotype_summary": geno_txt,
                    "genetic_tag": sig or "BSA 显著区",
                    "genetic_ctx": {
                        "significance": sig,
                        "snp_index": idx_val,
                    },
                })

    # 若 candidate_variants 较少，补充全基因组 chrom_snp_index_sites.json 中命中基因的位点
    sites_json = os.path.join(out_dir, "tables", "chrom_snp_index_sites.json")
    if os.path.isfile(sites_json):
        try:
            with open(sites_json, "r", encoding="utf-8") as fh:
                sites = json.load(fh)
            for s in sites:
                gene = (s.get("gene") or "").strip()
                if not gene:
                    continue
                k = (s.get("chrom", ""), int(s.get("pos", 0)), s.get("ref", ""), s.get("alt", ""))
                if k in seen_keys:
                    continue
                seen_keys.add(k)
                idx_val = s.get("snp_index")
                sig = s.get("sig") or ""
                records.append({
                    "chrom": s.get("chrom", ""),
                    "pos": int(s.get("pos", 0)),
                    "ref": s.get("ref", ""),
                    "alt": s.get("alt", ""),
                    "var_type": s.get("var_type") or ("SNP" if len(s.get("ref", "")) == 1 and len(s.get("alt", "")) == 1 else "INDEL"),
                    "impact": (s.get("impact") or "MODIFIER").upper(),
                    "effect": s.get("effect") or "",
                    "effect_zh": s.get("effect") or "",
                    "gene_id": gene,
                    "gene_name": gene,
                    "hgvs_c": "",
                    "hgvs_p": "",
                    "gene_desc": "",
                    "genotype_summary": f"SNP-index {idx_val} · DP {s.get('depth', '—')}×",
                    "genetic_tag": sig or "全基因组位点",
                    "genetic_ctx": {
                        "significance": sig,
                        "snp_index": idx_val,
                    },
                })
        except Exception:
            pass

    return records


def _generate_phenotype_plot(
    out_dir: str,
    trait_overview: list[dict[str, Any]],
    cloned_gene_summary: list[dict[str, Any]],
    out_format: str = "png",
    dpi: int = 200,
) -> Optional[str]:
    """生成 200 DPI Apple 出版级基因型-表型总览双联图。"""
    if not trait_overview and not cloned_gene_summary:
        return None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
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
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.0))
    fig.patch.set_facecolor("#FFFFFF")

    # 左图：农艺表型大类命中的克隆基因数 vs S/A 高优先级基因数
    active_traits = [t for t in trait_overview if t["n_genes"] > 0][:10]
    if active_traits:
        y = np.arange(len(active_traits))
        labels = [t["label_en"] for t in reversed(active_traits)]
        g_tot = np.array([t["n_genes"] for t in reversed(active_traits)], dtype=float)
        g_sa = np.array([t["n_sa_genes"] for t in reversed(active_traits)], dtype=float)
        ax1.barh(y, g_tot, height=0.56, color="#0F6D7A", alpha=0.85, label="All Linked Genes")
        ax1.barh(y, g_sa, height=0.56, color="#FF3B30", alpha=0.92, label="S/A High-Priority Cloned")
        for yi, tv, sv in zip(y, g_tot, g_sa):
            txt = f"{int(tv)} ({int(sv)} S/A)" if sv > 0 else f"{int(tv)}"
            ax1.text(tv + max(1.0, float(np.max(g_tot))) * 0.025, yi, txt, va="center", ha="left", fontsize=8.5, color="#334155")
        ax1.set_yticks(y)
        ax1.set_yticklabels(labels, fontsize=8.8)
        ax1.set_xlim(0, max(1.0, float(np.max(g_tot)) * 1.28))
        ax1.set_xlabel("Linked Functional Genes", fontsize=9.5)
        ax1.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=8.3, loc="lower right")
    else:
        ax1.text(0.5, 0.5, "No matched trait categories", ha="center", va="center", color="#64748B")
    ax1.set_title("Agronomic Trait Enrichment of Mutated Genes", fontsize=11.8, fontweight="bold", pad=10, loc="left")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # 右图：Top 12 基因型-表型关联靶点综合评分榜（按等级着色）
    top_g = cloned_gene_summary[:12]
    if top_g:
        y2 = np.arange(len(top_g))
        g_labels = [f"{g['symbol']} ({g['max_impact']})" for g in reversed(top_g)]
        scores = [g["best_score"] for g in reversed(top_g)]
        tier_colors = {"S": "#FF3B30", "A": "#FF9500", "B": "#007AFF", "C": "#94A3B8"}
        cols = [tier_colors.get(g["best_tier"], "#94A3B8") for g in reversed(top_g)]
        ax2.barh(y2, scores, height=0.56, color=cols, alpha=0.92)
        for yi, sc, g in zip(y2, scores, reversed(top_g)):
            ax2.text(sc + 1.5, yi, f"{sc} [{g['best_tier']}]", va="center", ha="left", fontsize=8.5, fontweight="bold", color="#334155")
        ax2.set_yticks(y2)
        ax2.set_yticklabels(g_labels, fontsize=8.8)
        ax2.set_xlim(0, 115)
        ax2.set_xlabel("Genotype-Phenotype Correlation Score (0-100)", fontsize=9.5)
    else:
        ax2.text(0.5, 0.5, "No linked cloned genes", ha="center", va="center", color="#64748B")
    ax2.set_title("Top Ranked Genotype-Phenotype Cloned Targets", fontsize=11.8, fontweight="bold", pad=10, loc="left")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.tight_layout(pad=1.8)
    out_img = os.path.join(plots_dir, f"genotype_phenotype_overview.{out_format}")
    fig.savefig(out_img, dpi=dpi, facecolor="#FFFFFF")
    plt.close(fig)
    return out_img


def _infer_species_from_path_hint(path_text: str) -> str:
    """根据参考基因组或 GFF3 文件名关键词辅助推断目标物种。"""
    low = (path_text or "").lower()
    if not low:
        return ""
    rules = (
        ("arabidopsis", ("arabidopsis", "tair10", "tair", "araport")),
        ("maize", ("maize", "zea_mays", "zm-b73", "b73", "nam-5")),
        ("tomato", ("tomato", "solanum_lycopersicum", "sl3.0", "sl3_", "itag")),
        ("soybean", ("soybean", "glycine_max", "wm82", "w82", "soyzh13")),
        ("rice", ("oryza", "rice", "nip_msu", "nip_rap", "nipponbare", "msu7", "rapdb", "r498", "mh63", "zs97", "zh11", "9311", "93-11")),
    )
    for sp, kws in rules:
        if any(kw in low for kw in kws):
            return sp
    return ""


def _infer_run_species(out_dir: str, variants: list[dict[str, Any]]) -> str:
    """结合任务变异基因编号分布与参考基因组/GFF3 文件名推断当前分析所属物种，防止跨物种短符号串台。"""
    sp_votes: Counter = Counter()
    for v in variants:
        sp = _infer_species_from_id(v.get("gene_id") or "") or _infer_species_from_id(v.get("gene_name") or "")
        if sp:
            sp_votes[sp] += 1
    if sp_votes:
        top_sp, top_cnt = sp_votes.most_common(1)[0]
        total_votes = sum(sp_votes.values())
        if len(sp_votes) == 1 or (top_cnt / total_votes) >= 0.6:
            return top_sp

    for meta_rel in ("summary.json", os.path.join("compare", "compare_summary.json")):
        mp = os.path.join(out_dir, meta_rel)
        if not os.path.isfile(mp):
            continue
        try:
            with open(mp, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            params = meta.get("parameters") or meta
            for key in ("gff", "gff_path", "ref", "ref_path", "genome", "species"):
                val = params.get(key)
                if isinstance(val, str) and val.strip():
                    sp = _infer_species_from_path_hint(val)
                    if sp:
                        return sp
        except Exception:
            pass
    return ""


def build_genotype_phenotype_analysis(
    out_dir: str,
    mode: str,
    kb: PhenotypeKnowledgeBase,
    out_format: str = "png",
    dpi: int = 200,
    stage_cb: Any = None,
) -> dict[str, Any]:
    """对任务变异位点执行克隆基因功能库关联，生成基因型-表型总览与相关性明细表。"""
    pheno_dir = os.path.join(out_dir, "phenotype")
    os.makedirs(pheno_dir, exist_ok=True)

    variants = _load_variants_for_phenotype(out_dir, mode)
    run_species = _infer_run_species(out_dir, variants)
    correlations: list[dict[str, Any]] = []
    gene_lookup_cache: dict[tuple[str, str, str, str], Optional[dict[str, Any]]] = {}

    total_v = len(variants)
    report_step = max(100, min(500, total_v // 10)) if total_v >= 200 else max(total_v, 1)
    for idx, v in enumerate(variants, 1):
        if idx % report_step == 0 or idx == total_v:
            print(f"[克隆库关联] 正在关联候选变异：{idx} / {total_v}", flush=True)
        gid = (v.get("gene_id") or "").strip()
        gname = (v.get("gene_name") or "").strip()
        gdesc = (v.get("gene_desc") or "").strip()
        if not gid and not gname:
            continue
        ck = (gid, gname, gdesc, run_species)
        if ck not in gene_lookup_cache:
            gene_lookup_cache[ck] = kb.lookup(gid, gname, gdesc, preferred_species=run_species)
        hit = gene_lookup_cache[ck]
        if not hit:
            continue

        score, tier, evidence_note = _score_correlation(
            impact=v["impact"],
            mode=mode,
            genetic_ctx=v["genetic_ctx"],
            match_type=hit["match_type"],
            sources=hit["sources"],
        )

        correlations.append({
            "correlation_score": score,
            "correlation_tier": tier,
            "tier_label": TIER_LABELS[tier],
            "evidence_note": evidence_note,
            "chrom": v["chrom"],
            "pos": v["pos"],
            "ref": v["ref"],
            "alt": v["alt"],
            "var_type": v["var_type"],
            "genotype_summary": v["genotype_summary"],
            "genetic_tag": v["genetic_tag"],
            "impact": v["impact"],
            "effect": v["effect"],
            "effect_zh": v["effect_zh"],
            "hgvs_c": v["hgvs_c"],
            "hgvs_p": v["hgvs_p"],
            "gene_id": gid or gname,
            "locus_id": hit.get("locus_id") or gid or gname,
            "species": hit.get("species") or "rice",
            "species_zh": hit.get("species_zh") or _species_label_zh(hit.get("species") or "rice"),
            "symbol": hit["symbol"],
            "aliases": ", ".join(hit["aliases"]),
            "msu_id": hit["msu_id"],
            "rap_id": hit["rap_id"],
            "match_type": hit["match_type"],
            "sources": hit["sources"],
            "sources_text": " + ".join(hit["sources"]),
            "trait_categories": hit["trait_categories"],
            "primary_category": hit["primary_category"],
            "primary_category_zh": hit["primary_category_zh"],
            "keywords": ", ".join(hit["keywords"]),
            "trait_class": hit["trait_class"],
            "phenotype_summary": hit["phenotype_summary"],
            "paper_title": hit["paper_title"],
            "external_links": hit["external_links"],
        })

    # 按相关性评分降序 -> 变异影响严重度 -> 染色体位置排序
    correlations.sort(
        key=lambda r: (
            -r["correlation_score"],
            TIER_ORDER.get(r["correlation_tier"], 9),
            IMPACT_RANK.get(r["impact"], 9),
            _chrom_sort_key(r["chrom"]),
            r["pos"],
        )
    )

    # 按基因去重汇总克隆基因表型总表
    by_gene: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in correlations:
        gkey = f"{r['species']}:{r['msu_id'] or r['rap_id'] or r['locus_id'] or r['gene_id'] or r['symbol']}"
        by_gene[gkey].append(r)

    cloned_gene_summary: list[dict[str, Any]] = []
    for gkey, rows in by_gene.items():
        top = rows[0]
        n_hi = sum(1 for x in rows if x["impact"] == "HIGH")
        n_md = sum(1 for x in rows if x["impact"] == "MODERATE")
        cloned_gene_summary.append({
            "gene_key": gkey,
            "gene_id": top["gene_id"],
            "locus_id": top["locus_id"],
            "species": top["species"],
            "species_zh": top["species_zh"],
            "symbol": top["symbol"],
            "aliases": top["aliases"],
            "msu_id": top["msu_id"],
            "rap_id": top["rap_id"],
            "chrom": top["chrom"],
            "top_pos": top["pos"],
            "top_ref": top["ref"],
            "top_alt": top["alt"],
            "top_effect": top["effect"],
            "top_hgvs": top["hgvs_p"] or top["hgvs_c"] or f"{top['ref']}>{top['alt']}",
            "top_genotype": top["genotype_summary"],
            "max_impact": top["impact"],
            "best_score": top["correlation_score"],
            "best_tier": top["correlation_tier"],
            "tier_label": top["tier_label"],
            "evidence_note": top["evidence_note"],
            "match_type": top["match_type"],
            "sources": top["sources"],
            "sources_text": top["sources_text"],
            "trait_categories": top["trait_categories"],
            "primary_category": top["primary_category"],
            "primary_category_zh": top["primary_category_zh"],
            "keywords": top["keywords"],
            "phenotype_summary": top["phenotype_summary"],
            "paper_title": top["paper_title"],
            "external_links": top["external_links"],
            "n_variants": len(rows),
            "n_high": n_hi,
            "n_moderate": n_md,
        })

    cloned_gene_summary.sort(
        key=lambda g: (-g["best_score"], -g["n_high"], -g["n_moderate"], _chrom_sort_key(g["chrom"]), g["top_pos"])
    )

    # 汇总 9+ 农艺表型大类富集统计
    cat_genes: dict[str, set[str]] = defaultdict(set)
    cat_sa_genes: dict[str, set[str]] = defaultdict(set)
    cat_vars: Counter = Counter()
    cat_high_mod: Counter = Counter()
    cat_symbols: dict[str, list[str]] = defaultdict(list)

    for g in cloned_gene_summary:
        for cid in g["trait_categories"]:
            cat_genes[cid].add(g["gene_key"])
            if g["best_tier"] in ("S", "A"):
                cat_sa_genes[cid].add(g["gene_key"])
            if g["symbol"] not in cat_symbols[cid] and len(cat_symbols[cid]) < 6:
                cat_symbols[cid].append(g["symbol"])

    for r in correlations:
        for cid in r["trait_categories"]:
            cat_vars[cid] += 1
            if r["impact"] in ("HIGH", "MODERATE"):
                cat_high_mod[cid] += 1

    trait_overview: list[dict[str, Any]] = []
    for cat in TRAIT_CATEGORIES:
        cid = cat["id"]
        ng = len(cat_genes.get(cid, set()))
        nsa = len(cat_sa_genes.get(cid, set()))
        nv = int(cat_vars.get(cid, 0))
        nhm = int(cat_high_mod.get(cid, 0))
        trait_overview.append({
            "cat_id": cid,
            "label_zh": cat["label_zh"],
            "label_en": cat["label_en"],
            "n_genes": ng,
            "n_sa_genes": nsa,
            "n_variants": nv,
            "n_high_mod": nhm,
            "top_symbols": cat_symbols.get(cid, []),
        })
    trait_overview.sort(key=lambda t: (-t["n_sa_genes"], -t["n_genes"], -t["n_variants"]))

    # 统计表型总览 KPI
    tier_cnt = Counter(r["correlation_tier"] for r in correlations)
    cloned_only_genes = [g for g in cloned_gene_summary if g["match_type"] in ("cloned_verified", "oryzabase_trait")]
    sa_genes = [g for g in cloned_gene_summary if g["best_tier"] in ("S", "A")]
    top_cand = cloned_gene_summary[0] if cloned_gene_summary else None

    if callable(stage_cb):
        stage_cb("phenotype_plot", "正在生成基因型-表型统计表与 200 DPI 总览图...")

    # 导出 Excel 友好 UTF-8 BOM CSV 文件
    corr_headers = [
        "correlation_tier", "correlation_score", "evidence_note",
        "species_zh", "symbol", "locus_id", "msu_id", "rap_id", "gene_id",
        "primary_category_zh", "keywords", "phenotype_summary", "paper_title", "sources_text",
        "chrom", "pos", "ref", "alt", "var_type", "genotype_summary", "genetic_tag",
        "impact", "effect", "effect_zh", "hgvs_c", "hgvs_p",
    ]
    gene_headers = [
        "best_tier", "best_score", "species_zh", "symbol", "aliases", "locus_id", "msu_id", "rap_id", "gene_id",
        "primary_category_zh", "keywords", "phenotype_summary", "paper_title", "sources_text",
        "chrom", "top_pos", "max_impact", "top_effect", "top_hgvs", "top_genotype",
        "n_variants", "n_high", "n_moderate", "evidence_note",
    ]

    corr_csv_rel = "phenotype/genotype_phenotype_correlations.csv"
    gene_csv_rel = "phenotype/cloned_gene_phenotype_summary.csv"

    with open(os.path.join(out_dir, corr_csv_rel), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=corr_headers, extrasaction="ignore")
        w.writeheader()
        for r in correlations:
            w.writerow(r)

    with open(os.path.join(out_dir, gene_csv_rel), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=gene_headers, extrasaction="ignore")
        w.writeheader()
        for g in cloned_gene_summary:
            w.writerow(g)

    # 保存完整相关性明细供后端毫秒级分页查询
    with open(os.path.join(pheno_dir, "correlations.json"), "w", encoding="utf-8") as fh:
        json.dump(correlations, fh, ensure_ascii=False)

    # 生成 200 DPI 基因型-表型统计图
    plot_rel = None
    try:
        img_path = _generate_phenotype_plot(out_dir, trait_overview, cloned_gene_summary, out_format=out_format, dpi=dpi)
        if img_path and os.path.isfile(img_path):
            plot_rel = os.path.relpath(img_path, out_dir).replace("\\", "/")
    except Exception as exc:
        print(f"[基因型-表型绘图] 非致命警告：{exc}", flush=True)

    kb_stat = kb.get_status()
    chroms_present = sorted({r["chrom"] for r in correlations if r.get("chrom")}, key=_chrom_sort_key)

    summary_payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mode": mode,
        "detected_species": run_species,
        "kb_version": kb_stat.get("version"),
        "kb_total_genes": kb_stat.get("total_indexed_genes", 0),
        "kb_custom_count": kb_stat.get("custom_genes_count", 0),
        "kb_species_breakdown": kb_stat.get("species_breakdown", []),
        "kpi": {
            "n_input_variants": len(variants),
            "n_correlated_variants": len(correlations),
            "n_cloned_variants": sum(1 for r in correlations if r["match_type"] in ("cloned_verified", "oryzabase_trait")),
            "n_linked_genes": len(cloned_gene_summary),
            "n_cloned_genes": len(cloned_only_genes),
            "n_sa_genes": len(sa_genes),
            "n_s_tier": int(tier_cnt.get("S", 0)),
            "n_a_tier": int(tier_cnt.get("A", 0)),
            "n_b_tier": int(tier_cnt.get("B", 0)),
            "n_c_tier": int(tier_cnt.get("C", 0)),
            "n_trait_categories_hit": sum(1 for t in trait_overview if t["n_genes"] > 0),
        },
        "top_candidate": top_cand,
        "top_highlights": cloned_gene_summary[:6],
        "trait_overview": trait_overview,
        "chroms": chroms_present,
        "corr_csv_rel": corr_csv_rel,
        "gene_csv_rel": gene_csv_rel,
        "plot_rel": plot_rel,
    }

    with open(os.path.join(pheno_dir, "phenotype_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary_payload, fh, ensure_ascii=False, indent=2)

    return summary_payload


def load_or_build_phenotype_analysis(out_dir: str, mode: str, kb: PhenotypeKnowledgeBase) -> Optional[dict[str, Any]]:
    summary_path = os.path.join(out_dir, "phenotype", "phenotype_summary.json")
    if os.path.isfile(summary_path):
        try:
            with open(summary_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            pass
    try:
        return build_genotype_phenotype_analysis(out_dir=out_dir, mode=mode, kb=kb)
    except Exception:
        return None


def _filter_correlations(
    rows: list[dict[str, Any]],
    tier: str = "ALL",
    trait_cat: str = "ALL",
    source_scope: str = "ALL",
    impact: str = "ALL",
    chrom: str = "ALL",
    search: str = "",
    species: str = "ALL",
) -> list[dict[str, Any]]:
    t = (tier or "ALL").upper()
    tc = trait_cat or "ALL"
    ss = source_scope or "ALL"
    imp = (impact or "ALL").upper()
    sp = (species or "ALL").lower()
    kw = (search or "").strip().lower()

    out: list[dict[str, Any]] = []
    for r in rows:
        if t == "SA":
            if r.get("correlation_tier") not in ("S", "A"):
                continue
        elif t in ("S", "A", "B", "C"):
            if r.get("correlation_tier") != t:
                continue
        if tc != "ALL" and tc not in (r.get("trait_categories") or []):
            continue
        if sp != "all" and (r.get("species") or "").lower() != sp:
            continue

        r_srcs = r.get("sources") or []
        if ss == "cloned_only" and r.get("match_type") not in ("cloned_verified", "oryzabase_trait"):
            continue
        elif ss == "funrice" and "FunRiceGenes" not in r_srcs:
            continue
        elif ss == "oryzabase" and "Oryzabase" not in r_srcs:
            continue
        elif ss == "tair" and "TAIR/Araport11" not in r_srcs:
            continue
        elif ss == "maizegdb" and not any(x in r_srcs for x in ("MaizeGDB", "NCBI Maize")):
            continue
        elif ss == "sgn" and "SGN Tomato" not in r_srcs:
            continue
        elif ss == "soybase" and "SoyBase" not in r_srcs:
            continue
        elif ss == "custom" and not any(s not in BUILTIN_SOURCES and s != "GFF3注释推断" for s in r_srcs):
            continue

        if imp == "CODING":
            if r.get("impact") not in ("HIGH", "MODERATE"):
                continue
        elif imp in ("HIGH", "MODERATE", "LOW", "MODIFIER"):
            if r.get("impact") != imp:
                continue
        if chrom and chrom != "ALL" and r.get("chrom") != chrom:
            continue
        if kw:
            hay = " ".join([
                str(r.get("symbol") or ""),
                str(r.get("aliases") or ""),
                str(r.get("gene_id") or ""),
                str(r.get("locus_id") or ""),
                str(r.get("msu_id") or ""),
                str(r.get("rap_id") or ""),
                str(r.get("species_zh") or ""),
                str(r.get("sources_text") or ""),
                str(r.get("primary_category_zh") or ""),
                str(r.get("keywords") or ""),
                str(r.get("phenotype_summary") or ""),
                str(r.get("paper_title") or ""),
                str(r.get("effect") or ""),
                str(r.get("hgvs_p") or ""),
                str(r.get("chrom") or ""),
            ]).lower()
            if kw not in hay:
                continue
        out.append(r)
    return out


def query_phenotype_correlations(
    out_dir: str,
    tier: str = "ALL",
    trait_cat: str = "ALL",
    source_scope: str = "ALL",
    impact: str = "ALL",
    chrom: str = "ALL",
    search: str = "",
    sort_by: str = "score",
    page: int = 1,
    page_size: int = 60,
    species: str = "ALL",
) -> dict[str, Any]:
    path = os.path.join(out_dir, "phenotype", "correlations.json")
    if not os.path.isfile(path):
        return {"total": 0, "total_all": 0, "page": 1, "page_size": page_size, "total_pages": 1, "items": []}
    with open(path, "r", encoding="utf-8") as fh:
        rows = json.load(fh)

    filtered = _filter_correlations(rows, tier, trait_cat, source_scope, impact, chrom, search, species=species)
    if sort_by == "pos":
        filtered.sort(key=lambda r: (_chrom_sort_key(r.get("chrom", "")), r.get("pos", 0)))
    elif sort_by == "impact":
        filtered.sort(key=lambda r: (IMPACT_RANK.get(r.get("impact", ""), 9), -r.get("correlation_score", 0)))

    total = len(filtered)
    page_size = max(10, min(200, int(page_size)))
    total_pages = max(1, math.ceil(total / page_size))
    page = max(1, min(total_pages, int(page)))
    start = (page - 1) * page_size
    return {
        "total": total,
        "total_all": len(rows),
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": filtered[start:start + page_size],
    }


def export_phenotype_correlations_csv(
    out_dir: str,
    tier: str = "ALL",
    trait_cat: str = "ALL",
    source_scope: str = "ALL",
    impact: str = "ALL",
    chrom: str = "ALL",
    search: str = "",
    species: str = "ALL",
) -> tuple[str, bytes]:
    path = os.path.join(out_dir, "phenotype", "correlations.json")
    rows = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as fh:
            rows = json.load(fh)
    filtered = _filter_correlations(rows, tier, trait_cat, source_scope, impact, chrom, search, species=species)
    headers = [
        "correlation_tier", "correlation_score", "evidence_note",
        "species_zh", "symbol", "locus_id", "msu_id", "rap_id", "gene_id",
        "primary_category_zh", "keywords", "phenotype_summary", "paper_title", "sources_text",
        "chrom", "pos", "ref", "alt", "var_type", "genotype_summary", "genetic_tag",
        "impact", "effect", "effect_zh", "hgvs_c", "hgvs_p",
    ]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    w.writeheader()
    for r in filtered:
        w.writerow(r)
    tag = f"{trait_cat}_{tier}".replace("/", "_")
    return f"genotype_phenotype_{tag}.csv", ("\ufeff" + buf.getvalue()).encode("utf-8")
