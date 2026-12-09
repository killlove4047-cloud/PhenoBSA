"""常用作物参考基因组与 GFF3 注释库管理：覆盖水稻、玉米、小麦、大豆、番茄、油菜、棉花、花生、拟南芥等 23 套官方参考库。"""

from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import tarfile
import threading
import time
from typing import Any, Optional


# 作物大类定义（供前端标签页筛选展示）
CROP_CATEGORIES: list[dict[str, str]] = [
    {"id": "ALL", "label": "全部作物"},
    {"id": "ready", "label": "本机已就绪"},
    {"id": "rice", "label": "水稻 Rice"},
    {"id": "cereal", "label": "玉米/小麦/禾谷"},
    {"id": "oilseed", "label": "大豆/油菜/棉/花生"},
    {"id": "vegetable", "label": "番茄/黄瓜/茄科蔬菜"},
    {"id": "model", "label": "拟南芥模式植物"},
]

# 精选 23 套常用农作物与模式植物 MutMap / BSA-seq 官方参考基因组与 GFF3 注释（全部直链均已实测 HTTP 200 可用）
GENOME_CATALOG: list[dict[str, Any]] = [
    # ==================== 1. 水稻 Rice (8 套) ====================
    {
        "id": "nip_msu7",
        "crop": "rice",
        "crop_label": "水稻 · 粳稻",
        "species": "Oryza sativa (Japonica)",
        "name": "NIP 日本晴 · MSU RGAP v7.0",
        "short_name": "水稻 NIP (MSU7)",
        "subspecies": "japonica",
        "subspecies_label": "粳稻 Japonica",
        "recommended_tag": "国内最常用",
        "chrom_style": "Chr1 ~ Chr12",
        "gene_id_style": "LOC_Os01g...",
        "source": "UGA / MSU RGAP v7.0",
        "size_hint": "约 441 MB",
        "summary": "国内水稻功能基因组与论文最常用版本（LOC_Os 编号），12 条主染色体序列与 IRGSP-1.0 完全一致。",
        "folder": "NIP_MSU7",
        "fasta_filename": "NIP_MSU7.fa",
        "gff_filename": "NIP_MSU7.gff3",
        "fasta_url": "https://rice.uga.edu/pub/data/Eukaryotic_Projects/o_sativa/annotation_dbs/pseudomolecules/version_7.0/all.dir/all.chrs.con",
        "fasta_archive": "plain",
        "fasta_est_bytes": 380710511,
        "gff_url": "https://rice.uga.edu/pub/data/Eukaryotic_Projects/o_sativa/annotation_dbs/pseudomolecules/version_7.0/all.dir/all.gff3",
        "gff_archive": "plain",
        "gff_est_bytes": 81498659,
        "portal_url": "https://rice.uga.edu/",
    },
    {
        "id": "nip_rapdb",
        "crop": "rice",
        "crop_label": "水稻 · 粳稻",
        "species": "Oryza sativa (Japonica)",
        "name": "NIP 日本晴 · RAP-DB IRGSP-1.0",
        "short_name": "水稻 NIP (RAP-DB)",
        "subspecies": "japonica",
        "subspecies_label": "粳稻 Japonica",
        "recommended_tag": "国际金标准",
        "chrom_style": "chr01 ~ chr12",
        "gene_id_style": "Os01g...",
        "source": "RAP-DB (2025-03-19)",
        "size_hint": "下载 131 MB / 解压 404 MB",
        "summary": "国际水稻基因组标准参考版本（Os01g 编号），内置 2025 年最新代表转录本含完整 CDS 注释。",
        "folder": "NIP_IRGSP1.0_RAPDB",
        "fasta_filename": "IRGSP-1.0.fa",
        "gff_filename": "IRGSP-1.0_representative.gff3",
        "fasta_url": "https://rapdb.dna.naro.go.jp/download/archive/irgsp1/IRGSP-1.0_genome.fasta.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 121184922,
        "gff_url": "https://rapdb.dna.naro.go.jp/download/archive/irgsp1/IRGSP-1.0_representative_2025-03-19.tar.gz",
        "gff_archive": "tar.gz:transcripts.gff",
        "gff_est_bytes": 16279411,
        "portal_url": "https://rapdb.dna.naro.go.jp/download/irgsp1.html",
    },
    {
        "id": "r498",
        "crop": "rice",
        "crop_label": "水稻 · 籼稻",
        "species": "Oryza sativa (Indica)",
        "name": "R498 蜀恢 498 · MBKbase IGDBv3",
        "short_name": "水稻 R498",
        "subspecies": "indica",
        "subspecies_label": "籼稻 Indica",
        "recommended_tag": "籼稻首选",
        "chrom_style": "Chr1 ~ Chr12",
        "gene_id_style": "OsR498G...",
        "source": "MBKbase / 四川农大 & 遗传发育所",
        "size_hint": "下载 256 MB / 解压 525 MB",
        "summary": "高质量籼稻参考基因组与 IGDBv3 注释，西南杂交稻恢复系及籼稻 EMS 突变体定位首选。",
        "folder": "R498",
        "fasta_filename": "R498_Chr.fa",
        "gff_filename": "R498_IGDBv3.gff3",
        "fasta_url": "https://www.mbkbase.org/download/mbkbase/R498_Chr.fasta.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 109189343,
        "gff_url": "https://www.mbkbase.org/download/mbkbase/R498_IGDBv3_allset.gff",
        "gff_archive": "plain",
        "gff_est_bytes": 160042234,
        "portal_url": "https://www.mbkbase.org/download/mbkbase/",
    },
    {
        "id": "mh63rs3",
        "crop": "rice",
        "crop_label": "水稻 · 籼稻",
        "species": "Oryza sativa (Indica)",
        "name": "MH63RS3 明恢 63 · Gap-free T2T",
        "short_name": "水稻 MH63RS3",
        "subspecies": "indica",
        "subspecies_label": "籼稻 Indica",
        "recommended_tag": "无缺口 T2T",
        "chrom_style": "Chr01 ~ Chr12",
        "gene_id_style": "MH01t...",
        "source": "华中农大 RIGW v3.0",
        "size_hint": "下载约 125 MB",
        "summary": "华中农业大学发布的明恢 63 无缺口参考基因组，适合杂交稻恢复系背景材料高精度比对。",
        "folder": "MH63RS3",
        "fasta_filename": "MH63RS3.fa",
        "gff_filename": "MH63RS3.gff3",
        "fasta_url": "http://rice.hzau.edu.cn/rice_rs3/download_ext/MH63RS3.fasta.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 115000000,
        "gff_url": "http://rice.hzau.edu.cn/rice_rs3/download_ext/MH63RS3.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 12000000,
        "portal_url": "http://rice.hzau.edu.cn/cgi-bin/rice_rs3/download_ext",
    },
    {
        "id": "zs97rs3",
        "crop": "rice",
        "crop_label": "水稻 · 籼稻",
        "species": "Oryza sativa (Indica)",
        "name": "ZS97RS3 珍汕 97 · Gap-free T2T",
        "short_name": "水稻 ZS97RS3",
        "subspecies": "indica",
        "subspecies_label": "籼稻 Indica",
        "recommended_tag": "无缺口 T2T",
        "chrom_style": "Chr01 ~ Chr12",
        "gene_id_style": "ZS01t...",
        "source": "华中农大 RIGW v3.0",
        "size_hint": "下载约 125 MB",
        "summary": "华中农业大学发布的珍汕 97 无缺口参考基因组，适合籼稻保持系与传统杂交稻母本背景。",
        "folder": "ZS97RS3",
        "fasta_filename": "ZS97RS3.fa",
        "gff_filename": "ZS97RS3.gff3",
        "fasta_url": "http://rice.hzau.edu.cn/rice_rs3/download_ext/ZS97RS3.fasta.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 115000000,
        "gff_url": "http://rice.hzau.edu.cn/rice_rs3/download_ext/ZS97RS3.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 12000000,
        "portal_url": "http://rice.hzau.edu.cn/cgi-bin/rice_rs3/download_ext",
    },
    {
        "id": "zh11",
        "crop": "rice",
        "crop_label": "水稻 · 粳稻",
        "species": "Oryza sativa (Japonica)",
        "name": "ZH11 中花 11 · 粳稻常用背景",
        "short_name": "水稻 ZH11",
        "subspecies": "japonica",
        "subspecies_label": "粳稻 Japonica",
        "recommended_tag": "转基因/突变体库",
        "chrom_style": "Chr1 ~ Chr12",
        "gene_id_style": "ZH11...",
        "source": "华中农大 RIGW / RiceRC",
        "size_hint": "约 420 MB",
        "summary": "国内高频使用的粳稻转基因、CRISPR 与 EMS 突变体背景基因组（更多最新 T2T 版可至 RiceRC 获取）。",
        "folder": "ZH11",
        "fasta_filename": "ZH11.fa",
        "gff_filename": "ZH11.gff3",
        "fasta_url": "http://rice.hzau.edu.cn/rice_rs3/download_ext/zh11_consensus_arrow_2.genome.fa",
        "fasta_archive": "plain",
        "fasta_est_bytes": 385000000,
        "gff_url": "http://rice.hzau.edu.cn/rice_rs3/download_ext/zh11all.sorted.gff",
        "gff_archive": "plain",
        "gff_est_bytes": 45000000,
        "portal_url": "https://ricerc.sicau.edu.cn/",
    },
    {
        "id": "9311_ensembl",
        "crop": "rice",
        "crop_label": "水稻 · 籼稻",
        "species": "Oryza sativa (Indica)",
        "name": "93-11 扬稻 6 号 · Ensembl Plants r60",
        "short_name": "水稻 93-11",
        "subspecies": "indica",
        "subspecies_label": "籼稻 Indica",
        "recommended_tag": "纯数字染色体",
        "chrom_style": "1 ~ 12",
        "gene_id_style": "BGIOSGA...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载约 126 MB",
        "summary": "经典超级杂交稻父本籼稻基因组，染色体采用 1~12 纯数字命名，直接匹配 Ensembl 流程 VCF。",
        "folder": "9311_Ensembl",
        "fasta_filename": "9311_ASM465v1.fa",
        "gff_filename": "9311_ASM465v1.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/oryza_indica/dna/Oryza_indica.ASM465v1.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 120000000,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/oryza_indica/Oryza_indica.ASM465v1.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 6500000,
        "portal_url": "https://plants.ensembl.org/Oryza_indica/Info/Index",
    },
    {
        "id": "nip_ensembl",
        "crop": "rice",
        "crop_label": "水稻 · 粳稻",
        "species": "Oryza sativa (Japonica)",
        "name": "NIP 日本晴 · Ensembl Plants r60",
        "short_name": "水稻 NIP (1~12)",
        "subspecies": "japonica",
        "subspecies_label": "粳稻 Japonica",
        "recommended_tag": "纯数字染色体",
        "chrom_style": "1 ~ 12",
        "gene_id_style": "Os01g...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载约 122 MB",
        "summary": "若测序公司交付的日本晴 VCF 染色体名为 1、2、3…（不带 chr 前缀），请直接选用本套版本。",
        "folder": "NIP_Ensembl",
        "fasta_filename": "NIP_IRGSP1.0_Ensembl.fa",
        "gff_filename": "NIP_IRGSP1.0_Ensembl.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/oryza_sativa/dna/Oryza_sativa.IRGSP-1.0.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 114731629,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/oryza_sativa/Oryza_sativa.IRGSP-1.0.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 7299962,
        "portal_url": "https://plants.ensembl.org/Oryza_sativa/Info/Index",
    },

    # ==================== 2. 玉米 / 小麦 / 禾谷粮食 Cereals (5 套) ====================
    {
        "id": "maize_b73",
        "crop": "cereal",
        "crop_label": "玉米 Maize",
        "species": "Zea mays",
        "name": "玉米 B73 · Zm-B73-NAM-5.0 (v5)",
        "short_name": "玉米 B73 v5",
        "subspecies": "cereal",
        "subspecies_label": "禾谷类 · 玉米",
        "recommended_tag": "玉米最新金标准",
        "chrom_style": "1 ~ 10",
        "gene_id_style": "Zm00001eb...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 628 MB / 解压 2.2 GB",
        "summary": "玉米最权威 B73 RefGen_v5 参考基因组（约 2.18 Gb，10 条染色体），广泛用于玉米 EMS 与 BSA 定位。",
        "folder": "Maize_B73_v5",
        "fasta_filename": "Zea_mays_B73_v5.fa",
        "gff_filename": "Zea_mays_B73_v5.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/zea_mays/dna/Zea_mays.Zm-B73-REFERENCE-NAM-5.0.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 645391865,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/zea_mays/Zea_mays.Zm-B73-REFERENCE-NAM-5.0.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 12727562,
        "portal_url": "https://plants.ensembl.org/Zea_mays/Info/Index",
    },
    {
        "id": "wheat_iwgsc",
        "crop": "cereal",
        "crop_label": "小麦 Wheat",
        "species": "Triticum aestivum",
        "name": "普通小麦 · 中国春 IWGSC RefSeq",
        "short_name": "小麦 IWGSC",
        "subspecies": "cereal",
        "subspecies_label": "禾谷类 · 六倍体小麦",
        "recommended_tag": "大基因组注意磁盘",
        "chrom_style": "1A ~ 7D",
        "gene_id_style": "TraesCS...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 4.0 GB / 解压 14.5 GB",
        "summary": "六倍体普通小麦中国春标准参考基因组（A/B/D 共 21 条染色体），下载解压前请确保磁盘剩余 ≥ 20 GB。",
        "folder": "Wheat_IWGSC",
        "fasta_filename": "Triticum_aestivum_IWGSC.fa",
        "gff_filename": "Triticum_aestivum_IWGSC.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/triticum_aestivum/dna/Triticum_aestivum.IWGSC.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 4294990673,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/triticum_aestivum/Triticum_aestivum.IWGSC.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 24463854,
        "portal_url": "https://plants.ensembl.org/Triticum_aestivum/Info/Index",
    },
    {
        "id": "sorghum_v3",
        "crop": "cereal",
        "crop_label": "高粱 Sorghum",
        "species": "Sorghum bicolor",
        "name": "高粱 BTx623 · Sorghum_bicolor_NCBIv3",
        "short_name": "高粱 NCBIv3",
        "subspecies": "cereal",
        "subspecies_label": "禾谷类 · 高粱",
        "recommended_tag": "C4 禾谷标准",
        "chrom_style": "1 ~ 10",
        "gene_id_style": "SORBI_3...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 201 MB / 解压 709 MB",
        "summary": "高粱 BTx623 标准参考基因组与 GFF3 注释，适用于高粱抗旱、株高、粒型等性状 MutMap / QTL-seq。",
        "folder": "Sorghum_NCBIv3",
        "fasta_filename": "Sorghum_bicolor_NCBIv3.fa",
        "gff_filename": "Sorghum_bicolor_NCBIv3.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/sorghum_bicolor/dna/Sorghum_bicolor.Sorghum_bicolor_NCBIv3.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 203131834,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/sorghum_bicolor/Sorghum_bicolor.Sorghum_bicolor_NCBIv3.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 7583199,
        "portal_url": "https://plants.ensembl.org/Sorghum_bicolor/Info/Index",
    },
    {
        "id": "barley_morex3",
        "crop": "cereal",
        "crop_label": "大麦 Barley",
        "species": "Hordeum vulgare",
        "name": "大麦 Morex · MorexV3 最新组装",
        "short_name": "大麦 MorexV3",
        "subspecies": "cereal",
        "subspecies_label": "禾谷类 · 大麦",
        "recommended_tag": "新版 MorexV3",
        "chrom_style": "1H ~ 7H",
        "gene_id_style": "HORVU.MOREX...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 1.18 GB / 解压 4.2 GB",
        "summary": "二倍体大麦高质量 MorexV3 参考基因组（7 条染色体），下载解压前请确保磁盘剩余 ≥ 8 GB。",
        "folder": "Barley_MorexV3",
        "fasta_filename": "Hordeum_vulgare_MorexV3.fa",
        "gff_filename": "Hordeum_vulgare_MorexV3.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/hordeum_vulgare/dna/Hordeum_vulgare.MorexV3_pseudomolecules_assembly.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 1258897143,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/hordeum_vulgare/Hordeum_vulgare.MorexV3_pseudomolecules_assembly.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 6128374,
        "portal_url": "https://plants.ensembl.org/Hordeum_vulgare/Info/Index",
    },
    {
        "id": "foxtail_v2",
        "crop": "cereal",
        "crop_label": "谷子 Foxtail Millet",
        "species": "Setaria italica",
        "name": "谷子 / 小米 · Yugu1 v2.0",
        "short_name": "谷子 Yugu1 v2",
        "subspecies": "cereal",
        "subspecies_label": "禾谷类 · 谷子",
        "recommended_tag": "紧凑 C4 模式",
        "chrom_style": "I ~ IX",
        "gene_id_style": "SETIT_...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 124 MB / 解压 406 MB",
        "summary": "谷子（豫谷 1 号）紧凑二倍体参考基因组（约 400 Mb），非常适合 EMS 突变体高效 MutMap 克隆。",
        "folder": "Foxtail_Setaria_v2",
        "fasta_filename": "Setaria_italica_v2.fa",
        "gff_filename": "Setaria_italica_v2.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/setaria_italica/dna/Setaria_italica.Setaria_italica_v2.0.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 123772935,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/setaria_italica/Setaria_italica.Setaria_italica_v2.0.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 6490356,
        "portal_url": "https://plants.ensembl.org/Setaria_italica/Info/Index",
    },

    # ==================== 3. 大豆 / 油菜 / 棉花 / 花生 Oilseed & Cash Crops (4 套) ====================
    {
        "id": "soybean_w82",
        "crop": "oilseed",
        "crop_label": "大豆 Soybean",
        "species": "Glycine max",
        "name": "大豆 Williams 82 · Glycine_max_v2.1",
        "short_name": "大豆 Wm82",
        "subspecies": "oilseed",
        "subspecies_label": "豆科 · 大豆",
        "recommended_tag": "大豆标准参考",
        "chrom_style": "1 ~ 20",
        "gene_id_style": "GLYMA_...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 288 MB / 解压 978 MB",
        "summary": "大豆经典 Williams 82 参考基因组（20 条染色体），适用于大豆生育期、粒重、抗病与油分 QTL-seq/MutMap。",
        "folder": "Soybean_Wm82",
        "fasta_filename": "Glycine_max_v2.1.fa",
        "gff_filename": "Glycine_max_v2.1.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/glycine_max/dna/Glycine_max.Glycine_max_v2.1.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 287383451,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/glycine_max/Glycine_max.Glycine_max_v2.1.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 13966002,
        "portal_url": "https://plants.ensembl.org/Glycine_max/Info/Index",
    },
    {
        "id": "rapeseed_bnapus",
        "crop": "oilseed",
        "crop_label": "油菜 Rapeseed",
        "species": "Brassica napus",
        "name": "甘蓝型油菜 · Darmor-bzh (AST_v1)",
        "short_name": "油菜 B. napus",
        "subspecies": "oilseed",
        "subspecies_label": "油料 · 甘蓝型油菜",
        "recommended_tag": "油菜通用标准",
        "chrom_style": "A01~A10 / C01~C09",
        "gene_id_style": "BnaA01g...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 235 MB / 解压 850 MB",
        "summary": "异源四倍体甘蓝型油菜（A/C 共 19 条染色体）标准参考库，广泛用于油菜株型、花期、含油量 BSA 定位。",
        "folder": "Rapeseed_Bnapus",
        "fasta_filename": "Brassica_napus.fa",
        "gff_filename": "Brassica_napus.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/brassica_napus/dna/Brassica_napus.AST_PRJEB5043_v1.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 226156055,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/brassica_napus/Brassica_napus.AST_PRJEB5043_v1.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 20319991,
        "portal_url": "https://plants.ensembl.org/Brassica_napus/Info/Index",
    },
    {
        "id": "cotton_tm1",
        "crop": "oilseed",
        "crop_label": "陆地棉 Cotton",
        "species": "Gossypium hirsutum",
        "name": "陆地棉 TM-1 · NCBI RefSeq v2.1",
        "short_name": "陆地棉 TM-1",
        "subspecies": "oilseed",
        "subspecies_label": "纤维 · 四倍体陆地棉",
        "recommended_tag": "NCBI RefSeq",
        "chrom_style": "NC_053424.1...",
        "gene_id_style": "LOC107...",
        "source": "NCBI RefSeq (GCF_007990345.1)",
        "size_hint": "下载 704 MB / 解压 2.3 GB",
        "summary": "四倍体陆地棉 TM-1（A/D 亚组 26 条染色体）NCBI RefSeq 官方基因组与完整基因注释。",
        "folder": "Cotton_Ghirsutum_TM1",
        "fasta_filename": "Gossypium_hirsutum_TM1.fa",
        "gff_filename": "Gossypium_hirsutum_TM1.gff3",
        "fasta_url": "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/007/990/345/GCF_007990345.1_Gossypium_hirsutum_v2.1/GCF_007990345.1_Gossypium_hirsutum_v2.1_genomic.fna.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 708607260,
        "gff_url": "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/007/990/345/GCF_007990345.1_Gossypium_hirsutum_v2.1/GCF_007990345.1_Gossypium_hirsutum_v2.1_genomic.gff.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 29652802,
        "portal_url": "https://www.ncbi.nlm.nih.gov/datasets/genome/GCF_007990345.1/",
    },
    {
        "id": "peanut_tifrunner",
        "crop": "oilseed",
        "crop_label": "花生 Peanut",
        "species": "Arachis hypogaea",
        "name": "栽培花生 Tifrunner · NCBI RefSeq",
        "short_name": "花生 Tifrunner",
        "subspecies": "oilseed",
        "subspecies_label": "油料 · 四倍体花生",
        "recommended_tag": "NCBI RefSeq",
        "chrom_style": "NC_041849.1...",
        "gene_id_style": "LOC112...",
        "source": "NCBI RefSeq (GCF_003086295.2)",
        "size_hint": "下载 755 MB / 解压 2.5 GB",
        "summary": "栽培四倍体花生 Tifrunner（20 条染色体）NCBI 官方参考基因组与 GFF3 注释，适合花生 BSA-seq。",
        "folder": "Peanut_Tifrunner",
        "fasta_filename": "Arachis_hypogaea_Tifrunner.fa",
        "gff_filename": "Arachis_hypogaea_Tifrunner.gff3",
        "fasta_url": "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/003/086/295/GCF_003086295.2_arahy.Tifrunner.gnm1.KYV3/GCF_003086295.2_arahy.Tifrunner.gnm1.KYV3_genomic.fna.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 765639204,
        "gff_url": "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/003/086/295/GCF_003086295.2_arahy.Tifrunner.gnm1.KYV3/GCF_003086295.2_arahy.Tifrunner.gnm1.KYV3_genomic.gff.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 26217958,
        "portal_url": "https://www.ncbi.nlm.nih.gov/datasets/genome/GCF_003086295.2/",
    },

    # ==================== 4. 蔬菜园艺与茄科 Vegetables & Horticulture (5 套) ====================
    {
        "id": "tomato_sl3",
        "crop": "vegetable",
        "crop_label": "番茄 Tomato",
        "species": "Solanum lycopersicum",
        "name": "番茄 Heinz 1706 · SL3.0 (ITAG)",
        "short_name": "番茄 SL3.0",
        "subspecies": "vegetable",
        "subspecies_label": "茄科 · 番茄",
        "recommended_tag": "蔬菜定位首选",
        "chrom_style": "1 ~ 12",
        "gene_id_style": "Solyc01g...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 224 MB / 解压 828 MB",
        "summary": "番茄经典 Heinz 1706 参考基因组（12 条染色体，Solyc 基因编号），园艺作物 EMS MutMap 最常用参考库。",
        "folder": "Tomato_SL3",
        "fasta_filename": "Solanum_lycopersicum_SL3.fa",
        "gff_filename": "Solanum_lycopersicum_SL3.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/solanum_lycopersicum/dna/Solanum_lycopersicum.SL3.0.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 227747063,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/solanum_lycopersicum/Solanum_lycopersicum.SL3.0.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 6609559,
        "portal_url": "https://plants.ensembl.org/Solanum_lycopersicum/Info/Index",
    },
    {
        "id": "cucumber_v2",
        "crop": "vegetable",
        "crop_label": "黄瓜 Cucumber",
        "species": "Cucumis sativus",
        "name": "黄瓜 9930 · ChineseLong (ASM407v2)",
        "short_name": "黄瓜 9930",
        "subspecies": "vegetable",
        "subspecies_label": "葫芦科 · 黄瓜",
        "recommended_tag": "轻量小基因组",
        "chrom_style": "1 ~ 7",
        "gene_id_style": "Csa_...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 60 MB / 解压 203 MB",
        "summary": "华北型黄瓜 9930 紧凑二倍体参考基因组（仅约 200 Mb，7 条染色体），非常适合黄瓜瓜型、苦味、抗病 MutMap。",
        "folder": "Cucumber_9930",
        "fasta_filename": "Cucumis_sativus_ASM407v2.fa",
        "gff_filename": "Cucumis_sativus_ASM407v2.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/cucumis_sativus/dna/Cucumis_sativus.ASM407v2.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 58315578,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/cucumis_sativus/Cucumis_sativus.ASM407v2.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 4104071,
        "portal_url": "https://plants.ensembl.org/Cucumis_sativus/Info/Index",
    },
    {
        "id": "cabbage_brapa",
        "crop": "vegetable",
        "crop_label": "大白菜 Cabbage",
        "species": "Brassica rapa",
        "name": "大白菜 Chiifu · Brapa_1.0",
        "short_name": "大白菜 Brapa",
        "subspecies": "vegetable",
        "subspecies_label": "十字花科 · 大白菜",
        "recommended_tag": "十字花科蔬菜",
        "chrom_style": "A01 ~ A10",
        "gene_id_style": "Bra00...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 88 MB / 解压 284 MB",
        "summary": "二倍体白菜/油菜 A 基因组标准参考（10 条染色体，约 284 Mb），适用于叶球、抽薹、雄性不育突变定位。",
        "folder": "Cabbage_Brapa",
        "fasta_filename": "Brassica_rapa_v1.fa",
        "gff_filename": "Brassica_rapa_v1.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/brassica_rapa/dna/Brassica_rapa.Brapa_1.0.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 83867451,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/brassica_rapa/Brassica_rapa.Brapa_1.0.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 8655851,
        "portal_url": "https://plants.ensembl.org/Brassica_rapa/Info/Index",
    },
    {
        "id": "potato_v3",
        "crop": "vegetable",
        "crop_label": "马铃薯 Potato",
        "species": "Solanum tuberosum",
        "name": "马铃薯 DM1-3 · SolTub_3.0",
        "short_name": "马铃薯 SolTub3",
        "subspecies": "vegetable",
        "subspecies_label": "茄科 · 马铃薯",
        "recommended_tag": "薯类主粮",
        "chrom_style": "1 ~ 12",
        "gene_id_style": "PGSC0003...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 207 MB / 解压 727 MB",
        "summary": "马铃薯单倍体 DM1-3 参考基因组（12 条染色体），广泛用于薯块发育、抗晚疫病与自交亲和性定位。",
        "folder": "Potato_SolTub3",
        "fasta_filename": "Solanum_tuberosum_SolTub3.fa",
        "gff_filename": "Solanum_tuberosum_SolTub3.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/solanum_tuberosum/dna/Solanum_tuberosum.SolTub_3.0.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 208606011,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/solanum_tuberosum/Solanum_tuberosum.SolTub_3.0.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 8461323,
        "portal_url": "https://plants.ensembl.org/Solanum_tuberosum/Info/Index",
    },
    {
        "id": "pepper_v2",
        "crop": "vegetable",
        "crop_label": "辣椒 Pepper",
        "species": "Capsicum annuum",
        "name": "辣椒 遵辣 1 号 · ASM51225v2",
        "short_name": "辣椒 遵辣1号",
        "subspecies": "vegetable",
        "subspecies_label": "茄科 · 辣椒",
        "recommended_tag": "遵辣 1 号参考",
        "chrom_style": "1 ~ 12",
        "gene_id_style": "T459_...",
        "source": "Ensembl Plants Release 60",
        "size_hint": "下载 869 MB / 解压 3.2 GB",
        "summary": "辣椒遵辣 1 号染色体级参考基因组（约 3.2 Gb，12 条染色体），适用于辣度、果色与抗病 BSA 定位。",
        "folder": "Pepper_Zunla1",
        "fasta_filename": "Capsicum_annuum_Zunla1.fa",
        "gff_filename": "Capsicum_annuum_Zunla1.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/capsicum_annuum/dna/Capsicum_annuum.ASM51225v2.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 902780048,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/capsicum_annuum/Capsicum_annuum.ASM51225v2.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 8422061,
        "portal_url": "https://plants.ensembl.org/Capsicum_annuum/Info/Index",
    },

    # ==================== 5. 模式植物 Model Plant (1 套) ====================
    {
        "id": "arabidopsis_tair10",
        "crop": "model",
        "crop_label": "拟南芥 Arabidopsis",
        "species": "Arabidopsis thaliana",
        "name": "拟南芥 Col-0 · TAIR10 标准参考",
        "short_name": "拟南芥 TAIR10",
        "subspecies": "model",
        "subspecies_label": "模式植物 · 拟南芥",
        "recommended_tag": "EMS 经典模式",
        "chrom_style": "1 ~ 5",
        "gene_id_style": "AT1G01010...",
        "source": "Ensembl Plants Release 60 (TAIR10)",
        "size_hint": "下载 44 MB / 解压 119 MB",
        "summary": "植物遗传学核心模式物种 Col-0（5 条染色体，仅 119 Mb），下载极快，最适合 EMS MutMap 快速克隆。",
        "folder": "Arabidopsis_TAIR10",
        "fasta_filename": "Arabidopsis_TAIR10.fa",
        "gff_filename": "Arabidopsis_TAIR10.gff3",
        "fasta_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/fasta/arabidopsis_thaliana/dna/Arabidopsis_thaliana.TAIR10.dna.toplevel.fa.gz",
        "fasta_archive": "gz",
        "fasta_est_bytes": 36462703,
        "gff_url": "https://ftp.ensemblgenomes.ebi.ac.uk/pub/plants/release-60/gff3/arabidopsis_thaliana/Arabidopsis_thaliana.TAIR10.60.gff3.gz",
        "gff_archive": "gz",
        "gff_est_bytes": 9560902,
        "portal_url": "https://plants.ensembl.org/Arabidopsis_thaliana/Info/Index",
    },
]

EXTERNAL_PORTALS: list[dict[str, str]] = [
    {
        "name": "RiceRC 四川农大水稻资源中心（100+ 品种）",
        "desc": "涵盖 NIP-T2T、ZH11-T2T、R498、Kasalath、IR64 等百余水稻高质量参考库",
        "url": "https://ricerc.sicau.edu.cn/",
    },
    {
        "name": "Ensembl Plants 全植物基因组门户",
        "desc": "涵盖 150+ 农作物与植物物种统一标准的 FASTA 与 GFF3 下载库",
        "url": "https://plants.ensembl.org/species.html",
    },
    {
        "name": "MaizeGDB（玉米多自交系基因组库）",
        "desc": "B73 / Mo17 / NAM 26 个玉米自交系及最新基因注释官方库",
        "url": "https://www.maizegdb.org/",
    },
    {
        "name": "Sol Genomics Network（茄科作物库）",
        "desc": "番茄 SL4.0 / ITAG4.0、马铃薯、辣椒、烟草、茄子最新参考基因组",
        "url": "https://solgenomics.net/",
    },
    {
        "name": "SoyBase（大豆多版本参考库）",
        "desc": "Williams 82 v4/v6、中黄 13 (ZH13) 等大豆基因与 QTL 综合库",
        "url": "https://www.soybase.org/",
    },
    {
        "name": "Kitaake 水稻极早熟库（NCBI Datasets）",
        "desc": "NCBI GCA_009797565.1，快速传代 MutMap 突变体库一键下载",
        "url": "https://www.ncbi.nlm.nih.gov/datasets/genome/GCA_009797565.1/",
    },
]


class GenomeHubManager:
    """管理本地多作物参考基因组存储目录、已下载识别与后台断点续传下载任务。"""

    def __init__(self, project_root: str, runs_dir: str):
        self.project_root = project_root
        self.runs_dir = runs_dir
        self._cfg_path = os.path.join(runs_dir, "genome_hub_config.json")
        self._lock = threading.Lock()
        self._tasks: dict[str, dict[str, Any]] = {}
        self._storage_dir = self._resolve_initial_storage_dir()

    def _resolve_initial_storage_dir(self) -> str:
        # 1. 优先读取用户自定义保存目录
        if os.path.isfile(self._cfg_path):
            try:
                with open(self._cfg_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                saved = (data.get("storage_dir") or "").strip()
                if saved and os.path.isdir(saved):
                    return saved
            except Exception:
                pass
        # 2. 若 D:\genome 已存在则直接识别并复用
        if os.path.isdir(r"D:\genome"):
            return r"D:\genome"
        # 3. 若 D 盘存在且剩余空间充裕（>= 5 GB），默认放在 D:\genome 保护 C 盘
        if os.path.isdir("D:\\"):
            try:
                usage = shutil.disk_usage("D:\\")
                if usage.free >= 5 * 1024 * 1024 * 1024:
                    return r"D:\genome"
            except Exception:
                pass
        # 4. 单盘电脑默认落在工作台同级 genomes 目录
        return os.path.join(self.project_root, "genomes")

    def get_storage_dir(self) -> str:
        with self._lock:
            return self._storage_dir

    def set_storage_dir(self, new_dir: str) -> str:
        clean = os.path.abspath((new_dir or "").strip().strip('"').strip("'"))
        if not clean:
            raise ValueError("存储目录路径不能为空。")
        os.makedirs(clean, exist_ok=True)
        with self._lock:
            self._storage_dir = clean
            os.makedirs(self.runs_dir, exist_ok=True)
            with open(self._cfg_path, "w", encoding="utf-8") as fh:
                json.dump({"storage_dir": clean}, fh, ensure_ascii=False, indent=2)
        return clean

    def _search_roots(self) -> list[str]:
        roots = [self.get_storage_dir(), os.path.join(self.project_root, "genomes"), r"D:\genome"]
        seen: list[str] = []
        for r in roots:
            norm = os.path.normcase(os.path.abspath(r))
            if norm not in [os.path.normcase(x) for x in seen]:
                seen.append(os.path.abspath(r))
        return seen

    def _locate_local_files(self, item: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
        """在当前存储目录及常见根目录中探测该物种参考库是否已在本地就绪。"""
        for root in self._search_roots():
            sub = os.path.join(root, item["folder"])
            fa = os.path.join(sub, item["fasta_filename"])
            gff = os.path.join(sub, item["gff_filename"])
            if (
                os.path.isfile(fa)
                and os.path.getsize(fa) > 5_000_000
                and os.path.isfile(gff)
                and os.path.getsize(gff) > 100_000
            ):
                return os.path.abspath(fa), os.path.abspath(gff)
        return None, None

    def list_genomes(self) -> dict[str, Any]:
        storage_dir = self.get_storage_dir()
        entries: list[dict[str, Any]] = []
        ready_count = 0

        with self._lock:
            task_snapshot = {k: dict(v) for k, v in self._tasks.items()}

        for item in GENOME_CATALOG:
            gid = item["id"]
            fa_path, gff_path = self._locate_local_files(item)
            is_ready = bool(fa_path and gff_path)
            if is_ready:
                ready_count += 1
            tinfo = task_snapshot.get(gid) or {}
            status = tinfo.get("status")
            if is_ready and status not in ("downloading", "extracting"):
                status = "ready"
            elif not status:
                status = "not_downloaded"

            entries.append({
                "id": gid,
                "crop": item["crop"],
                "crop_label": item["crop_label"],
                "species": item["species"],
                "name": item["name"],
                "short_name": item["short_name"],
                "subspecies": item["subspecies"],
                "subspecies_label": item["subspecies_label"],
                "recommended_tag": item["recommended_tag"],
                "chrom_style": item["chrom_style"],
                "gene_id_style": item["gene_id_style"],
                "source": item["source"],
                "size_hint": item["size_hint"],
                "summary": item["summary"],
                "fasta_url": item["fasta_url"],
                "gff_url": item["gff_url"],
                "portal_url": item["portal_url"],
                "status": status,
                "is_ready": is_ready,
                "fasta_path": fa_path,
                "gff_path": gff_path,
                "fasta_size_bytes": os.path.getsize(fa_path) if fa_path else 0,
                "gff_size_bytes": os.path.getsize(gff_path) if gff_path else 0,
                "progress": 100 if is_ready else int(tinfo.get("progress", 0)),
                "message": "本地已就绪，点击即可一键选用" if is_ready else (tinfo.get("message") or ""),
                "error": tinfo.get("error"),
            })

        return {
            "storage_dir": storage_dir,
            "ready_count": ready_count,
            "total_count": len(entries),
            "categories": CROP_CATEGORIES,
            "genomes": entries,
            "portals": EXTERNAL_PORTALS,
        }

    def start_download(self, genome_id: str) -> dict[str, Any]:
        item = next((g for g in GENOME_CATALOG if g["id"] == genome_id), None)
        if not item:
            raise KeyError(f"未找到参考基因组配置：{genome_id}")

        fa_path, gff_path = self._locate_local_files(item)
        if fa_path and gff_path:
            return {"status": "ready", "id": genome_id, "fasta_path": fa_path, "gff_path": gff_path}

        with self._lock:
            cur = self._tasks.get(genome_id)
            if cur and cur.get("status") in ("downloading", "extracting"):
                return dict(cur)
            task = {
                "id": genome_id,
                "status": "downloading",
                "progress": 1,
                "message": "正在连接官方服务器准备下载…",
                "error": None,
            }
            self._tasks[genome_id] = task

        thread = threading.Thread(
            target=self._download_worker,
            args=(item, self.get_storage_dir()),
            daemon=True,
        )
        thread.start()
        return dict(task)

    def _update_task(self, gid: str, **kwargs: Any) -> None:
        with self._lock:
            t = self._tasks.setdefault(gid, {"id": gid})
            t.update(kwargs)

    def _curl_download(
        self,
        url: str,
        dst_path: str,
        gid: str,
        label: str,
        base_pct: int,
        span_pct: int,
        est_bytes: int,
    ) -> None:
        """使用 Windows 系统自带 curl.exe 断点续传下载（原生走系统 TLS 证书库，兼容性最好）。"""
        curl_exe = shutil.which("curl.exe") or shutil.which("curl")
        if not curl_exe:
            raise RuntimeError("系统未找到 curl.exe，请点击卡片上的官方直链使用浏览器手动下载。")

        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        part_path = dst_path + ".part"
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(
            [curl_exe, "-fL", "-C", "-", "--retry", "3", "--connect-timeout", "20", "-sS", url, "-o", part_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
        )

        # 实时监测文件大小变化推算下载进度
        while proc.poll() is None:
            cur_sz = os.path.getsize(part_path) if os.path.isfile(part_path) else 0
            frac = min(0.98, cur_sz / max(1, est_bytes))
            pct = min(99, int(base_pct + frac * span_pct))
            mb = cur_sz / (1024 * 1024)
            est_mb = est_bytes / (1024 * 1024)
            self._update_task(
                gid,
                status="downloading",
                progress=max(1, pct),
                message=f"正在下载 {label}：{mb:.1f} MB / 约 {est_mb:.0f} MB…",
            )
            time.sleep(0.7)

        if proc.returncode != 0:
            err_txt = (proc.stderr.read() if proc.stderr else b"").decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"下载 {label} 失败（退出码 {proc.returncode}）：{err_txt or '网络中断，可重试续传'}")

        if not os.path.isfile(part_path) or os.path.getsize(part_path) < 1024:
            raise RuntimeError(f"下载的 {label} 文件异常偏小或为空，请稍后重试。")

        os.replace(part_path, dst_path)

    def _unpack_file(self, src_path: str, archive_mode: str, final_path: str) -> None:
        if archive_mode == "plain":
            if os.path.abspath(src_path) != os.path.abspath(final_path):
                os.replace(src_path, final_path)
            return

        tmp_out = final_path + ".unpacking"
        if archive_mode == "gz":
            with gzip.open(src_path, "rb") as fin, open(tmp_out, "wb") as fout:
                shutil.copyfileobj(fin, fout, length=1024 * 1024)
            os.replace(tmp_out, final_path)
            os.remove(src_path)
            return

        if archive_mode.startswith("tar.gz:"):
            target_suffix = archive_mode.split(":", 1)[1].lower()
            extracted = False
            with tarfile.open(src_path, "r:gz") as tf:
                for member in tf.getmembers():
                    if member.isfile() and member.name.lower().endswith(target_suffix):
                        src_fh = tf.extractfile(member)
                        if src_fh is not None:
                            with src_fh, open(tmp_out, "wb") as fout:
                                shutil.copyfileobj(src_fh, fout, length=1024 * 1024)
                            extracted = True
                            break
            if not extracted:
                raise RuntimeError(f"压缩包中未找到目标注释文件：{target_suffix}")
            os.replace(tmp_out, final_path)
            os.remove(src_path)
            return

        raise ValueError(f"不支持的压缩格式：{archive_mode}")

    def _download_worker(self, item: dict[str, Any], storage_dir: str) -> None:
        gid = item["id"]
        target_dir = os.path.join(storage_dir, item["folder"])
        os.makedirs(target_dir, exist_ok=True)
        final_fa = os.path.join(target_dir, item["fasta_filename"])
        final_gff = os.path.join(target_dir, item["gff_filename"])

        try:
            # 1. 下载基因组 FASTA（0% -> 62%）
            if not (os.path.isfile(final_fa) and os.path.getsize(final_fa) > 5_000_000):
                raw_fa = final_fa if item["fasta_archive"] == "plain" else final_fa + ".download"
                self._curl_download(
                    item["fasta_url"], raw_fa, gid, "基因组 FASTA", 2, 58, item["fasta_est_bytes"]
                )
                if item["fasta_archive"] != "plain":
                    self._update_task(gid, status="extracting", progress=64, message="正在解压基因组 FASTA…")
                    self._unpack_file(raw_fa, item["fasta_archive"], final_fa)

            # 2. 下载基因注释 GFF3（66% -> 94%）
            if not (os.path.isfile(final_gff) and os.path.getsize(final_gff) > 100_000):
                raw_gff = final_gff if item["gff_archive"] == "plain" else final_gff + ".download"
                self._curl_download(
                    item["gff_url"], raw_gff, gid, "基因注释 GFF3", 66, 28, item["gff_est_bytes"]
                )
                if item["gff_archive"] != "plain":
                    self._update_task(gid, status="extracting", progress=96, message="正在解压基因注释 GFF3…")
                    self._unpack_file(raw_gff, item["gff_archive"], final_gff)

            self._update_task(
                gid,
                status="ready",
                progress=100,
                message="下载并解压完成，已就绪！",
                error=None,
            )
        except Exception as exc:
            self._update_task(
                gid,
                status="error",
                message="下载中断，可点击重试（支持断点续传）",
                error=str(exc),
            )
