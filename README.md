# PhenoBSA 1.3.4

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](#quick-start-zero-code)
[![UI: English / 中文](https://img.shields.io/badge/UI-English%20%2F%20%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-0F6D7A.svg)](#highlights--核心特性)
[![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10%E2%80%933.12-3776AB.svg)](pyproject.toml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25012994.svg)](https://doi.org/10.5281/zenodo.25012994)

> **PhenoBSA: An End-to-End, Zero-Code Bilingual Desktop Workbench for Rapid Gene Cloning, Multi-Algorithm BSA-seq Cross-Validation, and Phenotype-Linked Marker Design**
>
> **面向个人 Windows 电脑的零编程、中英双语全可视化基因克隆工作台（支持 Clean/Raw Data FASTQ → VCF → 三算法共识定位 → 五物种克隆表型关联 → Sanger/CAPS/dCAPS/KASP 引物一键设计）**

Both **Windows Portable** (bundled Python 3.12 runtime) and **Windows Lite** (auto-bootstrapping `.venv` via `scripts/bootstrap.ps1` / system Python 3.10–3.12) share **100% identical core application code (`app/`), upstream scripts (`scripts/`), and automated tests (`tests/`)**, differing only in the bundled runtime and edition-specific startup instructions.

---

## Language selection / 中英文切换

Extract the archive to a writable folder. Exit any older running copy from the Windows tray. Double-click `Start_in_English.cmd` to open in English. For ordinary launches, use `PhenoBSA.exe`. A new installation without a saved preference starts in Simplified Chinese. Choose **English** in the startup guide or **EN** in the workspace. Choose **ZH** to return to Chinese.

The setting is stored locally for this copy. Changing the language keeps file selections, settings, filters and the report open. Paths, identifiers, user text and original analysis files retain their original values. The standalone SNPindexViewer report and scientific plots retain the original English labels. Standard Windows controls use the OS language.

This is local build **1.3.4** with the **MutMap 3.0.0** engine. The Zenodo concept DOI identifies the upstream project. Check the software versions, selected tools, databases and reference assemblies against the actual run before using the Methods template.

首次启动可从向导或右上角切换语言。语言设置在本机保存。切换界面语言不会重新提交分析或改写原始结果。

## Six-step tour / 六步使用向导

The six-step tour opens once on first use, including for users who saw earlier wizards. Open **Quick guide** on Home to replay it. Select **English** or **ZH** at any step.

1. Choose MutMap or sample comparison in the highlighted area.
2. Select the mode that matches your experimental design.
3. Check the sample groups. Optionally choose Clean Data, Raw Data or VCF. Click the same type again to return to automatic detection.
4. Locate the controls for a joint VCF, reference FASTA and annotation GFF3.
5. Check the launch button and the local environment message. After finishing the tour, add your files and start the job manually.
6. Find **Progress** and **Results** in the navigation bar. **Finish tour** applies your choices on Home. If you selected a file type, **Open workbench** transfers the choices to the workbench instead. An explicit demo button starts a separate example job in supported modes.

Navigate with **Back**, **Next** or the left and right arrow keys. **Skip**, **Close** and Esc discard preview choices and retain your language setting. Once files are attached, replaying the tour leaves sample assignments and files unchanged.

首次打开自动逐步高亮操作控件，可在首页点击“使用向导”重看。前两步直接点亮目标和模式，第三步可选数据类型。跳过或关闭会放弃本轮预选。完成向导后再添加文件、手动运行。已添加文件时，向导只介绍操作位置。

## Highlights / 核心特性

- **Local file selection & decentralized PC-scale alignment:** Select R1 and R2 together for each sample using native OS pickers to read large files in place without copying onto `C:`. Semantic multi-material VCF naming (`<Material>_vs_<WT>.<Ref>.vcf.gz`) and collision-safe centralized archiving allow multiple ordinary Windows PCs to align independent materials concurrently and aggregate compact `.vcf.gz` files without a centralized HPC server.
- **FASTQ to VCF (WSL2 / Linux):** The upstream script budgets mapping threads and sort memory at runtime. Clean Data bypasses trimming by default; Raw Data keeps `fastp` quality control and prefers ordered streaming (with multi-threaded `fastp` enabled by default and a strict single-thread toggle for bit-exact ordering). Select “Keep cleaned FASTQ” to save trimmed read pairs. In v1.3.3–v1.3.4, `bcftools` uses dynamic 2–10 Mb equal-length BED-chunk parallel calling, optional WSL2 native `ext4` reference-index hot-caching, semantic reusable WT BAM auto-discovery, container-distro filtering (`docker-desktop`, etc.), and `qc/performance.tsv` timing logs.
- **Portable verification:** The two included PE100 samples were processed through both Clean Data and Raw Data workflows in the original v1.1.0 vs. v1.3.0 verification on Linux; within each workflow, all BAM records and the 266 VCF data lines matched. See [使用说明](使用说明.txt) and [版本核对](版本核对.txt).
- **Synchronized Three-Algorithm Consensus Cross-Validation:** Runs **MutMap v3.0 exact analytical PMF SNP-index**, **Magwene $G'$-statistic (left-tail MAD log-normal null + BH-FDR via pure-NumPy survival function)**, and **Hill $\mathrm{ED}^4$ (median + $3\times$MAD)** on identical filtered variants to **suppress single-method false positives and identify discordant peaks**.
- **Zero-Java Pure-Python GFF3 Annotation & 5-Species Offline Cloned-Gene KB:** Built-in 1.92 MB offline index covering **41,791 cloned/functional genes** across **Rice** (FunRiceGenes + Oryzabase + 33,663 RAP–MSU pairs), ***Arabidopsis*** (NCBI/TAIR), **Maize** (MaizeGDB B73 v5), **Tomato** (SGN), and **Soybean** (SoyBase), plus custom CSV/TSV import for any species.
- **One-Click *In-Silico* Thermodynamic Molecular Marker Design:** Automatically generates **Sanger sequencing pairs**, **natural CAPS restriction assays (32 built-in curated restriction enzymes)**, **1-bp mismatch dCAPS fallback assays**, and **FAM/HEX KASP fluorescent primers** using SantaLucia nearest-neighbor thermodynamics with whole-genome 3' 15-mer specificity screening and Top-5 CSV export.
- **Three Unified Modes, Offline Summary Report & 23-Entry Crop Reference Hub:** Supports **MutMap**, **MutMap+ / QTL-seq**, **WT-free single-bulk MutMap** (with non-isogenic mismatch auditing), and **Cultivar/Mutant vs. WT Comparative Genomics** across **23 reference/annotation catalog entries spanning 16 plant species**, interactive sliding-window drill-down tables, and standalone zero-CDN offline HTML cloning summary reports.

---

## Historical & Cross-Species Benchmarks

### 1. Historical Rice *Hd16*/*EL1* Benchmark (45.0 GB Clean Data)

The baseline (`80.3 min`, v1.1.0 release) and adaptive multi-core + Linux `/tmp` `ext4` sort-cache (`66.2 min`, v1.3.0 optimization) timings below were measured on a standard Windows desktop (12 logical CPU cores, 31.8 GB RAM, 15.9 GB WSL2 quota, `F:` scratch drive) using **45.0 GB** of paired-end rice Clean Data (`10079` WT [`26.0 GB`, 85.98M reads] + `SC247` EMS F2 bulk [`19.0 GB`, 64.63M reads]) against Nipponbare MSU7 (373 Mb). This raw rice dataset was not re-run for the 1.3.0 synthetic PE100 parity check; features added in v1.3.3–v1.3.4 (2–10 Mb BED-chunk calling, WSL2 `ext4` reference hot-cache, semantic archiving) build on this verified engine.

| Stage | Result / Metric | Baseline (v1.1.0) | Multi-Core + `/tmp` Cache (v1.3.0) |
| :--- | :--- | :---: | :---: |
| Shared Reference Index (`NIP_MSU7.fa`) | Persistent reuse (`36.5 s` initial build, `3.97 GB` peak RSS) | **0.0 s** | **0.0 s** |
| WT Alignment + Sort + Dedup (`10079`, 26.0 GB) | 85.98M → 82.46M properly paired reads (`2.29–2.30 GB` aligner RSS) | **41.0 min** | **34.25 min** |
| F2 Bulk Alignment + Sort + Dedup (`SC247`, 19.0 GB) | 64.63M → 61.81M properly paired reads (`2.40 GB` aligner RSS) | **30.7 min** | **25.63 min** |
| Parallel 12-Chr `bcftools` Calling | 24,580 biallelic variants (`1.30 MB` VCF.GZ, median MQ = 49.04) | **8.2 min** | **6.12 min** |
| MutMap + GFF3 + 3-Alg + Phenotype + HTML | 2,044 kept variants → **1 unique 3/3 consensus peak (`Chr3: 27.50–36.30 Mb`)** | **17 s** | **14 s** |
| Causal Gene & *In-Silico* Marker Design | **Rank #1 S-tier `Hd16`/`EL1` (`LOC_Os03g57940`, `p.Ala331Val`, SI = 1.00)** + Sanger (312 bp) + natural ***NheI* CAPS** (193+119 bp) + **KASP** (95 bp) | **< 1 s** | **< 1 s** |
| **Total End-to-End (`FASTQ → Primers`)** | **Observed in tested desktop benchmark: zero OOM & zero `C:` overflow** | **80.3 min** | **66.2 min** (~32.0 min WT-BAM reuse) |

### 2. Cross-Species Validation: *Arabidopsis* `SRP119118` (12.05 GB Raw Reads)

Processed end-to-end on Windows/WSL2 against TAIR10 (119.7 Mb): PhenoBSA pinpointed the published causal *BIG* mutation (`AT3G02260`, `Chr3:433,767 C>T`, `p.Trp1321*`, SNP-index = 1.00) as Rank #1 inside a single 3/3 consensus interval (`Chr3: 0.00–2.40 Mb`) with ready-to-order *in-silico* Sanger, dCAPS (*TaqI*), and KASP assays.

---

## Quick Start (Zero-Code)

### Option A · Windows Portable 1.3.4 (Bundled Python 3.12)

1. Extract the entire `PhenoBSA-Windows-Portable-1.3.4.zip` archive to a new writable directory on a drive with sufficient free space (e.g., `F:\PhenoBSA-1.3.4`).
2. Close earlier instances from the Windows tray and double-click **`PhenoBSA.exe`** (or **`Start_in_English.cmd`** for English). The bundled Windows Python 3.12 runtime supports offline VCF analysis immediately.
3. Follow the six-step tour. Try the built-in VCF demo without WSL2, or configure WSL2 from the Workbench for local FASTQ analysis.

### Option B · Windows Lite 1.3.4 (Lightweight Auto-Bootstrapping Edition)

1. Extract `PhenoBSA-Windows-Lite-1.3.4.zip` to a writable folder. Lite **does not bundle `runtime/`**; on first launch, `PhenoBSA.exe` (or `Launch_PhenoBSA_Debug.bat`) automatically invokes `scripts/bootstrap.ps1` to set up a local `.venv` using `uv` / Python 3.10–3.12 (requires network on first setup), or uses your system Python.
2. Double-click **`重置与修复环境.bat`** if `.venv` ever needs to be rebuilt.

### Option C · Original Rice *Hd16* Reviewer Demo (VCF)

1. Download **`Hd16_10079_vs_SC247.vcf.gz`** (or use `Dataset_S1_Hd16_Reviewer_Demo_VCF` from the PBJ submission package / releases).
2. In PhenoBSA, open **Genomes** and download **Nipponbare (MSU7)** (or supply your local `NIP_MSU7.fa` + `NIP_MSU7.gff3`).
3. Drop `Hd16_10079_vs_SC247.vcf.gz` onto Home and run — reproduces the unique `Chr3: 27.50–36.30 Mb` 3/3 consensus interval, S-tier *Hd16*/*EL1* ranking, and *NheI* CAPS/KASP markers in **<15 seconds**.

### Option D · Run from Source / Automated Test Suite

```bash
pip install -e . -e vendor/MutMap-master
python -m unittest discover -s tests -v    # cross-platform; WSL CLI integration test skips if Linux tools absent
python -m app.main                         # Launches local server at http://127.0.0.1:18765
```

---

## License & Citations

- **Software License:** GNU General Public License v3.0 or later ([LICENSE](LICENSE)).
- **Permanent Archive (Zenodo Concept DOI):** [10.5281/zenodo.25012994](https://doi.org/10.5281/zenodo.25012994)
- **Third-Party Tools & Database Terms:** Full attribution, academic citations, and commercial-use boundaries (e.g., FunRiceGenes/SGN CC BY 4.0 vs. Oryzabase/RAP-DB non-commercial academic terms) are documented in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) and [CITATION.cff](CITATION.cff).
- **Citing PhenoBSA:** Please cite PhenoBSA (`10.5281/zenodo.25012994`) together with the underlying MutMap v3.0 engine (Sugihara et al., 2022, *PeerJ*; Abe et al., 2012, *Nat Biotechnol*) and any upstream tools/databases used in your analysis.

---

## Developer & Feedback / 开发单位与联系反馈

- **Institution / 开发单位:** Rice Research Institute, Sichuan Agricultural University（四川农业大学水稻研究所）
- **Contact / 联系人:** Changhui Sun（孙昌辉）
- **Email / 反馈邮箱:** [sunhui0307@163.com](mailto:sunhui0307@163.com) — Bug reports and suggestions are always welcome / 使用过程中如遇任何 Bug 或建议，欢迎随时邮件反馈。
