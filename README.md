# PhenoBSA

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](#quick-start-zero-code)
[![UI: English / 中文](https://img.shields.io/badge/UI-English%20%2F%20%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-0F6D7A.svg)](#highlights--核心特性)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg)](pyproject.toml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25012994.svg)](https://doi.org/10.5281/zenodo.25012994)

> **PhenoBSA: An End-to-End, Zero-Code Bilingual Desktop Workbench for Rapid Gene Cloning, Multi-Algorithm BSA-seq Cross-Validation, and Phenotype-Linked Marker Design**
>
> **面向个人 Windows 电脑的零编程、中英双语全可视化基因克隆工作台（支持 Clean/Raw Data FASTQ → VCF → 三算法共识定位 → 五物种克隆表型关联 → Sanger/CAPS/KASP 引物一键设计）**

---

## Highlights / 核心特性

- **Bilingual Desktop Interface (English Default + 1-Click `中文 / EN` Switch):** Opens in crisp scientific English for international accessibility and switches instantaneously to Simplified Chinese (and back) without reloading or losing state.
- **Zero-Code Email-Style Dual-Slot UI:** Distinct **Slot ① Wild-Type Parent** vs. **Slot ② F2 Mutant Bulk** native zero-copy file pickers (0.1 s load for 40+ GB `.fq`/`.fq.gz`, zero C-drive duplication, 100% local data privacy).
- **Pre-Flight Hardware Diagnostics:** Automatically profiles CPU cores, physical & WSL2 RAM, and per-partition disk space before installation or analysis, grading suitability for VCF, small/medium crop FASTQ, and large genomes (maize/wheat) while automatically routing bulky BAM caches to large non-C drives.
- **Multi-Core & Native-ext4 WSL2 Upstream Engine (`FASTQ → VCF`):** Guided one-click WSL2 Ubuntu setup, adaptive `nproc - 1` thread scaling (`threads=0`), persistent shared `minibwa` reference indexing (`0.0 s` reuse), Clean Data fast-path (auto-skip `fastp`), native Linux `ext4` `/tmp` staging with automatic `EXIT` cleanup, RAM-guarded `samtools sort`, and up to **16-way parallel per-chromosome `bcftools` joint calling**.
- **Synchronized Three-Algorithm Consensus Cross-Validation:** Runs **MutMap v3.0 exact analytical PMF SNP-index**, **Magwene $G'$-statistic (left-tail MAD log-normal null + BH-FDR)**, and **Hill $\mathrm{ED}^4$ (median + $3\times$MAD)** on identical filtered variants to eliminate single-method false-positive peaks.
- **Zero-Java Pure-Python GFF3 Annotation & 5-Species Offline Cloned-Gene KB:** Built-in 1.92 MB offline index covering **41,791 cloned/functional genes** across **Rice** (FunRiceGenes + Oryzabase + 33,663 RAP–MSU pairs), ***Arabidopsis*** (NCBI/TAIR), **Maize** (MaizeGDB B73 v5), **Tomato** (SGN), and **Soybean** (SoyBase), plus custom CSV/TSV import for any species.
- **One-Click Thermodynamic Molecular Marker Design:** Automatically generates **Sanger sequencing pairs**, **natural CAPS restriction assays (>100 enzymes)**, and **FAM/HEX KASP fluorescent primers** using SantaLucia nearest-neighbor thermodynamics.
- **Three Unified Modes & 23-Crop Reference Hub:** Supports **MutMap**, **MutMap+ / QTL-seq**, and **Cultivar/Mutant vs. WT Comparative Genomics**, alongside a one-click catalog of 23 official crop reference genomes (8 rice cultivars, maize, wheat, soybean, tomato, cotton, rapeseed, etc.).

---

## Real-World Benchmark: 44.0 GB Rice *Hd16*/*EL1* End-to-End Validation

Executed locally on a standard Windows desktop (12 logical CPU cores, 31.8 GB RAM, 15.9 GB WSL2 quota) using 44.0 GB of paired-end rice Clean Data (`10079` WT [26 GB] vs. `SC247` EMS F2 bulk [19 GB]) against Nipponbare MSU7 (373 Mb):

| Stage | Result / Metric | Runtime |
| :--- | :--- | :---: |
| Shared Reference Index (`NIP_MSU7.fa`) | Persistent reuse (`36.5 s` initial build, `3.97 GB` peak RSS) | **0.0 s** |
| WT Alignment + Sort + Dedup (`10079`) | 85.98M → 82.46M properly paired reads (`2.30 GB` aligner RSS) | **41.0 min** |
| F2 Bulk Alignment + Sort + Dedup (`SC247`) | 64.63M → 61.81M properly paired reads (`2.40 GB` aligner RSS) | **30.7 min** |
| Parallel 12-Chr `bcftools` Calling | 24,580 biallelic variants (`1.30 MB` VCF.GZ, median MQ = 49.04) | **8.2 min** |
| MutMap + GFF3 + 3-Alg + Phenotype + HTML | 2,044 kept variants → **1 unique 3/3 consensus peak (`Chr3: 27.50–36.30 Mb`)** | **17 s** |
| Causal Gene & Wet-Lab Marker Output | **Rank #1 S-tier `Hd16`/`EL1` (`LOC_Os03g57940`, `p.Ala331Val`, SI = 1.00)** + Sanger (312 bp) + natural ***NheI* CAPS** (193+119 bp) + **KASP** (95 bp) | **< 1 s** |
| **Total End-to-End (`FASTQ → Primers`)** | **Zero CLI commands · Zero C-drive overflow · Zero OOM** | **80.3 min** |

*(v1.1.0 further introduces `nproc - 1` auto-thread scaling, `samtools view -b -1` fast compression, and native Linux `ext4` `/tmp` sort staging, reducing alignment/sort wall time by ~30–40% on multi-core desktops.)*

---

## Quick Start (Zero-Code)

### Option A · Windows Portable Edition (Recommended, Zero Installation)
1. Download **`PhenoBSA-Windows-Portable.zip`** from the [Releases](../../releases) page.
2. Unzip to a non-C data drive (e.g., `D:\PhenoBSA\`).
3. Double-click **`PhenoBSA.exe`** — your browser opens automatically at `http://127.0.0.1:18765`.
4. Use the top-bar **`🌐 中文 / EN`** toggle anytime to switch between English (default) and Simplified Chinese.

### Option B · 10-Second Reviewer Reproduction of Rice *Hd16* Mapping
1. Download **`Hd16_10079_vs_SC247.vcf.gz`** (1.33 MB) from the [v1.1.0 Release](../../releases).
2. In PhenoBSA, open **Genomes** and download **Nipponbare (MSU7)** (or supply your local `NIP_MSU7.fa` + `NIP_MSU7.gff3`).
3. Drop `Hd16_10079_vs_SC247.vcf.gz` onto the homepage and click **Send & Run MutMap Cloning** — reproduces the unique `Chr3: 27.50–36.30 Mb` 3/3 consensus interval, S-tier *Hd16*/*EL1* ranking, and *NheI* CAPS/KASP markers in **<15 seconds**.

### Option C · Run from Source / Automated Test Suite
```bash
pip install -e . -e vendor/MutMap-master
python -m unittest discover -s tests -v    # 30 automated unit & integration tests
python -m app.main                         # Launches local server at http://127.0.0.1:18765
```

---

## License & Citations

- **Software License:** GNU General Public License v3.0 or later ([LICENSE](LICENSE)).
- **Permanent Archive (Zenodo Concept DOI):** [10.5281/zenodo.25012994](https://doi.org/10.5281/zenodo.25012994)
- **Third-Party Tools & Database Terms:** Full attribution, academic citations, and commercial-use boundaries (e.g., FunRiceGenes/SGN CC BY 4.0 vs. Oryzabase/RAP-DB non-commercial academic terms) are documented in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) and [CITATION.cff](CITATION.cff).
- **Citing PhenoBSA:** Please cite PhenoBSA (`10.5281/zenodo.25012994`) together with the underlying MutMap v3.0 engine (Sugihara et al., 2022, *PeerJ*; Abe et al., 2012, *Nat Biotechnol*) and any upstream tools/databases used in your analysis.
