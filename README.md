# PhenoBSA · Windows Portable 1.3.3

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](#quick-start-zero-code)
[![UI: English / 中文](https://img.shields.io/badge/UI-English%20%2F%20%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-0F6D7A.svg)](#highlights--核心特性)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg)](pyproject.toml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25012994.svg)](https://doi.org/10.5281/zenodo.25012994)

> **PhenoBSA: An End-to-End, Zero-Code Bilingual Desktop Workbench for Rapid Gene Cloning, Multi-Algorithm BSA-seq Cross-Validation, and Phenotype-Linked Marker Design**
>
> **面向个人 Windows 电脑的零编程、中英双语全可视化基因克隆工作台（支持 Clean/Raw Data FASTQ → VCF → 三算法共识定位 → 五物种克隆表型关联 → Sanger/CAPS/KASP 引物一键设计）**

---

## Language selection / 中英文切换

Extract the archive to a writable folder. Exit any older running copy from the Windows tray. Double-click `Start_in_English.cmd` to open in English. For ordinary launches, use `PhenoBSA.exe`. A new installation without a saved preference starts in Simplified Chinese. Choose **English** in the startup guide or **EN** in the workspace. Choose **ZH** to return to Chinese.

The setting is stored locally for this copy. Changing the language keeps file selections, settings, filters and the report open. Paths, identifiers, user text and original analysis files retain their original values. The standalone SNPindexViewer report and scientific plots retain the original English labels. Standard Windows controls use the OS language.

This is local build 1.3.3 with the MutMap 3.0.0 engine. The project concept DOI identifies the upstream project. Check the software versions, selected tools, databases and reference assemblies against the actual run before using the Methods template.

首次启动可从向导或右上角切换语言。语言设置在本机保存。切换界面语言不会重新提交分析或改写原始结果。

## Six-step tour / 六步使用向导

The new tour opens once on first use, including for users who saw the old wizard. Open **Quick guide** on Home to replay it. Select **English** or **ZH** at any step.

1. Choose MutMap or sample comparison in the highlighted area.
2. Select the mode that matches your experimental design.
3. Check the sample groups. Optionally choose Clean Data, Raw Data or VCF. Click the same type again to return to automatic detection.
4. Locate the controls for a joint VCF, reference FASTA and annotation GFF3.
5. Check the launch button and the local environment message. After finishing the tour, add your files and start the job manually.
6. Find **Progress** and **Results** in the navigation bar. **Finish tour** applies your choices on Home. If you selected a file type, **Open workbench** transfers the choices to the workbench instead. An explicit demo button starts a separate example job in supported modes.

Navigate with **Back**, **Next** or the left and right arrow keys. **Skip**, **Close** and Esc discard preview choices and retain your language setting. Once files are attached, replaying the tour leaves sample assignments and files unchanged.

首次打开自动逐步高亮操作控件，可在首页点击“使用向导”重看。前两步直接点亮目标和模式，第三步可选数据类型。跳过或关闭会放弃本轮预选。完成向导后再添加文件、手动运行。已添加文件时，向导只介绍操作位置。

## Highlights / 核心特性

- **Local file selection** · Select R1 and R2 together for each sample. Use the native picker to read large files in place.
- **FASTQ to VCF** · The Linux/WSL2 script budgets mapping threads and sort memory at runtime. Two new samples may run concurrently. Clean Data bypasses trimming by default. Raw Data keeps fastp quality control and prefers ordered streaming. Select “Keep cleaned FASTQ” to also save the trimmed read pairs. The script indexes BAM during writing, computes alignment statistics in the same pipeline, checks reusable outputs and records timing in `qc/performance.tsv`.
- **Portable verification** · The two included PE100 samples were processed through both Clean Data and Raw Data workflows with the original Portable 1.1.0 and Portable 1.3.0. Within each workflow, all BAM records and the 266 VCF data lines matched. The upstream comparison ran on Linux. See [使用说明](使用说明.txt) and [版本核对](版本核对.txt).

- **Synchronized Three-Algorithm Consensus Cross-Validation:** Runs **MutMap v3.0 exact analytical PMF SNP-index**, **Magwene $G'$-statistic (left-tail MAD log-normal null + BH-FDR)**, and **Hill $\mathrm{ED}^4$ (median + $3\times$MAD)** on identical filtered variants to eliminate single-method false-positive peaks.
- **Zero-Java Pure-Python GFF3 Annotation & 5-Species Offline Cloned-Gene KB:** Built-in 1.92 MB offline index covering **41,791 cloned/functional genes** across **Rice** (FunRiceGenes + Oryzabase + 33,663 RAP–MSU pairs), ***Arabidopsis*** (NCBI/TAIR), **Maize** (MaizeGDB B73 v5), **Tomato** (SGN), and **Soybean** (SoyBase), plus custom CSV/TSV import for any species.
- **One-Click Thermodynamic Molecular Marker Design:** Automatically generates **Sanger sequencing pairs**, **natural CAPS restriction assays (>100 enzymes)**, and **FAM/HEX KASP fluorescent primers** using SantaLucia nearest-neighbor thermodynamics.
- **Three Unified Modes & 23-Crop Reference Hub:** Supports **MutMap**, **MutMap+ / QTL-seq**, and **Cultivar/Mutant vs. WT Comparative Genomics**, alongside a one-click catalog of 23 official crop reference genomes (8 rice cultivars, maize, wheat, soybean, tomato, cotton, rapeseed, etc.).

---

## Historical benchmark from the supplied release · 44 GB rice *Hd16*/*EL1*

The original project reported the following figures. This dataset was unavailable for the 1.3.0 tests.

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

---

## Quick Start (Zero-Code)

### Option A · Windows Portable 1.3.2

1. Extract the entire ZIP to a new writable directory on a drive with sufficient free space.
2. Close earlier instances and double-click **PhenoBSA.exe**. The included Windows Python 3.12 runtime and desktop dependencies support offline VCF analysis.
3. Follow the guide. Try the built-in VCF demo without WSL2 or open the workbench to configure WSL2 for local FASTQ analysis. Linux script export is also available.
4. For a different bulk size or filtering parameters, open the workbench and verify the settings before submitting.

### Option B · Original rice *Hd16* example using external data
1. Download **`Hd16_10079_vs_SC247.vcf.gz`** (1.33 MB) from the [v1.1.0 Release](../../releases).
2. In PhenoBSA, open **Genomes** and download **Nipponbare (MSU7)** (or supply your local `NIP_MSU7.fa` + `NIP_MSU7.gff3`).
3. Drop `Hd16_10079_vs_SC247.vcf.gz` onto the homepage and click **Send & Run MutMap Cloning** — reproduces the unique `Chr3: 27.50–36.30 Mb` 3/3 consensus interval, S-tier *Hd16*/*EL1* ranking, and *NheI* CAPS/KASP markers in **<15 seconds**.

### Option C · Run from Source / Automated Test Suite
```bash
pip install -e . -e vendor/MutMap-master
python -m unittest discover -s tests -v    # some integration tests need Linux tools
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
