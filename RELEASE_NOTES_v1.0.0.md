# MutMap Studio v1.0.0 — Initial Publication Release

**MutMap Studio** is an open-source (GNU GPL-3.0), zero-code Windows desktop workbench for end-to-end BSA-seq gene cloning (MutMap / MutMap+ / QTL-seq), comparative variant profiling, five-species cloned-gene phenotype linking, and thermodynamic Sanger/CAPS/KASP marker design.

### Release Assets Included
1. **`MutMap-Studio-Windows-Portable.zip`** (~67.7 MB) — Self-contained offline Windows 10/11 portable edition with bundled Python 3.12 runtime and native `MutMapStudio.exe` launcher (unzip and double-click, zero setup).
2. **`MutMap-Studio-Windows-Lite.zip`** (~2.5 MB) — Lightweight auto-bootstrapping Windows installer with built-in pre-flight hardware diagnostics.
3. **`Hd16_10079_vs_SC247.vcf.gz` & `.tbi`** (~1.33 MB) — Standardized real-world rice validation VCF (derived from 44.0 GB Clean Data of `10079` WT vs. `SC247` *hd16* F2 bulk) enabling reviewers and users to reproduce the Chr3 3/3 consensus peak (`27.50–36.30 Mb`), sole S-tier *Hd16*/*EL1* (`p.Ala331Val`) ranking, and *NheI* CAPS / KASP markers in <15 seconds.

### Key Capabilities in v1.0.0
- Dual-Slot Apple-Mail-style submission UI with 0.1 s zero-copy file mounting and pre-flight CPU/RAM/WSL2/disk diagnostics.
- One-click WSL2 upstream FASTQ engine featuring automatic non-C scratch routing, persistent shared reference indexing, RAM-guarded `samtools sort`, and 6-way parallel per-chromosome `bcftools` calling.
- Synchronized three-algorithm consensus cross-validation (MutMap v3.0 exact PMF SNP-index + Magwene $G'$-value BH-FDR + Hill $\mathrm{ED}^4$).
- Zero-Java pure-Python GFF3 annotator + offline 5-species cloned-gene knowledge base (41,791 genes across rice, *Arabidopsis*, maize, tomato, and soybean) + 23-crop Reference Genome Hub.
- Integrated SantaLucia nearest-neighbor Sanger, natural CAPS (>100 enzymes), and FAM/HEX KASP marker designer.
- Verified by 29 automated unit & integration tests (`python -m unittest discover -s tests -v`).
