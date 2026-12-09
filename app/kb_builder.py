"""多物种官方基因克隆功能知识库编译工具（水稻 / 拟南芥 / 玉米 / 番茄 / 大豆五物种融合）。

权威数据源（全部官方公开实采）：
1. 水稻 Rice: FunRiceGenes + Oryzabase (NIG) + RAP-DB 2025 双向编号映射
2. 拟南芥 Arabidopsis: TAIR / Araport11（同步自 NCBI Plant Gene Info）
3. 玉米 Maize: MaizeGDB B73 NAM-5.0 经典基因座 + NCBI Maize Gene + Ensembl Entrez 跨版本映射 (v5/v4/v3)
4. 番茄 Tomato: Sol Genomics Network (SGN Curated Tomato Loci)
5. 大豆 Soybean: SoyBase Curated Gene Functions (traits.yml + citations.txt + Wm82 同义映射)
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime
import gzip
import json
import os
import re
from typing import Any

# 9 大标准化农艺表型大类及其匹配规则（中英文双语，覆盖禾谷、茄科、豆科与模式植物）
TRAIT_CATEGORY_RULES: list[tuple[str, str, str, tuple[str, ...]]] = [
    (
        "yield_grain",
        "粒型/果实与产量性状",
        "Yield, Grain & Fruit Size",
        (
            "grain", "yield", "panicle", "spikelet", "grain weight", "grain length",
            "grain width", "grain size", "grain shape", "seed size", "seed weight",
            "100-seed weight", "kernel", "ear size", "ear row", "fasciated ear",
            "fruit size", "fruit weight", "fruit shape", "locule", "carpel",
            "hull", "glume", "lemma", "palea", "tiller number", "grain number",
            "thousand-grain", "1000-grain", "pod", "silique",
        ),
    ),
    (
        "plant_arch",
        "株型与生长发育",
        "Plant Architecture & Growth",
        (
            "plant height", "dwarf", "semi-dwarf", "culm", "internode", "tiller",
            "leaf angle", "architecture", "lodging", "lamina joint", "root",
            "shoot", "stem", "seedling", "vegetative organ", "growth", "branching",
            "shoot branching", "determinacy", "self-pruning", "meristem", "clavata",
            "apical meristem", "stem cell", "ligule",
            "teosinte branched", "ramosa", "knotted", "cell elongation", "stem node",
            "株高", "矮秆", "分蘖", "株型", "有限结荚",
        ),
    ),
    (
        "heading_flower",
        "抽穗/开花与生育期",
        "Heading, Flowering & Maturity",
        (
            "heading", "heading date", "flowering", "flowering time", "flowering locus",
            "florigen", "photoperiod", "circadian", "vernalization", "early heading",
            "late heading", "floral transition", "days to maturity", "maturity",
            "phytochrome", "short-day", "long-day", "constans", "抽穗", "开花", "生育期",
        ),
    ),
    (
        "fertility_repro",
        "育性与花器官发育",
        "Fertility & Reproduction",
        (
            "sterility", "male sterility", "pollen", "anther", "fertility", "embryo",
            "ovule", "stigma", "floral", "flower", "meiosis",
            "seed setting", "gametophyte", "reproductive organ", "hybrid sterility",
            "seed dormancy", "germination", "vivipary", "petal", "sepal", "stamen",
            "floral meristem", "tassel", "不育", "育性", "花粉",
        ),
    ),
    (
        "biotic_stress",
        "抗病与抗虫性",
        "Disease & Pest Resistance",
        (
            "blast", "blight", "bacterial blight", "bacterial", "sheath blight",
            "planthopper", "disease resistance", "resistance", "immunity", "defense",
            "disease", "pathogen", "fungal", "virus", "lesion mimic", "insect",
            "herbivore", "pamp", "magnaporthe", "xanthomonas", "xoo", "nematode",
            "cyst nematode", "stripe virus", "mildew", "wilt", "phytophthora",
            "mosaic virus", "polygalacturonase inhibiting",
            "稻瘟病", "白叶枯", "抗病", "抗虫", "胞囊线虫",
        ),
    ),
    (
        "abiotic_stress",
        "抗逆与环境适应",
        "Abiotic Stress Tolerance",
        (
            "drought", "salt", "salinity", "cold", "chilling", "heat", "thermotolerance",
            "submergence", "flooding", "osmotic", "oxidative", "cadmium", "arsenic",
            "aluminum", "heavy metal", "stress", "tolerance", "aba", "water deficit",
            "freezing", "uv", "tolerance and resistance", "耐旱", "耐盐", "耐冷", "抗逆",
        ),
    ),
    (
        "grain_quality",
        "品质、成熟与次生代谢",
        "Quality, Ripening & Metabolism",
        (
            "amylose", "starch", "waxy", "glutinous", "grain quality", "opaque endosperm",
            "sugary", "shrunken", "opaque", "zein",
            "chalk", "chalkiness", "aroma", "fragrance", "ripening", "lycopene",
            "carotenoid", "phytoene", "ethylene", "fruit color", "flavor",
            "eating quality", "cooking", "gelatinization", "anthocyanin", "flavonoid",
            "isoflavone", "saponin", "soyasaponin", "oil content", "fatty acid",
            "linolenic", "pigment", "pericarp", "coloration", "lipid", "sucrose",
            "sugar", "protein content", "quality", "lignin", "brown midrib",
            "cellulose", "cell wall", "直链淀粉", "糯性", "垩白", "香味", "品质", "成熟",
        ),
    ),
    (
        "leaf_chloroplast",
        "叶片形态与叶绿素/衰老",
        "Leaf, Chloroplast & Senescence",
        (
            "chlorophyll", "chloroplast", "photosynthesis", "yellow leaf", "albino",
            "stripe", "spotted leaf", "senescence", "leaf senescence", "leaf rolling",
            "leaf width", "stomata", "leaf", "green", "virescent", "necrosis",
            "trichome", "cuticle", "wax", "叶色", "黄叶", "早衰", "卷叶",
        ),
    ),
    (
        "nutrient_hormone",
        "养分高效、共生与激素调控",
        "Nutrient Use, Nodulation & Hormones",
        (
            "nitrogen", "nitrate", "ammonium", "phosphate", "phosphorus", "potassium",
            "iron", "zinc", "boron", "silicon", "copper", "manganese", "nutrient",
            "nodulation", "nodule", "rhizobia", "symbiosis", "transporter",
            "auxin", "gibberellin", "cytokinin", "brassinosteroid",
            "strigolactone", "jasmonate", "salicylic", "biochemical character",
            "氮高效", "磷高效", "结瘤", "赤霉素", "生长素",
        ),
    ),
]

SPECIES_LABELS: dict[str, dict[str, str]] = {
    "rice": {"zh": "水稻", "en": "Oryza sativa"},
    "arabidopsis": {"zh": "拟南芥", "en": "Arabidopsis thaliana"},
    "maize": {"zh": "玉米", "en": "Zea mays"},
    "tomato": {"zh": "番茄", "en": "Solanum lycopersicum"},
    "soybean": {"zh": "大豆", "en": "Glycine max"},
}


def _clean_msu(raw: str) -> str:
    s = (raw or "").strip()
    if not s or s.lower() in ("none", "na", "n/a", "-"):
        return ""
    s = re.split(r"[,;\s|]+", s)[0].strip()
    if "." in s and s.upper().startswith("LOC_OS"):
        s = s.split(".", 1)[0]
    return s


def _clean_rap(raw: str) -> str:
    s = (raw or "").strip()
    if not s or s.lower() in ("none", "na", "n/a", "-"):
        return ""
    s = re.split(r"[,;\s|]+", s)[0].strip()
    m = re.match(r"^(Os\d{2})[tTgG](\d{7})", s, re.IGNORECASE)
    if m:
        return f"{m.group(1).capitalize()}g{m.group(2)}"
    return s


def _clean_solyc(raw: str) -> str:
    s = (raw or "").strip()
    m = re.search(r"(Solyc\d{2}g\d{6})", s, re.IGNORECASE)
    if m:
        body = m.group(1)
        return "Solyc" + body[5:7] + "g" + body[8:]
    return ""


def _clean_glyma(raw: str) -> str:
    """将 Glyma.19G145200 / GLYMA_19G145200 / glyma.Wm82.gnm4.ann1.Glyma.19G145200 统一归一化为 Glyma.19G145200。"""
    s = (raw or "").strip()
    m = re.search(r"Glyma[._](\d{2}G\d{6})", s, re.IGNORECASE)
    if m:
        return f"Glyma.{m.group(1).upper()}"
    return ""


_COMPILED_TRAIT_RULES: list[tuple[int, str, list[tuple[str, Any, int]]]] = []
for _idx, (_cid, _zh, _en, _kws) in enumerate(TRAIT_CATEGORY_RULES):
    _items: list[tuple[str, Any, int]] = []
    for _kw in _kws:
        _bonus = 2 if (" " in _kw or len(_kw) >= 8) else 1
        # 对长度 <= 5 的纯 ASCII 英文短词使用词边界正则（允许紧跟编号如 dwarf8 / leaf1），避免 "stem" 误中 "system"、"wax" 误中 "waxy"
        if len(_kw) <= 5 and _kw.isascii() and _kw.isalpha():
            _items.append((_kw, re.compile(rf"\b{re.escape(_kw)}(?:\b|(?=\d))"), _bonus))
        else:
            _items.append((_kw, None, _bonus))
    _COMPILED_TRAIT_RULES.append((_idx, _cid, _items))


def classify_trait_categories(text_blob: str, primary_hint: str = "") -> list[str]:
    """按加权关键词得分判定最精准的主表型大类（最多返回 3 个，首位为核心主表型）。"""
    low_all = (text_blob or "").lower()
    low_pri = (primary_hint or "").lower()
    if not low_all.strip() and not low_pri.strip():
        return ["other_cloned"]

    scores: list[tuple[int, int, str]] = []
    for idx, cat_id, kw_items in _COMPILED_TRAIT_RULES:
        sc = 0
        for kw, pat, bonus in kw_items:
            if low_pri:
                hit_pri = bool(pat.search(low_pri)) if pat is not None else (kw in low_pri)
                if hit_pri:
                    sc += 3 * bonus
            if low_all:
                hit_all = bool(pat.search(low_all)) if pat is not None else (kw in low_all)
                if hit_all:
                    sc += bonus
        if sc > 0:
            scores.append((sc, -idx, cat_id))

    if not scores:
        return ["other_cloned"]
    scores.sort(reverse=True)
    return [cid for _sc, _neg_idx, cid in scores[:3]]


def _parse_soybase_traits_yaml(yaml_path: str) -> list[dict[str, Any]]:
    """纯 Python 轻量解析 SoyBase glyma.traits.yml（无需安装 PyYAML）。"""
    if not os.path.isfile(yaml_path):
        return []
    text = open(yaml_path, "r", encoding="utf-8", errors="replace").read()
    raw_docs = [d.strip() for d in re.split(r"(?m)^---\s*$", text) if d.strip()]
    parsed: list[dict[str, Any]] = []

    for doc in raw_docs:
        rec: dict[str, Any] = {
            "symbols": [],
            "long_name": "",
            "pub_name": "",
            "full_id": "",
            "synopsis": "",
            "traits": [],
            "citations": [],
            "pmids": [],
            "comments": [],
        }
        lines = doc.splitlines()
        cur_section = ""
        cur_multiline_key = ""
        i = 0
        while i < len(lines):
            ln = lines[i]
            stripped = ln.strip()
            if not stripped or stripped.startswith("#"):
                i += 1
                continue
            indent = len(ln) - len(ln.lstrip(" "))
            if indent == 0 and ":" in ln:
                cur_multiline_key = ""
                k, v = ln.split(":", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                cur_section = k
                if k == "gene_symbol_long":
                    rec["long_name"] = v
                    cur_multiline_key = "long_name"
                elif k == "gene_model_pub_name":
                    rec["pub_name"] = v
                elif k == "gene_model_full_id":
                    rec["full_id"] = v
                elif k == "phenotype_synopsis":
                    rec["synopsis"] = v
                    cur_multiline_key = "synopsis"
            elif cur_multiline_key and indent > 0 and not stripped.startswith("- "):
                rec[cur_multiline_key] = (rec[cur_multiline_key] + " " + stripped).strip()
            elif cur_section == "gene_symbols" and stripped.startswith("- "):
                val = stripped[2:].strip().strip('"').strip("'")
                if val:
                    rec["symbols"].append(val)
            elif cur_section == "traits":
                m_en = re.match(r"^(?:-\s*)?entity_name:\s*(.+)$", stripped)
                if m_en:
                    val = m_en.group(1).strip().strip('"').strip("'")
                    if val and val not in rec["traits"]:
                        rec["traits"].append(val)
            elif cur_section == "references":
                m_cit = re.match(r"^(?:-\s*)?citation:\s*(.+)$", stripped)
                m_pm = re.match(r"^(?:-\s*)?pmid:\s*(\d+)", stripped)
                if m_cit:
                    rec["citations"].append(m_cit.group(1).strip().strip('"').strip("'"))
                elif m_pm:
                    rec["pmids"].append(m_pm.group(1).strip())
            elif cur_section == "comments":
                if stripped.startswith("- "):
                    rec["comments"].append(stripped[2:].strip())
                elif rec["comments"]:
                    rec["comments"][-1] = (rec["comments"][-1] + " " + stripped).strip()
            i += 1
        if rec["symbols"] or rec["pub_name"] or rec["full_id"]:
            parsed.append(rec)
    return parsed


def _parse_rice_records(raw_dir: str) -> tuple[list[dict[str, Any]], dict[str, str], list[dict[str, Any]]]:
    """解析水稻 FunRiceGenes + Oryzabase + RAP-MSU 2025。"""
    rap_to_msu: dict[str, str] = {}
    msu_to_rap: dict[str, str] = {}

    rap_msu_file = os.path.join(raw_dir, "RAP-MSU_2025-03-19.txt.gz")
    if os.path.isfile(rap_msu_file):
        with gzip.open(rap_msu_file, "rt", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                parts = line.strip().split("\t")
                if len(parts) < 2:
                    continue
                rap = _clean_rap(parts[0])
                msu_raw = parts[1].strip()
                if not rap or not msu_raw or msu_raw.lower() == "none":
                    continue
                msu_list = []
                for tok in msu_raw.split(","):
                    cm = _clean_msu(tok)
                    if cm and cm not in msu_list:
                        msu_list.append(cm)
                if msu_list:
                    rap_to_msu.setdefault(rap, msu_list[0])
                    for m in msu_list:
                        msu_to_rap.setdefault(m, rap)

    genes: dict[str, dict[str, Any]] = {}

    def _get_or_create(msu_id: str, rap_id: str, symbol: str) -> dict[str, Any]:
        msu = _clean_msu(msu_id)
        rap = _clean_rap(rap_id)
        if rap and not msu:
            msu = rap_to_msu.get(rap, "")
        if msu and not rap:
            rap = msu_to_rap.get(msu, "")
        key = msu or rap or f"SYM:{symbol.split('|')[0].strip()}"
        rec = genes.get(key)
        if rec is None:
            rec = {
                "key": key,
                "msu_id": msu,
                "rap_id": rap,
                "symbol": "",
                "aliases": [],
                "name": "",
                "keywords": [],
                "trait_class": "",
                "phenotype": "",
                "paper_title": "",
                "sources": [],
            }
            genes[key] = rec
        else:
            if msu and not rec["msu_id"]:
                rec["msu_id"] = msu
            if rap and not rec["rap_id"]:
                rec["rap_id"] = rap
        return rec

    def _merge_symbols(rec: dict[str, Any], raw_sym: str) -> None:
        if not raw_sym:
            return
        toks = [t.strip() for t in re.split(r"[|;]+|,(?![^(]*\))", raw_sym) if t.strip() and t.strip() != "_"]
        for t in toks:
            t = t.strip().strip("*")
            if not t or len(t) > 48:
                continue
            if not rec["symbol"]:
                rec["symbol"] = t
            elif t.lower() != rec["symbol"].lower() and all(t.lower() != a.lower() for a in rec["aliases"]) and len(rec["aliases"]) < 6:
                rec["aliases"].append(t)

    fun_count = 0
    fun_info_file = os.path.join(raw_dir, "funrice_geneInfo.txt")
    if os.path.isfile(fun_info_file):
        with open(fun_info_file, "r", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                sym = (row.get("Symbol") or "").strip()
                rap = (row.get("RAPdb") or "").strip()
                msu = (row.get("MSU") or "").strip()
                if not (sym or rap or msu):
                    continue
                rec = _get_or_create(msu, rap, sym)
                _merge_symbols(rec, sym)
                if "FunRiceGenes" not in rec["sources"]:
                    rec["sources"].append("FunRiceGenes")
                    fun_count += 1

    fun_kw_file = os.path.join(raw_dir, "funrice_geneKeyword.txt")
    kw_by_key: dict[str, Counter] = defaultdict(Counter)
    title_by_key: dict[str, str] = {}
    if os.path.isfile(fun_kw_file):
        with open(fun_kw_file, "r", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                sym = (row.get("Symbol") or "").strip()
                rap = (row.get("RAPdb") or "").strip()
                msu = (row.get("MSU") or "").strip()
                kw = (row.get("Keyword") or "").strip()
                title = (row.get("Title") or "").strip()
                if not (sym or rap or msu):
                    continue
                rec = _get_or_create(msu, rap, sym)
                _merge_symbols(rec, sym)
                if "FunRiceGenes" not in rec["sources"]:
                    rec["sources"].append("FunRiceGenes")
                k = rec["key"]
                if kw:
                    kw_by_key[k][kw] += 1
                if title and k not in title_by_key:
                    title_by_key[k] = title[:170]

    for k, counter in kw_by_key.items():
        if k in genes:
            genes[k]["keywords"] = [w for w, _ in counter.most_common(5)]
    for k, title in title_by_key.items():
        if k in genes:
            genes[k]["paper_title"] = title

    ory_count = 0
    ory_file = os.path.join(raw_dir, "oryzabase_genes.txt")
    if os.path.isfile(ory_file):
        with open(ory_file, "r", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                rap = _clean_rap(row.get("RAP ID") or "")
                msu = _clean_msu(row.get("MSU ID") or "")
                if not rap and not msu:
                    continue
                sym = (row.get("CGSNL Gene Symbol") or "").strip()
                syn = (row.get("Gene symbol synonym(s)") or "").strip()
                gname = (row.get("CGSNL Gene Name") or "").strip()
                tc = (row.get("Trait Class") or "").strip()
                expl = (row.get("Explanation") or "").strip()
                if not (sym or syn or tc or gname):
                    continue
                rec = _get_or_create(msu, rap, sym or syn)
                _merge_symbols(rec, sym)
                if syn:
                    _merge_symbols(rec, syn)
                if gname and not rec["name"]:
                    rec["name"] = gname[:130]
                if tc and not rec["trait_class"]:
                    rec["trait_class"] = tc[:130]
                if expl and not rec["phenotype"]:
                    rec["phenotype"] = re.sub(r"\s+", " ", expl)[:180]
                if "Oryzabase" not in rec["sources"]:
                    rec["sources"].append("Oryzabase")
                    ory_count += 1

    out: list[dict[str, Any]] = []
    for rec in genes.values():
        if not rec["msu_id"] and not rec["rap_id"] and not rec["symbol"]:
            continue
        # 若存在 FunRiceGenes 人工关键词，优先以关键词 + 基因名为核心权重，trait_class 作为补充
        if rec["keywords"]:
            pri = " | ".join([" ".join(rec["keywords"][:5]), rec["name"]])
            blob = " | ".join([pri, rec["trait_class"], rec["phenotype"], rec["paper_title"]])
        else:
            pri = " | ".join([rec["trait_class"], rec["name"]])
            blob = " | ".join([pri, rec["phenotype"], rec["paper_title"]])
        entry: dict[str, Any] = {
            "sp": "rice",
            "s": rec["symbol"] or rec["msu_id"] or rec["rap_id"],
            "c": classify_trait_categories(blob, primary_hint=pri),
            "src": rec["sources"],
        }
        if rec["msu_id"]:
            entry["m"] = rec["msu_id"]
        if rec["rap_id"]:
            entry["r"] = rec["rap_id"]
        if rec["aliases"]:
            entry["a"] = rec["aliases"][:4]
        if rec["name"]:
            entry["n"] = rec["name"]
        if rec["keywords"]:
            entry["k"] = rec["keywords"][:5]
        if rec["trait_class"]:
            entry["tc"] = rec["trait_class"]
        if rec["phenotype"]:
            entry["p"] = rec["phenotype"]
        if rec["paper_title"]:
            entry["ref"] = rec["paper_title"]
        out.append(entry)

    src_meta = [
        {"name": "FunRiceGenes (水稻)", "species": "rice", "url": "https://funricegenes.github.io/", "count": fun_count},
        {"name": "Oryzabase (水稻)", "species": "rice", "url": "https://shigen.nig.ac.jp/rice/oryzabase/", "count": ory_count},
        {"name": "RAP-DB 映射 (水稻)", "species": "rice", "url": "https://rapdb.dna.naro.go.jp/", "count": len(rap_to_msu)},
    ]
    return out, rap_to_msu, src_meta


def _parse_arabidopsis_records(raw_dir: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """解析拟南芥 TAIR / Araport11 已命名功能表征基因（来源 NCBI Plant Gene Info 同步 TAIR）。"""
    fp = os.path.join(raw_dir, "tair_ncbi_gene_info.gz")
    if not os.path.isfile(fp):
        return [], []
    out: list[dict[str, Any]] = []
    with gzip.open(fp, "rt", encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            sym = (row.get("Symbol") or "").strip()
            lt = (row.get("LocusTag") or "").strip().upper()
            if not lt or not sym:
                continue
            # 仅收录经 TAIR 命名/克隆表征的基因（Symbol 不同于裸编号 ATxGxxxxx）
            if sym.upper() == lt or re.match(r"^AT[1-5CM]G\d+", sym, re.IGNORECASE):
                continue
            desc = (row.get("description") or "").strip()
            full_nm = (row.get("Full_name_from_nomenclature_authority") or "").strip()
            if full_nm == "-":
                full_nm = ""
            raw_syns = (row.get("Synonyms") or "").strip()
            aliases = []
            full_aliases = []
            if raw_syns and raw_syns != "-":
                for t in raw_syns.split("|"):
                    t = t.strip()
                    if not t or re.match(r"^[A-Z]\d+[A-Z]\d+\.\d+$", t) or re.match(r"^[A-Z]\d+[A-Z]\d+_\d+$", t):
                        continue
                    if " " in t:
                        if len(full_aliases) < 2:
                            full_aliases.append(t)
                    elif t.lower() != sym.lower() and len(t) <= 24 and len(aliases) < 4:
                        aliases.append(t)

            pheno = full_aliases[0] if full_aliases else (full_nm or desc)
            if full_aliases and desc and desc.lower() not in pheno.lower():
                pheno = f"{full_aliases[0]}; {desc}"
            pri = " | ".join([sym, full_aliases[0] if full_aliases else "", full_nm])
            blob = " | ".join([pri, " ".join(full_aliases[1:]), desc])
            entry: dict[str, Any] = {
                "sp": "arabidopsis",
                "id": lt,
                "s": sym,
                "c": classify_trait_categories(blob, primary_hint=pri),
                "src": ["TAIR/Araport11"],
            }
            if aliases:
                entry["a"] = aliases
            if desc and desc != "-":
                entry["n"] = desc[:130]
            if pheno and pheno != "-":
                entry["p"] = pheno[:190]
            out.append(entry)

    meta = [{"name": "TAIR / Araport11 (拟南芥)", "species": "arabidopsis", "url": "https://www.arabidopsis.org/", "count": len(out)}]
    return out, meta


def _parse_maize_records(raw_dir: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """融合 MaizeGDB B73 NAM-5.0 经典基因座表 + NCBI Maize Gene + Ensembl Entrez 跨版本编号 (v5/v4/v3)。"""
    locus_file = os.path.join(raw_dir, "maize_b73_locus.txt.gz")
    ncbi_file = os.path.join(raw_dir, "maize_ncbi_gene_info.gz")
    entrez_file = os.path.join(raw_dir, "maize_ensembl_entrez.tsv.gz")
    if not os.path.isfile(locus_file) and not os.path.isfile(ncbi_file):
        return [], []

    # 1. Ensembl Entrez 映射：EntrezGene ID -> Zm00001eb...
    entrez_to_eb: dict[str, str] = {}
    if os.path.isfile(entrez_file):
        with gzip.open(entrez_file, "rt", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                gid = (row.get("gene_stable_id") or "").strip()
                xr = (row.get("xref") or "").strip()
                if gid.startswith("Zm00001eb") and xr.isdigit():
                    entrez_to_eb.setdefault(xr, gid)

    # 2. MaizeGDB B73 v5 经典基因符号映射：Zm00001eb... -> [tb1, d8, ...]
    b73_syms: dict[str, list[str]] = defaultdict(list)
    _NOISE_LOCUS_RE = re.compile(
        r"^(\d+|A0A[0-9A-Z]+|B\d[A-Z0-9]{4,}|C0[A-Z0-9]{4,}|K7[A-Z0-9]{4,}|Q\d[A-Z0-9]{4,}|P\d[A-Z0-9]{4,}"
        r"|LOC\d+|GRMZM\w+|Zm00001\w+|ZEAMMB\w+|AC\d+\w*|AY\d+\w*|AF\d+\w*|CL\d+\w*"
        r"|pco\d+\w*|umc\d+\w*|bnlg\d+\w*|phi\d+\w*|IDP\d+\w*|TIDP\d+\w*|gpm\d+\w*|csu\d+\w*|mmp\d+\w*)$",
        re.IGNORECASE,
    )
    if os.path.isfile(locus_file):
        with gzip.open(locus_file, "rt", encoding="utf-8", errors="replace") as fh:
            next(fh, None)
            for ln in fh:
                parts = ln.strip().split("\t")
                if len(parts) < 2:
                    continue
                gm, loc = parts[0].strip(), parts[1].strip()
                if not gm.startswith("Zm00001eb") or not loc or len(loc) > 32:
                    continue
                if _NOISE_LOCUS_RE.match(loc):
                    continue
                if loc not in b73_syms[gm] and len(b73_syms[gm]) < 5:
                    b73_syms[gm].append(loc)

    # 3. 读取 NCBI Maize Gene Info（补充功能描述、别名、v4 Zm00001d 与 v3 GRMZM2G 编号）
    ncbi_by_eb: dict[str, dict[str, Any]] = {}
    extra_ncbi_named: list[dict[str, Any]] = []
    if os.path.isfile(ncbi_file):
        with gzip.open(ncbi_file, "rt", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                gene_id = (row.get("GeneID") or "").strip()
                sym = (row.get("Symbol") or "").strip()
                lt = (row.get("LocusTag") or "").strip()
                syns_raw = (row.get("Synonyms") or "").strip()
                xrefs = (row.get("dbXrefs") or "").strip()
                desc = (row.get("description") or "").strip()
                other = (row.get("Other_designations") or "").strip()

                eb = ""
                m_eb = re.search(r"(Zm00001eb\d+)", xrefs + " " + syns_raw)
                if m_eb:
                    eb = m_eb.group(1)
                elif gene_id in entrez_to_eb:
                    eb = entrez_to_eb[gene_id]

                alt_ids: list[str] = []
                m_v4 = re.search(r"(Zm00001d\d+)", lt + " " + syns_raw)
                if m_v4:
                    alt_ids.append(m_v4.group(1))
                for m_v3 in re.findall(r"(GRMZM[0-9A-Z]+)", syns_raw + " " + lt):
                    if m_v3 not in alt_ids and len(alt_ids) < 3:
                        alt_ids.append(m_v3)

                clean_syns = []
                if syns_raw and syns_raw != "-":
                    for t in syns_raw.split("|"):
                        t = t.strip()
                        if t and not _NOISE_LOCUS_RE.match(t) and len(t) <= 24 and t not in clean_syns:
                            clean_syns.append(t)

                is_named_sym = bool(sym and not _NOISE_LOCUS_RE.match(sym))
                info = {
                    "eb": eb,
                    "sym": sym if is_named_sym else "",
                    "syns": clean_syns[:5],
                    "alt_ids": alt_ids,
                    "desc": "" if desc in ("-", "uncharacterized protein", "") else desc,
                    "other": "" if other == "-" else other.split("|")[0][:120],
                }
                if eb:
                    prev = ncbi_by_eb.get(eb)
                    if prev is None or (info["sym"] and not prev["sym"]) or (info["desc"] and not prev["desc"]):
                        ncbi_by_eb[eb] = info
                elif is_named_sym and info["alt_ids"]:
                    extra_ncbi_named.append(info)

    # 4. 合并：优先收录所有 MaizeGDB B73 v5 经典/命名位点 + NCBI 命名玉米基因
    merged_ebs = sorted(set(b73_syms.keys()) | {eb for eb, v in ncbi_by_eb.items() if v["sym"] or v["syns"]})
    out: list[dict[str, Any]] = []
    for eb in merged_ebs:
        mg_list = b73_syms.get(eb, [])
        nb = ncbi_by_eb.get(eb) or {}
        # 优先采用短小经典的 MaizeGDB 符号（如 tb1 / o2 / wx1 / kn1 / d8），其次 NCBI Symbol
        cand_syms = list(mg_list)
        if nb.get("sym") and nb["sym"].lower() not in {x.lower() for x in cand_syms}:
            cand_syms.append(nb["sym"])
        for x in nb.get("syns") or []:
            if x.lower() not in {c.lower() for c in cand_syms}:
                cand_syms.append(x)
        if not cand_syms:
            continue

        primary_sym = cand_syms[0]
        aliases = cand_syms[1:5]
        desc = nb.get("desc") or nb.get("other") or ""
        sources = []
        if mg_list:
            sources.append("MaizeGDB")
        if nb.get("sym") or nb.get("desc"):
            sources.append("NCBI Maize")
        if not sources:
            sources = ["MaizeGDB"]

        pri = " | ".join([primary_sym, " ".join(aliases), desc])
        entry: dict[str, Any] = {
            "sp": "maize",
            "id": eb,
            "s": primary_sym,
            "c": classify_trait_categories(pri, primary_hint=pri),
            "src": sources,
        }
        if nb.get("alt_ids"):
            entry["x"] = nb["alt_ids"][:3]
        if aliases:
            entry["a"] = aliases
        if desc:
            entry["n"] = desc[:130]
            entry["p"] = desc[:180]
        out.append(entry)

    # 补充未映到 v5 但含 v4/v3 ID 的经典 NCBI 玉米基因
    for nb in extra_ncbi_named:
        prim_id = nb["alt_ids"][0]
        entry = {
            "sp": "maize",
            "id": prim_id,
            "s": nb["sym"],
            "c": classify_trait_categories(f"{nb['sym']} {nb['desc']}", primary_hint=nb["desc"]),
            "src": ["MaizeGDB", "NCBI Maize"],
        }
        if len(nb["alt_ids"]) > 1:
            entry["x"] = nb["alt_ids"][1:3]
        if nb["syns"]:
            entry["a"] = nb["syns"][:4]
        if nb["desc"]:
            entry["n"] = nb["desc"][:130]
            entry["p"] = nb["desc"][:180]
        out.append(entry)

    meta = [{"name": "MaizeGDB B73 v5 (玉米)", "species": "maize", "url": "https://www.maizegdb.org/", "count": len(out)}]
    return out, meta


def _parse_tomato_records(raw_dir: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """解析番茄 Sol Genomics Network (SGN) 人工审校已克隆/命名基因座（精确对应 Solyc 编号）。"""
    fp = os.path.join(raw_dir, "sgn_tomato_loci.txt")
    if not os.path.isfile(fp):
        return [], []
    by_solyc: dict[str, dict[str, Any]] = {}
    with open(fp, "r", encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            gm = _clean_solyc(row.get("gene_model") or "")
            sym = (row.get("locus_symbol") or "").strip()
            if not gm or not sym or sym.lower().startswith("solyc"):
                continue
            name = (row.get("locus_name") or "").strip()
            desc = re.sub(r"\s+", " ", (row.get("description") or "").strip())
            sp_ann = (row.get("SP_annotations") or "").strip()
            prev = by_solyc.get(gm)
            if prev is None:
                by_solyc[gm] = {
                    "id": gm,
                    "s": sym,
                    "a": [],
                    "name": name,
                    "desc": desc,
                    "sp_ann": sp_ann,
                }
            else:
                if sym.lower() != prev["s"].lower() and sym not in prev["a"] and len(prev["a"]) < 4:
                    prev["a"].append(sym)
                if len(desc) > len(prev["desc"]):
                    prev["desc"] = desc
                if not prev["name"] and name:
                    prev["name"] = name

    out: list[dict[str, Any]] = []
    for rec in by_solyc.values():
        pheno = rec["desc"] or rec["name"]
        if rec["name"] and rec["desc"] and rec["name"].lower() not in rec["desc"].lower():
            pheno = f"{rec['name']} — {rec['desc']}"
        pri = " | ".join([rec["s"], rec["name"]])
        blob = " | ".join([pri, rec["desc"], rec["sp_ann"]])
        entry: dict[str, Any] = {
            "sp": "tomato",
            "id": rec["id"],
            "s": rec["s"],
            "c": classify_trait_categories(blob, primary_hint=pri),
            "src": ["SGN Tomato"],
        }
        if rec["a"]:
            entry["a"] = rec["a"]
        if rec["name"]:
            entry["n"] = rec["name"][:130]
        if pheno:
            entry["p"] = pheno[:200]
        out.append(entry)

    meta = [{"name": "Sol Genomics SGN (番茄)", "species": "tomato", "url": "https://solgenomics.net/", "count": len(out)}]
    return out, meta


def _parse_soybean_records(raw_dir: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """解析大豆 SoyBase 专家人工审校功能基因表（traits.yml + citations.txt + Wm82 v1/v2/v4 编号映射）。"""
    yml_file = os.path.join(raw_dir, "soybase_traits.yml")
    cit_file = os.path.join(raw_dir, "soybase_citations.txt")
    syn_file = os.path.join(raw_dir, "soy_wm82a2_syn.txt.gz")
    if not os.path.isfile(yml_file):
        return [], []

    # 1. 构建 PMID / 短引用 -> 论文完整标题映射
    cit_by_pmid: dict[str, str] = {}
    cit_by_short: dict[str, str] = {}
    if os.path.isfile(cit_file):
        with open(cit_file, "r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                parts = ln.rstrip("\r\n").split("\t")
                if len(parts) >= 4:
                    pmid, short_c, full_c = parts[1].strip(), parts[2].strip(), parts[3].strip()
                    if pmid and pmid != "null":
                        cit_by_pmid[pmid] = full_c[:180]
                    if short_c:
                        cit_by_short[short_c] = full_c[:180]

    # 2. 构建 Glyma.19G145200 -> Wm82.v1 Glyma19g... 同义编号映射
    v2_to_v1: dict[str, str] = {}
    if os.path.isfile(syn_file):
        with gzip.open(syn_file, "rt", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                parts = ln.strip().split("\t")
                if len(parts) >= 2:
                    g2 = _clean_glyma(parts[0])
                    g1 = parts[1].strip()
                    if g2 and g1 and g2 not in v2_to_v1:
                        v2_to_v1[g2] = g1

    docs = _parse_soybase_traits_yaml(yml_file)
    by_key: dict[str, dict[str, Any]] = {}
    for d in docs:
        glyma_id = _clean_glyma(d["full_id"]) or _clean_glyma(d["pub_name"])
        pub_raw = (d["pub_name"] or "").strip()
        primary_id = glyma_id or pub_raw
        syms = d["symbols"]
        if not primary_id and not syms:
            continue
        sym = syms[0] if syms else primary_id
        alt_ids: list[str] = []
        if glyma_id:
            # 同步挂接 Ensembl Plants 命名格式 GLYMA_19G145200 与 Wm82 v1 旧编号
            ens_id = "GLYMA_" + glyma_id.split(".", 1)[1]
            alt_ids.append(ens_id)
            if glyma_id in v2_to_v1:
                alt_ids.append(v2_to_v1[glyma_id])
        if pub_raw and pub_raw != primary_id and pub_raw not in alt_ids and not pub_raw.startswith("NM_"):
            alt_ids.append(pub_raw)

        paper = ""
        for pm in d["pmids"]:
            if pm in cit_by_pmid:
                paper = cit_by_pmid[pm]
                break
        if not paper:
            for sc in d["citations"]:
                if sc in cit_by_short:
                    paper = cit_by_short[sc]
                    break
        if not paper and d["citations"]:
            paper = d["citations"][0]

        pheno = d["synopsis"] or (d["comments"][0] if d["comments"] else d["long_name"])
        traits_kw = d["traits"][:5]
        pri = " | ".join([" ".join(traits_kw), d["synopsis"], d["long_name"]])
        blob = " | ".join([pri, " ".join(d["comments"][:2]), paper])

        entry: dict[str, Any] = {
            "sp": "soybean",
            "id": primary_id,
            "s": sym,
            "c": classify_trait_categories(blob, primary_hint=pri),
            "src": ["SoyBase"],
        }
        if alt_ids:
            entry["x"] = alt_ids[:3]
        if len(syms) > 1:
            entry["a"] = syms[1:5]
        if d["long_name"]:
            entry["n"] = d["long_name"][:130]
        if traits_kw:
            entry["k"] = traits_kw
        if pheno:
            entry["p"] = re.sub(r"\s+", " ", pheno)[:200]
        if paper:
            entry["ref"] = paper[:180]
        by_key[primary_id.upper() or sym.upper()] = entry

    out = list(by_key.values())
    meta = [{"name": "SoyBase Curated (大豆)", "species": "soybean", "url": "https://www.soybase.org/", "count": len(out)}]
    return out, meta


def build_kb_from_raw(raw_dir: str, out_path: str) -> dict[str, Any]:
    """解析五大物种（水稻/拟南芥/玉米/番茄/大豆）官方克隆基因文件，输出紧凑 gzip JSON 知识库。"""
    all_genes: list[dict[str, Any]] = []
    sources_meta: list[dict[str, Any]] = []

    rice_genes, rap_to_msu, rice_meta = _parse_rice_records(raw_dir)
    all_genes.extend(rice_genes)
    sources_meta.extend(rice_meta)

    at_genes, at_meta = _parse_arabidopsis_records(raw_dir)
    all_genes.extend(at_genes)
    sources_meta.extend(at_meta)

    zm_genes, zm_meta = _parse_maize_records(raw_dir)
    all_genes.extend(zm_genes)
    sources_meta.extend(zm_meta)

    sl_genes, sl_meta = _parse_tomato_records(raw_dir)
    all_genes.extend(sl_genes)
    sources_meta.extend(sl_meta)

    gm_genes, gm_meta = _parse_soybean_records(raw_dir)
    all_genes.extend(gm_genes)
    sources_meta.extend(gm_meta)

    species_counts: Counter = Counter(g.get("sp", "rice") for g in all_genes)
    cat_counts: Counter = Counter()
    for g in all_genes:
        for c in g.get("c") or []:
            cat_counts[c] += 1

    payload = {
        "version": datetime.now().strftime("%Y-%m-%d"),
        "sources": sources_meta,
        "species_counts": dict(species_counts),
        "total_genes": len(all_genes),
        "category_counts": dict(cat_counts),
        "rap_to_msu": rap_to_msu,
        "genes": all_genes,
    }

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with gzip.open(out_path, "wt", encoding="utf-8", compresslevel=9) as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    return payload
