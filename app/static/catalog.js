// Offline PhenoBSA UI messages. ⁂ delimits fields. @0, @1, … refer to the original arguments.
window.PhenoCatalog = {
 "labels": {
  "开发单位与联系信息": "Developer and contact information",
  "开发单位与反馈联系": "Developer & Bug Feedback",
  "📄 VCF 命名：": "VCF name:",
  "留空自动按材料名生成": "Auto from sample name",
  "自定义输出 VCF 文件名": "Custom output VCF filename",
  "📁 VCF 库": "VCF Library",
  "打开多材料 VCF 集中保存文件夹": "Open centralized VCF archive folder",
  "输出 VCF 文件名与多材料集中保存目录": "Output VCF filename & centralized VCF archive folder",
  "如 M12_dwarf（留空自动）": "e.g. M12_dwarf (auto if blank)",
  "更改保存目录": "Change folder",
  "打开 VCF 库": "Open VCF folder",
  "⬇ 下载上游 VCF": "Download upstream VCF",
  "更多专业入口、四步流程、本地统计与小贴士": "More entry points, workflow steps, local stats & tips",
  "展开 / 收起": "Expand / Collapse",
  "WSL2 安装盘符": "WSL2 install drive",
  "WSL2 安装盘：自动优选": "WSL2 drive: Auto",
  "fastp 严格单线程顺序模式（用于比特级复现）": "Strict single-thread fastp order (bit-exact reproducibility)",
  "默认关闭以启用 2–4 线程流式质控提速；仅在做严格比特级复现对比时开启": "Off by default for multi-thread streaming speedup; enable only for strict bit-exact comparisons.",
  "minibwa（推荐：水稻/拟南芥极速省内存）": "minibwa (Recommended: fast & low-RAM for rice/Arabidopsis)",
  "bwa-mem2（大基因组高速，需 ≥16 GB 内存）": "bwa-mem2 (Fast for large genomes, requires >=16 GB RAM)",
  "bwa mem（经典通用兼容模式）": "bwa mem (Classic general compatibility)",
  "🎯 按表型快速聚焦：": "Focus by mutant trait:",
  "株型/矮化": "Plant Arch / Dwarf",
  "穗型/粒型": "Yield / Grain",
  "叶色/叶绿素": "Leaf / Chlorophyll",
  "育性/抽穗": "Fertility / Heading",
  "抗逆/抗病": "Stress / Disease",
  "输入突变体表型或基因关键词（如 dwarf / 矮秆 / 粒长）…": "Filter by trait or gene keyword (e.g. dwarf, grain, leaf)...",
  "候选变异验证引物与分子标记设计（Sanger · KASP · CAPS · dCAPS）": "Validation Primer & Marker Design (Sanger · KASP · CAPS · dCAPS)",
  "基于 SantaLucia (1998) Nearest-Neighbor 热力学模型 + 全基因组 15-mer 特异性检验": "SantaLucia (1998) Nearest-Neighbor thermodynamics + whole-genome 15-mer specificity check",
  "⚡ 批量设计 Top 5 引物合成单": "Batch Top 5 Primers CSV",
  "4. dCAPS 1-bp 错配酶切引物方案": "4. dCAPS 1-bp Mismatch Restriction Primers",
  "当目标 SNP 天然不改变酶切位点时，引入 1 个 3' 邻近错配制造差异切点": "Introduces a single 3'-proximal mismatch to create a differential cut site when no natural CAPS exists.",
  "工作盘缓存检测中…": "Checking work-drive cache...",
  "清理缓存": "Clean cache",
  "返回工作台首页": "Back to home",
  "主导航": "Main navigation",
  "打开常用作物参考基因组与注释库（水稻/玉米/小麦/大豆/番茄/拟南芥等）": "Browse crop reference genomes and annotations",
  "打开历史分析记录抽屉": "View previous analyses",
  "查看本机内存、硬盘容量体检与各分析模式推荐配置": "View memory, free disk space and system recommendations",
  "查看开源许可协议 (GPL-3.0)、第三方工具与数据库学术引用": "View the GPL license and citations for software and databases",
  "Switch interface language (中 / EN)": "Switch languages",
  "纯 Windows 本地 Python 引擎": "Local Python engine for Windows",
  "MutMap 子模式": "MutMap design",
  "若野生型对照也是 F2 混池（而非亲本单株），选择此项自动计算 ΔSNP-index": "Select this option for two F₂ bulks to calculate the ΔSNP-index.",
  "仅适用于纯系参考基因组背景（如纯正日本晴 / Col-0）：不传野生型，仅凭 F2 突变池对比参考基因组": "Use the reference as the control only if the background matches the assembly, such as Nipponbare or Col-0.",
  "免复制直接挂载合并 VCF、FASTA 或 GFF3，适合任意体积大文件": "Select a joint VCF, FASTA or GFF3 directly on disk without copying it.",
  "适合直接从网页上传中小型 VCF / GFF3；GB 级大 FASTQ 强烈建议用上方秒加载按钮": "Upload small VCF or GFF3 files here. For large FASTQ files, use the local file picker above.",
  "测序公司已清洗的 Clean Data 勾选此项跳过 fastp 直连比对；未去接头的 Raw Data 请取消勾选": "Select for trimmed, filtered reads. Clear for raw reads that still require fastp.",
  "无亲本单混池模式下仅保留经典 EMS 转换 (G→A / C→T)，大幅抑制亚系背景噪音": "In single-bulk mode, retain only canonical EMS transitions (G→A or C→T).",
  "默认自动避开系统 C 盘并选空间最充裕的数据盘，也可手动指定任意本机可用硬盘符存放 BAM 与排序缓存": "Choose a drive for BAM and sort files. Automatic selection favors the data drive with the most free space.",
  "上游大文件工作盘符": "Working drive for alignment",
  "野生型对照样本": "Wild-type control",
  "一键对调野生型与突变体样本列": "Swap wild-type and mutant samples",
  "突变体样本": "Mutant sample",
  "选择分析模式与数据类型": "Select the analysis and input format",
  "VCF 文件路径": "VCF file path",
  "支持 .vcf / .vcf.gz / .vcf.bgz": "Accepts .vcf, .vcf.gz and .vcf.bgz",
  "一键互换样本列": "Swap sample columns",
  "突变体池个体数 (": "Plants in mutant bulk (",
  "F2 突变体混池中混合测序的植株株数（影响 p95 / p99 统计置信线）": "Number of plants in the F₂ mutant bulk. This affects the 95th and 99th percentile thresholds.",
  "野生型池个体数 (": "Plants in wild-type bulk (",
  "MutMap+ 野生型表型混池中包含的植株株数": "Number of plants in the wild-type bulk for MutMap+",
  "根据 VCF 深度分布与变异密度自动计算最优": "Use VCF read depth and variant density to estimate",
  "与": "and",
  "随机种子": "Random seed",
  "支持 GATK / bcftools / FreeBayes 等各类": "Compare variants from GATK, bcftools or FreeBayes using",
  "，无论是否含 AD 字段均可直接解析差异突变位点。": " with or without the AD field.",
  "野生型对照 VCF 路径": "Wild-type VCF path",
  "作为背景对照扣除共有多态性": "Use as the control to remove shared polymorphisms",
  "野生型 VCF 对应样本列": "Sample column in wild-type VCF",
  "多样本 VCF 文件路径": "Multisample VCF path",
  "样本对照列映射": "Assign sample columns",
  "左侧为野生型/参考亲本对照，右侧为待分析品种或突变体材料": "Select the wild type or reference parent on the left and the test accession or mutant on the right.",
  "野生型对照（Wild-Type / 背景品种）": "Wild type or parental control",
  "一键互换对照与待测材料": "Swap control and test samples",
  "待测材料 / 目标品种 / 突变体": "Test accession or mutant",
  "挂载与比对一致的 FASTA + GFF3 后，自动计算每个受累基因的编码区变化（提前终止 / 移码 / 错义 / 剪接破坏）及功能描述。": "Supply the matching FASTA and GFF3 to annotate genes and predict coding and splice effects.",
  "用于推算精确密码子与氨基酸改变（HGVS p.）及后续引物设计": "Used for codon changes, protein HGVS annotations and primer design",
  "GFF3 / GTF 基因注释文件": "GFF3 or GTF gene annotation",
  "自动汇总全部存在突变的基因及其功能注释（Note / description）": "Summarize genes with variants and their functional annotations.",
  "剔除低深度测序假阳性与双方共有背景多态性，精准保留待测材料相对野生型的真实突变位点。": "Filter low-depth calls and shared polymorphisms to prioritize variants in the test sample.",
  "PNG 高清位图 (200 DPI)": "PNG image (200 dpi)",
  "移码突变与框内缺失是品系变异及基因编辑（如 CRISPR/Cas9）最关键的致病/表型突变类型": "Retain frameshift and in-frame variants when comparing lines or screening edited plants.",
  "适合 EMS 化学诱变突变体单株精筛；普通自然品种比较或物理诱变请保持关闭": "Use for EMS mutants. Leave off for natural variation or physical mutagenesis.",
  "支持全自动一键配置本机环境（免敲命令、自动避开 C 盘保护系统空间），或一键生成服务器运行脚本。": "Set up the local environment or export scripts for a Linux server.",
  "正在自动配置本机 FASTQ 分析环境…": "Configuring the local FASTQ environment…",
  "⚙ 主板 BIOS / UEFI 虚拟化开启指引": "⚙ Enable hardware virtualization in BIOS or UEFI",
  "点击下方": "Select",
  "按钮（免去开机手速狂按": "below to open the firmware settings without pressing",
  "「重启并直接进入 UEFI / BIOS 设置」": "Restart into UEFI or BIOS",
  "在主板设置中找到": "Locate",
  "（通常位于": "under",
  "菜单下），将其改为": "and set it to",
  "按": "Press",
  "保存并退出重启，回到桌面后再次点击「继续一键自动配置」即可秒速完成。": "to save and restart. Back in Windows, select Resume setup.",
  "🔄 重启并直接进入 UEFI / BIOS 设置": "🔄 Restart into UEFI or BIOS",
  "✓ 我已开启，重新检测并继续配置": "✓ Check again and resume setup",
  "方案 A · 实验室 Linux 服务器（推荐处理大体积 Raw Data）": "Option A · Linux server for large FASTQ datasets",
  "在下方选好文件并点击": "Select the input files and click",
  "，将生成的": ". Upload",
  "上传至服务器目录后依次执行：": "to the server and run the commands in order.",
  "「生成上游流程脚本包」": "Generate workflow scripts",
  "bash setup_bioenv.sh # 首次运行：自动安装 Miniforge + fastp/minibwa/samtools/bcftools bash run_upstream_bsa.sh # 支持断点续跑，完成后将 vcf/mutmap_input.vcf.gz 拖回本工作台 VCF 页": "bash setup_bioenv.sh  # Install Miniforge and the analysis tools on first use\nbash run_upstream_bsa.sh  # Resume if needed. Import vcf/mutmap_input.vcf.gz when complete.",
  "方案 B · 本机 Windows 10/11 安装 WSL2 一键端到端运行": "Option B · Run locally with WSL2 on Windows 10 or 11",
  "以管理员身份打开 PowerShell 安装 Ubuntu，重启进入 Ubuntu 后运行": "Install Ubuntu from an elevated PowerShell window. After restarting, open Ubuntu and run",
  "，再回到本页点击「重新检测环境」即可解锁一键端到端执行：": ". Return here and select Check environment.",
  "第 1 列输出 cultivar，第 2 列输出 mutant_bulk": "Column 1 is cultivar and column 2 is mutant_bulk.",
  "第 1 列输出 wt_bulk，第 2 列输出 mutant_bulk": "Column 1 is wt_bulk and column 2 is mutant_bulk.",
  "第 1 列 wildtype，第 2 列 material，直出突变基因总表": "Column 1 is wildtype and column 2 is material. Output includes a gene summary.",
  "自动按文件名与服务器数据目录生成可移植脚本": "Generate scripts using the server data directory and input file names.",
  "/mnt/盘符": "/mnt/drive",
  "自动将本机路径转换为 WSL2 挂载路径直接运行": "Translate Windows paths to WSL2 mount points.",
  "支持 .fa / .fasta（与测序物种一致）": "Use a .fa or .fasta file for the target species.",
  "供 WSL2 端到端完成后直接自动注释因果突变": "Annotate candidate variants after the WSL2 run.",
  "野生型亲本 (Cultivar) 双端 Raw Data": "Wild-type parent · paired-end raw reads",
  "突变体混池 (Mutant Bulk) 双端 Raw Data": "Mutant bulk · paired-end raw reads",
  "默认关闭以完整保留小片段 INDEL 供下游可选分析；仅需 EMS 点突变时可开启以提速": "Leave off to retain small indels. Enable for an EMS substitution-only analysis.",
  "需在本机安装 WSL2 及生信工具链后解锁": "Requires WSL2 and the local analysis tools.",
  "上游标准化脚本包已生成（纯 LF 换行符，可直接 Linux / WSL2 运行）": "Workflow scripts are ready for Linux or WSL2 (LF line endings).",
  "⬇ 下载 run_upstream_bsa.sh": "⬇ Download run_upstream_bsa.sh",
  "⬇ 下载 setup_bioenv.sh": "⬇ Download setup_bioenv.sh",
  "⬇ 下载 environment_upstream.yml": "⬇ Download environment_upstream.yml",
  "运行命令：": "Run command",
  "run_upstream_bsa.sh（主流水线）": "run_upstream_bsa.sh (workflow)",
  "setup_bioenv.sh（环境一键装机）": "setup_bioenv.sh (environment setup)",
  "耗时：—": "Elapsed time —",
  "高影响候选变异 (HIGH)": "High-impact candidate variants (HIGH)",
  "存在突变的基因总数": "Genes with variants",
  "含编码区破坏性/错义突变基因": "Genes with disruptive or missense variants",
  "含 HIGH 级破坏性突变基因": "Genes with HIGH-impact variants",
  "纯合突变位点 / 碱基替换特征": "Homozygous variants and substitution spectrum",
  "存在突变的受累基因总表": "Genes with variants",
  "默认按影响等级从高到低排序（无义/移码/剪接破坏 HIGH 基因置顶），点击「查看位点」可精确定位该基因内全部突变": "Ranked by predicted impact. Select View sites to see all variants in a gene.",
  "⬇ 导出全部突变基因 (Excel CSV)": "⬇ All genes with variants (CSV)",
  "⬇ 导出当前筛选 (CSV)": "⬇ Filtered results (CSV)",
  "⬇ 注释后差异 VCF": "⬇ Annotated VCF",
  "全部基因": "All genes",
  "破坏性+错义 (HIGH/MOD)": "HIGH or MODERATE",
  "仅 LOW": "LOW only",
  "按染色体筛选": "Filter by chromosome",
  "基因排序方式": "Sort genes",
  "按严重程度优先 (HIGH → MOD)": "Highest impact first",
  "按破坏性突变数降序": "Most disruptive variants first",
  "按受累突变总数降序": "Most variants first",
  "按染色体位置升序": "Genomic position, ascending",
  "仅含纯合突变": "Homozygous variants only",
  "仅基因本体": "Within gene boundaries",
  "基因编号 / 名称": "Gene ID or symbol",
  "染色体区间": "Genomic interval",
  "最高等级": "Highest impact",
  "突变统计 (总/HIGH/MOD/纯合)": "Variants (total / HIGH / MOD / hom.)",
  "主要变异类型与蛋白变化": "Main effects and protein changes",
  "基因功能描述 (GFF3)": "Gene description (GFF3)",
  "快捷操作": "Actions",
  "第 1 / 1 页": "Page 1 of 1",
  "全部差异突变位点明细表": "All variant differences",
  "清除基因锁定": "Clear gene filter",
  "⬇ 导出全部差异位点 (Excel CSV)": "⬇ All variant differences (CSV)",
  "全部对比类型": "All comparisons",
  "纯合新突变 (0/0→1/1)": "New homozygous alternate (0/0→1/1)",
  "杂合新突变 (0/0→0/1)": "New heterozygote (0/0→0/1)",
  "杂合转纯合 (0/1→1/1)": "Heterozygous to homozygous (0/1→1/1)",
  "多等位切换": "Multiallelic change",
  "野生型独有 (1/1→0/0)": "Wild-type only (1/1→0/0)",
  "仅 SNP": "SNPs only",
  "仅 INDEL": "Indels only",
  "物理位置": "Position",
  "类型": "Type",
  "野生型 (GT / DP)": "Wild type (GT / DP)",
  "待测材料 (GT / DP / AF)": "Test sample (GT / DP / AF)",
  "对比类型": "Comparison",
  "等级": "Impact",
  "变异效应": "Variant effect",
  "基因": "Gene",
  "HGVS 变化": "HGVS change",
  "操作": "Actions",
  "SNP 碱基替换谱与 EMS 诱变特征": "Substitution spectrum and EMS signature",
  "变异功能后果 Top 分布": "Most frequent functional consequences",
  "按最高影响转录本统计": "Highest-impact transcript per variant",
  "按染色体差异突变与受累基因统计表": "Variants and affected genes by chromosome",
  "点击任意染色体行，可直接跳转查看该染色体上存在突变的全部基因": "Select a chromosome to view its genes with variants.",
  "⬇ 导出染色体汇总 (Excel CSV)": "⬇ Chromosome summary (CSV)",
  "差异位点总数": "Variant differences",
  "纯合突变": "Homozygous",
  "杂合突变": "Heterozygous",
  "受累突变基因": "Genes with variants",
  "含 HIGH/MOD 基因": "Genes with HIGH or MODERATE effects",
  "MutMap SNPindexViewer 交互式报告": "Interactive SNPindexViewer report",
  "未生成交互式 report.html": "No interactive report",
  "可能关闭了报告选项，或过滤后无有效变异。可切换至其他标签页查看详情。": "Report generation may be disabled or no variants passed filtering. Check the other tabs.",
  "暂无 SNP 系数位点数据": "No SNP-index data",
  "本次任务过滤后未保留有效变异位点，无法生成分染色体统计表。": "No variants passed filtering for the chromosome summary.",
  "点击任意染色体行，可自动联动筛选下方该染色体的全部位点明细（CSV 均带 UTF-8 BOM，Excel 双击打开无乱码）": "Select a chromosome to filter the table below. The CSV files use UTF-8 with a BOM for Excel.",
  "覆盖过滤后全部保留位点（不仅限候选峰区），支持按染色体、显著性、最小 SNP 系数筛选并导出": "Explore all retained sites. Filter by chromosome, significance or minimum SNP-index before export.",
  "位点排序方式": "Sort sites",
  "本次任务未包含多算法交叉验证结果": "No cross-method results for this analysis",
  "请在新建分析时开启“多算法 BSA 交叉验证（G'-value · ED⁴）”开关，或点击右上角“修改参数重跑”。": "Enable cross-method analysis (G′ and ED⁴) in a new run or select Edit and rerun.",
  "清除区间筛选": "Clear interval filter",
  "正在加载克隆基因知识库统计…": "Loading gene database summary…",
  "当前任务的基因编号未命中内置五物种克隆基因库": "No gene IDs matched the five-species database.",
  "内置离线库已预置": "The local database covers",
  "共": "and includes",
  "官方克隆/经典功能基因，支持": "experimentally characterized genes. It recognizes",
  "自动识别。若您分析的是小麦、油菜、棉花等其他作物或非标准命名，可一键导入自定义克隆基因表，或试跑水稻示范：": "automatically. For other crops or nonstandard identifiers, import a gene table or try the rice example.",
  "水稻 (FunRiceGenes + Oryzabase)": "Rice (FunRiceGenes + Oryzabase)",
  "拟南芥 (TAIR / Araport11)": "Arabidopsis (TAIR / Araport11)",
  "玉米 (MaizeGDB B73 v5/v4/v3)": "Maize (MaizeGDB B73 v5/v4/v3)",
  "番茄 (Sol Genomics SGN)": "Tomato (Sol Genomics SGN)",
  "大豆 (SoyBase Curated)": "Soybean (SoyBase curated)",
  "41,791 个": "41,791",
  "⚙ 导入当前作物的自定义克隆基因表 (CSV/TSV)": "⚙ Import a custom gene table (CSV/TSV)",
  "▶ 1 秒体验水稻克隆基因型-表型示范 (sd1 / GS3 / GW2 / Wx)": "▶ Rice example (sd1 / GS3 / GW2 / Wx)",
  "清除表型大类筛选": "Clear trait filter",
  "综合变异破坏性（40 分）+ 遗传学纯合/BSA 显著性（30 分）+ 克隆库实证（30 分），附权威数据库直达外链": "Ranking combines predicted impact (40 points), zygosity or BSA evidence (30) and published gene evidence (30).",
  "逐位点展示基因型变化、编码区功能效应、命中克隆基因表型、发表文献及 FunRiceGenes / TAIR / MaizeGDB / SGN / SoyBase / PubMed 直链": "Inspect genotype changes, coding effects, traits and publications for each site. Links open the source databases.",
  "按表型大类筛选": "Filter by trait",
  "按数据库来源筛选": "Filter by source",
  "按变异等级筛选": "Filter by impact",
  "蓝色下划线为 Top 1 正向引物，青色为反向引物；突变点距引物 ≥ 45 bp": "Blue marks the top forward primer and teal marks the reverse primer. Each is at least 45 bp from the variant.",
  "常用作物参考基因组库": "Crop reference genomes",
  "基因克隆功能数据库管理": "Manage gene databases",
  "默认离线内置水稻 (FunRiceGenes/Oryzabase/RAP-DB)、拟南芥 (TAIR/Araport11)、玉米 (MaizeGDB v5/v4/v3)、番茄 (SGN)、大豆 (SoyBase) 五大权威库；可一键在线同步最新版，或导入小麦/油菜/棉花/实验室私有克隆基因 CSV 表。": "Includes rice, Arabidopsis, maize, tomato and soybean. Update the public datasets or import a custom gene table for another crop.",
  "正在读取知识库状态…": "Loading database status…",
  "支持 UTF-8 / GBK 编码的 CSV 或 TSV，包含": "Import a UTF-8 or GBK CSV/TSV file with columns such as",
  "等列即可自动融合匹配": "for automatic matching.",
  "实验室自定义克隆库": "Laboratory gene database",
  "当前已导入自定义条目：0 条": "No custom entries imported",
  "本机硬件体检与运行建议": "System resources and recommendations",
  "开源许可与学术引用": "Licenses and citations",
  "2006 (10.1104/pp.105.063008) — 商业用途须获 NIG 授权": "2006 (10.1104/pp.105.063008) — commercial use requires NIG permission",
  "2013 (10.1093/pcp/pcs183) — 商业用途须获 NARO 授权": "2013 (10.1093/pcp/pcs183) — commercial use requires NARO permission",
  "(中科院遗传发育所)": "(Institute of Genetics and Developmental Biology, CAS)",
  "2020 (10.1093/nar/gkz921) — 禁止未授权商业使用或打包再分发": "2020 (10.1093/nar/gkz921) — no unlicensed commercial use or redistribution",
  "2026 (按实际 Ensembl Release 版本署名引用)": "2026 (cite the Ensembl release used)",
  "NCBI Plant Gene (TAIR 命名)": "NCBI Plant Gene (TAIR nomenclature)",
  "同步自 NCBI 公开 FTP（非 TAIR 付费订阅区），建议同时致谢 TAIR / Araport11 命名体系": "Retrieved from the public NCBI FTP site. Please acknowledge TAIR and Araport11 nomenclature.",
  "静态图表预览": "Figure preview",
  "尚无已完成结果，点击示例即可 2 秒体验完整图谱": "No completed analyses. Run an example to explore the results.",
  "请先输入或选择 VCF 文件路径": "Enter or select a VCF file path first.",
  "已互换样本 1 与样本 2 映射顺序": "Swapped the assignments for samples 1 and 2.",
  "已发送终止指令": "Stop request sent.",
  "运行日志已复制到剪贴板": "Run log copied to the clipboard.",
  "已带回该任务参数，修改后即可重新运行": "Parameters restored. Review them before rerunning.",
  "可复现命令已复制到剪贴板": "Command copied to the clipboard.",
  "已复制带 [REF/ALT] 标记的侧翼 FASTA 序列": "Copied the flanking FASTA sequence with [REF/ALT] marked.",
  "已切换为 v3.0 智能自动调参预设": "Selected the v3.0 automatic parameter preset.",
  "已开启 SNP + INDEL 联合定位预设": "Enabled joint SNP and indel mapping.",
  "已切换为经典水稻固定滑窗参数（2Mb / 100kb）": "Selected the rice preset with a 2 Mb window and a 100 kb step.",
  "已重置全部输入与参数": "All inputs and parameters reset.",
  "已启用内置 GFF3 注释": "Built-in GFF3 annotation enabled.",
  "启用 GFF3 需补充 FASTA": "A FASTA file is required for GFF3 annotation.",
  "未找到示例数据配置": "Example configuration unavailable.",
  "已填充官方示例数据并通过体检，点击“开始运行分析”即可体验": "Example data loaded and validated. Select “Run analysis” to continue.",
  "正在体检解析 VCF 表头与样本列…": "Checking VCF header and sample columns…",
  "大小：": "Size",
  "样本列：": "Sample columns",
  "链偏好：": "Strand bias",
  "完整": "Complete",
  "缺失": "Missing",
  "支持": "Supported",
  "无": "None",
  "VCF 体检失败": "VCF validation failed",
  "请先选择输入 VCF 文件": "Select an input VCF file first.",
  "启用 GFF3/GTF 注释时，必须同时指定参考基因组 FASTA 文件": "GFF3/GTF annotation requires a reference FASTA file.",
  "任务已启动，正在实时监控进度…": "Analysis started. Monitoring progress…",
  "材料对比": "Sample comparison",
  "差异位点": "Differential variants",
  "变异": "Variants",
  "删除任务及本地结果": "Delete run and local results",
  "确定要删除该任务及其本地输出目录吗？": "Delete this run and its local output directory?",
  "任务已删除": "Run deleted.",
  "分析完成，正在打开结果中心…": "Analysis complete. Opening results…",
  "分析运行失败，请查看日志详情": "Analysis failed. See the run log for details.",
  "材料 vs 野生型比较": "Sample vs. wild type",
  "等待中": "Queued",
  "运行失败": "Failed",
  "已终止": "Stopped",
  "输入 VCF 变异总数": "Total variants in input VCF",
  "通过全部过滤（保留差异/有效位点）": "Variants passing all filters",
  "└ 保留 SNP": "└ SNPs retained",
  "└ 保留 INDEL": "└ Indels retained",
  "丢弃：低于最小变异质量 (QUAL)": "Excluded · QUAL below threshold",
  "丢弃：基因型缺失 (./.)": "Excluded · Missing genotype (./.)",
  "丢弃：低于最小测序深度 (DP)": "Excluded · Depth below threshold (DP)",
  "剔除：待测材料与野生型基因型相同（共有背景）": "Excluded · Same genotype as wild type",
  "剔除：野生型独有位点（材料与参考一致）": "Excluded · Wild type only (sample matches reference)",
  "过滤：不满足纯合/杂合限定条件": "Excluded · Zygosity filter",
  "过滤：未启用 INDEL 纳入": "Excluded · Indels disabled",
  "过滤：ALT 等位基因支持率未达阈值": "Excluded · ALT allele fraction below threshold",
  "过滤：非经典 EMS 转换（非 G>A / C>T）": "Excluded · Noncanonical EMS substitution (other than G>A or C>T)",
  "丢弃：非双等位 / 多等位": "Excluded · Non-biallelic sites",
  "丢弃：缺少 AD 深度字段": "Excluded · Missing allele depths (AD)",
  "丢弃：亲本非纯合 (非 0/0 或 1/1)": "Excluded · Parent not homozygous (0/0 or 1/1)",
  "丢弃：单态位点（突变池无变异）": "Excluded · Monomorphic sites in mutant bulk",
  "丢弃：双池固定 ALT（背景差异）": "Excluded · ALT fixed in both bulks",
  "丢弃：测序深度越界 (-d/-D)": "Excluded · Depth out of range (-d/-D)",
  "丢弃：低于最小 SNP-index (-m)": "Excluded · SNP-index below threshold (-m)",
  "丢弃：链偏好性过滤 (-S)": "Excluded · Strand bias (-S)",
  "无过滤统计记录": "No filtering statistics available.",
  "本次任务未生成静态图表。": "No static figures were generated for this run.",
  "矢量文档": "Vector file",
  "打开 / 下载文档": "Open / download",
  "未检出超过 p95 阈值的候选区间。": "No candidate intervals above the 95th percentile.",
  "当前筛选条件下无匹配变异。": "No variants match the current filters.",
  "验证标记": "Validation markers",
  "当前没有可导出的筛选记录": "No filtered records to export.",
  "建议测序深度范围": "Suggested sequencing depth range",
  "全部 QC 指标正常，未发现异常告警。": "All QC metrics passed. No warnings.",
  "诊断": "Diagnostics",
  "滑窗密度（每窗中位变异数 / 空窗率）": "Window density (median variants per window / empty windows)",
  "基因组 Contig N50": "Contig N50",
  "Contig 总数": "Total contigs",
  "加载转录本（编码）": "Transcripts loaded (coding)",
  "FASTA 参考碱基校验": "FASTA reference base check",
  "基因注释文件": "Genome annotation file",
  "对照样本映射": "Control sample assignment",
  "碱基替换特征": "Substitution spectrum",
  "暂无额外深度/注释统计": "No additional depth or annotation statistics.",
  "按实验数据形态匹配野生型与待测材料": "Assign wild-type and test samples according to the input format.",
  "过滤低覆盖位点，降低测序假阳性": "Exclude low-coverage sites to reduce false positives.",
  "剔除低质量检出位点（QUAL 缺失时自动放行）": "Exclude low-quality calls. Missing QUAL values pass this filter.",
  "含 AD 字段时过滤低频测序噪声": "Filter low-frequency noise when AD is available.",
  "all=全部 / hom_only=仅纯合 / het_only=仅杂合": "all = all / hom_only = homozygous / het_only = heterozygous",
  "target_mutations=待测材料新增突变 / all_diff=含 WT 独有": "target_mutations = test sample only / all_diff = include WT-only variants",
  "包含 INDEL / 仅限 EMS": "Include indels / EMS only",
  "开": "On",
  "关": "Off",
  "仅 G>A/C>T": "G>A/C>T only",
  "全类型": "All types",
  "控制移码缺失纳入与 EMS 转换筛查": "Control indel inclusion and EMS transition filtering.",
  "# MutMap Studio 材料对比模式（纯 Python 原生）": "# MutMap Studio sample comparison (Python)",
  "最短 Contig 长度 (--min-contig-len)": "Minimum contig length (--min-contig-len)",
  "显著性阈值算法 (--null-method)": "Significance threshold method (--null-method)",
  "随机种子 (--seed)": "Random seed (--seed)",
  "（无记录）": "(no records)",
  "三种算法均未检出显著候选区间。": "None of the three methods identified significant intervals.",
  "共识置信等级": "Consensus support",
  "起始 (bp)": "Start (bp)",
  "终止 (bp)": "End (bp)",
  "跨度 (kb)": "Span (kb)",
  "支持算法": "Supporting methods",
  "峰值 SNP-index": "Peak SNP-index",
  "峰值 G'": "Peak G′",
  "最小 G' FDR": "Minimum G′ FDR",
  "峰值 ED⁴": "Peak ED⁴",
  "HIGH 变异": "High-impact variants",
  "候选基因": "Candidate genes",
  "3/3 共识": "3/3 support",
  "2/3 共识": "2/3 support",
  "（当前任务无候选变异，可手动填写坐标）": "(No candidate variants. Enter coordinates manually.)",
  "请先指定参考基因组 FASTA 文件，再点击“提取序列并设计引物”": "Specify the reference FASTA file before extracting sequences and designing primers.",
  "请填写完整的染色体、位置、REF 与 ALT 碱基": "Enter chromosome, position, REF and ALT.",
  "正在热力学计算…": "Calculating thermodynamic properties…",
  "侧翼序列提取与引物/标记设计完成！": "Flanking sequence extracted and marker design complete.",
  "当前产物长度/GC 条件下未找到合适 Sanger 引物对，可适当放宽侧翼或产物上下限重试。": "No Sanger primer pair meets the length and GC criteria. Try wider flanking or product length limits.",
  "方向": "Direction",
  "引物序列 (5' → 3')": "Primer sequence (5′ → 3′)",
  "长度": "Length",
  "基因组坐标": "Genomic coordinates",
  "该变异为长片段 INDEL 或邻近序列不足，暂无法生成标准 KASP 引物。": "Standard KASP primers could not be designed for this long indel or short flanking sequence.",
  "引物名称": "Primer name",
  "合成序列 (5'→3'，彩字为荧光接头)": "Sequence for synthesis (5′ → 3′, fluorescent tails in color)",
  "核心 Tm": "Core Tm",
  "无天然酶切变化": "No restriction site change",
  "突变位点处未检测到常见 32 种限制性内切酶的天然切点增益或缺失，建议直接采用左侧 KASP 或 Sanger 引物进行实验验证。": "None of the 32 enzymes tested showed a gain or loss of a restriction site. Consider KASP or Sanger validation.",
  "任意品种/突变体/编辑株系 vs 野生型（或参考基因组），快速检出全部差异突变位点并汇总存在突变的受累基因。": "Compare a cultivar, mutant or edited line with wild type or a reference genome to identify variants and affected genes.",
  "已拿到测序公司去接头后的 Clean Data？先核验质量再跳过 fastp 直连比对。": "For trimmed reads, verify quality before proceeding directly to alignment.",
  "刚拿到测序原始 Raw Data？先在 Windows 原生体检，再一键生成 fastp → 比对 → bcftools 全流程。": "For raw reads, check quality locally, then run fastp, alignment and bcftools.",
  "跳过": "Skip",
  "跳过 fastp 清洗": "Skip fastp",
  "Clean Data 核验直连": "Validate clean reads and align",
  "fastp 复检清洗": "Repeat trimming with fastp",
  "二次复核接头与低质量末端": "Recheck adapters and low-quality ends.",
  "纯 Windows 体检将自动核验 Clean Data 是否确实已去净接头且 Q30 ≥ 85%；核验达标即可跳过": "Local QC checks for residual adapters and a Q30 rate ≥ 85%. If the reads pass, skip",
  "极速比对。": "and proceed to alignment.",
  "支持直接对本机双端": "Check local paired-end",
  "进行纯 Python 极速体检（抽检前 2,000 对 reads 的 Q20/Q30、GC%、接头残留及配对一致性）。": "files in Python (Q20, Q30, GC content, residual adapters and mate consistency for the first 2,000 pairs).",
  "可选：对 Clean Data 开启 fastp 二次复检清洗（默认关闭以直连提速）": "Optional additional fastp trimming for clean reads (off by default)",
  "若上方体检提示 Clean Data 仍有接头残留或 Q30 < 85%，可打开此开关进行保险复洗；否则保持关闭直连比对即可。": "Enable this option for residual adapters or Q30 < 85%. Otherwise, proceed directly to alignment.",
  "参数：": "Parameters",
  "，若输入已是 Clean Data 可切换上方 Clean 模式跳过": ". For trimmed reads, select Clean Data above to skip",
  "e.g., 载入官方 Clean Data 直连示例 (PE100)": "Load the clean read example (PE100)",
  "Clean Data 任务名称（可选，如 rice_ems_cleandata）": "Clean Data run name (optional, e.g. rice_ems_cleandata)",
  "Raw Data 任务名称（可选，如 rice_ems_rawdata）": "Raw Data run name (optional, e.g. rice_ems_rawdata)",
  "生成 Raw Data 上游脚本包 (.sh + yml)": "Generate raw read scripts (.sh + yml)",
  "电脑即将在 5 秒后重启并进入 UEFI / BIOS 设置界面…": "Restarting in 5 seconds to open UEFI / BIOS settings…",
  "无法一键进入 UEFI/BIOS，请手动重启并按 F2 / Del 进入主板设置。": "Unable to open UEFI / BIOS automatically. Restart and press F2 or Del to open firmware settings.",
  "已切换到材料对比分析页；上游完成后直接选择 vcf/mutmap_input.vcf.gz 即可！": "Sample comparison selected. Once processing is complete, select vcf/mutmap_input.vcf.gz.",
  "已切换到 VCF 分析页；上游完成后直接浏览选择 vcf/mutmap_input.vcf.gz 即可！": "VCF analysis selected. Once processing is complete, select vcf/mutmap_input.vcf.gz.",
  "点击上方「一键自动配置本机环境」即可自动补齐工具": "Select “Set up local environment” above to install missing tools.",
  "✨ 一键自动补齐本机生信工具（免敲命令）": "Install missing analysis tools",
  "无需打开命令行！点一下右侧蓝色按钮，系统将自动安装轻量 Conda 与 fastp / minibwa / samtools / bcftools 并点亮全部绿灯。": "Install Conda, fastp, minibwa, samtools and bcftools using the button on the right.",
  "首次在本机运行 FASTQ 需要自动配置环境（只需点 1 下，自动保护 C 盘）": "Set up the environment before running FASTQ analyses locally. Setup prioritizes drives other than C:.",
  "点击上方「一键自动配置本机环境」即可自动安装": "Select “Set up local environment” above to install.",
  "无需任何编程或命令行！点一下右侧按钮即可自动配置本机 WSL2 与全套生信引擎（自动安装到充裕非 C 盘）；或直接点底部按钮生成服务器脚本包。": "Set up WSL2 and analysis tools on a drive with sufficient space, or generate a script bundle for a server below.",
  "已启动全自动环境配置，请放松等待进度完成…": "Environment setup started. Follow the progress below.",
  "已安全中止自动配置（已下载缓存已保留）": "Setup stopped. Downloaded files have been retained.",
  "🎉 本机 FASTQ 分析环境已全自动配置完毕，所有工具已亮绿灯！": "Local FASTQ environment ready. All tools are available.",
  "基础功能已开启！只需重启一次电脑，登录后将自动装完并打开工作台": "System features enabled. Restart once to complete setup and reopen the workspace after sign-in.",
  "检测到主板 BIOS 尚未开启 CPU 虚拟化，请按下方指引一键进入 BIOS 开启后再继续。": "CPU virtualization is disabled. Follow the instructions below to enable it in BIOS.",
  "自动配置遇到问题，请查看日志或点击重试": "Setup encountered an error. Check the log or retry.",
  "🎉 本机 FASTQ 分析环境已全部就绪": "Local FASTQ environment ready",
  "🔄 已开启系统功能 · 重启一次电脑后将自动装完": "System features enabled · Restart to finish setup",
  "⚙ 需先在主板 BIOS / UEFI 中开启 CPU 虚拟化": "Enable CPU virtualization in BIOS / UEFI first",
  "⚠ 自动配置暂停，可随时点击按钮断点续装": "⚠ Setup paused. Resume at any time.",
  "处理中": "Processing",
  "↻ 继续一键自动配置（断点续传）": "↻ Resume setup",
  "正在自动配置中…": "Setting up…",
  "官方 Clean Data 直连示例": "Clean read example",
  "官方 Raw Data 示例": "Raw read example",
  "已载入官方 Clean Data 直连示例，点击「纯 Windows 体检 R1/R2」核验后即可生成跳过 fastp 的直连脚本！": "Clean reads loaded. Check R1/R2 locally before generating the script to skip fastp.",
  "已载入官方双端 Raw Data 示例，点击「纯 Windows 体检 R1/R2」或直接生成上游脚本包！": "Raw paired-end reads loaded. Check R1/R2 locally or generate the script bundle.",
  "Clean Data 核验": "Clean read validation",
  "Raw Data 质检": "Raw read QC",
  "检测到临界质量/接头 · 一键开启 fastp 复检清洗": "Borderline quality or residual adapters · Enable fastp",
  "已开启 fastp 复检清洗，确保彻底去除残留接头与低质量末端": "Additional fastp trimming enabled for adapters and low-quality ends.",
  "FASTQ 体检失败": "FASTQ check failed",
  "正在生成脚本包…": "Generating scripts…",
  "Clean Data 直连比对脚本包已生成（跳过 fastp，纯 LF 换行符）": "Clean read scripts ready (fastp skipped, LF line endings).",
  "Clean Data 脚本包已生成（含 fastp 复检清洗，纯 LF 换行符）": "Clean read scripts ready (additional fastp trimming, LF line endings).",
  "Raw Data 上游标准化脚本包已生成（纯 LF 换行符，可直接 Linux / WSL2 运行）": "Raw read scripts ready for Linux / WSL2 (LF line endings).",
  "推荐执行命令：": "Suggested command",
  "已生成 Clean Data 直连比对脚本包（自动跳过 fastp 提速）！": "Clean read scripts generated with fastp disabled.",
  "已生成标准化上游脚本包（run_upstream_bsa.sh + setup_bioenv.sh + environment_upstream.yml）": "Generated run_upstream_bsa.sh, setup_bioenv.sh and environment_upstream.yml.",
  "已复制当前脚本文本到剪贴板": "Script copied to the clipboard.",
  "正在启动 WSL2 端到端任务…": "Starting full pipeline in WSL2…",
  "WSL2 上游 + 下游端到端任务已启动！": "WSL2 pipeline started.",
  "有效位点 (SNP/INDEL)": "Retained sites (SNPs/indels)",
  "平均深度": "Mean depth",
  "最大值": "Maximum",
  "≥ p95 (占比)": "≥ p95 (%)",
  "≥ p99 (占比)": "≥ p99 (%)",
  "峰值滑窗位置 (峰值)": "Peak window (value)",
  "候选区 / HIGH+MOD": "Intervals / HIGH + MOD",
  "点击显示全基因组全部位点": "Show sites across the genome",
  "全基因组": "Whole genome",
  "深度": "Depth",
  "p95 / p99 阈值": "p95 / p99 thresholds",
  "显著性": "Significance",
  "影响级别": "Impact",
  "基因 / 效应 / HGVS": "Gene / effect / HGVS",
  "当前筛选条件下无匹配位点，请放宽条件。": "No sites match these filters. Try broader criteria.",
  "设计引物": "Design primers",
  "MutMap VCF 分析页（基因注释 FASTA + GFF3）": "MutMap VCF analysis (FASTA + GFF3)",
  "材料对比突变分析页（参考基因组 FASTA + GFF3）": "Sample comparison (FASTA + GFF3)",
  "Raw / Clean Data 上游页（FASTA + GFF3）": "Raw / Clean Data processing (FASTA + GFF3)",
  "引物与标记设计页（参考基因组 FASTA）": "Primer and marker design (FASTA)",
  "工作台全部页面（同步填入 MutMap、材料对比与上游页）": "All relevant pages (MutMap, sample comparison and read processing)",
  "全部作物": "All crops",
  "本机已就绪": "Available locally",
  "参考基因组快选：": "Quick selection",
  "该参考基因组尚未下载，请先点击「一键下载并解压」": "Download and extract this reference genome first.",
  "当前分类下暂无已就绪参考基因组，可切换至「全部作物」一键下载。": "No local references in this category. Select “All crops” to download.",
  "✓ 本机已就绪": "✓ Available locally",
  "解压中": "Extracting",
  "下载中": "Downloading",
  "下载中断": "Download interrupted",
  "未下载": "Not downloaded",
  "正在处理…": "Processing…",
  "下载失败": "Download failed",
  "一键选用填入": "Use reference",
  "打开位置": "Open location",
  "后台下载中…": "Downloading in background…",
  "断点续传重试": "Resume download",
  "一键下载并解压": "Download and extract",
  "FASTA直链↗": "FASTA ↗",
  "GFF3直链↗": "GFF3 ↗",
  "已启动后台断点续传下载，完成后自动解压并可直接选用！": "Background download started. Files will be extracted when complete.",
  "待测材料 / 品种 / 突变体 VCF 文件路径": "Test sample / cultivar / mutant VCF path",
  "待测材料样本列选择": "Test sample column",
  "已指定待测材料 VCF 文件": "Test sample VCF selected",
  "以参考基因组序列作为野生型对照": "Use the reference genome as the wild-type control",
  "已指定独立野生型对照 VCF": "Separate wild-type VCF selected",
  "选择野生型对照 VCF 文件": "Select the wild-type VCF",
  "野生型与待测材料两列映射有效": "Wild-type and test sample assignments are valid.",
  "该 VCF 仅 1 列样本，可改选单样本对比参考基因组": "This VCF contains one sample. Compare it with the reference genome.",
  "体检 VCF 并映射野生型与待测材料两列": "Check the VCF and assign the wild-type and test sample columns.",
  "已挂载参考基因组与 GFF3（输出完整突变基因表）": "Reference genome and GFF3 selected for gene-level summaries.",
  "已选 GFF3，请同时指定参考基因组 FASTA": "GFF3 selected. Specify a reference FASTA file as well.",
  "未挂载 GFF3（建议从参考库快选以汇总受累基因）": "No GFF3 selected. Choose a reference with annotations to summarize genes.",
  "已应用「全面差异扫描」预设：保留 SNP + INDEL（纯合与杂合）": "All differences preset · SNPs and indels, homozygous and heterozygous",
  "已应用「仅纯合稳定突变」预设：聚焦待测材料纯合变异位点": "Homozygous variants preset · Homozygous sites in the test sample",
  "已应用「EMS 经典诱变筛查」预设：仅保留纯合 G→A / C→T 转换": "EMS preset · Homozygous G→A and C→T transitions only",
  "正在解析野生型对照 VCF…": "Reading wild-type VCF…",
  "AD/深度：": "AD / depth",
  "含 AD": "AD present",
  "仅 GT/DP": "GT/DP only",
  "基因型字段可用": "Genotypes available",
  "缺少 GT 基因型字段": "Genotype field (GT) missing",
  "— 请确认输入为包含样本基因型列的标准 VCF。": "— Use a standard VCF with sample genotypes.",
  "仅检测到 1 列样本": "Only one sample column detected",
  "— 可自动切换左侧「单样本对比参考基因组」或「两个独立 VCF 文件」模式。": "— Select “Single sample vs. reference” or “Two VCF files”.",
  "VCF 解析失败": "VCF parsing failed",
  "未找到内置示例数据": "Built-in example unavailable.",
  "材料对比示例 · 突变体 vs 野生型对照（含 GFF3 注释）": "Sample comparison · Mutant vs. wild type (with GFF3)",
  "已载入材料对比示例（含参考基因组与 GFF3），点击「开始材料对比分析」即可查看受累突变基因总表": "Example loaded with reference and GFF3. Run the sample comparison to view affected genes.",
  "请先选择待测材料 VCF 文件": "Select the test sample VCF first.",
  "双独立 VCF 模式下请同时选择野生型对照 VCF 文件": "Select a wild-type VCF when comparing two separate VCF files.",
  "启用 GFF3/GTF 基因注释时，必须同时指定参考基因组 FASTA 文件": "Specify a reference FASTA file when using GFF3/GTF annotations.",
  "野生型对照与待测材料不能选择同一个样本列": "Select distinct wild-type and test sample columns.",
  "参考基因组 (REF)": "Reference genome (REF)",
  "材料对比突变分析已启动，正在实时监控进度…": "Sample comparison started. Monitoring progress…",
  "请先选择野生型对照 VCF 文件": "Select the wild-type VCF first.",
  "已互换野生型对照与待测材料列": "Swapped wild-type and test sample columns.",
  "多样本 VCF 双列对比": "Two samples in one VCF",
  "双独立 VCF 对比": "Two separate VCFs",
  "沿用输入 VCF 内置 INFO/ANN 注释": "Use INFO/ANN annotations from the input VCF",
  "未配置 GFF3 基因注释": "GFF3 annotation not configured",
  "野生型对照：": "Wild type",
  "待测材料：": "Test sample",
  "(EMS 主峰)": "(EMS peak)",
  "暂无 SNP 替换数据": "No SNP substitution data",
  "暂无效应分布数据": "No effect distribution data",
  "当前筛选条件下未找到存在突变的基因（若未配置 GFF3 注释，请先在分析配置页挂载作物参考库）。": "No genes match these filters. If GFF3 is missing, select an annotated reference in the workspace.",
  "查看位点": "View sites",
  "当前筛选条件下无匹配差异突变位点。": "No differential variants match these filters.",
  "未找到水稻克隆基因型-表型示范数据": "Rice genotype–phenotype example unavailable.",
  "已载入水稻明星克隆基因示范（含 sd1 / GW2 / GS3 / Wx / DEP1 / NAL1 / Hd1 / Xa21），点击「开始材料对比分析」即可查看基因型-表型全貌！": "Rice example loaded (sd1, GW2, GS3, Wx, DEP1, NAL1, Hd1 and Xa21). Run a comparison to explore genotype–phenotype associations.",
  "正在重新匹配…": "Updating matches…",
  "已用最新克隆基因知识库重新完成基因型-表型关联！": "Genotype–phenotype matches updated using the current gene database.",
  "正在后台同步官方最新克隆基因库…": "Updating the gene database in the background…",
  "已启动在线同步（水稻 / 拟南芥 / 玉米 / 番茄 / 大豆官方库）": "Synchronizing gene records for rice, Arabidopsis, maize, tomato and soybean.",
  "自定义克隆库": "Custom gene database",
  "请先选择本地 CSV / TSV 自定义克隆基因表": "Select a local CSV or TSV file first.",
  "确定清空所有已导入的自定义克隆基因条目吗？（内置五大物种官方克隆基因库不受影响）": "Clear all imported gene records? The five built-in species databases will be retained.",
  "已清空自定义克隆基因条目": "Custom gene records cleared.",
  "已刷新克隆基因知识库状态": "Gene database status refreshed.",
  "官方克隆基因库在线同步完成！": "Gene database synchronization complete.",
  "在线同步失败": "Synchronization failed",
  "在线同步最新版": "Sync latest release",
  "五物种离线内置快照": "Offline database · 5 species",
  "正在同步中…": "Synchronizing…",
  "水稻/拟南芥/玉米/番茄/大豆离线库": "Rice / Arabidopsis / maize / tomato / soybean",
  "暂无匹配": "No matches",
  "可导入自定义克隆库或试跑水稻示范": "Import a custom gene database or run the rice example.",
  "命中基因": "Matched genes",
  "关联位点": "Associated sites",
  "编码区": "Coding region",
  "水稻": "Rice",
  "暂无高优先级克隆基因靶点。": "No high-priority gene matches.",
  "全部农艺表型大类": "All agronomic trait classes",
  "当前筛选条件下暂无匹配的变异-表型-基因关联记录。": "No variant–trait–gene records match these filters.",
  "① 选择【野生型亲本 / WT 对照】文件（按住 Ctrl 框选 _1 和 _2，免复制秒加载）": "① Select wild-type parent / WT files (Ctrl-select _1 and _2 to use local paths)",
  "② 选择【F2 突变株混池 / 待测材料】文件（按住 Ctrl 框选 _1 和 _2，免复制秒加载）": "② Select F2 mutant bulk / test sample files (Ctrl-select _1 and _2 to use local paths)",
  "选择合并双样本 VCF，或参考基因组 FASTA / GFF3（免复制秒加载）": "Select a two-sample VCF or reference FASTA / GFF3 file",
  "已对调野生型对照与突变体样本列": "Swapped wild-type and mutant sample columns.",
  "网络异常，未能上传附件": "Network error. Unable to upload the file.",
  "• 推荐点击「取消」，改用上方【📂 选择野生型文件 / 选择 F2 突变池文件（秒加载）】：0.1 秒直接引用本机路径，完全不复制、不额外占硬盘！": "• Select Cancel to use the file picker above. Local files can be referenced without copying them.",
  "• 如仍希望复制上传到工作目录，请点「确定」。": "• Select OK to copy the file to the working directory.",
  "已取消大文件复制：请直接点上方「📂 选择野生型 / 选择 F2 突变池（秒加载）」0.1 秒挂载！": "Copy canceled. Use the file picker above to link local files.",
  "原始测序 FASTQ": "Sequencing reads (FASTQ)",
  "变异 VCF": "Variants (VCF)",
  "参考基因组": "Reference genome",
  "基因注释": "Gene annotation",
  "＋ 更多基因组…": "＋ More genomes…",
  "点击从基因组库一键下载参考基因组 →": "Download a reference from the genome library →",
  "🧬 已选定本机参考基因组与注释：": "Selected local reference and annotation",
  "✨ 已按染色体自动配对本机参考基因组与注释：": "Matched a local reference and annotation by chromosome",
  "（含 GFF3 候选基因注释与引物支持）": "Includes GFF3 annotation and primer design",
  "请先添加有效的 VCF 或双端 FASTQ 附件": "Add a valid VCF or paired-end FASTQ files first.",
  "请先添加有效的 VCF 附件": "Add a valid VCF file first.",
  "正在发送并启动分析…": "Submitting analysis…",
  "已发送！全自动分析启动中，完成后自动展示定位图与候选基因": "Analysis submitted. Mapping results and candidate genes will appear when complete.",
  "未找到内置双端 Clean Data 演示数据": "Built-in paired-end clean read example unavailable.",
  "已装好 4 个双端 Clean Data 附件！请点右下角「先一键自动配置本机环境」即可直接跑出最终定位图": "Four clean read files loaded. Set up the local environment below to run the analysis.",
  "未找到对应官方演示数据": "Example data unavailable.",
  "当前暂无可导出的候选基因记录": "No candidate gene records to export.",
  "已刷新本机内存与硬盘容量体检！": "Memory and storage information refreshed.",
  "剩": "free",
  "本机硬件体检已完成": "System check complete",
  "VCF 定位克隆": "VCF mapping",
  "水稻/拟南芥等 FASTQ": "Rice / Arabidopsis FASTQ",
  "玉米/小麦大基因组": "Large genomes (maize / wheat)",
  "剩余": "Free",
  "无有效滑动窗口数据，跳过多算法交叉验证。": "No valid sliding windows. Skipping comparison across methods.",
  "滑动窗口表为空。": "Sliding window table is empty.",
  "过滤空窗口后无有效滑动窗口数据。": "No valid data after removing empty windows.",
  "全基因组总计": "Genome-wide total",
  "野生型差异 (偏向参考)": "Wild-type difference (test allele matches reference)",
  "无义突变(提前终止)": "Stop gained",
  "终止密码子丢失": "Stop lost",
  "起始密码子丢失": "Start lost",
  "移码突变": "Frameshift variant",
  "剪接供体破坏": "Splice donor variant",
  "剪接受体破坏": "Splice acceptor variant",
  "错义突变": "Missense variant",
  "框内插入": "In-frame insertion",
  "框内缺失": "In-frame deletion",
  "破坏性框内插入": "Disruptive in-frame insertion",
  "破坏性框内缺失": "Disruptive in-frame deletion",
  "同义突变": "Synonymous variant",
  "剪接区附近变异": "Splice region variant",
  "5' UTR 变异": "5′ UTR variant",
  "3' UTR 变异": "3′ UTR variant",
  "内含子变异": "Intron variant",
  "基因上游 2kb 调控区": "Upstream region (2 kb)",
  "基因下游 2kb 调控区": "Downstream region (2 kb)",
  "非编码外显子变异": "Noncoding exon variant",
  "基因间区": "Intergenic region",
  "启用 GFF3/GTF 基因注释时，必须同时指定参考基因组 FASTA 文件。": "GFF3/GTF annotation requires a reference FASTA file.",
  "双样本对比模式要求输入 VCF 至少包含 2 列样本；若仅含单样本，请切换至「单样本对比参考基因组」模式。": "Two-sample mode requires at least two sample columns. For a single sample, choose comparison with the reference.",
  "输入 VCF 不包含任何样本基因型列。": "No sample genotype columns in the input VCF.",
  "0/0 (WT未检出)": "0/0 (not called in WT)",
  "请检查并选用与测序比对一致的参考基因组版本（例如 MSU7 使用 Chr1~Chr12，RAP-DB 使用 chr01~chr12，Ensembl 使用 1~12）。": "Choose the reference assembly used for alignment. Check chromosome names (Chr1–Chr12 for MSU7, chr01–chr12 for RAP-DB or 1–12 for Ensembl).",
  "检测到输入 VCF 已包含 INFO/ANN 功能注释，正在自动解析基因与效应...": "Detected INFO/ANN annotations. Reading genes and effects…",
  "未提供 GFF3/GTF 且 VCF 无内置 ANN 注释，跳过基因功能注释步骤。": "No GFF3/GTF or ANN annotations. Skipping functional annotation.",
  "本次分析未挂载 GFF3/GTF 与参考基因组 FASTA，因此无法汇总受累突变基因及氨基酸变化。": "Gene and amino acid summaries require a GFF3/GTF annotation and reference FASTA.",
  "可在分析配置页点击「参考基因组快选」一键填入内置 23 套常用作物参考库后重新运行，即可完整列出全部存在突变的基因。": "Select an annotated reference in the workspace and rerun to list genes with variants.",
  "当前使用「两个独立 VCF 文件」对比模式：未在野生型 VCF 中出现的位点默认视作与参考基因组一致 (0/0)。": "When comparing two VCF files, sites absent in the wild-type VCF are assumed to match the reference (0/0).",
  "若需要严格校验野生型在该位点的测序覆盖深度，推荐使用上游 bcftools/GATK 联合检出的双样本 VCF。": "To check wild-type coverage at each site, use a two-sample VCF jointly called with bcftools or GATK.",
  "当前为「单样本对比参考基因组」模式：所有检出的变异均为待测材料相对参考基因组序列的差异位点。": "Single-sample mode reports differences between the test sample and the reference sequence.",
  "若要剔除同背景品种共有的背景多态性，可选择同一亲本/野生型对照进行双样本比较。": "Use a matched parent or wild-type sample to exclude shared background polymorphisms.",
  "正在汇总存在突变的基因清单、染色体分布与碱基替换谱...": "Summarizing genes with variants, chromosome distributions and substitution spectra…",
  "对照": "Control",
  "杂合": "Heterozygous",
  "纯合": "Homozygous",
  "正在绘制分染色体突变统计图与碱基替换谱（Ti/Tv · EMS 特征）...": "Plotting chromosome summaries and substitution spectra (Ti/Tv and EMS transitions)…",
  "未检测到样本列": "No sample columns found",
  "MutMap 官方示范参考基因组 (chr1–chr3)": "MutMap example reference genome (chr1–chr3)",
  "VCF 变异数据": "VCF variants",
  "GFF3/GTF 基因注释": "GFF3/GTF annotation",
  "FASTA 参考基因组": "FASTA reference genome",
  "FASTQ 测序数据": "FASTQ reads",
  "其他附件": "Other files",
  "抽检发现突变池 R1 与 R2 的首条 Read ID 不一致，请核对配对。": "The first read IDs in mutant bulk R1 and R2 differ. Check pairing.",
  "需要选择与该野生型 BAM 一致的参考基因组 FASTA（.fa）。": "Select the reference FASTA used for this wild-type BAM.",
  "以参考基因组为对照比对需要配套 FASTA（.fa）：请拖入或从右上角「基因组库」一键选用。": "A matching reference FASTA is required. Add a .fa file or select one from the genome library.",
  "🧬 已选定以参考基因组作为野生型对照：请在右侧卡槽 ② 选入待测品种/突变材料的双端 R1 + R2 FASTQ（或单样本 VCF）即可一键分析。": "Reference selected as the wild-type control. Add paired R1/R2 FASTQ files or a single-sample VCF in panel ②.",
  "⚡ 已挂载可复用野生型 WT BAM（跳过 WT 比对）：请在右侧卡槽 ② 选入待测双端 R1 + R2 FASTQ。": "Reusing WT BAM and skipping WT alignment. Add test sample R1/R2 FASTQ files in panel ②.",
  "抽检中 R1 与 R2 的读段编号不一致，请核对文件配对。": "Read IDs in R1 and R2 do not match. Verify pairing.",
  "文件名同时包含 Raw 和 Clean 标识。此任务对两个样本使用相同的质控设置，请先确认两组数据的处理状态。": "File names contain both Raw and Clean. Both samples use the same QC settings. Verify the processing status of each sample.",
  "自动选择 Clean Data，跳过 fastp 直接比对。": "Clean Data selected. Skipping fastp and proceeding to alignment.",
  "自动选择 Raw Data，使用 fastp 质控并去接头。": "Raw Data selected. Using fastp for QC and adapter trimming.",
  "从 Clean / Raw Data 比对生成 VCF 需要配套的参考基因组 FASTA（.fa）：请拖入 .fa 文件，或点右上角「基因组库」一键下载。": "A reference FASTA is needed to generate a VCF from reads. Add a .fa file or use the genome library.",
  "请先拖入或添加 .vcf / .vcf.gz，或者 2 组双端 Clean / Raw Data (.fq.gz / .fastq.gz) 文件。": "Add a .vcf / .vcf.gz file or two sets of paired-end FASTQ files (.fq.gz / .fastq.gz).",
  "双独立 VCF 对比模式：无需选列，直接全基因组比对": "Two separate VCF files · No column selection required",
  "您附带了 GFF3 注释文件，但缺少配套的参考基因组 FASTA（.fa）；可再拖入 FASTA 或先不附 GFF3 直接绘制 SNP-index 定位图。": "GFF3 supplied without a reference FASTA. Add a FASTA or remove the GFF3 to plot the SNP-index alone.",
  "当前仅附带 VCF：可立即绘制完美 SNP-index 定位图与预测定位区间；若再拖入 FASTA + GFF3，还可同步列出每个候选基因与氨基酸突变。": "The VCF supports SNP-index plots and candidate intervals. Add FASTA and GFF3 to obtain candidate genes and amino acid changes.",
  "无亲本单混池 MutMap 需要 VCF 包含有效的 GT 与 AD（等位基因深度）字段。": "Single-bulk MutMap requires GT and AD fields in the VCF.",
  "VCF 文件缺少标准表头或正文为空，请检查后重试。": "VCF header missing or no records present. Check the file and retry.",
  "水稻 Rice": "Rice",
  "玉米/小麦/禾谷": "Maize / wheat / cereals",
  "大豆/油菜/棉/花生": "Soybean / rapeseed / cotton / peanut",
  "番茄/黄瓜/茄科蔬菜": "Tomato / cucumber / vegetables",
  "拟南芥模式植物": "Arabidopsis",
  "水稻 · 粳稻": "Rice · japonica",
  "NIP 日本晴 · MSU RGAP v7.0": "Nipponbare · MSU RGAP v7.0",
  "水稻 NIP (MSU7)": "Rice NIP (MSU7)",
  "粳稻 Japonica": "Japonica",
  "国内最常用": "Widely used in China",
  "约 441 MB": "~441 MB",
  "国内水稻功能基因组与论文最常用版本（LOC_Os 编号），12 条主染色体序列与 IRGSP-1.0 完全一致。": "Rice assembly with LOC_Os identifiers. The 12 primary chromosome sequences match IRGSP-1.0.",
  "NIP 日本晴 · RAP-DB IRGSP-1.0": "Nipponbare · RAP-DB IRGSP-1.0",
  "水稻 NIP (RAP-DB)": "Rice NIP (RAP-DB)",
  "国际金标准": "Standard reference",
  "下载 131 MB / 解压 404 MB": "131 MB download / 404 MB extracted",
  "国际水稻基因组标准参考版本（Os01g 编号），内置 2025 年最新代表转录本含完整 CDS 注释。": "Rice reference with Os01g identifiers and representative transcripts including CDS annotations (2025).",
  "水稻 · 籼稻": "Rice · indica",
  "R498 蜀恢 498 · MBKbase IGDBv3": "Shuhui 498 (R498) · MBKbase IGDBv3",
  "水稻 R498": "Rice R498",
  "籼稻 Indica": "Indica",
  "籼稻首选": "Indica reference",
  "MBKbase / 四川农大 & 遗传发育所": "MBKbase / Sichuan Agricultural University & IGDB",
  "下载 256 MB / 解压 525 MB": "256 MB download / 525 MB extracted",
  "高质量籼稻参考基因组与 IGDBv3 注释，西南杂交稻恢复系及籼稻 EMS 突变体定位首选。": "Indica genome and IGDBv3 annotation for hybrid rice restorer lines and indica EMS mapping.",
  "MH63RS3 明恢 63 · Gap-free T2T": "Minghui 63 (MH63RS3) · Gap-free T2T",
  "水稻 MH63RS3": "Rice MH63RS3",
  "无缺口 T2T": "Gap-free T2T",
  "华中农大 RIGW v3.0": "HZAU RIGW v3.0",
  "下载约 125 MB": "~125 MB download",
  "华中农业大学发布的明恢 63 无缺口参考基因组，适合杂交稻恢复系背景材料高精度比对。": "Gap-free Minghui 63 assembly from Huazhong Agricultural University for restorer line backgrounds.",
  "ZS97RS3 珍汕 97 · Gap-free T2T": "Zhenshan 97 (ZS97RS3) · Gap-free T2T",
  "水稻 ZS97RS3": "Rice ZS97RS3",
  "华中农业大学发布的珍汕 97 无缺口参考基因组，适合籼稻保持系与传统杂交稻母本背景。": "Gap-free Zhenshan 97 assembly from Huazhong Agricultural University for maintainer and maternal lines.",
  "ZH11 中花 11 · 粳稻常用背景": "Zhonghua 11 (ZH11) · japonica",
  "水稻 ZH11": "Rice ZH11",
  "转基因/突变体库": "Transgenics / mutants",
  "华中农大 RIGW / RiceRC": "HZAU RIGW / RiceRC",
  "约 420 MB": "~420 MB",
  "国内高频使用的粳稻转基因、CRISPR 与 EMS 突变体背景基因组（更多最新 T2T 版可至 RiceRC 获取）。": "Japonica background used for transgenic, CRISPR and EMS lines. See RiceRC for T2T assemblies.",
  "93-11 扬稻 6 号 · Ensembl Plants r60": "Yangdao 6 (93-11) · Ensembl Plants r60",
  "水稻 93-11": "Rice 93-11",
  "纯数字染色体": "Numeric chromosomes",
  "下载约 126 MB": "~126 MB download",
  "经典超级杂交稻父本籼稻基因组，染色体采用 1~12 纯数字命名，直接匹配 Ensembl 流程 VCF。": "Indica parent of hybrid rice. Numeric chromosome labels (1–12) match Ensembl VCFs.",
  "NIP 日本晴 · Ensembl Plants r60": "Nipponbare · Ensembl Plants r60",
  "水稻 NIP (1~12)": "Rice NIP (1–12)",
  "下载约 122 MB": "~122 MB download",
  "若测序公司交付的日本晴 VCF 染色体名为 1、2、3…（不带 chr 前缀），请直接选用本套版本。": "Use for Nipponbare VCFs with numeric chromosome labels (1–12) without the chr prefix.",
  "玉米 Maize": "Maize",
  "玉米 B73 · Zm-B73-NAM-5.0 (v5)": "Maize B73 · Zm-B73-NAM-5.0 (v5)",
  "玉米 B73 v5": "Maize B73 v5",
  "禾谷类 · 玉米": "Cereals · maize",
  "玉米最新金标准": "B73 reference",
  "下载 628 MB / 解压 2.2 GB": "628 MB download / 2.2 GB extracted",
  "玉米最权威 B73 RefGen_v5 参考基因组（约 2.18 Gb，10 条染色体），广泛用于玉米 EMS 与 BSA 定位。": "Maize B73 RefGen_v5 (~2.18 Gb, 10 chromosomes) for EMS and bulked segregant analysis.",
  "小麦 Wheat": "Wheat",
  "普通小麦 · 中国春 IWGSC RefSeq": "Bread wheat · Chinese Spring IWGSC RefSeq",
  "小麦 IWGSC": "Wheat IWGSC",
  "禾谷类 · 六倍体小麦": "Cereals · hexaploid wheat",
  "大基因组注意磁盘": "Large genome",
  "下载 4.0 GB / 解压 14.5 GB": "4.0 GB download / 14.5 GB extracted",
  "六倍体普通小麦中国春标准参考基因组（A/B/D 共 21 条染色体），下载解压前请确保磁盘剩余 ≥ 20 GB。": "Chinese Spring bread wheat reference (21 chromosomes, A/B/D). Allow at least 20 GB of free disk space.",
  "高粱 Sorghum": "Sorghum",
  "高粱 BTx623 · Sorghum_bicolor_NCBIv3": "Sorghum BTx623 · Sorghum_bicolor_NCBIv3",
  "高粱 NCBIv3": "Sorghum NCBIv3",
  "禾谷类 · 高粱": "Cereals · sorghum",
  "C4 禾谷标准": "C4 cereal",
  "下载 201 MB / 解压 709 MB": "201 MB download / 709 MB extracted",
  "高粱 BTx623 标准参考基因组与 GFF3 注释，适用于高粱抗旱、株高、粒型等性状 MutMap / QTL-seq。": "BTx623 reference and GFF3 annotations for MutMap or QTL-seq studies of drought tolerance, height and grain shape.",
  "大麦 Barley": "Barley",
  "大麦 Morex · MorexV3 最新组装": "Barley Morex · MorexV3",
  "大麦 MorexV3": "Barley MorexV3",
  "禾谷类 · 大麦": "Cereals · barley",
  "新版 MorexV3": "MorexV3",
  "下载 1.18 GB / 解压 4.2 GB": "1.18 GB download / 4.2 GB extracted",
  "二倍体大麦高质量 MorexV3 参考基因组（7 条染色体），下载解压前请确保磁盘剩余 ≥ 8 GB。": "Diploid barley MorexV3 (7 chromosomes). Allow at least 8 GB of free disk space.",
  "谷子 Foxtail Millet": "Foxtail millet",
  "谷子 / 小米 · Yugu1 v2.0": "Foxtail millet · Yugu1 v2.0",
  "谷子 Yugu1 v2": "Foxtail millet Yugu1 v2",
  "禾谷类 · 谷子": "Cereals · foxtail millet",
  "紧凑 C4 模式": "Compact C4 model",
  "下载 124 MB / 解压 406 MB": "124 MB download / 406 MB extracted",
  "谷子（豫谷 1 号）紧凑二倍体参考基因组（约 400 Mb），非常适合 EMS 突变体高效 MutMap 克隆。": "Diploid foxtail millet Yugu1 reference (~400 Mb) for EMS mapping.",
  "大豆 Soybean": "Soybean",
  "大豆 Williams 82 · Glycine_max_v2.1": "Soybean Williams 82 · Glycine_max_v2.1",
  "大豆 Wm82": "Soybean Wm82",
  "豆科 · 大豆": "Legumes · soybean",
  "大豆标准参考": "Soybean reference",
  "下载 288 MB / 解压 978 MB": "288 MB download / 978 MB extracted",
  "大豆经典 Williams 82 参考基因组（20 条染色体），适用于大豆生育期、粒重、抗病与油分 QTL-seq/MutMap。": "Williams 82 reference (20 chromosomes) for QTL-seq or MutMap analysis of maturity, seed weight, resistance and oil content.",
  "油菜 Rapeseed": "Rapeseed",
  "甘蓝型油菜 · Darmor-bzh (AST_v1)": "Brassica napus · Darmor-bzh (AST_v1)",
  "油菜 B. napus": "Rapeseed B. napus",
  "油料 · 甘蓝型油菜": "Oil crops · B. napus",
  "油菜通用标准": "Rapeseed reference",
  "下载 235 MB / 解压 850 MB": "235 MB download / 850 MB extracted",
  "异源四倍体甘蓝型油菜（A/C 共 19 条染色体）标准参考库，广泛用于油菜株型、花期、含油量 BSA 定位。": "Allotetraploid rapeseed reference (19 chromosomes, A/C) for mapping plant architecture, flowering and oil content.",
  "陆地棉 Cotton": "Upland cotton",
  "陆地棉 TM-1 · NCBI RefSeq v2.1": "Upland cotton TM-1 · NCBI RefSeq v2.1",
  "陆地棉 TM-1": "Upland cotton TM-1",
  "纤维 · 四倍体陆地棉": "Fiber crops · upland cotton",
  "下载 704 MB / 解压 2.3 GB": "704 MB download / 2.3 GB extracted",
  "四倍体陆地棉 TM-1（A/D 亚组 26 条染色体）NCBI RefSeq 官方基因组与完整基因注释。": "NCBI RefSeq TM-1 reference with annotations (26 chromosomes, A/D subgenomes).",
  "花生 Peanut": "Peanut",
  "栽培花生 Tifrunner · NCBI RefSeq": "Cultivated peanut Tifrunner · NCBI RefSeq",
  "花生 Tifrunner": "Peanut Tifrunner",
  "油料 · 四倍体花生": "Oil crops · tetraploid peanut",
  "下载 755 MB / 解压 2.5 GB": "755 MB download / 2.5 GB extracted",
  "栽培四倍体花生 Tifrunner（20 条染色体）NCBI 官方参考基因组与 GFF3 注释，适合花生 BSA-seq。": "NCBI Tifrunner reference and GFF3 annotation (20 chromosomes) for peanut BSA-seq.",
  "番茄 Tomato": "Tomato",
  "番茄 Heinz 1706 · SL3.0 (ITAG)": "Tomato Heinz 1706 · SL3.0 (ITAG)",
  "番茄 SL3.0": "Tomato SL3.0",
  "茄科 · 番茄": "Solanaceae · tomato",
  "蔬菜定位首选": "Vegetable mapping",
  "下载 224 MB / 解压 828 MB": "224 MB download / 828 MB extracted",
  "番茄经典 Heinz 1706 参考基因组（12 条染色体，Solyc 基因编号），园艺作物 EMS MutMap 最常用参考库。": "Heinz 1706 reference (12 chromosomes, Solyc identifiers) for EMS mapping in tomato.",
  "黄瓜 Cucumber": "Cucumber",
  "黄瓜 9930 · ChineseLong (ASM407v2)": "Cucumber 9930 · ChineseLong (ASM407v2)",
  "黄瓜 9930": "Cucumber 9930",
  "葫芦科 · 黄瓜": "Cucurbitaceae · cucumber",
  "轻量小基因组": "Compact genome",
  "下载 60 MB / 解压 203 MB": "60 MB download / 203 MB extracted",
  "华北型黄瓜 9930 紧凑二倍体参考基因组（仅约 200 Mb，7 条染色体），非常适合黄瓜瓜型、苦味、抗病 MutMap。": "Diploid cucumber 9930 (~200 Mb, 7 chromosomes) for mapping fruit shape, bitterness and resistance.",
  "大白菜 Cabbage": "Chinese cabbage",
  "大白菜 Chiifu · Brapa_1.0": "Chinese cabbage Chiifu · Brapa_1.0",
  "大白菜 Brapa": "Chinese cabbage Brapa",
  "十字花科 · 大白菜": "Brassicaceae · Chinese cabbage",
  "十字花科蔬菜": "Brassica vegetables",
  "下载 88 MB / 解压 284 MB": "88 MB download / 284 MB extracted",
  "二倍体白菜/油菜 A 基因组标准参考（10 条染色体，约 284 Mb），适用于叶球、抽薹、雄性不育突变定位。": "Diploid A-genome reference (10 chromosomes, ~284 Mb) for mapping head formation, bolting and male sterility.",
  "马铃薯 Potato": "Potato",
  "马铃薯 DM1-3 · SolTub_3.0": "Potato DM1-3 · SolTub_3.0",
  "马铃薯 SolTub3": "Potato SolTub3",
  "茄科 · 马铃薯": "Solanaceae · potato",
  "薯类主粮": "Tuber crop",
  "下载 207 MB / 解压 727 MB": "207 MB download / 727 MB extracted",
  "马铃薯单倍体 DM1-3 参考基因组（12 条染色体），广泛用于薯块发育、抗晚疫病与自交亲和性定位。": "Haploid potato DM1-3 reference (12 chromosomes) for mapping tuber development, late blight resistance and self-compatibility.",
  "辣椒 Pepper": "Pepper",
  "辣椒 遵辣 1 号 · ASM51225v2": "Pepper Zunla-1 · ASM51225v2",
  "辣椒 遵辣1号": "Pepper Zunla-1",
  "茄科 · 辣椒": "Solanaceae · pepper",
  "遵辣 1 号参考": "Zunla-1 reference",
  "下载 869 MB / 解压 3.2 GB": "869 MB download / 3.2 GB extracted",
  "辣椒遵辣 1 号染色体级参考基因组（约 3.2 Gb，12 条染色体），适用于辣度、果色与抗病 BSA 定位。": "Chromosome-level Zunla-1 assembly (~3.2 Gb, 12 chromosomes) for mapping pungency, fruit color and resistance.",
  "拟南芥 Arabidopsis": "Arabidopsis",
  "拟南芥 Col-0 · TAIR10 标准参考": "Arabidopsis Col-0 · TAIR10",
  "拟南芥 TAIR10": "Arabidopsis TAIR10",
  "模式植物 · 拟南芥": "Model plant · Arabidopsis",
  "EMS 经典模式": "EMS model",
  "下载 44 MB / 解压 119 MB": "44 MB download / 119 MB extracted",
  "植物遗传学核心模式物种 Col-0（5 条染色体，仅 119 Mb），下载极快，最适合 EMS MutMap 快速克隆。": "Col-0 model reference (5 chromosomes, 119 Mb) for EMS MutMap studies.",
  "RiceRC 四川农大水稻资源中心（100+ 品种）": "RiceRC · Sichuan Agricultural University (100+ accessions)",
  "涵盖 NIP-T2T、ZH11-T2T、R498、Kasalath、IR64 等百余水稻高质量参考库": "Over 100 rice assemblies, including NIP-T2T, ZH11-T2T, R498, Kasalath and IR64",
  "Ensembl Plants 全植物基因组门户": "Ensembl Plants",
  "涵盖 150+ 农作物与植物物种统一标准的 FASTA 与 GFF3 下载库": "FASTA and GFF3 downloads for 150+ plant species",
  "MaizeGDB（玉米多自交系基因组库）": "MaizeGDB",
  "B73 / Mo17 / NAM 26 个玉米自交系及最新基因注释官方库": "B73, Mo17 and 26 NAM lines with gene annotations",
  "Sol Genomics Network（茄科作物库）": "Sol Genomics Network",
  "番茄 SL4.0 / ITAG4.0、马铃薯、辣椒、烟草、茄子最新参考基因组": "Tomato SL4.0 / ITAG4.0, potato, pepper, tobacco and eggplant references",
  "SoyBase（大豆多版本参考库）": "SoyBase",
  "Williams 82 v4/v6、中黄 13 (ZH13) 等大豆基因与 QTL 综合库": "Soybean genes and QTLs for Williams 82 v4/v6, Zhonghuang 13 and other accessions",
  "Kitaake 水稻极早熟库（NCBI Datasets）": "Kitaake rice (NCBI Datasets)",
  "NCBI GCA_009797565.1，快速传代 MutMap 突变体库一键下载": "NCBI GCA_009797565.1 · Early-maturing rice reference",
  "存储目录路径不能为空。": "Storage directory cannot be empty.",
  "本地已就绪，点击即可一键选用": "Available locally. Select to use.",
  "正在连接官方服务器准备下载…": "Connecting to the download server…",
  "系统未找到 curl.exe，请点击卡片上的官方直链使用浏览器手动下载。": "curl.exe unavailable. Use the direct link to download in your browser.",
  "网络中断，可重试续传": "Network interrupted. Resume to retry.",
  "基因组 FASTA": "Genome FASTA",
  "正在解压基因组 FASTA…": "Extracting genome FASTA…",
  "基因注释 GFF3": "GFF3 annotation",
  "正在解压基因注释 GFF3…": "Extracting GFF3 annotation…",
  "下载并解压完成，已就绪！": "Download and extraction complete.",
  "下载中断，可点击重试（支持断点续传）": "Download interrupted. Select retry to resume.",
  "VCF 定位克隆 · 材料对比 · 5 物种表型 · 引物设计": "VCF mapping · Sample comparison · Trait lookup · Primer design",
  "流畅畅跑": "Ready",
  "≥ 8 GB 内存 · ≥ 5 GB 硬盘": "≥8 GB RAM · ≥5 GB disk space",
  "当前电脑硬件完全满足，导入测序公司提供的 VCF 可在数秒内完成定位出图与候选基因挖掘。": "Hardware is sufficient for VCF analysis and candidate gene mapping.",
  "可以运行": "Supported",
  "≥ 4 GB 内存 · ≥ 2 GB 硬盘": "≥4 GB RAM · ≥2 GB disk space",
  "可正常运行 VCF 定位与表型分析；处理超大 VCF（>500 万位点）时建议关闭其他占用内存的大型软件。": "VCF and trait analyses are supported. Close memory-intensive applications for VCFs with over five million sites.",
  "资源偏紧": "Limited resources",
  "建议 ≥ 4 GB 内存 · ≥ 2 GB 硬盘": "Recommended · ≥4 GB RAM and ≥2 GB disk space",
  "内存或硬盘空间非常紧张，请先释放至少 5 GB 磁盘空间后再导入数据。": "Memory or storage is limited. Free at least 5 GB before importing data.",
  "水稻 / 拟南芥 / 番茄 / 大豆 Clean & Raw Data（本机一键出图）": "Local processing of rice, Arabidopsis, tomato and soybean reads",
  "推荐畅跑": "Recommended",
  "推荐 ≥ 24–32 GB 内存 · 非 C 盘 ≥ 120 GB 空间": "Recommended · 24–32 GB RAM and ≥120 GB outside drive C",
  "可运行（注意内存）": "Supported with memory limits",
  "最低 16 GB 内存 · 非 C 盘 ≥ 60 GB 空间": "Minimum · 16 GB RAM and ≥60 GB outside drive C",
  "勉强运行 / 建议精简": "Limited · Use smaller inputs",
  "推荐 ≥ 16 GB 内存 · 非 C 盘 ≥ 80 GB 空间": "Recommended · ≥16 GB RAM and ≥80 GB outside drive C",
  "不建议本机跑 FASTQ": "Local FASTQ processing discouraged",
  "最低 16 GB 内存 · ≥ 60–80 GB 空余硬盘": "Minimum · 16 GB RAM and 60–80 GB free",
  "且": "and",
  "玉米 (~2.3 Gb) / 小麦 (~14.5 Gb) 等大基因组 FASTQ 本机比对": "Local alignment of large genomes such as maize (~2.3 Gb) or wheat (~14.5 Gb)",
  "支持玉米本机跑": "Maize supported locally",
  "玉米 ≥ 32–48 GB 内存 · ≥ 250 GB 硬盘；小麦推荐服务器": "Maize · 32–48 GB RAM and ≥250 GB disk space. Use a server for wheat.",
  "玉米可调优运行": "Maize requires tuning",
  "玉米需 WSL2 内存 ≥ 20 GB + 硬盘 ≥ 200 GB": "Maize · ≥20 GB WSL2 RAM and ≥200 GB disk space",
  "建议服务器出 VCF": "Generate a VCF on a server",
  "需 ≥ 32–64 GB 内存 · ≥ 250 GB 空余硬盘": "32–64 GB RAM and ≥250 GB free",
  "玉米/小麦全基因组比对对内存与临时盘要求极高，建议点击「Raw/Clean Data」生成标准化 Linux 服务器脚本包，由服务器产出 VCF 后拖入本工作台秒出图。": "Maize and wheat alignment requires substantial memory and temporary storage. Use the Linux script bundle and import the resulting VCF.",
  "本机配置充裕！既可秒跑全作物 VCF 定位克隆，也可流畅运行水稻/拟南芥等 Clean & Raw Data 一键端到端分析。": "Resources are sufficient for VCF mapping and local read processing for rice and Arabidopsis.",
  "本机可流畅运行所有 VCF 分析，并支持在低内存防爆模式下运行水稻/拟南芥等 Clean & Raw Data 分析。": "VCF analysis supported. Rice and Arabidopsis reads can be processed in low-memory mode.",
  "本机适合高效运行「VCF 定位克隆 + 克隆表型 + 引物设计」；若需处理几十 GB 原始 FASTQ，建议使用内置服务器脚本包模式。": "VCF mapping, trait lookup and primer design supported. Use server scripts for large read datasets.",
  "检测到当前系统可用磁盘空间或内存严重偏低，建议先清理磁盘后再开始分析。": "Low memory or disk space. Free resources before analysis.",
  "强烈建议先清理至少 20–30 GB 磁盘空间，或外接 ≥200 GB 移动固态硬盘（SSD）存放测序数据与参考基因组。": "Free 20–30 GB or use an external SSD of at least 200 GB for reads and references.",
  "仅跑 VCF 模式完全足够；如需本机跑全基因组 FASTQ，建议清理出 ≥80 GB 空间。": "Sufficient for VCF analysis. Allow ≥80 GB free for local FASTQ processing.",
  "跑 VCF 定位克隆绰绰有余（通常只需 <1 GB）；如需本机跑 20–50 GB 的 Clean/Raw Data，请至少腾出 80–120 GB 空间或外接 USB3.0 移动 SSD。": "VCF mapping usually requires <1 GB. Reserve 80–120 GB or use an external SSD for 20–50 GB of input reads.",
  "本机跑 VCF 定位、多算法交叉验证（ED⁴/G'）、5 物种克隆表型和 KASP 引物设计完全流畅；但 16 GB 以下内存不适合本机运行全基因组 BWA/minibwa 比对，建议直接让测序公司附送 VCF 或用实验室服务器跑完上游脚本后导入 VCF。": "VCF mapping, cross-method comparison, trait lookup and KASP design are supported. For local systems below 16 GB RAM, use a VCF from the provider or a server.",
  "运行时依据可用内存调整排序线程和每线程内存。空间或内存有限时，建议使用 minibwa，关闭占用内存较多的程序，并保留自动分配设置。": "Sort threads and memory are adjusted at runtime. For limited resources, use automatic settings, minibwa and fewer background applications.",
  "Windows WSL2 默认分配 50% 物理内存": "Default WSL2 memory allocation · 50% of RAM",
  "已自定义 .wslconfig": "Custom .wslconfig",
  "[硬件预检] 本机内存与硬盘容量评估报告": "[System check] Memory and storage report",
  "本地硬盘 :": "Local drives",
  "系统盘": "System drive",
  "推荐数据/缓存盘": "Preferred data / cache drive",
  "当前安装盘": "Application drive",
  "分场景能力 :": "Supported workflows",
  "[受限]": "[Limited]",
  "[可跑]": "[Supported]",
  "[建议服务器]": "[Server suggested]",
  "装前建议 :": "Setup recommendations",
  "Windows 本地全可视化 BSA-seq 与表型关联基因克隆工作台（支持中英双语切换）": "Local BSA-seq mapping and trait association workspace for Windows (English / Chinese)",
  "无法保存使用向导状态": "Could not save guide preferences.",
  "上传的附件内容为空。": "Uploaded file is empty.",
  "无法打开指定路径，请确认文件或目录存在。": "Cannot open the path. Verify that the file or directory exists.",
  "野生型对照与待测材料不能选择相同的样本列。": "Wild type and test sample must use different columns.",
  "未指定": "Not specified",
  "亲本/野生型池与突变体池不能选择相同的样本列。": "Parent or wild-type bulk and mutant bulk must use different columns.",
  "启用 GFF3/GTF 注释时必须提供有效的参考基因组 FASTA 文件。": "GFF3/GTF annotation requires a valid reference FASTA file.",
  "找不到指定任务。": "Run not found.",
  "任务未处于运行状态或不存在。": "Run unavailable or no longer active.",
  "提取侧翼序列与设计引物需要有效的参考基因组 FASTA 文件。请在下方指定本地 FASTA 路径。": "Select a valid local reference FASTA for flanking sequence extraction and primer design.",
  "请在本机工作台确认是否重启进入 UEFI。": "Confirm the restart into UEFI in the local workspace.",
  "当前无需进入 UEFI，请重新检测环境。": "UEFI access is unnecessary at present. Check the environment again.",
  "官方 Raw Data 示例 (Cultivar vs Bulk PE100)": "Raw read example (cultivar vs. bulk, PE100)",
  "官方 Clean Data 直连示例 (Cultivar vs Bulk PE100)": "Clean read example (cultivar vs. bulk, PE100)",
  "未能连接到本机 WSL2 发行版（请确认 WSL2 已安装且未处于系统更新挂起状态）": "Cannot connect to a local WSL2 distribution. Check the installation and pending system updates.",
  "本次任务缺少工具": "Missing tools for this run",
  "，请补齐环境或在工作台选择已安装的比对器。": ". Complete setup or select an installed aligner.",
  "突变体池 R1 FASTQ": "Mutant bulk R1 FASTQ",
  "突变体池 R2 FASTQ": "Mutant bulk R2 FASTQ",
  "复用的野生型 BAM": "Reusable wild-type BAM",
  "样本 1 R1 FASTQ": "Sample 1 R1 FASTQ",
  "样本 1 R2 FASTQ": "Sample 1 R2 FASTQ",
  "启动 PhenoBSA 本地可视化基因克隆工作台": "Start PhenoBSA locally",
  "监听地址（默认 127.0.0.1）": "Bind address (default 127.0.0.1)",
  "监听端口（0 表示自动从 18765 起分配空闲端口）": "Port (0 selects a free port starting at 18765)",
  "启动时不自动打开系统浏览器": "Do not launch the browser at startup",
  "其他已克隆功能基因": "Other characterized genes",
  "S 级 · 极强关联": "Tier S · Very strong support",
  "A 级 · 强关联": "Tier A · Strong support",
  "B 级 · 中等关联": "Tier B · Moderate support",
  "C 级 · 参考关联": "Tier C · Supporting information",
  "小麦": "Wheat",
  "油菜": "Rapeseed",
  "棉花": "Cotton",
  "大麦": "Barley",
  "高粱": "Sorghum",
  "马铃薯": "Potato",
  "辣椒": "Pepper",
  "黄瓜": "Cucumber",
  "西瓜": "Watermelon",
  "自定义作物": "Custom crop",
  "通用作物": "General crop",
  "性状关键词:": "Trait keywords",
  "已收录克隆功能基因": "Characterized gene",
  "其他功能基因": "Other functional genes",
  "GFF3 功能注释推断": "Inferred from GFF3 annotation",
  "GFF3注释推断": "Inferred from GFF3",
  "请提供 CSV/TSV 文件路径或文本内容。": "Provide a CSV/TSV file path or table text.",
  "表格至少需要包含 1 行表头与 1 行基因数据。": "Include a header and at least one gene record.",
  "基因id": "Gene ID",
  "基因编号": "Gene ID",
  "基因名": "Gene name",
  "基因符号": "Gene symbol",
  "功能描述": "Functional description",
  "表型": "Phenotype",
  "表型描述": "Phenotype description",
  "性状分类": "Trait class",
  "表型大类": "Phenotype category",
  "参考文献": "References",
  "文献": "Reference",
  "作物": "Crop",
  "物种": "Species",
  "自定义克隆基因": "Custom gene",
  "未能解析出有效基因记录，请确认表头包含 gene_id（或 symbol）与 phenotype 列。": "No valid gene records. Include gene_id (or symbol) and phenotype columns.",
  "正在连接五大物种官方数据库（FunRiceGenes / TAIR / MaizeGDB / SGN / SoyBase）…": "Connecting to FunRiceGenes, TAIR, MaizeGDB, SGN and SoyBase…",
  "系统缺少 curl.exe，无法在线同步。": "curl.exe unavailable. Online updates require curl.",
  "水稻 FunRiceGenes 基因列表": "Rice · FunRiceGenes list",
  "水稻 FunRiceGenes 性状文献": "Rice · FunRiceGenes publications",
  "水稻 RAP-MSU 双向映射": "Rice · RAP–MSU mapping",
  "水稻 Oryzabase 表型基因": "Rice · Oryzabase trait genes",
  "拟南芥 TAIR / Araport11": "Arabidopsis · TAIR / Araport11",
  "玉米 MaizeGDB B73 v5 经典基因": "Maize · MaizeGDB B73 v5 genes",
  "玉米 NCBI Gene (v4/v3 编号)": "Maize · NCBI Gene (v4/v3 IDs)",
  "玉米 Ensembl Entrez 映射": "Maize · Ensembl Entrez mapping",
  "番茄 Sol Genomics (SGN)": "Tomato · Sol Genomics (SGN)",
  "大豆 SoyBase 审校性状表": "Soybean · SoyBase curated traits",
  "大豆 SoyBase 参考文献库": "Soybean · SoyBase publications",
  "大豆 Wm82 同义编号映射": "Soybean · Wm82 synonym mapping",
  "所有官方数据源均未能连通，请检查网络环境或稍后重试。": "No sources reachable. Check the network or retry later.",
  "正在编译并热加载最新五物种克隆基因知识库…": "Building and loading the gene database for five species…",
  "同步后编译基因数异常偏少，已自动保留原离线知识库。": "Unexpectedly few genes returned. Retained the previous offline database.",
  "HIGH 级破坏性突变": "HIGH · Disruptive variant",
  "MODERATE 错义/框内变异": "MODERATE · Missense / in-frame",
  "LOW 同义/剪接区变异": "LOW · Synonymous / splice region",
  "非编码/调控区变异": "Noncoding / regulatory variant",
  "纯合突变基因型": "Homozygous variant",
  "多等位基因型切换": "Multiallelic genotype change",
  "杂合新突变": "New heterozygous variant",
  "对照差异位点": "Control difference",
  "BSA p99 极显著峰区": "BSA peak above p99",
  "BSA p95 显著峰区": "BSA peak above p95",
  "BSA 候选变异": "BSA candidate variant",
  "双权威克隆库实证": "Evidence from two gene databases",
  "权威克隆/功能基因库实证": "Gene database evidence",
  "Oryzabase 性状基因库匹配": "Oryzabase trait gene match",
  "BSA 候选位点": "BSA candidate site",
  "BSA 显著区": "Significant BSA interval",
  "全基因组位点": "Genome-wide sites",
  "Allele-1 已拼接 FAM 通用接头，Allele-2 已拼接 HEX 通用接头，可直接用于 KASP 荧光分型合成下单。": "Allele 1 includes the FAM tail and allele 2 the HEX tail for KASP genotyping.",
  "GAIN (突变型新增切点，野生型不可切)": "GAIN (mutant restriction site only)",
  "LOSS (野生型可切，突变型不可切)": "LOSS (wild-type restriction site only)",
  "VCF 预处理": "VCF preprocessing",
  "GFF3 注释": "GFF3 annotation",
  "深度与调参": "Depth and parameters",
  "滑窗候选区": "Candidate windows",
  "出版级绘图": "Figure generation",
  "交互报告": "Interactive report",
  "多算法验证": "Method comparison",
  "克隆库关联": "Cloned-gene KB linking",
  "表型统计绘图": "Phenotype stats & plot",
  "结果校验收尾": "Finalizing outputs",
  "读取与质控": "Input and QC",
  "差异位点检出": "Variant detection",
  "GFF3 基因注释": "GFF3 annotation",
  "突变基因汇总": "Gene summary",
  "图表与文件导出": "Export plots and files",
  "等待启动": "Waiting to start",
  "分析完成": "Analysis complete",
  "已手动终止": "Stopped by user",
  "上次运行因服务关闭中断": "Previous run interrupted by service shutdown",
  "任务在后台执行期间服务已关闭，请重新提交运行。": "The service closed during the run. Submit the analysis again.",
  "上游环境核查": "Environment check",
  "上游 fastp 质控去接头": "fastp QC and adapter trimming",
  "上游基因组比对与去重": "Alignment and duplicate removal",
  "上游 bcftools 联合检出": "Joint calling with bcftools",
  "上游 VCF 已生成": "VCF generated",
  "基因型-表型农艺性状富集与高优先靶点总览图": "Genotype–phenotype associations and priority genes",
  "按染色体差异突变与受累基因分布图": "Differential variants and affected genes by chromosome",
  "功能影响分类与碱基替换谱 (Ti/Tv · EMS)": "Functional effects and substitution spectrum (Ti/Tv · EMS)",
  "多算法三轨交叉验证图 (SNP-index · G' · ED⁴)": "Comparison of SNP-index, G′ and ED⁴",
  "全基因组曼哈顿图": "Genome-wide Manhattan plot",
  "分染色体 SNP-index 分布图": "SNP-index by chromosome",
  "默认盘": "Default drive",
  "适用于": "For",
  "当前 Windows 尚未安装可用的 Linux 发行版或上游生信工具。您现在即可直接体检本地 Raw Data 并生成完整的 Linux / WSL2 上游脚本包，拷贝到实验室 Linux 服务器执行，或安装 WSL2 Ubuntu 后直接在工作台一键运行。": "No suitable WSL distribution or analysis tools detected. Check reads locally and generate a script bundle for Linux, or set up WSL2 Ubuntu to run locally.",
  "双端 Read ID 配对完全一致": "Paired read IDs match",
  "R1 与 R2 序列 ID 不匹配": "R1 and R2 read IDs differ",
  "抽检的前 5 条 Read ID 不一致，请核对是否误选了不同样本的 R1/R2 文件。": "IDs differ in the first five pairs. Check that R1 and R2 are from the same sample.",
  "虽为 Clean Data，但 Q30 略低于 85%，建议勾选「开启 fastp 复检清洗」裁切低质量末端。": "Q30 is below 85% for clean reads. Consider additional fastp trimming.",
  "强烈建议开启 fastp 自动滑窗质控裁切低质量末端。": "Consider sliding-window trimming of low-quality ends with fastp.",
  "请开启 fastp 过滤（-q 20 --cut_front --cut_tail），并检查测序公司质控报告。": "Enable fastp filtering (-q 20 --cut_front --cut_tail) and review the sequencing QC report.",
  "该 Clean Data 疑似仍有少量接头未除净，强烈建议勾选下方「开启 fastp 复检清洗」后再比对。": "Residual adapters detected. Consider additional fastp trimming before alignment.",
  "Clean Data 建议进行轻度 fastp 复检": "Additional fastp QC suggested",
  "序列质量与去接头状态达标，可直接跳过 fastp 极速进入基因组比对！": "Quality and adapter checks passed. You can proceed directly to alignment.",
  "属于典型的未过滤 Raw Data，建议保持开启 fastp（--detect_adapter_for_pe）自动去接头。": "Untrimmed reads detected. Keep fastp enabled for adapter removal (--detect_adapter_for_pe).",
  "接头污染极低（< 0.5%）": "Low adapter content (< 0.5%)",
  "对于原始 Raw Data 仍建议保留 fastp 统一质控；若确认已为测序公司去接头后的 Clean Data，可切换至「Clean Data 直连比对」模式提速。": "Keep fastp enabled for raw reads. For confirmed adapter-trimmed reads, select Clean Data.",
  "未知比对器": "Unknown aligner",
  "排序内存请填写 auto、512M 或 2G 等正整数值。": "Enter auto or a positive sort memory value such as 512M or 2G.",
  "单材料直比参考基因组 (Material vs Reference)": "Sample vs. reference",
  "无亲本单混池 MutMap (Mutant Bulk vs Reference)": "Single-bulk MutMap (mutant bulk vs. reference)",
  "极速复用野生型 BAM + F2 突变池（跳过 WT 比对）": "Reuse WT BAM + F2 bulk (skip WT alignment)",
  "MutMap+ / QTL-seq (双混池)": "MutMap+ / QTL-seq (two bulks)",
  "材料 vs 野生型比较基因组": "Sample vs. wild type",
  "标准 MutMap (亲本 vs 突变池)": "Standard MutMap (parent vs. mutant bulk)",
  "PhenoBSA · 标准化 BSA-seq Clean Data 直连比对流水线（跳过 fastp，支持断点续跑）": "PhenoBSA · Resumable BSA-seq alignment of clean reads without fastp",
  "Clean Data（跳过 fastp 去接头，直连参考基因组比对）": "Clean reads (align without fastp)",
  "PhenoBSA · 标准化 BSA-seq Clean Data（含 fastp 复检清洗）流水线": "PhenoBSA · BSA-seq analysis of clean reads with additional fastp trimming",
  "Clean Data（已开启 fastp 复检清洗，确保彻底无接头与低质量末端）": "Clean reads (additional fastp trimming enabled)",
  "PhenoBSA · 标准化 BSA-seq Raw Data 上游处理流水线（支持断点续跑）": "PhenoBSA · Resumable BSA-seq raw read processing",
  "Raw Data（原始下机双端 FASTQ，启用 fastp 自动去接头与滑窗质控）": "Raw paired-end FASTQ (fastp adapter trimming and sliding-window QC)",
  "Raw Data（已手动关闭 fastp，直连参考基因组比对）": "Raw reads (fastp disabled, align directly)",
  "文件路径或环境名包含无效换行符或空字符。": "Invalid newline or null character in a path or environment name.",
  "缺少标准 #CHROM 表头": "Missing #CHROM header",
  "文件不是合法的 VCF 格式，或缺少 #CHROM 列头行。": "Invalid VCF or missing #CHROM line.",
  "标准双样本 MutMap 需 2 列；但您可勾选「无亲本单混池 MutMap (vs Reference)」直接以参考基因组作为亲本，或切至「材料对比」模式。": "Standard MutMap requires two columns. Select single-bulk MutMap with a reference parent or use sample comparison.",
  "MutMap 至少需要 1 个突变池样本列（无亲本模式）或 2 个样本列（标准模式）。": "MutMap requires a mutant bulk column in single-bulk mode or two sample columns in standard mode.",
  "可直接确认样本顺序后运行；如果两列顺序相反，可在下方一键互换。": "Verify sample order before running. Swap columns below if needed.",
  "请在下方选择“野生型亲本/WT 池”和“突变体池”对应的两列，运行前将自动提取为标准双样本 VCF。": "Select the parent / WT bulk and mutant bulk below. A two-sample VCF will be extracted before analysis.",
  "未检测到变异记录": "No variant records detected",
  "VCF 正文为空，无法执行分析。": "VCF contains no records. Analysis cannot proceed.",
  "MutMap 计算 SNP-index 需要每个样本包含 GT（基因型）和 AD（等位基因深度）字段。": "SNP-index calculation requires GT (genotype) and AD (allele depths) for each sample.",
  "已包含核心 FORMAT 字段（GT、AD）": "Core FORMAT fields present (GT, AD)",
  "支持链偏好性过滤（含 ADF / ADR）": "Strand bias filtering available (ADF / ADR present)",
  "标准 MutMap 模式下可启用 -S 链偏好性过滤以减少假阳性。": "Standard MutMap supports strand bias filtering (-S) to reduce false positives.",
  "未检测到 ADF / ADR 字段": "ADF / ADR fields absent",
  "不影响运行；标准 MutMap 模式将自动跳过链偏好性过滤（MutMap+ 模式本身不使用该项）。": "Standard MutMap will skip the strand bias filter. MutMap+ does not use it.",
  "表头未声明 ##contig 长度": "Missing ##contig lengths in header",
  "仍可运行（将按变异最大位置估算染色体长度），建议配合参考基因组 FASTA 使用。": "Chromosome lengths will be estimated from maximum variant positions. A reference FASTA is recommended.",
  "检测到已有功能注释（ANN 字段）": "Functional annotations detected (ANN field)",
  "可直接读取注释，或额外提供 FASTA + GFF3/GTF 重新进行内置注释。": "Use the existing annotations or supply FASTA and GFF3/GTF files for reannotation.",
  "亲本/野生型池与突变体池不能选择同一个样本列！": "Select distinct parent / WT bulk and mutant bulk columns.",
  "输入 VCF 不包含任何样本列，无法运行单混池 MutMap。": "Single-bulk MutMap requires at least one sample column.",
  "官方示例：标准 MutMap（3 样本 VCF，chr1 含 Gene01 因果突变）": "Standard MutMap example (three-sample VCF, simulated Gene01 mutation on chr1)",
  "官方示例：MutMap+ 双混池（WT 池 vs 突变池 ΔSNP-index）": "MutMap+ example (WT vs. mutant bulk, ΔSNP-index)",
  "水稻克隆基因型-表型示范（NIP 野生型 vs 矮秆大粒糯稻改良株系）": "Rice genotype–phenotype example (NIP vs. a short, large-grained glutinous line)",
  "正在生成上游测序脚本并通过 WSL2 执行（FASTQ → VCF）...": "Generating and running read processing scripts in WSL2 (FASTQ → VCF)…",
  "材料对比突变分析与基因型-表型关联汇总完毕！": "Sample comparison and genotype–phenotype summary complete.",
  "正在校验输入 VCF 并检查样本列映射...": "Checking input VCF and sample assignments…",
  "未提供 GFF3/GTF，跳过内置基因注释步骤。": "No GFF3/GTF supplied. Skipping built-in annotation.",
  "开启": "Enabled",
  "正在运行多算法 BSA 交叉验证（G'-value · ED⁴ · 三算法共识区间）...": "Comparing BSA methods (G′, ED⁴ and consensus intervals)…",
  "未启用多算法交叉验证，跳过。": "Comparison across methods disabled. Skipping.",
  "全部分析与可视化报告生成完毕！": "Analysis and report generation complete.",
  "体检系统与选盘": "Check system and storage",
  "部署 Ubuntu 系统": "Set up Ubuntu",
  "安装轻量化 Conda": "Install Conda",
  "安装生信工具链": "Install analysis tools",
  "校验并绿灯解锁": "Verify installation",
  "Intel Virtualization Technology (VT-x) 或 AMD SVM Mode": "Intel Virtualization Technology (VT-x) or AMD SVM Mode",
  "一键进入 UEFI/BIOS 仅支持 Windows 10 / 11 桌面系统。": "Direct restart into UEFI / BIOS is available only on Windows 10 / 11.",
  "当前主板为传统 Legacy BIOS 模式，不支持从 Windows 一键直达 BIOS。请手动重启电脑，并在开机出现品牌 Logo 时连续按 F2 / Del / F10 进入 BIOS 开启虚拟化。": "Legacy BIOS cannot be opened directly from Windows. Restart and press F2, Del or F10 when the manufacturer logo appears to enable virtualization.",
  "未能获取管理员授权或主板不支持 /fw 快速引导，请手动重启并按 F2 / Del 进入 BIOS。": "Administrative permission unavailable or /fw unsupported. Restart and press F2 or Del to enter BIOS.",
  "等待启动一键配置": "Waiting for setup",
  "正在自动检测您的 Windows 系统功能与磁盘空间…": "Checking Windows features and disk space…",
  "[一键配置] 启动 iPhone 级全自动本机 FASTQ 分析环境部署…": "[Setup] Preparing the local FASTQ environment…",
  "已安全中止自动配置（已下载缓存将保留，下次可断点续传）。": "Setup stopped. Cached files are retained for resuming.",
  "系统缺少 curl.exe，无法自动下载环境包。": "curl.exe is required to download environment packages.",
  "国内高速镜像": "regional mirror",
  "官方源回退": "official source",
  "自动 WSL2 配置仅适用于 Windows 10 / 11 桌面系统。": "Automatic WSL2 setup requires Windows 10 / 11.",
  "正在检测当前是否已有可用工具链与最充裕磁盘…": "Checking installed tools and available disk space…",
  "正在前置检测主板 BIOS/UEFI CPU 硬件虚拟化开关…": "Checking CPU virtualization in BIOS / UEFI…",
  "[前置检测通过] CPU 硬件虚拟化已开启（BIOS/UEFI 正常）。": "[Precheck] CPU virtualization enabled.",
  "[前置检测] 暂无法直接读取固件虚拟化标志，继续常规配置流程。": "[Precheck] Firmware status unavailable. Continuing setup.",
  "正在请求系统授权开启 Windows WSL2 功能（请在弹出的确认窗点「是」）…": "Requesting Windows authorization to enable WSL2. Select Yes in the confirmation dialog.",
  "[系统授权] 正在拉起 Windows UAC 授权以自动启用 WSL2 与虚拟机平台并注册重启续跑…": "[Authorization] Requesting UAC approval to enable WSL2 and Virtual Machine Platform and resume setup after restart…",
  "未能获得管理员授权开启 WSL2 功能。请再次点击一键配置并在系统弹窗中点击「是」。": "WSL2 needs administrator permission. Retry setup and select Yes in the Windows dialog.",
  "系统 WSL2 功能已开启！正在提前预缓存安装包，重启后将全自动秒装完成…": "WSL2 features enabled. Caching packages before restart…",
  "Ubuntu 24.04 LTS WSL 镜像": "Ubuntu 24.04 LTS WSL image",
  "Windows WSL2 功能已为您自动开启，并已登记开机自动续装！只需重启一次电脑，重新登录后系统将自动完成剩余环境配置并自动打开 MutMap Studio，无需任何手动操作。": "WSL2 enabled. Restart once. After sign-in, setup will finish and the workspace will reopen automatically.",
  "[内核更新] 正在自动更新 WSL2 内核组件…": "[Kernel] Updating WSL2 components…",
  "正在通过国内高速镜像下载 Ubuntu 24.04 LTS（约 340 MB，支持断点续传）…": "Downloading Ubuntu 24.04 LTS from a regional mirror (~340 MB, resumable)…",
  "Ubuntu 24.04 LTS 镜像": "Ubuntu 24.04 LTS image",
  "导入 Ubuntu 到 WSL2 失败。请确认电脑 BIOS 虚拟化已开启或重启一次电脑后重试。": "Ubuntu import failed. Check BIOS virtualization or restart and retry.",
  "[性能优化] 配置秒级冷启动（关闭非必要 systemd 等待）…": "Optimizing startup by reducing unnecessary systemd delays…",
  "正在安装轻量化 Miniforge3 与清华 Bioconda 高速源…": "Installing Miniforge3 and configuring the Tsinghua Bioconda mirror…",
  "Miniforge3 安装包": "Miniforge3 installer",
  "正在自动安装 fastp / minibwa / bwa-mem2 / samtools / bcftools（约 1–3 分钟，请稍候）…": "Installing fastp, minibwa, bwa-mem2, samtools and bcftools (~1–3 min)…",
  "正在执行全工具链最终体检并解锁一键端到端运行…": "Verifying all tools before enabling local runs…",
  "尚未检测到 fastp。请检查所选环境或重试安装。": "fastp unavailable. Check the selected environment or retry installation.",
  "工具链已安装但最终校验未通过，请点击「重新检测环境」刷新查看。": "Final verification failed. Select “Check environment” to refresh.",
  "配置完成": "Setup complete",
  "高通量测序分析不用愁 — 基因克隆与差异位点一键出结果": "Genetic mapping and variant analysis",
  "引用与许可": "Citations",
  "使用向导": "Quick start",
  "MutMap 突变体定位克隆": "MutMap gene mapping",
  "品种/材料 vs 野生型变异对比": "Sample comparison",
  "全基因组差异位点 · 突变基因表 · 克隆表型": "Genome-wide variants · Affected genes · Associated traits",
  "双混池 MutMap+ (ΔSNP-index)": "MutMap+ · Two bulks (ΔSNP-index)",
  "无亲本单混池 (vs 参考基因组)": "Single bulk vs. reference",
  "野生型亲本 (WT)": "Wild-type parent (WT)",
  "F2 突变株混池": "F₂ mutant bulk",
  "选择野生型 FASTQ / WT BAM": "Select WT FASTQ / BAM",
  "选择 F2 突变池（秒加载）": "Select F₂ bulk",
  "选择 VCF / GFF3": "Select VCF / GFF3",
  "一键启动全自动分析 →": "Run analysis →",
  "1 秒试跑演示：": "Examples",
  "1 秒试发演示：": "Examples",
  "Clean Data 全流程": "Clean reads",
  "水稻克隆表型": "Rice traits",
  "专业调参工作台 →": "Open workbench →",
  "选择待测材料（秒加载）": "Select test sample",
  "合并 VCF / 自定义 FASTA · GFF3": "Joint VCF / FASTA / GFF3",
  "零编程 · VCF / Clean Data / Raw Data → 候选基因": "VCF · Clean Data · Raw Data",
  "检测到完整的本地 WSL2 上游工具链！": "Local WSL2 environment ready.",
  "[续跑跳过] VCF 与输入及参数匹配": "[Resume] VCF matches inputs and parameters",
  "正在核对复用 BAM 的染色体名称、顺序、长度和索引": "Checking the chromosome names, order, lengths and index of the reused BAM",
  "[ERROR] 比对索引不完整": "[ERROR] Incomplete alignment index",
  "[ERROR] 复用 BAM 与参考序列字典不一致。请核对参考基因组版本。": "[ERROR] The BAM sequence dictionary differs from the reference. Check the assembly.",
  "[ERROR] 另一任务正在使用此输出目录，请更换目录或稍后重试。": "[ERROR] Output directory in use. Select a different directory or try again later.",
  "[索引] 可用内存较少，使用 minibwa 低内存建索引。": "[Index] Limited RAM. Using low-memory minibwa indexing.",
  "各位点": "Sites",
  "选择野生型文件": "Select WT files",
  "未开启": "Disabled",
  "野生型亲本": "Wild-type parent",
  "运行中": "Running",
  "已完成": "Completed",
  "已取消": "Canceled",
  "已失败": "Failed",
  "已就绪": "Ready",
  "[1/3] 检查基础工具与 Conda / Mamba...": "[1/3] Checking prerequisites and Conda / Mamba…",
  "检测到本地预下载缓存，直接离线安装 Miniforge3...": "Installing Miniforge3 from the local cache…",
  "检测到清华 Bioconda 镜像高速可用，写入 ~/.condarc 加速装包...": "Configuring the Tsinghua Bioconda mirror in ~/.condarc…",
  "[3/3] 验证核心上游工具版本...": "[3/3] Checking tool versions…",
  "RAP-DB 映射": "RAP-DB mapping",
  "推荐": "Recommended",
  "外置盘": "External drive",
  "自动": "Automatic",
  "添加测序文件后立即激活": "Add input files to begin",
  "附入测序文件后立即激活": "Add input files to begin",
  "推荐/系统盘": "Recommended / System",
  "或拖放野生型 R1/R2 文件到此处 · 0.1 秒免复制加载": "Or drop paired WT reads here",
  "或拖放突变池 R1/R2 文件到此处 · 0.1 秒免复制加载": "Or drop paired reads here",
  "双端 R1+R2 FASTQ、复用 WT .bam 或下方直选参考基因组": "Paired reads, a WT BAM or a reference genome",
  "双端 R1+R2 FASTQ 或合并 VCF": "Paired reads or a joint VCF",
  "双端 R1+R2 FASTQ 或单独材料 VCF": "Paired reads or a test sample VCF",
  "水稻/拟南芥/玉米/番茄/大豆": "Rice / Arabidopsis / maize / tomato / soybean",
  "🎯 一站式克隆结论": "Summary",
  "交互式缩放图谱": "Viewer",
  "染色体 SNP 系数表": "Chromosomes",
  "多算法交叉验证": "Methods",
  "候选区间与变异": "Candidates",
  "存在突变的基因": "Genes with variants",
  "差异突变位点明细": "Variants",
  "染色体分布与替换谱": "Distributions",
  "基因型-表型关联": "Genotype–phenotype",
  "引物与标记设计": "Primers and markers",
  "静态图与漏斗": "Figures and filters",
  "质控与导出": "QC and export",
  "全屏打开报告 ↗": "Open report ↗",
  "下载离线 HTML": "Download HTML",
  "打开目录": "Open folder",
  "修改参数重跑": "Edit and rerun",
  "四步完成因果突变定位": "Four steps to candidate mapping",
  "全流程纯本地运行，数据不出本机": "Local analysis on your computer",
  "按实验设计与测序数据阶段一键进入，所有分析均纯本地完成": "Choose the experimental design and input type to begin a local analysis.",
  "✨ 先一键自动配置本机环境": "Set up the local environment",
  "✨ 一键自动配置本机环境（免敲命令）": "Set up the local environment",
  "本机 WSL2 一键端到端运行": "Run locally with WSL2",
  "候选因果变异": "Candidate variants",
  "MutMap / BSA 定位 (VCF)": "MutMap / BSA mapping (VCF)",
  "材料对比突变与基因 (VCF)": "Sample comparison (VCF)",
  "填写混池植株数量；若希望直接在图上定位因果基因，请补充参考基因组与 GFF3。": "Enter the number of plants in each bulk. Add reference FASTA and GFF3 files to annotate candidate genes.",
  "已有 .vcf / .vcf.gz？直接在本机秒级运行多算法交叉验证与引物设计。": "Use a VCF or VCF.GZ file for local mapping, method comparison and primer design.",
  "暂无历史任务，点击上方“快速体验”即可一键试跑。": "No previous runs. Select an example to explore the results.",
  "全基因组差异分析": "Genome-wide comparison",
  "BSA-seq 分析工作台": "BSA-seq and variant analysis",
  "按您手头的数据类型选择入口：已有 VCF 可纯 Windows 秒级定位；Raw / Clean Data 可原生体检后一键构建或执行上游流程。": "Choose an input format. Analyze VCF files locally or process paired-end reads with WSL2 or a Linux server.",
  "无缝全可视化定位": "Genetic mapping",
  "🔍 打开交互缩放图谱": "Open viewer",
  "参考基因组索引": "Reference index"
 },
 "templates": [
  [
   "请求失败（HTTP ⁂）",
   "Request failed (HTTP @0)"
  ],
  [
   "已配置 · ⁂ + ⁂",
   "Configured · @0 + @1"
  ],
  [
   "已选 ⁂ · 还需指定参考基因组 FASTA",
   "Selected @0 · Reference FASTA required"
  ],
  [
   "已选参考基因组 ⁂ · 未选 GFF3",
   "Reference genome selected · @0 · No GFF3 file"
  ],
  [
   "调用系统文件弹窗失败：⁂",
   "Unable to open the system file dialog. @0"
  ],
  [
   "(抽检中位深度 ~⁂×)",
   "(median depth in subsample ~@0×)"
  ],
  [
   "突变基因 ⁂",
   "Genes with variants · @0"
  ],
  [
   "候选区 ⁂",
   "Candidate regions · @0"
  ],
  [
   "耗时：⁂ 秒",
   "Elapsed time · @0 s"
  ],
  [
   "创建于：⁂",
   "Created · @0"
  ],
  [
   "加载分析结果失败：⁂",
   "Unable to load results. @0"
  ],
  [
   "总计读取 ⁂ 条 VCF 记录",
   "VCF records read · @0"
  ],
  [
   "共 ⁂ 个显著区间",
   "Significant intervals · @0"
  ],
  [
   "已锁定区间：⁂:⁂–⁂",
   "Selected interval · @0:@1–@2"
  ],
  [
   "显示 ⁂ / ⁂ 条候选变异记录",
   "Showing @0 of @1 candidate variants"
  ],
  [
   "建议：⁂",
   "Recommendation · @0"
  ],
  [
   "⁂ 测序深度（中位 / 均值）",
   "@0 depth (median / mean)"
  ],
  [
   "⁂ 个/窗 · 空窗 ⁂%",
   "@0 per window · @1% empty"
  ],
  [
   "抽检 ⁂ 处，失配 ⁂ 处",
   "Sites checked · @0 · Mismatches · @1"
  ],
  [
   "# 输入模式: ⁂ | 对照: ⁂ vs ⁂",
   "# Input mode: @0 · Comparison: @1 vs @2"
  ],
  [
   "# 过滤参数: min_depth=⁂, min_qual=⁂, min_alt_af=⁂, zygosity=⁂, include_indel=⁂, ems_only=⁂",
   "# Filters: min_depth=@0, min_qual=@1, min_alt_af=@2, zygosity=@3, include_indel=@4, ems_only=@5"
  ],
  [
   "点击下载 ⁂",
   "Download @0"
  ],
  [
   "G' FDR 0.05 阈值 ≈ ⁂ · FDR 0.01 ≈ ⁂ · ED⁴ 阈值 = ⁂",
   "G′ at FDR 0.05 ≈ @0 · FDR 0.01 ≈ @1 · ED⁴ threshold = @2"
  ],
  [
   "侧翼参考序列 · ⁂",
   "Flanking reference sequence · @0"
  ],
  [
   "来源：⁂ · 区间 ⁂:⁂–⁂ · 区域 GC% = ⁂%",
   "Source · @0 · Interval @1:@2–@3 · GC content @4%"
  ],
  [
   "✓ 参考碱基校验一致 (⁂)",
   "✓ Reference base matches (@0)"
  ],
  [
   "⚠ FASTA 碱基(⁂) 与 VCF REF(⁂) 不符",
   "⚠ FASTA base (@0) differs from VCF REF (@1)"
  ],
  [
   "Top 1 正向引物 (⁂°C)",
   "Top forward primer (@0°C)"
  ],
  [
   "Top 1 反向引物结合区 (⁂°C)",
   "Top reverse primer binding site (@0°C)"
  ],
  [
   "优选方案 #⁂",
   "Primer pair #@0"
  ],
  [
   "产物 ⁂ bp",
   "Product · @0 bp"
  ],
  [
   "突变距左端 ⁂ bp",
   "Variant distance from left end · @0 bp"
  ],
  [
   "热力学综合惩罚分：⁂（越低越优）",
   "Thermodynamic penalty · @0 (lower is better)"
  ],
  [
   "预期扩增产物：REF ⁂ bp / ALT ⁂ bp · ⁂",
   "Expected products · REF @0 bp / ALT @1 bp · @2"
  ],
  [
   "命中 ⁂ 种酶",
   "Matching enzymes · @0"
  ],
  [
   "搭配 Sanger #1 (⁂ bp) 预期酶切条带：",
   "Expected fragments with Sanger pair #1 (@0 bp)"
  ],
  [
   "选择样本 1 的 R1 ⁂",
   "Select sample 1 R1 @0"
  ],
  [
   "选择样本 1 的 R2 ⁂",
   "Select sample 1 R2 @0"
  ],
  [
   "选择样本 2 的 R1 ⁂",
   "Select sample 2 R1 @0"
  ],
  [
   "选择样本 2 的 R2 ⁂",
   "Select sample 2 R2 @0"
  ],
  [
   "野生型对照 (Wild-Type) 双端 ⁂",
   "Wild-type control · paired-end @0"
  ],
  [
   "待测材料 / 品种 / 突变体 双端 ⁂",
   "Test sample / cultivar / mutant · paired-end @0"
  ],
  [
   "野生型混池 (WT Bulk) 双端 ⁂",
   "Wild-type bulk · paired-end @0"
  ],
  [
   "突变体混池 (Mutant Bulk) 双端 ⁂",
   "Mutant bulk · paired-end @0"
  ],
  [
   "野生型亲本 (Cultivar) 双端 ⁂",
   "Wild-type parent (cultivar) · paired-end @0"
  ],
  [
   "检测上游环境失败：⁂",
   "Unable to check the processing environment. @0"
  ],
  [
   "已检测到本机 WSL2 (⁂)，点右侧按钮即可全自动补齐生信工具",
   "WSL2 detected (@0). Use the button on the right to install missing tools."
  ],
  [
   "启动自动配置失败：⁂",
   "Could not start setup. @0"
  ],
  [
   "正在全自动配置：⁂…",
   "Setting up @0…"
  ],
  [
   "安装位置：⁂",
   "Install location · @0"
  ],
  [
   "请先为样本 ⁂ 同时选择 R1 和 R2 文件",
   "Select both R1 and R2 for sample @0."
  ],
  [
   "正在纯本地抽检前 2,000 对双端 reads（⁂）…",
   "Checking the first 2,000 read pairs locally (@0)…"
  ],
  [
   "总大小 ⁂",
   "Total size @0"
  ],
  [
   "读长 ⁂ / ⁂ bp",
   "Read lengths @0 / @1 bp"
  ],
  [
   "接头检出 ⁂%",
   "Adapters detected in @0%"
  ],
  [
   "样本 ⁂ Clean Data 核验达标，可直接跳过 fastp 极速比对！",
   "Sample @0 passed validation. You can skip fastp and proceed to alignment."
  ],
  [
   "样本 ⁂ 双端 FASTQ 体检完成",
   "Paired-end FASTQ check complete for sample @0."
  ],
  [
   "已保存至：⁂",
   "Saved to @0"
  ],
  [
   "按染色体 ⁂ 统计汇总表",
   "@0 summary by chromosome"
  ],
  [
   "分染色体 ⁂ 全部位点明细表",
   "All @0 sites by chromosome"
  ],
  [
   "⁂ 均值 / 中位",
   "@0 mean / median"
  ],
  [
   "点击筛选 ⁂ 的全部位点",
   "Show all sites on @0"
  ],
  [
   "全部染色体 (⁂)",
   "All chromosomes (@0)"
  ],
  [
   "加载位点明细失败：⁂",
   "Could not load site details. @0"
  ],
  [
   "当前范围：⁂ · 共匹配 ⁂ 个位点（本页展示 ⁂ 条）",
   "@0 · @1 matching sites (@2 on this page)"
  ],
  [
   "第 ⁂ / ⁂ 页 · 共 ⁂ 条",
   "Page @0 of @1 · @2 records"
  ],
  [
   "已切换参考基因组保存目录至：⁂",
   "Reference genome directory changed to @0"
  ],
  [
   "点击「一键选用」将填入：⁂",
   "“Use reference” will populate @0"
  ],
  [
   "扫描完成：本机已就绪 ⁂ / ⁂ 套常用作物参考基因组",
   "Scan complete · @0 of @1 crop reference genomes available locally"
  ],
  [
   "刷新参考基因组库失败：⁂",
   "Could not refresh the genome library. @0"
  ],
  [
   "本机已就绪 (⁂)，点击一键填入",
   "Available locally (@0). Select to use."
  ],
  [
   "尚未下载 (⁂)，点击前往下载",
   "Download required (@0). Select to download."
  ],
  [
   "+ 全部 ⁂ 套常用作物 / 下载管理",
   "+ All @0 references / Downloads"
  ],
  [
   "已一键填入 ⁂（染色体命名：⁂）",
   "Applied @0 (chromosome naming · @1)"
  ],
  [
   "未找到匹配「⁂」的参考基因组，可清空搜索词或前往底部官方数据库门户。",
   "No reference matches “@0”. Clear the search or use a database portal below."
  ],
  [
   "染色体 ⁂",
   "Chromosomes · @0"
  ],
  [
   "野生型 VCF 解析失败：⁂",
   "Unable to read wild-type VCF. @0"
  ],
  [
   "— 检测到 ⁂ 列样本，支持直接开展材料对比突变与受累基因分析。",
   "— @0 sample columns detected. Variant and gene comparisons are available."
  ],
  [
   "内置纯 Python GFF3 注释 (⁂)",
   "Built-in GFF3 annotation (@0)"
  ],
  [
   "已筛选染色体 ⁂ 上存在突变的基因",
   "Showing genes with variants on chromosome @0"
  ],
  [
   "第 ⁂ / ⁂ 页（匹配 ⁂ 个基因）",
   "Page @0 of @1 (@2 genes)"
  ],
  [
   "当前筛选命中 ⁂ / 全部 ⁂ 个受累突变基因",
   "Showing @0 of @1 genes with variants"
  ],
  [
   "总 ⁂",
   "Total @0"
  ],
  [
   "纯合 ⁂",
   "Homozygous @0"
  ],
  [
   "已锁定基因：⁂",
   "Gene selected · @0"
  ],
  [
   "加载突变基因表失败：⁂",
   "Unable to load gene table. @0"
  ],
  [
   "第 ⁂ / ⁂ 页（匹配 ⁂ 个位点）",
   "Page @0 of @1 (@2 sites)"
  ],
  [
   "当前筛选命中 ⁂ / 全部 ⁂ 个差异突变位点",
   "Showing @0 of @1 differential variants"
  ],
  [
   "加载差异位点表失败：⁂",
   "Unable to load variants. @0"
  ],
  [
   "成功导入 ⁂ 条克隆基因记录（自定义库共 ⁂ 条）！",
   "Imported @0 gene records (@1 custom records in total)."
  ],
  [
   "版本：⁂ (⁂) · 共索引 ⁂ 个基因⁂",
   "Version @0 (@1) · @2 indexed genes@3"
  ],
  [
   "当前已导入自定义条目：⁂ 条",
   "Imported custom records · @0"
  ],
  [
   "已锁定农艺表型：⁂",
   "Selected agronomic trait · @0"
  ],
  [
   "+ 自定义库 ⁂ 条",
   "+ @0 custom records"
  ],
  [
   "⁂五物种离线库",
   "@0 offline database · 5 species"
  ],
  [
   "⁂ (⁂) · 共索引 ⁂ 个克隆/经典基因⁂",
   "@0 (@1) · @2 indexed genes@3"
  ],
  [
   "实证克隆/性状库 ⁂ 个 · S/A 级高关联 ⁂ 个",
   "@0 experimentally characterized genes or trait records · @1 tier S/A matches"
  ],
  [
   "S 级 ⁂ · A 级 ⁂ · B 级 ⁂",
   "Tier S · @0 · Tier A · @1 · Tier B · @2"
  ],
  [
   "输入已检出变异 ⁂ 个",
   "Input variants · @0"
  ],
  [
   "⁂ (⁂ 级 ⁂ 分)",
   "@0 (tier @1, score @2)"
  ],
  [
   "S/A 级 ⁂",
   "Tier S/A · @0"
  ],
  [
   "⁂ 基因",
   "@0 genes"
  ],
  [
   "文献：⁂",
   "Reference · @0"
  ],
  [
   "⁂ 级 · ⁂ 分",
   "Tier @0 · Score @1"
  ],
  [
   "· 别名: ⁂",
   "· Aliases · @0"
  ],
  [
   "⁂ (⁂基因)",
   "@0 (@1 genes)"
  ],
  [
   "第 ⁂ / ⁂ 页（匹配 ⁂ 条关联）",
   "Page @0 of @1 (@2 matches)"
  ],
  [
   "当前筛选命中 ⁂ / 全部 ⁂ 条变异-表型-基因相关性记录",
   "Showing @0 of @1 variant–trait–gene records"
  ],
  [
   "⁂ 级 · ⁂分",
   "Tier @0 · Score @1"
  ],
  [
   "加载变异-表型相关性列表失败：⁂",
   "Unable to load variant–trait associations. @0"
  ],
  [
   "打开文件选择框失败：⁂",
   "Unable to open the file dialog. @0"
  ],
  [
   "上传失败 (⁂)",
   "Upload failed (@0)"
  ],
  [
   "上传响应异常 (⁂)",
   "Invalid upload response (@0)"
  ],
  [
   "检测到「⁂」体积较大（约 ⁂ MB）。",
   "“@0” is large (about @1 MB)."
  ],
  [
   "正在添加附件 (⁂/⁂)：⁂…",
   "Adding file @0 of @1 · @2…"
  ],
  [
   "已添加 ⁂ 个附件，正在自动识别样本与参考基因组…",
   "Added @0 files. Identifying samples and references…"
  ],
  [
   "解析附件失败：⁂",
   "Unable to read files. @0"
  ],
  [
   "✓ 已使用您附带的 ⁂",
   "✓ Using the supplied @0"
  ],
  [
   "已暂停自动配对（⁂）— 将仅使用您手动添加的附件",
   "Automatic matching paused (@0). Only manually added files will be used."
  ],
  [
   "⁂（第 ⁂ 列）",
   "@0 (column @1)"
  ],
  [
   "一键演示失败：⁂",
   "Example failed. @0"
  ],
  [
   "硬件体检 · ⁂G⁂",
   "System check · @0 GB@1"
  ],
  [
   "CPU ⁂ 核",
   "@0 CPU cores"
  ],
  [
   "物理内存 ⁂ GB（WSL2 约 ⁂ GB）",
   "RAM @0 GB (~@1 GB in WSL2)"
  ],
  [
   "C 盘剩余 ⁂ GB",
   "Drive C · @0 GB free"
  ],
  [
   "最佳数据盘 ⁂ 剩余 ⁂ GB",
   "Recommended drive @0 · @1 GB free"
  ],
  [
   "系统：⁂ · CPU ⁂ 核 · 物理内存 ⁂ GB（当前可用 ⁂ GB，WSL2 预计可用 ⁂ GB）· 手动设置参考：",
   "OS @0 · @1 CPU cores · @2 GB RAM (@3 GB free, estimated @4 GB for WSL2) · Suggested settings"
  ],
  [
   "⁂ 线程 / sort ⁂",
   "@0 threads / sort @1"
  ],
  [
   "/ 总计 ⁂ GB（已用 ⁂%）",
   "/ @0 GB total (@1% used)"
  ],
  [
   "找不到输入 VCF 文件：⁂",
   "Input VCF not found · @0"
  ],
  [
   "找不到野生型对照 VCF 文件：⁂",
   "Wild-type VCF not found · @0"
  ],
  [
   "找不到 GFF3/GTF 文件：⁂",
   "GFF3/GTF not found · @0"
  ],
  [
   "正在初始化比较分析（模式：⁂，最小深度 ⁂×，最小 QUAL ⁂）...",
   "Initializing comparison (mode @0, minimum depth @1×, minimum QUAL @2)…"
  ],
  [
   "正在读取野生型对照 VCF：⁂...",
   "Reading wild-type VCF @0…"
  ],
  [
   "[野生型 VCF] 读取 ⁂ 条记录，建立 ⁂ 个变异索引位点。",
   "[Wild-type VCF] Read @0 records and indexed @1 sites."
  ],
  [
   "正在比对基因型并检出差异突变位点：⁂...",
   "Comparing genotypes and identifying differences in @0…"
  ],
  [
   "选择的样本列索引超出范围（VCF 共 ⁂ 列样本）。",
   "Sample column index out of range (@0 columns in VCF)."
  ],
  [
   "[差异检出] 扫描 ⁂ 条 VCF 记录 → 保留 ⁂ 个差异位点（SNP ⁂ · INDEL ⁂）。",
   "[Variant detection] @0 VCF records scanned → @1 differences (@2 SNPs · @3 indels)."
  ],
  [
   "正在加载参考基因组与 GFF3 注释并推算编码区氨基酸变化（⁂）...",
   "Loading the reference and GFF3 to predict amino acid changes (@0)…"
  ],
  [
   "VCF 染色体命名（如 ⁂）与 GFF3 染色体命名（如 ⁂）完全不重合，无法关联到具体基因！",
   "No shared chromosome labels in the VCF (e.g. @0) and GFF3 (e.g. @1). Gene mapping is unavailable."
  ],
  [
   "[GFF3 注释] 完成 ⁂ 个差异位点的编码区与剪接位点注释（转录本 ⁂ 条）。",
   "[GFF3] Annotated coding and splice sites for @0 variants (@1 transcripts)."
  ],
  [
   "[对比绘图] 非致命警告：⁂",
   "[Comparison plots] Warning · @0"
  ],
  [
   "[受累突变基因汇总] 完成：共发现 ⁂ 个存在突变的基因（其中含 HIGH/MODERATE 破坏性或错义突变基因 ⁂ 个，HIGH 位点 ⁂ 个）。",
   "[Gene summary] @0 genes with variants, @1 genes with HIGH/MODERATE effects and @2 HIGH-impact sites."
  ],
  [
   "单样本 VCF（⁂），将直接与参考基因组比对检出突变",
   "Single-sample VCF (@0). Variants will be compared with the reference."
  ],
  [
   "已默认第 1 列「⁂」为野生型对照、第 2 列「⁂」为突变体（如相反可一键对调）",
   "Column 1 “@0” assigned as wild type, column 2 “@1” as mutant. Swap if needed."
  ],
  [
   "已按样本名智能识别：「⁂」为野生型对照、「⁂」为突变体",
   "Assigned from sample names · “@0” as wild type and “@1” as mutant"
  ],
  [
   "有 ⁂ 个 FASTQ 尚未配成双端（R1 + R2）：⁂，请补齐另一端。",
   "@0 unpaired FASTQ files (@1). Add the missing mates."
  ],
  [
   "⚡ 已挂载可复用的野生型 BAM（⁂）：将直接跳过 WT 比对与去重，仅比对 F2 突变池「⁂」！",
   "Reusing the wild-type BAM (@0). Skipping WT alignment and duplicate removal. Only F2 bulk “@1” will be aligned."
  ],
  [
   "复用 WT BAM (⁂) vs 突变池「⁂」",
   "Reuse WT BAM (@0) vs. mutant bulk “@1”"
  ],
  [
   "🧬 单材料直比参考基因组：仅比对待测材料「⁂」，直接以所选参考基因组（如日本晴 NIP）作为野生型对照，全基因组检出 SNP + InDel 差异位点、受累基因表与克隆表型（跳过 WT 比对）！",
   "Only “@0” will be aligned. The selected reference (e.g. Nipponbare) serves as the control for variant, gene and trait summaries."
  ],
  [
   "🧪 无亲本单混池 MutMap (vs Reference)：仅比对突变池「⁂」并以参考基因组作为虚拟 0/0 亲本（适合与参考基因组同源的纯系，如纯正日本晴/Col-0；默认开启 EMS G→A/C→T 过滤降噪并自动检测背景失配）。",
   "Single-bulk MutMap · Aligning only “@0” with the reference as a virtual 0/0 parent. For reference-matched lines (e.g. Nipponbare or Col-0). EMS transition filtering and background checks are enabled by default."
  ],
  [
   "参考基因组 (WT 对照) vs 待测材料「⁂」",
   "Reference (WT control) vs. test sample “@0”"
  ],
  [
   "参考基因组 (虚拟 0/0 亲本) vs 突变池「⁂」",
   "Reference (virtual 0/0 parent) vs. mutant bulk “@0”"
  ],
  [
   "当前已识别 ⁂ 组完整双端样本；请在左侧选入「野生型 FASTQ/WT BAM」，或直接点击左侧「以参考基因组作对照（如日本晴 NIP）」仅凭右侧材料运行。",
   "Detected @0 complete read pairs by sample. Add wild-type FASTQ or BAM files, or use the reference genome as the control."
  ],
  [
   "当前已识别 ⁂ 组完整双端样本；请选入「野生型 FASTQ/复用 WT BAM」+「F2 突变池 FASTQ」，或选择上方「无亲本单混池 (vs 参考基因组)」仅凭突变池运行。",
   "Detected @0 complete paired-end samples. Add WT FASTQ or BAM and F2 bulk FASTQ files, or select single-bulk mode."
  ],
  [
   "已按您指定的分组配对：野生型「⁂」 vs F2 突变池「⁂」",
   "Assigned groups · Wild type “@0” vs. F2 mutant bulk “@1”"
  ],
  [
   "已按您指定的野生型「⁂」配对 F2 突变池「⁂」",
   "Selected wild type “@0” paired with F2 mutant bulk “@1”"
  ],
  [
   "已按您指定的 F2 突变池「⁂」配对野生型「⁂」",
   "Selected F2 mutant bulk “@0” paired with wild type “@1”"
  ],
  [
   "检测到双混池样本名（⁂ / ⁂），已自动推荐 MutMap+ 双混池 (ΔSNP-index) 模式。",
   "Two bulks detected (@0 / @1). MutMap+ (ΔSNP-index) is recommended."
  ],
  [
   "无法完成 FASTQ 抽检，请在分析前核对文件。⁂",
   "FASTQ check incomplete. Verify the files before analysis. @0"
  ],
  [
   "双样本抽检中较低的 Q30 为 ⁂%，单端最高接头检出率为 ⁂%。请按测序公司交付类型核对质控设置。",
   "Lowest Q30 rate across samples · @0%. Highest adapter rate per mate · @1%. Verify the QC settings against the supplied reads."
  ],
  [
   "已自动预选本机参考基因组：⁂（可在下方一键切换其他品种基因组）。",
   "Local reference selected · @0. You can change it below."
  ],
  [
   "检测到 2 个独立 VCF，已自动配对：野生型「⁂」 vs 待测材料「⁂」。",
   "Two VCFs detected · Wild type “@0” vs. test sample “@1”."
  ],
  [
   "🧬 单材料直比参考基因组：以参考基因组作为野生型对照 vs「⁂」",
   "Single sample vs. reference · Reference as WT control vs. “@0”"
  ],
  [
   "🧪 无亲本单混池 MutMap (vs Reference)：参考基因组虚拟亲本 vs「⁂」（默认开启 EMS G→A/C→T 降噪与背景失配检测）",
   "Single-bulk MutMap · Virtual parent vs. “@0” (EMS filtering and background checks enabled by default)"
  ],
  [
   "检测到单样本 VCF（⁂），已自动切换为「待测材料 vs 参考基因组」对比；若需绘制无亲本 SNP-index 图，可勾选上方「无亲本单混池 MutMap」",
   "Single-sample VCF (@0). Comparing with the reference. Select single-bulk MutMap for an SNP-index plot."
  ],
  [
   "检测到样本名「⁂」与「⁂」均为混池，已自动推荐 MutMap+ 双混池 (ΔSNP-index) 模式。",
   "“@0” and “@1” both appear to be bulks. MutMap+ (ΔSNP-index) is recommended."
  ],
  [
   "已按染色体自动匹配本机参考基因组：⁂（含 GFF3 注释与引物序列支持）。",
   "Matched local reference by chromosome · @0 (GFF3 annotations and primer support)."
  ],
  [
   "已自动补齐配套参考基因组 FASTA：⁂。",
   "Matching reference FASTA selected · @0."
  ],
  [
   "未找到参考基因组配置：⁂",
   "Reference configuration missing · @0"
  ],
  [
   "正在下载 ⁂：⁂ MB / 约 ⁂ MB…",
   "Downloading @0 · @1 MB of ~@2 MB…"
  ],
  [
   "下载 ⁂ 失败（退出码 ⁂）：⁂",
   "Download failed for @0 (exit @1) · @2"
  ],
  [
   "下载的 ⁂ 文件异常偏小或为空，请稍后重试。",
   "The @0 file is empty or smaller than expected. Try again later."
  ],
  [
   "压缩包中未找到目标注释文件：⁂",
   "Annotation file missing from archive · @0"
  ],
  [
   "不支持的压缩格式：⁂",
   "Unsupported archive format · @0"
  ],
  [
   "硬件非常充裕（⁂ GB 内存 / WSL2 可用约 ⁂ GB，⁂ 剩余 ⁂ GB），可直接在首页双卡槽一键跑完 20–50 GB 双端 FASTQ 到最终定位图（建议线程 ⁂，排序内存 ⁂）。",
   "@0 GB RAM (~@1 GB in WSL2), @2 has @3 GB free. For 20–50 GB of paired reads, suggested settings are @4 threads and @5 sort memory."
  ],
  [
   "支持在本机运行水稻/拟南芥等中小基因组 FASTQ 比对（WSL2 默认约 ⁂ GB 内存，最佳数据盘剩余 ⁂ GB）；工作台会自动启用低内存防爆排序（⁂），建议分析期间关闭 Chrome 多标签页与大型软件，并优先使用 minibwa 比对器。",
   "Small and medium genomes are supported (~@0 GB in WSL2, @1 GB free). Low-memory sorting (@2) is enabled. Close large applications and consider minibwa."
  ],
  [
   "当前内存（⁂ GB）或可用空间（⁂ GB）处于临界边缘，适合拟南芥或 ≤15 GB 的轻量化数据；若水稻双样本 Clean Data 超过 30 GB，建议用工作台生成 Linux 服务器脚本包跑出 VCF 后再导回本机出图。",
   "Resources are limited (@0 GB RAM, @1 GB free). Use smaller datasets (≤15 GB). For rice datasets over 30 GB, generate a server script and import the VCF."
  ],
  [
   "物理内存仅 ⁂ GB（建议 ≥16 GB）",
   "Only @0 GB RAM (≥16 GB suggested)"
  ],
  [
   "最大分区剩余空间仅 ⁂ GB（建议 ≥80 GB）",
   "Only @0 GB free on the largest partition (≥80 GB suggested)"
  ],
  [
   "因⁂，不建议直接在本机运行全基因组 FASTQ 比对。最佳方案：直接向测序公司索取 VCF 文件导入本机 10 秒出图，或使用本工作台一键生成「Linux 服务器上游脚本包」在实验室服务器跑出 VCF 后导回。",
   "Local FASTQ alignment is discouraged because @0. Import a VCF or generate one using the Linux script bundle on a server."
  ],
  [
   "本机大内存（⁂ GB）与大硬盘（⁂ GB）可胜任玉米全基因组 FASTQ 本机比对；六倍体小麦（~14.5 Gb）数据量动辄数百 GB，仍推荐导出服务器脚本包在集群运行后将 VCF 导回本机可视化。",
   "With @0 GB RAM and @1 GB disk space, maize alignment is supported. Use a server for hexaploid wheat and import the resulting VCF."
  ],
  [
   "物理内存 ⁂ GB 与硬盘 ⁂ GB 具备运行玉米的基础条件，但当前 WSL2 限额约 ⁂ GB；如需在本机跑玉米 FASTQ，建议在 %USERPROFILE%\\.wslconfig 中设置 memory=22GB 后重启 WSL2；小麦仍推荐走服务器脚本。",
   "@0 GB RAM and @1 GB storage available. WSL2 is limited to ~@2 GB. For maize, consider setting memory=22GB in .wslconfig and restarting WSL2. Use a server for wheat."
  ],
  [
   "C 盘仅剩 ⁂ GB（系统盘偏紧），已启用自动避让保护",
   "Drive C has only @0 GB free. Alternative storage enabled."
  ],
  [
   "请勿将软件解压到桌面/C 盘或把原始 FASTQ 拷贝至 C 盘；工作台安装 WSL2 与运行大体积比对排序时，将自动把缓存重定向至剩余空间最大的 ⁂ 盘（剩余 ⁂ GB），确保 C 盘安全。",
   "Avoid placing large files on C. WSL2 and sorting caches will use @0 (@1 GB free)."
  ],
  [
   "C 盘仅剩 ⁂ GB 且无其他大容量分区",
   "Drive C has only @0 GB free and no larger alternative is available."
  ],
  [
   "C 盘剩余 ⁂ GB，建议将测序数据与基因组放在非 C 盘",
   "Drive C has @0 GB free. Store reads and references on another drive."
  ],
  [
   "推荐把参考基因组库与 FASTQ 原始数据统一存放在 ⁂ 盘（当前剩余 ⁂ GB），避免系统盘变慢。",
   "Use @0 (@1 GB free) for references and reads."
  ],
  [
   "已检测到充裕的数据工作盘：⁂（剩余 ⁂ GB）",
   "Recommended data drive · @0 (@1 GB free)"
  ],
  [
   "跑一组 40–50 GB 水稻双端 Clean Data 约需 80–110 GB 峰值排序与 BAM 空间，⁂ 盘完全胜任；大文件请务必点击首页「📂 选择文件（秒加载）」实现 0.1 秒零拷贝直挂。",
   "A 40–50 GB paired-end rice dataset can require 80–110 GB for sorting and BAM files. Use @0 and select files by path to avoid copying."
  ],
  [
   "当前所有硬盘分区最大剩余仅 ⁂ GB（不足以容纳全基因组 FASTQ 临时排序文件）",
   "The largest free area is @0 GB, insufficient for alignment and sorting."
  ],
  [
   "物理内存 ⁂ GB：推荐主打「VCF 定位模式」",
   "@0 GB RAM · VCF mode recommended"
  ],
  [
   "物理内存 ⁂ GB（WSL2 默认可用约 ⁂ GB）：建议开启低内存护航",
   "@0 GB RAM (~@1 GB in WSL2) · Low-memory mode recommended"
  ],
  [
   "内存充裕：⁂ GB 物理内存（WSL2 约 ⁂ GB，⁂）",
   "Available resources · @0 GB RAM (~@1 GB in WSL2, @2)"
  ],
  [
   "检测到 ⁂ 个逻辑核。默认按 WSL2 运行时资源自动分配，空间和内存充足时可并行处理两个样本。",
   "@0 logical cores detected. Automatic allocation can process two samples concurrently when sufficient memory and storage are available."
  ],
  [
   "小贴士：当前工作台位于 C 盘，长期使用可整体移至 ⁂ 盘",
   "The workspace is on C. Consider moving it to @0."
  ],
  [
   "便携版支持绿色免安装任意移动，将整个文件夹剪切到 ⁂\\PhenoBSA 后直接双击 PhenoBSA.exe 即可继续使用（历史任务与设置不丢失）。",
   "Move the entire folder to @0\\PhenoBSA and open PhenoBSA.exe to retain run history and settings."
  ],
  [
   "CPU 核心 : ⁂ 逻辑核（推荐比对线程: ⁂）",
   "CPU · @0 logical cores (suggested alignment threads · @1)"
  ],
  [
   "物理内存 : ⁂ GB（当前可用 ⁂ GB；WSL2 预计可用约 ⁂ GB）",
   "RAM · @0 GB (@1 GB free, ~@2 GB available in WSL2)"
  ],
  [
   "- ⁂ 剩余 ⁂ GB / 总计 ⁂ GB（已用 ⁂%）⁂",
   "- @0 · @1 GB free of @2 GB (@3% used)@4"
  ],
  [
   "综合评估 : ⁂",
   "Assessment · @0"
  ],
  [
   "本机硬件体检失败：⁂",
   "System check failed. @0"
  ],
  [
   "准备示例数据失败：⁂",
   "Unable to prepare example data. @0"
  ],
  [
   "接收附件失败：⁂",
   "Could not receive file. @0"
  ],
  [
   "找不到指定 VCF 文件：⁂",
   "VCF not found · @0"
  ],
  [
   "解析 VCF 失败：⁂",
   "VCF parsing failed. @0"
  ],
  [
   "VCF 文件不存在：⁂",
   "VCF file does not exist · @0"
  ],
  [
   "双独立 VCF 模式下必须提供有效的野生型对照 VCF 文件：⁂",
   "Two-file mode requires a valid wild-type VCF · @0"
  ],
  [
   "GFF3/GTF 文件不存在：⁂",
   "GFF3/GTF file not found · @0"
  ],
  [
   "参考基因组 FASTA 文件不存在：⁂",
   "Reference FASTA not found · @0"
  ],
  [
   "引物设计失败：⁂",
   "Primer design failed. @0"
  ],
  [
   "FASTQ 体检失败：⁂",
   "FASTQ check failed. @0"
  ],
  [
   "生成上游脚本失败：⁂",
   "Could not generate read processing scripts. @0"
  ],
  [
   "已检测到 WSL2 (⁂)，但缺少 samtools / bcftools / 比对器",
   "WSL2 detected (@0). Missing samtools, bcftools or an aligner."
  ],
  [
   "本机尚未检测到完整的 WSL2 与上游生信工具链（⁂）。请先点击“一键自动配置本机环境”或“生成上游流程脚本包”。",
   "Incomplete WSL2 environment (@0). Set up the local environment or generate a script bundle."
  ],
  [
   "⁂ 文件不存在：⁂",
   "@0 file not found · @1"
  ],
  [
   "启动下载失败：⁂",
   "Could not start download. @0"
  ],
  [
   "设置存储目录失败：⁂",
   "Unable to set the storage directory. @0"
  ],
  [
   "导入自定义克隆基因库失败：⁂",
   "Custom gene import failed. @0"
  ],
  [
   "PhenoBSA v⁂ Ready (Bilingual EN / 中文)",
   "PhenoBSA v@0 ready (EN / ZH)"
  ],
  [
   "找不到自定义克隆基因表：⁂",
   "Custom gene table not found · @0"
  ],
  [
   "[⁂/⁂] 正在同步 ⁂…",
   "[@0/@1] Synchronizing @2…"
  ],
  [
   "（⁂ 项镜像超时已跳过）",
   "(@0 mirrors timed out and were skipped)"
  ],
  [
   "在线同步完成（⁂），已收录 ⁂ 个五大物种克隆/经典基因⁂！",
   "Update complete (@0) · @1 indexed genes across five species@2."
  ],
  [
   "在线同步失败：⁂",
   "Online update failed. @0"
  ],
  [
   "高 SNP-index (⁂)",
   "High SNP-index (@0)"
  ],
  [
   "WT ⁂ → 材料 ⁂",
   "WT @0 → test sample @1"
  ],
  [
   "[基因型-表型绘图] 非致命警告：⁂",
   "[Genotype–phenotype plots] Warning · @0"
  ],
  [
   "找不到参考基因组 FASTA 文件：⁂",
   "Reference FASTA not found · @0"
  ],
  [
   "参考基因组中未找到染色体/Contig：⁂",
   "Chromosome or contig missing from reference · @0"
  ],
  [
   "分析进程异常退出（退出码 ⁂），请查看详细日志。",
   "Analysis exited unexpectedly (code @0). See the run log."
  ],
  [
   "[多核极速加速] 检测到 WSL2 宿主机 ⁂ 盘剩余 ⁂ GB（预计安全余量 ⁂ GB），将复核 Linux /tmp 可用空间后选择排序目录。",
   "[Performance] WSL2 host drive @0 has @1 GB free (target @2 GB). Checking Linux /tmp before choosing a sort directory."
  ],
  [
   "[空间保护] WSL2 宿主机 ⁂ 盘剩余 ⁂ GB（低于安全阈值 ⁂ GB），排序临时块保留在数据工作盘以策安全。",
   "[Storage] WSL2 host drive @0 has @1 GB free (below @2 GB). Sort files will remain on the data drive."
  ],
  [
   "[工作盘指定 · 空间提醒] 已按您指定将上游大文件工作目录设为 ⁂（⁂ 剩余 ⁂ GB，低于推荐安全余量 ⁂ GB，请留意磁盘剩余空间）；完成后将自动回传标准 VCF！",
   "[Storage warning] Selected @0 on @1 (@2 GB free, below @3 GB recommended). Monitor free space. The final VCF will be copied back."
  ],
  [
   "[工作盘指定] 已按您指定将上游大文件工作目录设为 ⁂（⁂ 剩余 ⁂ GB），完成后将自动把标准 VCF 回传到任务目录！",
   "[Storage] Working directory @0 on @1 (@2 GB free). The final VCF will be copied to the run directory."
  ],
  [
   "[空间保护] 当前 ⁂ 仅剩 ⁂ GB（输入数据总计 ⁂ GB，排序与 BAM 需要充裕临时空间），已自动将上游大文件工作目录切换至 ⁂（所在盘剩余 ⁂ GB），完成后将自动把标准 VCF 回传到任务目录！",
   "[Storage] @0 has @1 GB free for @2 GB of input. Using @3 (@4 GB free) for sorting and BAM files. The final VCF will be copied back."
  ],
  [
   "已检测到 WSL2 (⁂) 及完整生信工具链，可直接在工作台一键端到端运行！",
   "WSL2 (@0) and analysis tools are ready for a local run."
  ],
  [
   "找不到 FASTQ 文件：⁂",
   "FASTQ not found · @0"
  ],
  [
   "文件 ⁂ 不符合标准 FASTQ 4 行格式（首字符应为 @ / +）。",
   "Invalid four-line FASTQ record in @0. Check the @ and + markers."
  ],
  [
   "文件 ⁂ 中序列长度与质量值长度不一致。",
   "Sequence and quality lengths differ in @0."
  ],
  [
   "FASTQ 文件为空：⁂",
   "Empty FASTQ file · @0"
  ],
  [
   "前 ⁂ 条双端序列名称严格匹配，R1 均长 ⁂ bp，R2 均长 ⁂ bp。",
   "First @0 pairs match. Mean R1 and R2 lengths are @1 bp and @2 bp."
  ],
  [
   "碱基质量优良（抽检 Q30: R1 ⁂% / R2 ⁂%）",
   "High base quality (sampled Q30 · R1 @0% / R2 @1%)"
  ],
  [
   "Q20 达 ⁂%，N 碱基 ⁂%，GC 含量约 ⁂%。",
   "Q20 @0% · N @1% · GC ~@2%."
  ],
  [
   "碱基质量中等（最低 Q30 ⁂%）",
   "Intermediate base quality (minimum Q30 @0%)"
  ],
  [
   "检测到偏低质量碱基（最低 Q30 ⁂%）",
   "Low base quality (minimum Q30 @0%)"
  ],
  [
   "Clean Data 复核警告：仍检出约 ⁂% 接头残留",
   "Clean read warning · ~@0% residual adapters"
  ],
  [
   "接头残留极低（⁂%），但质量或 N 比例略偏临界，建议开启 fastp 复检以保证变异检出精度。",
   "Residual adapters are low (@0%), but quality or N content is borderline. Consider fastp QC."
  ],
  [
   "Clean Data 核验通过（接头残留 ⁂% < 0.5%）",
   "Clean reads passed validation (residual adapters @0% < 0.5%)"
  ],
  [
   "检测到测序接头特征（约 ⁂% reads 含常见接头片段）",
   "Adapter fragments detected in ~@0% of reads"
  ],
  [
   "找不到 VCF 文件：⁂",
   "VCF not found · @0"
  ],
  [
   "检测到单样本 VCF（⁂）",
   "Single-sample VCF detected (@0)"
  ],
  [
   "样本列数量不足（当前 ⁂ 列）",
   "Too few sample columns (@0 present)"
  ],
  [
   "标准双样本 VCF（⁂ / ⁂）",
   "Two-sample VCF (@0 / @1)"
  ],
  [
   "检测到多样本 VCF（共 ⁂ 个样本）",
   "Multisample VCF detected (@0 samples)"
  ],
  [
   "缺少必需 FORMAT 字段：⁂",
   "Required FORMAT fields missing · @0"
  ],
  [
   "抽检前 ⁂ 条记录：SNP ⁂ 条，INDEL ⁂ 条",
   "First @0 records · @1 SNPs, @2 indels"
  ],
  [
   "，多等位 ⁂ 条（运行时将自动过滤）",
   ", @0 multiallelic sites (excluded during analysis)"
  ],
  [
   "已读取 ⁂ 条染色体/Contig 长度信息",
   "Lengths available for @0 chromosomes / contigs"
  ],
  [
   "表头总长度约 ⁂ bp，可直接用于曼哈顿图与候选区间坐标定位。",
   "Total header length ~@0 bp. These lengths will be used for plots and candidate intervals."
  ],
  [
   "输入 VCF 仅包含 ⁂ 个样本列，至少需要 2 列。",
   "Input VCF has @0 sample columns. At least two are required."
  ],
  [
   "样本列索引超出范围：共 ⁂ 个样本，请求索引 (⁂, ⁂)。",
   "Sample index out of range · @0 samples, requested (@1, @2)."
  ],
  [
   "输入已是标准双样本 VCF（⁂ -> ⁂），直接使用原文件。",
   "Two-sample VCF already in the correct order (@0 → @1). Using the input file."
  ],
  [
   "已从 ⁂ 个样本中流式抽取并重排为标准双样本 VCF：[⁂]（亲本/WT池）+ [⁂]（突变体池），共 ⁂ 条变异记录。",
   "Extracted two columns from @0 samples · [@1] (parent / WT bulk) + [@2] (mutant bulk), @3 variants."
  ],
  [
   "检测到全基因组有 ⁂% 的变异位点呈纯合固定 ALT（SNP-index ≥ 0.95，⁂/⁂）：强烈提示待测材料与参考基因组存在显著品种/亚系背景差异！单混池无亲本定位易出现全图基线抬高与假阳性峰，强烈建议补充真实野生型亲本（或同背景另一突变池）以扣除背景多态性。",
   "@0% of variants appear fixed for ALT (SNP-index ≥ 0.95, @1/@2). A background mismatch with the reference can elevate the baseline and produce spurious peaks. Consider including a matched parent or bulk."
  ],
  [
   "（已启用 EMS 特征过滤，剔除非 G>A/C>T 位点 ⁂ 条）",
   "(EMS filter excluded @0 sites other than G>A/C>T)"
  ],
  [
   "[无亲本单混池模式] 已基于参考基因组合成虚拟亲本列 [REF_PARENT (0/0)] + 突变池 [⁂]，保留 ⁂ / ⁂ 条记录⁂；全基因组固定 ALT (≥0.95) 占比 ⁂%。",
   "[Single bulk] Virtual parent [REF_PARENT (0/0)] + mutant bulk [@0]. Retained @1 of @2 records@3. Fixed ALT fraction (≥0.95) · @4%."
  ],
  [
   "[上游 WSL2] 执行命令: ⁂",
   "[WSL2] Command · @0"
  ],
  [
   "WSL2 上游流程执行失败（退出码 ⁂），请检查上方详细诊断日志。",
   "WSL2 pipeline failed (exit @0). See the diagnostic log."
  ],
  [
   "上游运行完成但未找到产出 VCF：⁂",
   "Pipeline completed but the VCF was not found · @0"
  ],
  [
   "[空间保护] 已将最终标准 VCF 回传归档至：⁂（中间 BAM 保留于 ⁂ 便于断点续跑）",
   "[Storage] Final VCF copied to @0 (BAM retained in @1 for resuming)."
  ],
  [
   "[上游 WSL2] 已产出单材料 VCF，将以参考基因组作为野生型对照进入差异位点与表型关联分析：⁂",
   "[WSL2] Single-sample VCF ready. Comparing with the reference for variant and trait analysis · @0"
  ],
  [
   "[上游 WSL2] 已产出单混池 VCF（无亲本模式），即将合成参考亲本并进入下游定位：⁂",
   "[WSL2] Single-bulk VCF ready. Creating a reference parent for mapping · @0"
  ],
  [
   "[上游 WSL2] 已产出标准双样本 VCF，开始无缝衔接下游全可视化分析：⁂",
   "[WSL2] Two-sample VCF ready. Starting downstream analysis · @0"
  ],
  [
   "[基因型-表型克隆库关联] 完成：命中 ⁂ 个已克隆/性状基因（S/A 级高关联 ⁂ 个，覆盖 ⁂ 个农艺表型大类）。",
   "[Genotype–phenotype] Matched @0 characterized genes (@1 tier S/A records across @2 trait categories)."
  ],
  [
   "[基因型-表型克隆库关联] 非致命警告：⁂",
   "[Genotype–phenotype] Warning · @0"
  ],
  [
   "[预处理] ⁂",
   "[Preprocessing] @0"
  ],
  [
   "[背景预警] ⁂",
   "[Background warning] @0"
  ],
  [
   "本次采用无亲本单混池 MutMap (vs Reference) 模式（EMS 过滤: ⁂，全基因组固定 ALT 占比 ⁂%）。",
   "Single-bulk MutMap with reference parent (EMS filter @0, fixed ALT fraction @1%)."
  ],
  [
   "[染色体 SNP 系数统计] 完成：共统计 ⁂ 条染色体、⁂ 个位点（≥p95: ⁂，≥p99: ⁂），已导出 chrom_snp_index_summary.csv 与 snp_index_sites_by_chrom.csv。",
   "[Chromosome summary] @0 chromosomes and @1 sites (≥p95 · @2, ≥p99 · @3). Exported chrom_snp_index_summary.csv and snp_index_sites_by_chrom.csv."
  ],
  [
   "[染色体 SNP 系数统计] 非致命警告：⁂",
   "[Chromosome summary] Warning · @0"
  ],
  [
   "[多算法交叉验证] 完成：SNP-index 区间 ⁂ 个，G'-value 区间 ⁂ 个，ED⁴ 区间 ⁂ 个，三算法高置信共识区 ⁂ 个。",
   "[Method comparison] Intervals · SNP-index @0, G′ @1, ED⁴ @2, supported by all three @3."
  ],
  [
   "[多算法交叉验证] 跳过或出现非致命警告：⁂",
   "[Method comparison] Skipped or warning · @0"
  ],
  [
   "已获得授权！电脑将在 ⁂ 秒后重启并自动进入 UEFI/BIOS 设置界面。",
   "Authorized. Restarting in @0 seconds to open UEFI / BIOS."
  ],
  [
   "[下载] 正在通过⁂获取 ⁂（支持断点续传）…",
   "[Download] Getting @1 from the @0 (resumable)…"
  ],
  [
   "[下载完成] ⁂ (⁂ MB)",
   "[Download complete] @0 (@1 MB)"
  ],
  [
   "下载 ⁂ 失败（退出码 ⁂），请检查网络连接后重试。",
   "Download failed for @0 (exit @1). Check the connection and retry."
  ],
  [
   "本机已就绪 WSL2 (⁂) 与完整生信工具链，无需重复安装！",
   "WSL2 (@0) and all tools are already installed."
  ],
  [
   "[前置检测拦截] 检测到主板 BIOS 硬件虚拟化尚未开启（建议开启项：⁂）。",
   "[Precheck] CPU virtualization disabled. Suggested setting · @0."
  ],
  [
   "检测到本机主板 BIOS/UEFI 尚未开启 CPU 硬件虚拟化（⁂）。Windows 软件无法直接修改主板固件开关：请点击下方「重启并直接进入 UEFI/BIOS 设置」按钮，找到并开启 ⁂（设为 Enabled）后按 F10 保存退出，回到桌面后再次点击「一键自动配置」即可完成安装。",
   "CPU virtualization is disabled (@0). Windows cannot change firmware settings. Restart into UEFI / BIOS, enable @1, press F10 to save and exit, then resume setup."
  ],
  [
   "[选盘策略] 已自动选定 ⁂（剩余空间 ⁂ GB，保护 C 盘不被占满）",
   "[Storage] Selected @0 (@1 GB free) to conserve space on drive C."
  ],
  [
   "[提示] 预缓存 Ubuntu 可在重启后继续：⁂",
   "[Note] Ubuntu download can resume after restart · @0"
  ],
  [
   "正在准备 Ubuntu 24.04 LTS（安装路径：⁂）…",
   "Preparing Ubuntu 24.04 LTS in @0…"
  ],
  [
   "[极速复用] 检测到本地缓存镜像，跳过下载：⁂",
   "[Cache] Using a local image · @0"
  ],
  [
   "正在导入 Ubuntu 24.04 LTS 至 ⁂（约 15–30 秒）…",
   "Importing Ubuntu 24.04 LTS to @0 (~15–30 s)…"
  ],
  [
   "检测到已有 WSL 发行版「⁂」，直接复用！",
   "Using existing WSL distribution “@0”."
  ],
  [
   "[复用] 复用现有 WSL 发行版：⁂",
   "[Reuse] Existing WSL distribution · @0"
  ],
  [
   "[提示] 宿主机预下载 Miniforge3 未完成，将由 Linux 内自动下载：⁂",
   "[Note] Host download incomplete. Downloading Miniforge3 from Linux · @0"
  ],
  [
   "缺少安装脚本：⁂",
   "Missing installation script · @0"
  ],
  [
   "生信工具链安装未完成（退出码 ⁂），请展开下方日志查看详情或点击重试。",
   "Tool installation incomplete (exit @0). Expand the log for details or retry."
  ],
  [
   "WSL2 (⁂) 已就绪，已检测到 fastp、比对器、samtools、bcftools 和 tabix。",
   "WSL2 (@0) ready. Detected fastp, aligner, samtools, bcftools and tabix."
  ],
  [
   "自动配置中断：⁂",
   "Setup interrupted · @0"
  ],
  [
   "[完成] ⁂",
   "[Complete] @0"
  ],
  [
   "检查输入、线程和内存预算，⁂",
   "Checking input, threads and available memory · @0"
  ],
  [
   "⁂ 准备参考基因组索引",
   "@0 Preparing reference index"
  ],
  [
   "[索引复用] 已核验 ⁂ 索引",
   "[Reuse] Verified @0 index"
  ],
  [
   "[调度] CPU ⁂ · 可用 ⁂ MiB · ⁂ 路样本 · 每路比对 ⁂ 线程 · 排序 ⁂ · fastp 流式 ⁂ · 排序目录 ⁂",
   "[Resources] CPU @0 · @1 MiB available · @2 simultaneous samples · @3 alignment threads per sample · Sort @4 · fastp streaming @5 · Sort directory @6"
  ],
  [
   "[Clean Data 直连 / fastp 关闭] ⁂ 直接读取双端 FASTQ",
   "[fastp disabled] @0 reading paired-end FASTQ directly"
  ],
  [
   "⁂ 使用 ⁂ 比对、排序、去重并同步建索引",
   "@0 Aligning with @1, sorting, removing duplicates and indexing"
  ],
  [
   "⁂ 质控后通过管道送入比对器，不写中间 FASTQ",
   "@0 Streaming QC output to the aligner without intermediate FASTQ files"
  ],
  [
   "⁂ 分步质控，保留清洗后的 FASTQ",
   "@0 Running QC and saving trimmed FASTQ files"
  ],
  [
   "[比对进度] ⁂",
   "[Alignment progress] @0"
  ],
  [
   "[完成] ⁂ 比对与质控用时 ⁂ 秒，⁂",
   "[Complete] @0 alignment and QC took @1 s · @2"
  ],
  [
   "[计时] 质控与比对阶段共 ⁂ 秒",
   "[Time] QC and alignment · @0 s"
  ],
  [
   "⁂ 执行变异检测",
   "@0 Calling variants"
  ],
  [
   "[变异检测] ⁂ 条序列，⁂ 路并行",
   "[Variant calling] @0 sequences, @1 parallel jobs"
  ],
  [
   "[变异检测进度] ⁂ 完成",
   "[Variant calling] @0 complete"
  ],
  [
   "⁂ 上游完成，共 ⁂ 秒",
   "@0 processing complete in @1 s"
  ],
  [
   "样本顺序 ⁂",
   "Sample order · @0"
  ],
  [
   "[续跑跳过] ⁂ 的比对输入和完整性检查通过",
   "[Resume] @0 inputs and alignment verified"
  ],
  [
   "[续跑跳过] ⁂ 已完成清洗",
   "[Resume] @0 already trimmed"
  ],
  [
   "[单样本] 仅处理 ⁂",
   "[Single sample] Processing @0 only"
  ],
  [
   "[复用] 跳过 ⁂ 比对",
   "[Reuse] Skipping @0 alignment"
  ],
  [
   "[ERROR] 缺少 ⁂，请检查 ⁂ 环境",
   "[ERROR] Missing @0. Check the @1 environment."
  ],
  [
   "[ERROR] 文件不存在、不可读或为空 ⁂",
   "[ERROR] File missing, empty or unreadable · @0"
  ],
  [
   "[ERROR] 上游处理失败，退出码 ⁂，行号 ⁂",
   "[ERROR] Pipeline failed · Exit @0 at line @1"
  ],
  [
   "[ERROR] ⁂ 输入不完整或双端不匹配，请检查 R1/R2。",
   "[ERROR] @0 input incomplete or unpaired. Check R1/R2."
  ],
  [
   "[ERROR] ⁂ 未得到有效的成对比对记录，请检查数据、参考序列和质控报告。",
   "[ERROR] @0 has no valid read pairs. Check input, reference and QC report."
  ],
  [
   "选择 ⁂ 文件",
   "Select @0 file"
  ],
  [
   "⁂ 基因型",
   "@0 genotype"
  ],
  [
   "⁂ · 别名: ⁂",
   "@0 · Aliases · @1"
  ],
  [
   "第 ⁂ / ⁂ 页",
   "Page @0 of @1"
  ],
  [
   "未检测到 Conda，正在自动安装轻量 Miniforge3 到 ⁂ ...",
   "Conda unavailable. Installing Miniforge3 in @0…"
  ],
  [
   "[2/3] 创建/更新生信环境: ⁂ ...",
   "[2/3] Creating or updating the @0 environment…"
  ],
  [
   "[完成] 上游环境 ⁂ 已就绪！现在可在 MutMap Studio 点击「重新检测环境」并一键端到端运行。",
   "[Complete] Environment @0 ready. Select “Check environment” to enable local runs."
  ],
  [
   "⁂ · 组装 ⁂",
   "@0 · Assembly @1"
  ],
  [
   "⁂ (抽检中位深度 ~⁂×)",
   "@0 (median depth ~@1×)"
  ],
  [
   "抽检前 ⁂ 条记录：SNP ⁂ 条，INDEL ⁂ 条。",
   "First @0 records · @1 SNPs, @2 indels."
  ],
  [
   "抽检前 ⁂ 条记录：SNP ⁂ 条，INDEL ⁂ 条，多等位 ⁂ 条（运行时将自动过滤）。",
   "First @0 records · @1 SNPs, @2 indels, @3 multiallelic (excluded)."
  ],
  [
   "⁂（不含⁂）",
   "@0 (excluding @1)"
  ],
  [
   "检测到 ⁂ 列样本，支持直接开展材料对比突变与受累基因分析。",
   "@0 sample columns detected. Variant and gene comparisons are available."
  ],
  [
   "参考碱基校验一致 (⁂)",
   "Reference base matches (@0)"
  ],
  [
   "（⁂）",
   " (@0)"
  ],
  [
   "⁂_材料对比",
   "@0_Comparison"
  ],
  [
   "材料对比 - ⁂",
   "Comparison - @0"
  ],
  [
   "最近已完成：⁂",
   "Latest completed run · @0"
  ],
  [
   "INDEL=⁂ · EMS=⁂",
   "Indels = @0 · EMS = @1"
  ]
 ],
 "rich": {
  "express-hero-desc": "Use paired-end reads or a VCF file to investigate <strong>candidate genes, sequence variants and associated traits</strong>.",
  "home-tip-report": "When enabled, the interactive report is saved as a standalone <code>report.html</code> file for offline viewing.",
  "up-clean-banner": "<div><strong>Clean Data</strong> · Adapter trimming with <code>fastp</code> is off by default. Check R1/R2 quality before alignment.</div>",
  "express-common-hint": "Joint VCF / FASTA / GFF3",
  "legal-compliance-note": "<strong>Database terms</strong> · Third-party database terms apply independently of the software license. The bundled Oryzabase / RAP-DB indexes are for <strong>nonprofit academic research</strong>. For commercial breeding or services, obtain permission from the data providers or use a custom gene table. See <code>LICENSE</code> and <code>THIRD_PARTY_LICENSES.md</code> for details."
 },
 "script": [
  [
   "PhenoBSA · 标准化 BSA-seq Clean Data 直连比对流水线（跳过 fastp，支持断点续跑）",
   "PhenoBSA · Resumable BSA-seq alignment of clean reads without fastp"
  ],
  [
   "若国内清华镜像可达且尚未配置自定义源，则启用清华 conda-forge / bioconda 加速",
   "Use the Tsinghua mirror when reachable and no custom channels are configured"
  ],
  [
   "PhenoBSA · 标准化 BSA-seq Clean Data（含 fastp 复检清洗）流水线",
   "PhenoBSA · BSA-seq analysis of clean reads with additional fastp trimming"
  ],
  [
   "输出 BAM、索引、质控报告与保留 GT:AD:ADF:ADR 的 VCF。使用 bash 运行。",
   "Run with bash. Outputs include BAM, indexes, QC reports and VCF with GT:AD:ADF:ADR."
  ],
  [
   "PhenoBSA · 标准化 BSA-seq Raw Data 上游处理流水线（支持断点续跑）",
   "PhenoBSA · Resumable BSA-seq raw read processing"
  ],
  [
   " 已就绪！现在可在 MutMap Studio 点击「重新检测环境」并一键端到端运行。",
   " ready. Select Check environment to enable local runs."
  ],
  [
   "上游生信工具链一键配置脚本（适用于 Linux 服务器 / WSL2 Ubuntu）",
   "Tool setup for a Linux server or WSL2 Ubuntu"
  ],
  [
   "Raw Data（原始下机双端 FASTQ，启用 fastp 自动去接头与滑窗质控）",
   "Raw paired-end FASTQ (fastp adapter trimming and sliding-window QC)"
  ],
  [
   "检测到清华 Bioconda 镜像高速可用，写入 ~/.condarc 加速装包",
   "Configuring the Tsinghua Bioconda mirror in ~/.condarc"
  ],
  [
   "无亲本单混池 MutMap (Mutant Bulk vs Reference)",
   "Single-bulk MutMap (mutant bulk vs. reference)"
  ],
  [
   "Clean Data（已开启 fastp 复检清洗，确保彻底无接头与低质量末端）",
   "Clean reads (additional fastp trimming enabled)"
  ],
  [
   "单材料直比参考基因组 (Material vs Reference)",
   "Sample vs. reference"
  ],
  [
   "Clean Data（跳过 fastp 去接头，直连参考基因组比对）",
   "Clean reads (align without fastp)"
  ],
  [
   "未检测到 Conda，正在自动安装轻量 Miniforge3 到",
   "Conda missing. Installing Miniforge3 in"
  ],
  [
   "Raw Data（已手动关闭 fastp，直连参考基因组比对）",
   "Raw reads (fastp disabled, align directly)"
  ],
  [
   "[索引] 可用内存较少，使用 minibwa 低内存建索引。",
   "[Index] Low RAM. Using low-memory minibwa indexing."
  ],
  [
   "极速复用野生型 BAM + F2 突变池（跳过 WT 比对）",
   "Reuse WT BAM + F2 bulk (skip WT alignment)"
  ],
  [
   "未得到有效的成对比对记录，请检查数据、参考序列和质控报告。",
   "has no valid paired alignments. Check reads, reference and QC report."
  ],
  [
   "复用 BAM 与参考序列字典不一致。请核对参考基因组版本。",
   "BAM dictionary differs from the reference. Check the assembly."
  ],
  [
   "检测到本地预下载缓存，直接离线安装 Miniforge3",
   "Installing Miniforge3 from the local cache"
  ],
  [
   "[Clean Data 直连 / fastp 关闭]",
   "[fastp disabled]"
  ],
  [
   "正在核对复用 BAM 的染色体名称、顺序、长度和索引",
   "Checking chromosome names, order, lengths and index of the reused BAM"
  ],
  [
   "另一任务正在使用此输出目录，请更换目录或稍后重试。",
   "Output directory in use. Select another directory or retry later."
  ],
  [
   " 质控后通过管道送入比对器，不写中间 FASTQ",
   " stream QC output to the aligner without intermediate FASTQ files"
  ],
  [
   "MutMap+ / QTL-seq (双混池)",
   "MutMap+ / QTL-seq (two bulks)"
  ],
  [
   "输入不完整或双端不匹配，请检查 R1/R2。",
   "input incomplete or unpaired. Check R1/R2."
  ],
  [
   "检查基础工具与 Conda / Mamba",
   "Checking prerequisites and Conda / Mamba"
  ],
  [
   "标准 MutMap (亲本 vs 突变池)",
   "Standard MutMap (parent vs. mutant bulk)"
  ],
  [
   " 分步质控，保留清洗后的 FASTQ",
   " run QC and save trimmed FASTQ files"
  ],
  [
   " 比对、排序、去重并同步建索引",
   " for alignment, sorting, duplicate removal and indexing"
  ],
  [
   " 的比对输入和完整性检查通过",
   " inputs and alignment verified"
  ],
  [
   "材料 vs 野生型比较基因组",
   "Sample vs. wild type"
  ],
  [
   "检查输入、线程和内存预算，",
   "Checking input, threads and memory · "
  ],
  [
   "[计时] 质控与比对阶段共",
   "[Time] QC and alignment took"
  ],
  [
   "文件不存在、不可读或为空",
   "File missing, empty or unreadable"
  ],
  [
   "直接读取双端 FASTQ",
   "read paired-end FASTQ directly"
  ],
  [
   "VCF 与输入及参数匹配",
   "VCF matches inputs and parameters"
  ],
  [
   "上游处理失败，退出码 ",
   "Processing failed with exit code "
  ],
  [
   "[索引复用] 已核验",
   "[Reuse] Verified"
  ],
  [
   "验证核心上游工具版本",
   "Checking tool versions"
  ],
  [
   "准备参考基因组索引",
   "Preparing reference index"
  ],
  [
   "[单样本] 仅处理",
   "[Single sample] Processing"
  ],
  [
   "创建/更新生信环境",
   "Creating or updating environment"
  ],
  [
   "[复用] 跳过 ",
   "[Reuse] Skipping "
  ],
  [
   "[变异检测进度]",
   "[Variant calling progress]"
  ],
  [
   "比对索引不完整",
   "Incomplete alignment index"
  ],
  [
   "比对与质控用时",
   "alignment and QC took"
  ],
  [
   " 上游完成，共",
   " processing complete in"
  ],
  [
   "[续跑跳过]",
   "[Resume]"
  ],
  [
   " 已完成清洗",
   " already trimmed"
  ],
  [
   "[比对进度]",
   "[Alignment progress]"
  ],
  [
   "执行变异检测",
   "Calling variants"
  ],
  [
   "[变异检测]",
   "[Variant calling]"
  ],
  [
   "生成时间：",
   "Generated at · "
  ],
  [
   "输入类型：",
   "Input type · "
  ],
  [
   "分析模式：",
   "Analysis mode · "
  ],
  [
   "，请检查 ",
   ". Check "
  ],
  [
   "每路比对 ",
   "Threads per sample "
  ],
  [
   " 条序列，",
   " sequences, "
  ],
  [
   "上游环境 ",
   "Environment "
  ],
  [
   "，行号 ",
   " at line "
  ],
  [
   "[调度]",
   "[Resources]"
  ],
  [
   " 路样本",
   " simultaneous samples"
  ],
  [
   "排序目录",
   "Sort directory"
  ],
  [
   " 流式 ",
   " streaming "
  ],
  [
   " 使用 ",
   " using "
  ],
  [
   "[完成]",
   "[Complete]"
  ],
  [
   " 路并行",
   " parallel jobs"
  ],
  [
   "样本顺序",
   "Sample order"
  ],
  [
   "缺少 ",
   "Missing "
  ],
  [
   " 环境",
   " environment"
  ],
  [
   " 索引",
   " index"
  ],
  [
   "可用 ",
   "Available "
  ],
  [
   " 线程",
   " threads"
  ],
  [
   "排序 ",
   "Sort "
  ],
  [
   " 秒，",
   " s · "
  ],
  [
   " 比对",
   " alignment"
  ],
  [
   " 完成",
   " complete"
  ],
  [
   "样本 ",
   "Sample "
  ],
  [
   "安装：",
   "Install "
  ],
  [
   " 秒",
   " s"
  ]
 ]
};
