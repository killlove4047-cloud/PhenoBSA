# 第三方开源软件依赖与数据库来源声明（THIRD-PARTY LICENSES & CITATIONS）

**MutMap Studio** 本体代码依据 **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** 开源发布（完整许可全文见根目录 [`LICENSE`](LICENSE)）。

本项目在核心统计分析、可选上游脚本生成、参考基因组目录与克隆基因功能关联模块中，集成了以下第三方开源软件与公开学术数据库资源。**软件本体代码许可与第三方数据库内容使用条款相互独立**；凡涉及限制商业用途的第三方数据库，请严格遵守各数据发布机构的官方条款并在发表论文时规范引用。

---

## 一、第三方开源软件与生信引擎

| 组件名称 | 集成方式 | 许可协议 | 官方仓库 / 版权方 | 规范学术引用（含 DOI） |
| :--- | :--- | :--- | :--- | :--- |
| **MutMap v3.0.0**（含 SNPindexViewer） | 随包集成 Python 核心引擎（保留完整源码与原始 `LICENSE`） | **GPL-3.0-or-later**（强传染性 Copyleft） | [YuSugihara/MutMap](https://github.com/YuSugihara/MutMap)（Copyright © Yu Sugihara & Iwate Biotechnology Research Center） | Sugihara Y, Young L, Yaegashi H, et al. (2022). High-performance pipeline for MutMap and QTL-seq. *PeerJ*, 10:e13170. https://doi.org/10.7717/peerj.13170<br>Abe A, Kosugi S, Yoshida K, et al. (2012). Genome sequencing reveals agronomically important loci in rice using MutMap. *Nature Biotechnology*, 30(2):174–178. https://doi.org/10.1038/nbt.2074 |
| **fastp** | 仅生成上游脚本调用（**不随包分发二进制**，由用户通过 Bioconda 安装） | **MIT License** | [OpenGene/fastp](https://github.com/OpenGene/fastp)（Copyright © Shifu Chen / OpenGene） | Chen S (2023). Ultrafast one-pass FASTQ data preprocessing, quality control, and deduplication using fastp. *iMeta*, 2(2):e107. https://doi.org/10.1002/imt2.107<br>Chen S, Zhou Y, Chen Y, Gu J (2018). fastp: an ultra-fast all-in-one FASTQ preprocessor. *Bioinformatics*, 34(17):i884–i890. https://doi.org/10.1093/bioinformatics/bty560 |
| **minibwa** | 仅生成上游脚本调用（**不随包分发二进制**，由用户通过 Bioconda 安装） | **MIT License**（默认构建不含可选 GPL-2 路径；含 Apache-2.0 `libsais` 与 MIT `mimalloc`） | [lh3/minibwa](https://github.com/lh3/minibwa)（Copyright © Heng Li） | Li H, Homer N (2026). Fast genomic read alignment with minibwa. *Bioinformatics*, btag856. https://doi.org/10.1093/bioinformatics/btag856 |
| **SAMtools** | 仅生成上游脚本调用（**不随包分发二进制**） | **MIT / Expat License** | [samtools/samtools](https://github.com/samtools/samtools)（Copyright © Genome Research Ltd.） | Danecek P, Bonfield JK, Liddle J, et al. (2021). Twelve years of SAMtools and BCFtools. *GigaScience*, 10(2):giab008. https://doi.org/10.1093/gigascience/giab008 |
| **BCFtools** | 仅生成上游脚本调用（**不随包分发二进制**） | **MIT / Expat License** | [samtools/bcftools](https://github.com/samtools/bcftools)（Copyright © Genome Research Ltd.） | Danecek P, Bonfield JK, Liddle J, et al. (2021). Twelve years of SAMtools and BCFtools. *GigaScience*, 10(2):giab008. https://doi.org/10.1093/gigascience/giab008 |

### 随便携版分发的 Python 运行时与基础依赖（均与 GPL-3.0 兼容）

| 组件 | 许可协议 | 说明 |
| :--- | :--- | :--- |
| **CPython 3.12** | PSF License 2.0 | 独立嵌入式 Python 解释器运行时 |
| **FastAPI / Starlette / Pydantic** | MIT License | 本地 Web 服务框架与参数校验 |
| **Uvicorn** | BSD-3-Clause | 本地 ASGI HTTP 服务器 |
| **NumPy / Pandas** | BSD-3-Clause | 数值矩阵、多算法统计与数据表格处理 |
| **Matplotlib** | PSF-based (Matplotlib License) | 200 DPI 出版级静态矢量/位图绘制 |

---

## 二、第三方基因组与克隆基因功能数据库来源

> **重要声明**：
> 1. **参考基因组 FASTA 与 GFF3 文件**：本软件**不内置、不二次打包任何参考基因组序列或注释文件**；Genome Hub 仅维护公开官方下载链接与门户索引，由用户在本地按需直接从官方服务器获取。
> 2. **内置离线克隆基因功能索引**（`app/data/cloned_genes_kb.json.gz`）：仅供**非营利学术研究与基因功能快速检索**使用，所有基因功能记录的知识产权归原始发布机构所有。商业用途请务必联系对应受限数据库（特别是 **Oryzabase** 与 **RAP-DB**）获取商业许可，或通过「自定义克隆基因表」模块替换为商业合规数据源。

| 数据库名称 | 涵盖物种 / 接入方式 | 官方许可 / 使用条款 | 商业用途限制 | 官方门户 | 规范学术引用（含 DOI） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FunRiceGenes** | 水稻 · 离线克隆基因索引 + 在线同步 | **CC BY 4.0**（署名即可共享与改编；商业应用建议联系作者确认） | 学术自由；商业建议联系维护者 | https://funricegenes.github.io/ | Huang F, Jiang Y, Chen T, et al. (2022). New Data and New Features of the FunRiceGenes Database: 2021 Update. *Rice*, 15(1):23. https://doi.org/10.1186/s12284-022-00569-1<br>Yao W, Ouyang Y, Huang J, et al. (2018). funRiceGenes dataset for comprehensive understanding and application of rice functional genes. *GigaScience*, 7(1):gix110. https://doi.org/10.1093/gigascience/gix110 |
| **Oryzabase** (NIG) | 水稻 · 离线性状基因索引 + 在线同步 | **机构学术免费条款（Free for Academic Use Only）** | **⚠️ 仅限非营利学术使用**；商业用途须联系 NIG 授权 | https://shigen.nig.ac.jp/rice/oryzabase/ | Kurata N, Yamazaki Y (2006). Oryzabase. An integrated biological and genome information database for rice. *Plant Physiology*, 140(1):12–17. https://doi.org/10.1104/pp.105.063008 |
| **RAP-DB** (NARO) | 水稻 · RAP↔MSU 映射索引 + 官方基因组直链（不打包 FASTA/GFF3） | **机构学术免费条款（Free for Academic Use Only）** | **⚠️ 仅限非营利学术使用**；商业用途须联系 NARO 授权 | https://rapdb.dna.naro.go.jp/ | Sakai H, Lee SS, Tanaka T, et al. (2013). Rice Annotation Project Database (RAP-DB): an integrative and interactive database for rice genomics. *Plant and Cell Physiology*, 54(2):e6. https://doi.org/10.1093/pcp/pcs183 |
| **MSU RGAP** (UGA) | 水稻 · 仅提供官方基因组直链（**不打包数据**） | **开放学术与教育使用（Free for Academic / Research / Educational Use）** | 仅链接直下，不构成软件再分发 | https://rice.uga.edu/ | Kawahara Y, de la Bastide M, Hamilton JP, et al. (2013). Improvement of the *Oryza sativa* Nipponbare reference genome using next generation sequence and optical mapping data. *Rice*, 6:4. https://doi.org/10.1186/1939-8433-6-4 |
| **MBKbase** (中科院遗传发育所 IGDB) | 水稻 · 仅提供官网门户与下载直链（**不打包任何数据**） | **CC BY-NC 4.0（署名-非商业性使用）**；禁止未经书面许可的商业使用或数据再分发 | **⚠️ 严禁商业使用及未经许可的数据打包再分发**（本软件仅跳转/直链，未打包数据） | https://www.mbkbase.org/ | Peng H, Wang K, Chen Z, et al. (2020). MBKbase for rice: an integrated omics knowledgebase for molecular breeding in rice. *Nucleic Acids Research*, 48(D1):D1115–D1121. https://doi.org/10.1093/nar/gkz921 |
| **Ensembl Plants** (EMBL-EBI) | 多作物 · 仅提供官方基因组直链与基因外链（**不打包 FASTA/GFF3**；玉米 Entrez 交叉编号表同步自公共 FTP） | **EMBL-EBI Open Terms of Use**（允许学术及商业自由下载使用，须署名与注明版本号） | 允许学术与商业（须署名） | https://plants.ensembl.org/ | Yates AD, et al. (2026). Ensembl 2026. *Nucleic Acids Research*, gkaf1239. (请按实际使用的 Ensembl Release 版本引用对应最新 NAR 论文) |
| **NCBI Plant Gene**（含 TAIR / Araport11 公开命名体系） | 拟南芥、玉米 · 离线基因索引（**采自 NCBI 公开 FTP，而非 TAIR 付费订阅区**） | **U.S. Public Domain（美国公有领域）** | 可自由用于学术与商业（须规范引用） | https://ftp.ncbi.nih.gov/gene/ | Sayers EW, et al. (2025). Database resources of the National Center for Biotechnology Information. *Nucleic Acids Research*. (同时建议按学术惯例致谢 TAIR / Araport11 命名体系) |
| **MaizeGDB** (USDA-ARS) | 玉米 · B73 NAM-5.0 经典基因座索引 + 官方外链 | **U.S. Public Domain（USDA 联邦公有领域）** | 可自由用于学术与商业（须规范引用） | https://www.maizegdb.org/ | Woodhouse MR, Portwood JL, et al. (2021). A pan-genomic approach to genome databases using maize as a model system. *BMC Plant Biology*, 21:317. https://doi.org/10.1186/s12870-021-03097-0 |
| **Sol Genomics Network (SGN)** | 番茄 · Curated Loci 索引 + 官方外链 | **CC BY 4.0**（须署名、附协议链接、标明改编） | 允许学术与商业（须遵守 CC BY 4.0 署名） | https://solgenomics.net/ | Fernández-Pozo N, Menda N, Edwards JD, et al. (2015). The Sol Genomics Network (SGN)—from genotype to phenotype to breeding. *Nucleic Acids Research*, 43(D1):D1036–D1041. https://doi.org/10.1093/nar/gku1195 |
| **SoyBase** (USDA-ARS) | 大豆 · Curated Gene Functions 索引 + 官方外链 | **U.S. Public Domain（USDA 联邦公有领域）** | 可自由用于学术与商业（须规范引用） | https://www.soybase.org/ | Brown AV, Conners SI, Huang W, et al. (2021). A new decade and new data at SoyBase, the USDA-ARS soybean genetics and genomics database. *Nucleic Acids Research*, 49(D1):D1496–D1501. https://doi.org/10.1093/nar/gkaa1107 |

---

## 三、关联算法文献引用（本工作台原生实现的补充模块）

- **G'-value (Magwene et al., 2011)**：Magwene PM, Willis JH, Kelly JK (2011). The statistics of bulk segregant analysis using next generation sequencing. *PLoS Computational Biology*, 7(11):e1002255. https://doi.org/10.1371/journal.pcbi.1002255
- **Euclidean Distance / ED⁴ (Hill et al., 2013)**：Hill JT, Demarest BL, Bisgrove BW, et al. (2013). MMAPPR: Mutation Mapping Analysis Pipeline for Pooled RNA-seq. *Genome Research*, 23(4):687–697. https://doi.org/10.1101/gr.146936.112
- **Nearest-Neighbor DNA Thermodynamics (SantaLucia, 1998)**：SantaLucia J Jr (1998). A unified view of polymer, dumbbell, and oligonucleotide DNA nearest-neighbor thermodynamics. *PNAS*, 95(4):1460–1465. https://doi.org/10.1073/pnas.95.4.1460
