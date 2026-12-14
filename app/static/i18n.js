/* PhenoBSA · Simplified Chinese / English. Language is a view preference. */
(function () {
  "use strict";

  const STORAGE_KEY = "phenobsa_ui_lang";
  const DEFAULT_LANG = "zh";

  function readSavedLang() {
    const saved=document.documentElement?.dataset?.uiLanguage;
    if (saved==="zh" || saved==="en") return saved;
    try {
      const v = localStorage.getItem(STORAGE_KEY);
      if (v === "en" || v === "zh") return v;
    } catch {
      // 忽略无痕模式 localStorage 限制
    }
    return DEFAULT_LANG;
  }

  let currentLang = readSavedLang();
  let observer = null;

  /* ==================== 物种 / 表型大类 / 基因效应权威英译表 ==================== */
  const SPECIES_EN = {
    rice: "Rice",
    arabidopsis: "Arabidopsis",
    maize: "Maize",
    tomato: "Tomato",
    soybean: "Soybean",
    wheat: "Wheat",
    rapeseed: "Rapeseed",
    cotton: "Cotton",
    barley: "Barley",
    sorghum: "Sorghum",
    potato: "Potato",
    pepper: "Pepper",
    cucumber: "Cucumber",
    watermelon: "Watermelon",
    custom: "Custom Crop",
    crop: "General Crop",
    "水稻": "Rice",
    "拟南芥": "Arabidopsis",
    "玉米": "Maize",
    "番茄": "Tomato",
    "大豆": "Soybean",
    "小麦": "Wheat",
    "油菜": "Rapeseed",
    "棉花": "Cotton",
    "大麦": "Barley",
    "高粱": "Sorghum",
    "马铃薯": "Potato",
    "辣椒": "Pepper",
    "黄瓜": "Cucumber",
    "西瓜": "Watermelon",
    "自定义作物": "Custom Crop",
    "通用作物": "General Crop",
  };

  const TRAIT_EN = {
    yield_grain: "Yield, Grain & Fruit Size",
    plant_arch: "Plant Architecture & Growth",
    heading_flower: "Heading, Flowering & Maturity",
    grain_quality: "Quality, Ripening & Metabolism",
    biotic_stress: "Disease & Pest Resistance",
    abiotic_stress: "Abiotic Stress Tolerance",
    fertility_repro: "Fertility & Reproduction",
    leaf_pigment: "Leaf, Chloroplast & Senescence",
    leaf_chloroplast: "Leaf, Chloroplast & Senescence",
    root_nutrient: "Nutrient Use, Nodulation & Hormones",
    nutrient_hormone: "Nutrient Use, Nodulation & Hormones",
    other_cloned: "Other Cloned Genes",
    "产量与粒型": "Yield, Grain & Fruit Size",
    "粒型/果实与产量性状": "Yield, Grain & Fruit Size",
    "株型与分蘖": "Plant Architecture & Growth",
    "株型与生长发育": "Plant Architecture & Growth",
    "抽穗与开花期": "Heading, Flowering & Maturity",
    "抽穗/开花与生育期": "Heading, Flowering & Maturity",
    "品质与营养": "Quality, Ripening & Metabolism",
    "品质、成熟与次生代谢": "Quality, Ripening & Metabolism",
    "抗病虫害": "Disease & Pest Resistance",
    "抗病与抗虫性": "Disease & Pest Resistance",
    "非生物逆境抗性": "Abiotic Stress Tolerance",
    "抗逆与环境适应": "Abiotic Stress Tolerance",
    "育性与生殖发育": "Fertility & Reproduction",
    "育性与花器官发育": "Fertility & Reproduction",
    "叶片与光合色素": "Leaf, Chloroplast & Senescence",
    "叶片形态与叶绿素/衰老": "Leaf, Chloroplast & Senescence",
    "根系与养分吸收": "Nutrient Use, Nodulation & Hormones",
    "养分高效、共生与激素调控": "Nutrient Use, Nodulation & Hormones",
    "其他已克隆功能基因": "Other Cloned Genes",
  };

  /* ==================== 含富文本 HTML 的元素精确英译（按 ID） ==================== */
  const HTML_ID_EN = {
    "express-hero-desc":
      '100% visual desktop workflow, zero command line — from NGS reads straight to <strong>causal genes, differential variants &amp; phenotypes</strong>.',
    "express-common-hint":
      'Merged VCF / Custom FASTA / GFF3',
    "home-tip-report":
      'Every run outputs a standalone offline <code>report.html</code> that collaborators can open in any browser.',
    "up-clean-banner":
      '<div><strong>⚡ Clean Data Direct Express Mode</strong> — Skips <code>fastp</code> adapter trimming by default and feeds Clean FASTQ directly into alignment. Run "Native Windows R1/R2 Check" below to verify adapter-free reads first.</div>',
    "up-card1-desc":
      'Supports instant pure-Python pre-flight QC on local paired-end <code>.fq.gz / .fastq.gz</code> (samples first 2,000 read pairs for Q20/Q30, GC%, adapter residue, and pairing consistency).',
    "up-fastp-desc":
      'Flags: <code>-q 20 -l 50 --cut_front --cut_tail --detect_adapter_for_pe</code>. Switch to Clean Data mode above to skip when reads are pre-cleaned.',
    "legal-subtitle":
      '<strong>PhenoBSA</strong> is open-source under <strong>GNU GPL-3.0-or-later</strong> (Zenodo Concept DOI: <code>10.5281/zenodo.25012994</code>). All third-party engines and public databases are cited with license boundaries below.',
    "legal-compliance-note":
      '⚠ <strong>Compliance Notice</strong>: Software licensing (GPL-3.0) is independent of third-party database terms. Built-in Oryzabase / RAP-DB indexes are for <strong>non-profit academic research</strong> only; commercial breeding or services must obtain authorization from respective providers or replace them via Custom Cloned-Gene CSV Import. See <code>LICENSE</code> and <code>THIRD_PARTY_LICENSES.md</code> for full terms.',
    "app-dev-footer":
      'Developed by: <strong>Rice Research Institute, Sichuan Agricultural University</strong> · Contact: <strong>Changhui Sun</strong> · Email: <a href="mailto:sunhui0307@163.com">sunhui0307@163.com</a> · Bug reports and feedback are welcome',
    "legal-dev-info":
      'Institution: <strong>Rice Research Institute, Sichuan Agricultural University</strong> | Contact: <strong>Changhui Sun</strong> | Email: <a href="mailto:sunhui0307@163.com">sunhui0307@163.com</a><br />If you encounter any bugs or have feature suggestions, please feel free to reach out via email.',
  };

  /* ==================== 静态与常见文本精确英译词典 ==================== */
  const EXACT_TEXT_EN = {
    // 顶部栏
    "首页": "Home",
    "分析工作台": "Workbench",
    "运行进度": "Progress",
    "结果中心": "Results",
    "基因组库": "Genomes",
    "历史记录": "History",
    "硬件体检": "Hardware",
    "引用与许可": "Cite & License",
    "引擎就绪": "Ready",
    "连接异常": "Disconnected",

    // 首页 Hero & Mail Composer
    "生信图形桌面时代 · 完全可视化操作 · 告别黑框命令行":
      "THE DESKTOP ERA OF BIOINFORMATICS · 100% VISUAL · ZERO COMMAND LINE",
    "高通量测序分析不用愁 — 基因克隆与差异位点一键出结果":
      "Effortless NGS Analysis — Clone Genes & Call Variants in One Click",
    "零编程 · VCF / Clean Data / Raw Data → 候选基因":
      "THE DESKTOP ERA OF BIOINFORMATICS · 100% VISUAL · ZERO COMMAND LINE",
    "像发邮件一样拖入测序文件，一键完成突变体定位克隆":
      "Attach sequencing files like an email — map causal genes in one click",
    "零编程 · 极简邮件式一键分析 · 支持 VCF / Clean Data / Raw Data 直出最终克隆结果":
      "ZERO-CODE · VCF / CLEAN DATA / RAW DATA → CANDIDATE GENES",
    "像发邮件一样，拖入附件点发送，秒级完成突变体定位克隆":
      "Attach sequencing files like an email — map causal genes in one click",
    "分析目标": "Goal",
    "MutMap 突变体定位克隆": "MutMap / BSA Gene Cloning",
    "SNP-index 图 · 预测定位区间 · 候选基因": "SNP-index plots · Mapping intervals · Candidate genes",
    "品种/材料 vs 野生型变异对比": "Line / Mutant vs. Wild-Type",
    "全基因组差异位点 · 突变基因表 · 克隆表型": "Genome-wide variants · Mutated genes · Cloned phenotypes",
    "标准 MutMap (SNP-index)": "Standard MutMap (SNP-index)",
    "双混池 MutMap+ (ΔSNP-index)": "MutMap+ Dual-Bulk (ΔSNP-index)",
    "无亲本单混池 (vs 参考基因组)": "Single-Bulk vs. Ref (No WT)",
    "🧪 无亲本单混池 (vs 参考基因组)": "Single-Bulk vs. Ref (No WT)",
    "野生型亲本 (WT)": "Wild-Type Parent (WT)",
    "双端 R1+R2 FASTQ 或复用已有 WT .bam": "Paired R1+R2 FASTQ or reusable WT .bam",
    "选择野生型 FASTQ / WT BAM": "Pick WT FASTQ / WT BAM",
    "F2 突变株混池": "F2 Mutant Bulk",
    "双端 R1+R2 FASTQ 或合并 VCF": "Paired R1+R2 FASTQ or merged VCF",
    "选择 F2 突变池（秒加载）": "Pick F2 Mutant Bulk (Instant)",
    "选择 VCF / GFF3": "Pick VCF / GFF3",
    "网页上传": "Web Upload",
    "一键启动全自动分析 →": "Launch One-Click Analysis →",
    "添加测序文件后立即激活": "Ready once files attached",
    "1 秒试跑演示：": "Try 1-Click Demo:",
    "1 秒试发演示：": "Try 1-Click Demo:",
    "Clean Data 全流程": "Clean Data E2E",
    "MutMap VCF": "MutMap VCF",
    "MutMap+": "MutMap+",
    "水稻克隆表型": "Rice Phenotype",
    "专业调参工作台 →": "Advanced Workbench →",
    "① 野生型亲本 / WT 对照": "① Wild-Type Parent / WT Control",
    "选野生型双端 R1 + R2（或单独 WT VCF）": "Select WT paired-end R1 + R2 (or standalone WT VCF)",
    "选野生型双端 R1+R2，或复用已有 WT .bam": "Select WT R1+R2, or reuse an existing WT .bam",
    "📂 选择野生型文件（秒加载）": "📂 Select WT Files (Instant)",
    "📂 选择野生型 / WT BAM": "📂 Pick WT FASTQ / BAM",
    "⚡ Clean Data 极速直连（跳过 fastp）": "⚡ Clean Data Direct (Skip fastp)",
    "🧪 仅保留 EMS 转换 (G→A / C→T 降噪)": "🧪 EMS Transitions Only (G→A / C→T)",
    "无亲本单混池 MutMap": "WT-Free Single-Bulk MutMap",
    "仅上传突变池，以参考基因组为虚拟 0/0 亲本（适合纯系参考背景）": "Mutant bulk only vs. reference genome as virtual 0/0 parent (isogenic lines)",
    "仅保留经典 EMS 转换（G→A / C→T 降噪，推荐）": "Retain Canonical EMS Transitions Only (G→A / C→T, Recommended)",
    "无亲本单混池模式下过滤非 EMS 多态性，大幅降低参考亚系背景噪音并自动预警背景失配":
      "Filters non-EMS background polymorphisms in WT-free mode and auto-warns on non-isogenic backgrounds",
    "双端 FASTQ": "Paired FASTQ",
    "⚡ 复用 WT BAM": "⚡ Reuse WT BAM",
    "🧪 无亲本跳过": "🧪 No WT (vs. Ref)",
    "复用的野生型已比对 BAM 文件": "Reusable Wild-Type Aligned BAM File",
    "跳过野生型比对与去重（须与上方参考基因组一致）":
      "Skips WT alignment & dedup (requires matching FASTA)",
    "浏览 BAM": "Browse BAM",
    "🧪 无亲本单混池 MutMap (vs Reference) 实验模式": "🧪 WT-Free Single-Bulk MutMap (vs. Reference) Mode",
    "仅比对下方 F2 突变池，并以参考基因组作为虚拟 0/0 亲本。适用于与参考基因组同源的纯系背景（如纯正日本晴/Col-0）；若检测到非同源背景导致全图 1.0 比例过高将自动预警。":
      "Aligns only the F2 mutant bulk and uses the reference genome as a virtual 0/0 WT parent. Suitable for isogenic reference backgrounds (e.g., pure Nipponbare/Col-0); auto-warns if genome-wide fixed ALT ratio is excessive.",
    "仅保留 EMS 转换 (G→A / C→T)": "EMS Only (G→A / C→T)",
    "② F2 突变株混池 (Mutant Bulk)": "② F2 Mutant Bulk",
    "② 待测品种 / 突变体材料": "② Target Line / Mutant Material",
    "选突变株混池双端 R1 + R2（或单独材料 VCF）": "Select Mutant Bulk paired-end R1 + R2 (or target VCF)",
    "📂 选择 F2 突变池文件（秒加载）": "📂 Select Mutant Bulk (Instant)",
    "📂 选择待测材料文件（秒加载）": "📂 Select Target Files (Instant)",
    "📂 选择合并 VCF / 注释（免复制）": "📂 Pick Merged VCF / GFF3 (Zero-Copy)",
    "📎 网页上传小文件": "📎 Web Upload",
    "正在添加附件…": "Adding attachments…",
    "不使用自动匹配": "Disable Auto-Match",
    "恢复自动配对": "Restore Auto-Match",
    "⚡ Clean Data 极速直连（跳过 fastp）": "⚡ Clean Data Direct (Skip fastp)",
    "配套参考基因组：": "Reference Genome:",
    "💾 工作盘：": "💾 Scratch Drive:",
    "上游大文件工作盘（BAM / 排序缓存盘符）": "Upstream Scratch Drive (BAM & Sort Work Dir)",
    "默认自动避开系统 C 盘并优先使用剩余空间最大的数据盘；也可手动指定任意可用硬盘":
      "Auto-avoids system C: and selects the roomiest drive by default; or choose any available local drive",
    "自动优选可用盘": "Auto (Best Available Drive)",
    "样本配对": "Sample Pairing",
    "野生型对照": "WT Control",
    "野生型混池": "WT Bulk",
    "突变体池": "Mutant Bulk",
    "突变体混池": "Mutant Bulk",
    "待测材料": "Target Material",
    "⇄ 对调": "⇄ Swap",
    "1 秒试发演示：": "1-Click Demos:",
    "⚡ Clean Data 一键出图演示": "⚡ Clean Data E2E Demo",
    "✨ MutMap (VCF) 演示": "✨ MutMap (VCF)",
    "✨ MutMap+ 双混池演示": "✨ MutMap+ (ΔSNP)",
    "✨ 水稻克隆表型对比演示": "✨ Rice Phenotype Demo",
    "专业调参模式 →": "Advanced Setup →",
    "清空附件": "Clear All",
    "✨ 先一键自动配置本机环境": "✨ 1-Click Auto-Setup Local WSL2",
    "发送并开始分析": "Send & Start Analysis",
    "请先添加 VCF 或 Clean/Raw FASTQ 附件": "Attach VCF or Clean/Raw FASTQ First",
    "正在自动检测本机内存与硬盘容量…": "Detecting local RAM, CPU, and disk partitions…",
    "查看硬盘分区与配置建议 →": "Disk & Hardware Report →",

    // 首页 5 列快捷卡片与 Bento
    "常用功能入口": "Quick Launch",
    "按实验设计与测序数据阶段一键进入，所有分析均纯本地完成":
      "Jump directly by experimental design or data format — 100% local execution",
    "MutMap / BSA 定位": "MutMap / BSA Mapping",
    "纯 Windows 原生支持 MutMap / MutMap+，多样本抽列 + 三算法验证与引物设计":
      "Native Windows MutMap / MutMap+ with multi-sample column extraction, 3-method validation & primer design",
    "材料对比突变分析": "Comparative Genomics",
    "任意品种/突变体 vs 野生型比较，列出全部差异突变位点及存在突变的受累基因":
      "Compare any cultivar or mutant vs. WT to catalog differential variants and affected genes",
    "Raw Data 全流程": "Raw Data Pipeline",
    "原始下机双端 FASTQ 体检，fastp 去接头 → 比对去重 → bcftools 联合检出":
      "Pre-flight paired-end FASTQ QC, fastp trimming → alignment/markdup → bcftools joint calling",
    "Clean Data 直连分析": "Clean Data Express",
    "测序公司已清洗 Clean FASTQ：智能核验无接头后跳过 fastp 直连比对提速":
      "Pre-cleaned FASTQ: verify adapter-free reads and bypass fastp for direct mapping",
    "探索分析结果": "Explore Results",
    "直达最近一次完成的交互式图谱、突变基因表与候选变异详情":
      "Open the latest interactive mapping plots, mutated gene tables, and candidate variants",
    "直达最近一次完成的交互式 SNPindexViewer 图谱与候选基因表":
      "Open the latest interactive SNPindexViewer plot and candidate gene table",
    "四步完成因果突变定位": "Four Steps to Causal Gene Cloning",
    "全流程纯本地运行，数据不出本机": "100% local privacy — sequencing data never leaves your PC",
    "选择 VCF 并体检": "Load & Inspect VCF / FASTQ",
    "自动解析多样本列与深度，无需手动拆分文件": "Auto-parse multi-sample columns and depth with zero manual splitting",
    "指定样本与注释": "Pair Samples & Reference",
    "下拉映射亲本与突变池，可选挂接 GFF3 注释": "Map WT vs. mutant bulk and auto-attach matched FASTA + GFF3",
    "自动调参与计算": "Auto-Tune & Cross-Validate",
    "精确 PMF 解析显著性阈值，秒级出图与报告": "Exact PMF thresholds + G'-value & ED⁴ consensus in seconds",
    "交互式筛选基因": "Clone & Design Primers",
    "浏览外显子轨道，高亮筛选 HIGH/MODERATE 突变": "Rank HIGH/MODERATE cloned genes and export Sanger/KASP/CAPS primers",
    "最近分析记录": "Recent Analyses",
    "查看全部 →": "View All →",
    "暂无历史任务，点击上方“快速体验”即可一键试跑。":
      "No jobs yet — click any 1-Click Demo above to try PhenoBSA instantly.",
    "本地工作台统计": "Local Workspace Summary",
    "累计分析任务": "Total Jobs",
    "已检出候选区间": "Mapped Candidate Regions",
    "高影响候选突变 (HIGH)": "High-Impact Variants (HIGH)",
    "本机已就绪参考基因组": "Local Reference Genomes Ready",
    "分析引擎版本": "Core Engine Version",
    "打开常用作物参考基因组库（一键下载 / 选用）": "Open 23-Crop Reference Genome Hub",
    "在资源管理器中打开结果总目录": "Open Runs Directory in Explorer",
    "小贴士": "Quick Tips",
    "拿到测序公司的多样本 VCF 时，无需命令行拆分，直接在工作台下拉选择两列即可。":
      "For multi-sample VCFs from sequencing providers, pick WT and Bulk columns directly—no CLI splitting needed.",
    "若要定位到具体基因与氨基酸改变（HGVS），请同时提供参考基因组 FASTA 与 GFF3。":
      "Attach matching FASTA + GFF3 (or pick from Genome Hub) to annotate exact amino-acid changes (HGVS).",
    "查看 →": "Open →",

    // Setup 工作台
    "BSA-seq 分析工作台": "BSA-seq & Comparative Workbench",
    "按您手头的数据类型选择入口：已有 VCF 可纯 Windows 秒级定位；Raw / Clean Data 可原生体检后一键构建或执行上游流程。":
      "Choose your data stage: run native Windows mapping on VCF in seconds, or execute end-to-end FASTQ pipelines via local WSL2 or HPC scripts.",
    "一键填充：": "Load Demo:",
    "快速体验：": "Quick Demo:",
    "e.g., 标准 MutMap 示例": "Standard MutMap Demo",
    "e.g., MutMap+ 示例": "MutMap+ Demo",
    "e.g., 通用对比示例 (含 GFF3)": "General Compare Demo (GFF3)",
    "e.g., 水稻明星克隆基因型-表型示范 (sd1/GS3/Wx)": "Rice Cloned Phenotype Demo (sd1/GS3/Wx)",
    "e.g., 载入官方双端 Raw Data 示例 (PE100)": "Load Paired-End Raw Data Demo (PE100)",
    "MutMap / BSA 定位 (VCF)": "MutMap / BSA (VCF)",
    "材料对比突变与基因 (VCF)": "Line vs. WT Compare (VCF)",
    "Raw Data (FASTQ)": "Raw Data (FASTQ)",
    "Clean Data (FASTQ)": "Clean Data (FASTQ)",
    "已有 .vcf / .vcf.gz？直接在本机秒级运行多算法交叉验证与引物设计。":
      "Have a .vcf / .vcf.gz? Run local multi-algorithm cross-validation and primer design in seconds.",
    "分析模式": "Analysis Mode",
    "标准 MutMap": "Standard MutMap",
    "野生型亲本 vs F2 突变体混池": "WT Parent vs. F2 Mutant Bulk",
    "MutMap+ 双混池": "MutMap+ Dual-Bulk",
    "WT F2 混池 vs 突变体 F2 混池": "WT F2 Bulk vs. Mutant F2 Bulk",
    "快捷场景预设": "Parameter Presets",
    "智能默认（推荐）": "Smart Auto (Recommended)",
    "v3.0 自动调参 + 精确 PMF": "Auto depth/window + Exact PMF",
    "SNP + INDEL 联合定位": "SNP + INDEL Joint Mapping",
    "纳入小片段插入缺失突变": "Include small insertions & deletions",
    "经典水稻参数 (2Mb/100kb)": "Classic Rice (2 Mb / 100 kb)",
    "固定深度 8–250×，适合传统对照": "Fixed depth 8–250× for traditional benchmarks",
    "运行前检查清单": "Pre-Flight Checklist",
    "选择有效 VCF 文件": "Select a valid VCF file",
    "映射两列不同样本": "Map two distinct sample columns",
    "基因注释（可选）": "Gene annotation (optional)",
    "统计参数已就绪": "Statistical parameters ready",
    "1. 输入 VCF 文件与样本映射": "1. Input VCF & Sample Mapping",
    "直接选择本地文件路径，不拷贝大文件；支持多样本 VCF 自动提取。":
      "Direct zero-copy local file path; auto-extracts target columns from multi-sample VCFs.",
    "浏览文件": "Browse",
    "浏览": "Browse",
    "体检解析": "Inspect",
    "选择": "Browse",
    "清除": "Clear",
    "样本列映射": "Sample Column Mapping",
    "请核对两列顺序，多样本或反序将自动流式重排":
      "Verify column order; multi-sample or reversed columns are streamed automatically",
    "野生型亲本（Cultivar）": "Wild-Type Parent (Cultivar)",
    "突变体混池（Mutant Bulk）": "Mutant Bulk",
    "2. 样本池参数与基因注释": "2. Bulk Parameters & Gene Annotation",
    "填写混池植株数量；若希望直接在图上定位因果基因，请补充参考基因组与 GFF3。":
      "Specify individuals per bulk; attach reference FASTA + GFF3 for causal gene & amino-acid annotation.",
    "滑窗与绘图中包含 INDEL 变异": "Include INDELs in sliding windows & plots",
    "适合 EMS 以外的物理诱变或可能由小片段缺失导致的移码突变":
      "Recommended for physical mutagenesis or frameshift-causing small deletions",
    "启用 v3.0 智能自动调参（推荐）": "Enable Smart Auto-Tuning (Recommended)",
    "多算法 BSA 交叉验证（G'-value · ED⁴）": "Multi-Algorithm BSA Cross-Validation (G'-value · ED⁴)",
    "同步计算 Magwene G' (BH-FDR) 与 Hill ED⁴，输出三算法共识区间与联合三轨对比图":
      "Concurrently computes Magwene G' (BH-FDR) & Hill ED⁴ to output 3/3 consensus intervals and triple-track plots",
    "内置纯 Python 基因功能注释（可选）": "Built-in Pure-Python Gene Annotation (Optional)",
    "未配置 · 留空则跳过基因注释": "Not configured · Leave blank to skip gene annotation",
    "GFF3 / GTF 注释文件": "GFF3 / GTF Annotation",
    "自动标注外显子轨道与 HIGH / MODERATE 因果效应": "Annotates exon tracks & HIGH / MODERATE coding impacts",
    "参考基因组 FASTA": "Reference Genome FASTA",
    "启用 GFF3 注释时必需，用于推算密码子与氨基酸变异": "Required with GFF3 to compute codon & amino-acid changes",
    "3. 高级统计阈值与出版级图表设置（可选）": "3. Advanced Statistics & Publication Plot Settings (Optional)",
    "深度范围、滑窗/步长、链偏好、精确/模拟空分布、输出格式与配色":
      "Depth range, window/step size, strand bias, exact/sim null distribution, output format & palette",
    "最小深度 (-d)": "Min Depth (-d)",
    "最大深度 (-D)": "Max Depth (-D)",
    "最小 SNP-index (-m)": "Min SNP-index (-m)",
    "滑窗大小 kb (-w)": "Window Size kb (-w)",
    "滑窗步长 kb (-s)": "Step Size kb (-s)",
    "链偏好阈值 (-S，0 关闭)": "Strand Bias (-S, 0=off)",
    "显著性阈值算法": "Null Distribution Method",
    "exact（解析精确 PMF，推荐）": "exact (Analytical PMF, Recommended)",
    "sim（传统蒙特卡洛模拟）": "sim (Monte Carlo Simulation)",
    "模拟次数 (-N，仅 sim)": "Replicates (-N, sim only)",
    "静态图导出格式": "Static Plot Format",
    "PNG 高清位图": "PNG High-Res Raster",
    "SVG 矢量图": "SVG Vector",
    "PDF 出版矢量": "PDF Publication Vector",
    "图像分辨率 DPI": "Image Resolution (DPI)",
    "最多显示 Contig": "Max Contigs Shown",
    "指定染色体（可选）": "Target Chromosomes (Optional)",
    "最短 Contig (bp)": "Min Contig Length (bp)",
    "曲线色（均值,p95,p99）": "Line Colors (Mean, p95, p99)",
    "变异散点颜色": "Variant Dot Color",
    "生成独立离线交互报告（report.html）": "Generate standalone offline interactive report (report.html)",
    "额外导出 IGV 轨道文件（.igv）": "Export IGV track file (.igv)",
    "重置参数": "Reset",
    "开始运行分析": "Run Analysis",

    // Compare Setup
    "对比输入方式": "Comparison Input Mode",
    "多样本 VCF 选两列": "2 Columns in Joint VCF",
    "推荐": "Recommended",
    "在同一个联合检出 VCF 中任选野生型与待测材料两列对比": "Select WT and target line columns from one joint-called VCF",
    "两个独立 VCF 文件": "Two Separate VCF Files",
    "双文件": "2 Files",
    "分别导入野生型对照 VCF 与待测品种/突变体 VCF 自动扣除背景": "Load separate WT and target VCFs to subtract background polymorphisms",
    "单样本对比参考基因组": "Single VCF vs. Reference",
    "单文件": "1 File",
    "仅上传待测材料 VCF，直接以参考基因组序列作为野生型对照": "Compare target VCF directly against the reference genome",
    "快捷筛选预设": "Filter Presets",
    "全面差异扫描（推荐）": "Full Differential Scan (Recommended)",
    "保留 SNP + INDEL（纯合与杂合全覆盖）": "Retains both homozygous and heterozygous SNPs + INDELs",
    "仅纯合稳定突变": "Homozygous Mutations Only",
    "聚焦待测材料纯合位点，适合稳定品系/编辑纯合体": "Focus on homozygous variants in fixed lines or edited homozygotes",
    "EMS 经典诱变筛查": "EMS Canonical Filter (G→A / C→T)",
    "仅保留纯合 G→A / C→T 转换，精准筛查 EMS 突变基因": "Retains homozygous G→A / C→T transitions for EMS mutant screening",
    "选择待测材料 VCF 文件": "Select target material VCF",
    "指定野生型对照": "Specify WT control",
    "参考基因组与 GFF3（推荐）": "Reference FASTA & GFF3 (Recommended)",
    "比较过滤参数已就绪": "Comparison filters ready",
    "1. 输入待测材料与野生型对照 VCF": "1. Input Target & Wild-Type Control VCF",
    "2. 参考基因组与 GFF3 基因注释（输出受累突变基因推荐配置）": "2. Reference FASTA & GFF3 Annotation (Recommended for Mutated Genes)",
    "3. 比较策略与质控过滤参数": "3. Comparison Strategy & QC Filters",
    "最小测序深度 (DP)": "Min Depth (DP)",
    "最小变异质量 (QUAL)": "Min Variant Quality (QUAL)",
    "待测材料最小 ALT 比例": "Min Target ALT Ratio",
    "基因型纯杂合筛选": "Zygosity Filter",
    "全部保留（纯合 + 杂合）": "Keep All (Hom + Het)",
    "仅保留纯合突变 (1/1)": "Homozygous Only (1/1)",
    "仅保留杂合突变 (0/1)": "Heterozygous Only (0/1)",
    "差异比较方向": "Comparison Direction",
    "待测材料相对 WT 的新增突变（推荐）": "Novel Mutations in Target vs. WT (Recommended)",
    "全部基因型差异（含 WT 独有变异）": "All Genotype Differences (Incl. WT-Specific)",
    "统计图导出格式": "Plot Format",
    "包含 INDEL 小片段插入缺失（强烈推荐）": "Include INDELs (Strongly Recommended)",
    "仅保留经典 EMS 诱变碱基替换（G→A / C→T）": "Retain Canonical EMS Transitions Only (G→A / C→T)",
    "开始材料对比分析": "Start Comparative Analysis",

    // Upstream FASTQ Setup
    "正在检测本机 FASTQ 分析引擎…": "Checking local FASTQ upstream engine…",
    "✨ 一键自动配置本机环境（免敲命令）": "✨ 1-Click Auto-Setup Local WSL2 (Zero CLI)",
    "重新检测环境": "Recheck Environment",
    "中止": "Abort",
    "查看实时配置详情（可选）": "View live setup log (optional)",
    "高级选项：实验室 Linux 服务器运行指南（仅在将任务发往服务器时需要）":
      "Advanced: Linux HPC Server Deployment Guide (Optional)",
    "fastp 质控去接头": "fastp QC & Trimming",
    "自动去接头 · Q20 滑窗裁切": "Auto-adapter · Q20 sliding trim",
    "参考基因组建索引": "Reference Indexing",
    "比对排序与 PCR 去重": "Align, Sort & Markdup",
    "bcftools 联合检出": "bcftools Joint Calling",
    "保留 AD/ADF/ADR · 双等位": "Retain AD/ADF/ADR · Biallelic",
    "无缝全可视化定位": "Visual Gene Cloning",
    "SNP-index · G' · ED⁴ · 引物": "SNP-index · G' · ED⁴ · Primers",
    "实验群体模式": "Population Design",
    "亲本 vs 突变池": "Parent vs. Bulk",
    "双混池": "Dual Bulk",
    "材料 vs 野生型对比": "Line vs. WT Compare",
    "单株/品种": "Line / Mutant",
    "脚本目标运行环境": "Target Execution Environment",
    "远程 Linux 服务器": "Remote Linux HPC",
    "通用推荐": "Portable",
    "本机 Windows WSL2": "Local Windows WSL2",
    "上游就绪检查清单": "Upstream Readiness Checklist",
    "指定参考基因组 FASTA": "Select reference FASTA",
    "样本 1 双端 R1 / R2": "Sample 1 Paired-End R1 / R2",
    "样本 2 双端 R1 / R2": "Sample 2 Paired-End R1 / R2",
    "fastp 质控与参数已就绪": "QC & alignment parameters ready",
    "1. 输入参考基因组与双端 Raw Data (FASTQ)": "1. Reference Genome & Paired-End Raw Data (FASTQ)",
    "1. 输入参考基因组与双端 Clean Data (FASTQ)": "1. Reference Genome & Paired-End Clean Data (FASTQ)",
    "基因注释 GFF3 / GTF（可选）": "Gene Annotation GFF3 / GTF (Optional)",
    "纯 Windows 体检 R1/R2": "Native Windows R1/R2 QC",
    "2. 上游质控、比对与变异检出参数": "2. Upstream QC, Alignment & Variant Calling Parameters",
    "启用 fastp 自动去接头与低质量裁切（Raw Data 推荐开启）": "Enable fastp Auto-Adapter Trimming (Recommended for Raw Data)",
    "变异检出时跳过 INDEL（bcftools mpileup -I）": "Skip INDELs in Variant Calling (bcftools mpileup -I)",
    "序列比对器": "Read Aligner",
    "minibwa（v3 默认，高速省内存）": "minibwa (v3 Default, Fast & Low-RAM)",
    "bwa-mem2（大基因组高速比对）": "bwa-mem2 (High-Speed Large Genomes)",
    "bwa mem（经典通用）": "bwa mem (Classic)",
    "使用向导": "Quick guide",
    "比对线程预算（0 = 自动分配）": "Mapping threads (0 = auto)",
    "每个排序线程的内存上限": "Sort memory limit per thread",
    "保留清洗后的 FASTQ": "Keep cleaned FASTQ files",
    "选择 VCF / FASTA / GFF3": "Select VCF / FASTA / GFF3",
    "内置示例": "Examples",
    "自动并行处理两个样本": "Process two samples in parallel when possible",
    "按可用 CPU 和内存分配比对与排序资源。资源不足时自动顺序处理，机械硬盘可手动关闭。": "Share CPU and RAM between samples. Low resources trigger sequential mode. Disable on a slow disk.",
    "默认将 fastp 输出直接送入比对器，保存质控报告。打开后先写出两份 .fq.gz，方便再次使用。": "Stream fastp output and keep QC reports by default. Enable to write a pair of .fq.gz files for reuse.",
    "比对完成后同步写入 BAM、建立索引并生成统计报告。每个阶段的用时记录在 qc/performance.tsv。": "Write BAM, index and statistics in one pass. See qc/performance.tsv for elapsed times.",
    "samtools 排序单线程内存": "samtools Sort Memory / Thread",
    "最小比对质量 MQ (-q)": "Min Mapping Quality MQ (-q)",
    "最小碱基质量 BQ (-Q)": "Min Base Quality BQ (-Q)",
    "Conda 环境名称": "Conda Environment Name",
    "服务器原始数据目录前缀（可选）": "Server Data Directory Prefix (Optional)",
    "服务器输出目录": "Server Output Directory",
    "突变体池个体数 (-n，用于端到端下游分析)": "Mutant Bulk Size (-n, for E2E mapping)",
    "野生型混池个体数（仅 MutMap+）": "WT Bulk Size (MutMap+ only)",
    "生成上游流程脚本包 (.sh + yml)": "Generate Upstream Script Bundle (.sh + yml)",
    "生成 Clean Data 直连脚本包 (.sh + yml)": "Generate Clean Data Script Bundle (.sh + yml)",
    "本机 WSL2 一键端到端运行": "1-Click Local WSL2 End-to-End Run",
    "复制当前脚本": "Copy Script",
    "打开脚本目录": "Open Folder",
    "去导入产出 VCF →": "Import Output VCF →",

    // Progress Monitor
    "尚未选择运行任务": "No Active Job Selected",
    "前往“分析工作台”提交任务，或在右上角“历史记录”中查看往期运行日志。":
      "Submit a job from Home or Workbench, or open a past run from History.",
    "前往配置分析": "Go to Workbench",
    "运行中": "Running",
    "已完成": "Completed",
    "失败": "Failed",
    "已取消": "Cancelled",
    "排队中": "Queued",
    "终止任务": "Cancel Job",
    "查看结果中心 →": "Open Results →",
    "打开目录": "Open Folder",
    "准备启动…": "Preparing…",
    "实时执行日志": "Live Execution Log",
    "复制日志": "Copy Log",

    // Results Center & Subtabs
    "暂无可展示的结果": "No Results Loaded Yet",
    "运行完成后将自动跳转至此；也可点击右上角“历史记录”打开已完成任务。":
      "Completed runs open here automatically, or pick any past job from History.",
    "打开历史记录": "Open History",
    "全屏打开报告 ↗": "Open Interactive Report ↗",
    "下载离线 HTML": "Download HTML Report",
    "修改参数重跑": "Edit & Rerun",
    "保留有效变异": "Kept Variants",
    "显著候选区间": "Mapped Candidate Regions",
    "滑动窗口数": "Sliding Windows",
    "超过 p95 / p99": "Exceeding p95 / p99",
    "差异突变总位点": "Differential Variants",
    "存在突变的基因": "Mutated Genes",
    "高影响破坏性突变 (HIGH)": "High-Impact Mutations (HIGH)",
    "中等影响错义突变 (MODERATE)": "Moderate-Impact Missense (MODERATE)",

    // Subtab labels
    "🎯 一站式克隆结论": "🎯 Executive Summary",
    "交互式缩放图谱": "Interactive Viewer",
    "染色体 SNP 系数表": "Chrom SNP-index",
    "多算法交叉验证": "Multi-Method (G'/ED⁴)",
    "候选区间与变异": "Regions & Variants",
    "差异突变位点明细": "Differential Sites",
    "染色体分布与替换谱": "Chrom & Spectrum",
    "基因型-表型关联": "Phenotype Links",
    "引物与标记设计": "Primers & Markers",
    "静态图与漏斗": "Static Plots & QC",
    "质控与导出": "Provenance & Exports",

    // Brief Tab (Figure 5 Panel C & D!)
    "正在汇总核心定位与候选基因结论…": "Summarizing mapped intervals and prioritized candidate genes…",
    "⬇ 导出候选基因清单 (Excel CSV)": "⬇ Export Candidate Genes (CSV)",
    "🔍 打开交互缩放图谱": "🔍 Interactive Viewer",
    "🧬 全部突变基因全表": "🧬 Full Mutated Gene Table",
    "1. SNP-index 全基因组定位图": "1. Genome-Wide SNP-index Mapping Plot",
    "点击图片可高清放大预览，或直接下载 200 DPI 论文级原图":
      "Click image for full-resolution preview or download 200 DPI publication figure",
    "⬇ 下载高清原图": "⬇ Download High-Res Figure",
    "切换至可缩放交互图谱 →": "Open Interactive Zoomable Plot →",
    "2. 预测定位区间（显著峰区）": "2. Predicted Mapping Intervals (Significant Peaks)",
    "自动合并超过 p95 / p99 统计阈值的显著窗口，并附带 G'-value / ED⁴ 跨算法验证标识":
      "Auto-merged intervals exceeding p95 / p99 thresholds with G'-value & ED⁴ cross-validation badges",
    "查看三算法对比图 →": "View 3-Method Triple-Track →",
    "3. 优先候选突变基因列表": "3. Prioritized Candidate Mutated Genes",
    "3. 定位区间核心候选突变基因列表": "3. Prioritized Candidate Genes in Mapped Intervals",
    "2. 优先受累突变基因列表（Top 25）": "2. Prioritized Mutated Genes (Top 25)",
    "已按变异破坏严重度（HIGH → MODERATE）与克隆基因表型匹配度智能排序，可直接一键设计验证引物":
      "Ranked by predicted functional severity (HIGH → MODERATE) and 5-species cloned-gene evidence; click to design primers",
    "查看完整表型总览 →": "Full Phenotype Overview →",
    "查看全部明细位点 →": "All Candidate Sites →",
    "排序": "Rank",
    "候选基因 & 位置": "Candidate Gene & Locus",
    "最高等级与突变效应": "Impact & Consequence",
    "氨基酸 / 编码改变": "HGVS / Coding Change",
    "遗传学信号": "Genetic Signal",
    "克隆基因功能与表型参考（五物种库）": "Cloned Gene Function & Phenotype (5-Species KB)",
    "一键操作": "Action",
    "设计引物 →": "Primers →",

    // Other Subtabs
    "参与统计染色体 / Contig": "Chromosomes / Contigs",
    "全基因组有效位点总数": "Total Genome-Wide Kept Sites",
    "达到 p95 显著位点（含 p99）": "Significant Sites (≥ p95)",
    "达到 p99 极显著位点": "Highly Significant Sites (≥ p99)",
    "按染色体 SNP-index 统计汇总表": "Per-Chromosome SNP-index Summary Table",
    "⬇ 导出汇总表 (Excel CSV)": "⬇ Export Summary (CSV)",
    "⬇ 导出汇总表 (TSV)": "⬇ Export Summary (TSV)",
    "⬇ 导出全部位点 (CSV)": "⬇ Export All Sites (CSV)",
    "分染色体 SNP 系数全部位点明细表": "Genome-Wide Per-Chromosome SNP-index Site Details",
    "⬇ 导出当前筛选位点 (CSV)": "⬇ Export Filtered Sites (CSV)",
    "全部位点": "All Sites",
    "系数 ≥": "Index ≥",
    "按染色体与物理位置升序": "Position (Asc)",
    "按 SNP 系数从高到低": "SNP-index (High → Low)",
    "按 SNP 系数从低到高": "SNP-index (Low → High)",
    "按测序深度从高到低": "Depth (High → Low)",
    "按显著性优先 (p99 → p95)": "Significance (p99 → p95)",
    "← 上一页": "← Prev",
    "下一页 →": "Next →",

    // Multi-Method
    "SNP-index / ΔSNP-index 检出区": "SNP-index / ΔSNP-index Regions",
    "三算法一致高置信共识区 (3/3)": "3/3 High-Confidence Consensus",
    "交互式三轨同步对比图（SNP-index · G'-value · ED⁴）":
      "Interactive Synchronized Triple-Track Plot (SNP-index · G'-value · ED⁴)",
    "移动鼠标可同步读取同一基因组坐标的三种统计量；淡琥珀色竖带为 3/3 高置信共识区":
      "Hover to inspect synchronized statistics across all three algorithms; amber bands highlight 3/3 consensus regions",
    "下载出版级三轨图": "Download Triple-Track Plot",
    "多算法交叉验证共识区间表（consensus_regions.tsv）": "Multi-Algorithm Consensus Regions Table (consensus_regions.tsv)",

    // Plots & Candidates
    "出版级静态图表": "Publication-Grade Static Figures",
    "点击任意图表可全屏放大预览，或直接下载高清原图": "Click any figure to enlarge or download high-resolution originals",
    "变异过滤漏斗与丢弃分布": "Variant Filtering Funnel & Attrition",
    "显著候选连锁区间": "Significant Candidate Linkage Intervals",
    "提示：点击任意区间行，可按该区间自动过滤下方变异表": "Tip: Click any interval row to filter candidate variants below",
    "候选因果变异": "Candidate Causal Variants",
    "全部": "All",
    "导出 CSV": "Export CSV",

    // Phenotype Tab
    "已链接基因克隆功能数据库": "Cloned-Gene Phenotype KB Linked",
    "↻ 重新匹配最新库": "↻ Re-Match Latest KB",
    "⚙ 管理克隆基因库 / 导入自定义表": "⚙ Manage KB / Import Custom CSV",
    "⬇ 基因表型总览 (CSV)": "⬇ Gene Phenotype Summary (CSV)",
    "⬇ 相关性全表 (CSV)": "⬇ Full Correlation Table (CSV)",
    "命中已克隆 / 性状功能基因": "Matched Cloned / Functional Genes",
    "基因型-表型关联变异总数": "Genotype–Phenotype Correlated Variants",
    "覆盖农艺表型大类": "Agronomic Trait Categories Covered",
    "9 大农艺表型体系": "9 Agronomic Trait Systems",
    "最高优先验证靶点": "Top Prioritized Validation Target",
    "基因型-表型分析结果总览 · 农艺表型大类分布": "Genotype–Phenotype Overview · Agronomic Trait Distribution",
    "点击任意农艺表型大类卡片，即可联动筛选下方详细变异表型-基因相关性列表":
      "Click any trait category card to cross-filter the variant–phenotype correlation table below",
    "重点高优先验证靶点（Top S / A 级已克隆基因）": "Top Prioritized Cloned Targets (Tier S / A)",
    "详细变异表型-基因相关性列表": "Detailed Variant–Phenotype–Gene Correlation List",
    "⬇ 导出当前筛选列表 (Excel CSV)": "⬇ Export Filtered List (CSV)",
    "全部等级": "All Tiers",
    "S+A 高关联": "Tier S + A",
    "S 级 (≥85)": "Tier S (≥85)",
    "A 级 (65-84)": "Tier A (65–84)",
    "B 级": "Tier B",
    "全部知识库来源": "All KB Sources",
    "仅已克隆/性状库实证": "Verified Cloned Genes Only",
    "水稻 · FunRiceGenes": "Rice · FunRiceGenes",
    "水稻 · Oryzabase": "Rice · Oryzabase",
    "拟南芥 · TAIR / Araport11": "Arabidopsis · TAIR / Araport11",
    "玉米 · MaizeGDB B73 v5": "Maize · MaizeGDB B73 v5",
    "番茄 · Sol Genomics (SGN)": "Tomato · Sol Genomics (SGN)",
    "大豆 · SoyBase Curated": "Soybean · SoyBase Curated",
    "仅自定义克隆库": "Custom Imported KB Only",
    "全部变异等级": "All Impacts",
    "仅 HIGH": "HIGH Only",
    "仅 MODERATE": "MODERATE Only",
    "相关性评级": "Tier & Score",
    "克隆基因 & 编号": "Cloned Gene & ID",
    "农艺表型大类": "Trait Category",
    "表型关键词、功能说明与文献依据": "Phenotype Summary, Function & Literature",
    "变异位点 & 基因型": "Locus & Genotype",
    "编码区影响 & HGVS": "Coding Impact & HGVS",
    "外链数据库 & 操作": "External DB & Action",

    // Primers Tab
    "候选变异验证引物与分子标记设计（Sanger · KASP · CAPS）":
      "Validation Primer & Molecular Marker Designer (Sanger · KASP · CAPS)",
    "基于 SantaLucia (1998) Nearest-Neighbor 热力学模型，纯本地即时计算":
      "Local thermodynamic design using SantaLucia (1998) nearest-neighbor parameters",
    "复制侧翼 FASTA": "Copy Flanking FASTA",
    "导出引物合成单 CSV": "Export Primer Order CSV",
    "快速选择候选变异（HIGH / MODERATE 优先）": "Quick-Select Candidate Variant (HIGH / MODERATE first)",
    "参考基因组 FASTA（自动继承任务配置）": "Reference Genome FASTA (Auto-inherited)",
    "染色体": "Chromosome",
    "物理位置 (1-based)": "Position (1-based)",
    "REF 碱基": "REF Allele",
    "ALT 碱基": "ALT Allele",
    "侧翼提取长度 (bp)": "Flanking Window (bp)",
    "产物下限 (bp)": "Min Amplicon (bp)",
    "产物上限 (bp)": "Max Amplicon (bp)",
    "提取序列并设计引物": "Extract Sequence & Design Primers",
    "侧翼参考序列视图": "Flanking Reference Sequence View",
    "1. Sanger 测序验证 PCR 引物对（Top 3）": "1. Sanger Sequencing PCR Primer Pairs (Top 3)",
    "2. KASP 荧光分型引物套装": "2. KASP Competitive Allele-Specific Primers",
    "FAM / HEX 通用接头": "FAM / HEX Universal Tails",
    "3. CAPS 限制性内切酶切位点扫描": "3. CAPS Restriction Enzyme Site Scan",

    // QC & Exports Tab
    "质控诊断与建议": "QC Diagnostics & Recommendations",
    "测序深度与滑窗摘要": "Depth & Sliding-Window Summary",
    "自动参数调优对照": "Auto-Tuned Parameter Audit",
    "参数项": "Parameter",
    "用户设定": "User Input",
    "解析结果": "Resolved Value",
    "推导依据": "Derivation",
    "可复现命令行": "Reproducible Command Line",
    "复制命令": "Copy Command",
    "输出文件清单": "Output Files & Artifacts",

    // History Drawer
    "历史分析记录": "Analysis History",
    "点击切换结果，支持随时清理本地任务": "Click any run to inspect results or delete local outputs",
    "＋ 新建分析任务": "＋ New Analysis Job",
    "尚无分析记录": "No analysis jobs yet",
    "在资源管理器中查看全部结果": "Open All Runs in Explorer",

    // Genome Hub Modal
    "常用作物参考基因组与注释库（MutMap / BSA-seq 专用）": "Crop Reference Genome & GFF3 Hub (23 Official Assemblies)",
    "内置水稻、玉米、小麦、大豆、番茄、油菜、棉花、花生、黄瓜、马铃薯、拟南芥等 23 套官方配对参考库（FASTA 与 GFF3 染色体命名严格一致），支持工作台内一键下载自动解压，或一键填入当前分析页。":
      "23 curated paired reference assemblies (Rice, Maize, Wheat, Soybean, Tomato, Rapeseed, Cotton, Peanut, Cucumber, Potato, Arabidopsis, etc.) with matching FASTA/GFF3 chromosome IDs — 1-click download & mount.",
    "本地保存目录：": "Local Storage Directory:",
    "更改目录": "Change Dir",
    "刷新扫描": "Rescan",
    "点击「一键选用」将自动填入当前活动页面的参考基因组与 GFF3":
      "Click 'Use Now' to auto-fill Reference FASTA & GFF3 in the active form",
    "更多作物泛基因组与官方数据库门户": "Additional Crop Pan-Genomes & Official Portals",

    // Phenotype KB Modal
    "基因克隆功能数据库管理（五物种离线库 · 在线同步 · 自定义扩展）":
      "Cloned-Gene Phenotype KB Manager (5-Species Offline · Online Sync · Custom Import)",
    "1. 内置官方克隆基因知识库": "1. Built-in Official Cloned-Gene Knowledge Base",
    "↻ 在线同步最新官方库": "↻ Sync Latest Online",
    "2. 导入自定义克隆基因功能表（支持任意作物 / 实验室内部库）":
      "2. Import Custom Cloned-Gene Table (Any Crop / In-House Lab KB)",
    "⬇ 下载标准模板 CSV": "⬇ Download Template CSV",
    "自定义数据库标签名称": "Custom Database Label",
    "本地 CSV / TSV 文件路径": "Local CSV / TSV Path",
    "清空自定义条目": "Clear Custom Entries",
    "导入并立即生效": "Import & Apply",

    // Hardware Diagnostics Modal (Figure 5 Panel B!)
    "💻 本机硬件体检与运行建议": "💻 Pre-Flight Hardware Diagnostics & Optimization",
    "自动评估内存、WSL2 限额与各硬盘剩余空间，帮您选择最顺畅的分析模式":
      "Automatically profiles CPU, physical RAM, WSL2 memory cap, and local drives to prevent OOM & system-drive exhaustion",
    "🔄 重新检测": "🔄 Re-Scan",
    "关闭": "Close",
    "1. 本机分析能力分级预判": "1. Three-Tier Workload Readiness Assessment",
    "2. 各硬盘分区剩余空间（自动保护系统 C 盘）": "2. Local Disk Partition Availability (Auto C: Protection)",
    "3. 针对您电脑的专属优化建议": "3. Tailored Workstation Optimization Advice",

    // Legal / Citations Modal
    "开源许可协议、第三方依赖与数据库学术引用": "Open-Source License, Third-Party Dependencies & Citations",
    "1. 第三方开源软件与生信引擎": "1. Third-Party Open-Source Software & Bioinformatic Engines",
    "上游工具（fastp / minibwa / samtools / bcftools）仅生成调用脚本，不随包分发二进制":
      "Upstream CLI tools (fastp / minibwa / samtools / bcftools) are invoked via scripts only — no binaries bundled",
    "📋 复制英文 SCI 论文引用段落": "📋 Copy Ready-to-Cite Methods Paragraph",
    "组件": "Component",
    "集成方式": "Integration",
    "许可协议": "License",
    "规范学术引用（DOI）": "Citation (DOI)",
    "随包集成源码（保留原始 GPL LICENSE）": "Bundled source (original GPL LICENSE preserved)",
    "仅脚本调用（不打包二进制）": "Script invocation only (no bundled binary)",
    "2. 基因组与克隆基因功能数据库来源及合规边界": "2. Reference Genome & Functional Database Provenance",
    "所有参考基因组 FASTA/GFF3 均不打包，由用户本地直连官方服务器按需下载；受限数据库仅限非营利学术使用":
      "Reference FASTA/GFF3 files are never bundled (downloaded directly by user from official servers); restricted DBs are for academic use",
    "数据库": "Database",
    "接入方式": "Access Mode",
    "官方许可 / 使用条款": "License / Terms",
    "水稻离线索引 + 在线同步": "Rice offline index + online sync",
    "仅限学术免费": "Academic Free Only",
    "ID 映射索引 + 官网直链": "ID mapping + official links",
    "仅官网直链（不打包数据）": "Direct official link (no data bundled)",
    "开放学术/教育": "Open Academic",
    "仅官网门户直链（不打包数据）": "Direct portal link (no data bundled)",
    "官网直链 + 玉米 Entrez 表": "Direct link + Maize Entrez table",
    "拟南芥/玉米公开 FTP 索引": "Arabidopsis/Maize public FTP index",
    "玉米/大豆经典基因索引": "Maize/Soybean classic gene index",
    "番茄 Curated Loci 索引": "Tomato curated loci index",

    // Express WT BAM & Single-Bulk Notices
    "已比对 WT BAM": "Aligned WT BAM",
    "🧪 已开启无亲本单混池模式：请在右侧卡槽 ② 选入 F2 突变池的双端 R1 + R2 FASTQ（或 1 个单样本 VCF）即可一键运行。":
      "🧪 WT-Free Single-Bulk Mode enabled: pick F2 Mutant Bulk paired-end R1 + R2 FASTQ (or a 1-sample VCF) in Slot ② to run.",
    "⚡ 已挂载可复用野生型 WT BAM（跳过 WT 比对）：请在右侧卡槽 ② 选入 F2 突变池双端 R1 + R2 FASTQ。":
      "⚡ Reusable WT BAM mounted (skips WT alignment): pick F2 Mutant Bulk paired-end R1 + R2 FASTQ in Slot ②.",
    "⚠ 已挂载野生型 BAM，请在右侧卡槽 ② 选入 F2 突变池的双端 R1 + R2 FASTQ 文件。":
      "⚠ WT BAM mounted: pick F2 Mutant Bulk paired-end R1 + R2 FASTQ in Slot ②.",
    "⚠ 无亲本单混池比对需要配套参考基因组 FASTA（.fa）：请拖入或从右上角「基因组库」一键选用。":
      "⚠ Reference FASTA (.fa) is required for WT-free single-bulk alignment: drop one or pick from Genome Hub.",

    // Lightbox & KPI Drill-down / Sliding Windows
    "下载原图": "Download Original",
    "查看列表 ↘": "View list ↘",
    "滑动窗口表": "Windows",
    "滑动窗口明细表": "Sliding Windows Table",
    "全部窗口": "All windows",
    "暂无滑动窗口数据": "No sliding window data available",
    "本次任务尚未生成滑动窗口文件（tables/sliding_window.tsv）。":
      "This job did not produce a sliding window table (tables/sliding_window.tsv).",
    "参与统计染色体": "Chromosomes",
    "滑动窗口总数": "Total Sliding Windows",
    "达到 p95 显著窗口（含 p99）": "Significant Windows (≥ p95)",
    "达到 p99 极显著窗口": "Highly Significant Windows (≥ p99)",
    "⬇ 导出当前筛选窗口 (CSV)": "⬇ Export Filtered Windows (CSV)",
    "支持按染色体、显著性（≥ p95 / ≥ p99）与窗口均值排序筛选，默认按峰值从高到低排列":
      "Filter by chromosome, significance (≥ p95 / ≥ p99), or minimum index; sorted by peak value descending by default",
    "按窗口均值从高到低": "Window index (high to low)",
    "按窗口均值从低到高": "Window index (low to high)",
    "＋ 切换/下载其他作物…": "+ Switch / Download Crop…",
    "📂 选本机 FASTA/GFF3": "📂 Local FASTA/GFF3",
  };

  const PLACEHOLDER_EN = {
    "点击右侧“浏览文件”或粘贴本机路径，如 D:\\data\\variants.vcf.gz":
      "Click Browse or paste local VCF path, e.g., D:\\data\\variants.vcf.gz",
    "选择 .gff3 / .gtf 文件…": "Select .gff3 / .gtf annotation file…",
    "选择 .fasta / .fa 文件…": "Select .fasta / .fa reference file…",
    "auto 或整数": "auto or integer",
    "auto 或 kb": "auto or kb",
    "留空画全部，如 chr1,chr2": "Leave blank for all, e.g., Chr1,Chr3",
    "auto 或 0": "auto or 0",
    "任务名称（可选，留空自动按 VCF 文件名命名）": "Job name (optional; defaults to VCF filename)",
    "选择野生型对照 .vcf / .vcf.gz 文件…": "Select wild-type control .vcf / .vcf.gz…",
    "点击右侧“浏览文件”或粘贴本机路径，如 D:\\data\\varieties.vcf.gz":
      "Click Browse or paste local VCF path, e.g., D:\\data\\varieties.vcf.gz",
    "点击上方参考库一键填入，或浏览本地 .fa / .fasta 文件…":
      "Pick a ready genome above or browse local .fa / .fasta…",
    "点击上方参考库一键填入，或浏览本地 .gff3 / .gtf 文件…":
      "Pick a ready genome above or browse local .gff3 / .gtf…",
    "任务名称（可选，留空自动按对照材料命名）": "Job name (optional; defaults to sample pair)",
    "选择或点击下方历史 WT .bam，如 F:\\MutMapStudio_Work\\...\\cultivar.markdup.bam":
      "Select or click a reusable WT .bam below, e.g., F:\\MutMapStudio_Work\\...\\cultivar.markdup.bam",
    "选择参考基因组 FASTA，如 D:\\genome\\IRGSP-1.0.fa":
      "Select reference FASTA, e.g., D:\\genome\\NIP_MSU7.fa",
    "可选：如 D:\\genome\\genes.gff3": "Optional: e.g., D:\\genome\\NIP_MSU7.gff3",
    "选择样本 1 的 R1 (.fq.gz / .fastq.gz)": "Select Sample 1 R1 (.fq.gz / .fastq.gz)",
    "选择样本 1 的 R2 (.fq.gz / .fastq.gz)": "Select Sample 1 R2 (.fq.gz / .fastq.gz)",
    "选择样本 2 的 R1 (.fq.gz / .fastq.gz)": "Select Sample 2 R1 (.fq.gz / .fastq.gz)",
    "选择样本 2 的 R2 (.fq.gz / .fastq.gz)": "Select Sample 2 R2 (.fq.gz / .fastq.gz)",
    "推荐 512M（运行时自动按可用内存防爆）": "Recommended 512M (auto OOM-capped at runtime)",
    "留空默认 ./data/文件名，可填如 /data/bsa/raw": "Default ./data/<file>, or e.g., /data/bsa/raw",
    "上游任务名称（可选，如 rice_ems_rawdata）": "Upstream job name (optional, e.g., rice_ems_clean)",
    "搜索基因编号、名称、功能描述、氨基酸变化…": "Search gene ID, symbol, function, HGVS…",
    "搜索位置、基因、效应、HGVS…": "Search position, gene, effect, HGVS…",
    "不限": "Any",
    "搜索位置、基因、效应…": "Search position, gene, effect…",
    "搜索基因、效应、HGVS…": "Search gene, effect, HGVS…",
    "搜索基因名(sd1/FT/tb1/rin/Dt2)、编号、表型(grain/dwarf/flowering)…":
      "Search gene symbol (Hd16/sd1/FT/tb1), ID, or trait (heading/grain/dwarf)…",
    "选择本地参考基因组 FASTA 文件…": "Select local reference FASTA…",
    "如 chr1": "e.g., Chr3",
    "搜索作物/品种/学名/编号（如 玉米、小麦、TAIR10、R498）…":
      "Search crop, cultivar, species, or assembly (e.g., Rice, NIP, TAIR10, Maize)…",
    "如 小麦克隆库 / 油菜功能基因表": "e.g., Wheat Cloned Genes / Lab KB",
    "选择本地 .csv / .tsv 文件…": "Select local .csv / .tsv file…",
    "搜索染色体、位置…": "Search chrom, position…",
  };

  /* ==================== 动态片段正则英译兜底（覆盖动态渲染的表/胶囊/提示） ==================== */
  const REGEX_EN = [
    [/^第\s*(\d+)\s*\/\s*(\d+)\s*页$/, "Page $1 / $2"],
    [/^共\s*([\d,]+)\s*条(?:匹配)?(?:记录|位点|基因)?$/, "$1 matches"],
    [/^耗时[：:]\s*(.+)$/, "Elapsed: $1"],
    [/^耗时\s*([\d.]+)\s*秒$/, "Runtime $1 s"],
    [/^宽度\s*$/, "Span "],
    [/^峰值\s*$/, "Peak "],
    [/^位点数\s*$/, "Sites "],
    [/^✓ 三算法共识$/, "✓ 3/3 Consensus"],
    [/^([SABC])\s*级$/, "Tier $1"],
    [/^系统盘$/, "System Drive"],
    [/^推荐数据\/缓存盘$/, "Best Scratch Drive"],
    [/^当前工作台所在盘$/, "App Drive"],
    [/^全部\s*\((\d+)\)$/, "All ($1)"],
    [/^水稻\s*\((\d+)\)$/, "Rice ($1)"],
    [/^禾谷类\s*\((\d+)\)$/, "Cereals ($1)"],
    [/^豆类\/油料\s*\((\d+)\)$/, "Legumes & Oil ($1)"],
    [/^茄科\/园艺\s*\((\d+)\)$/, "Solanaceae & Hort ($1)"],
    [/^纤维\/模式\s*\((\d+)\)$/, "Fiber & Model ($1)"],
    [/^一键选用$/, "Use Now"],
    [/^下载$/, "Download"],
    [/^已就绪$/, "Ready"],
    [/^未下载$/, "Not Downloaded"],
    [/^变异\s+([\d,]+)$/, "Variants $1"],
    [/^差异位点\s+([\d,]+)$/, "Diff Sites $1"],
    [/^突变基因\s+([\d,]+)$/, "Mutated Genes $1"],
    [/^候选区\s+([\d,]+)$/, "Regions $1"],
    [/^材料对比$/, "Line Compare"],
    [/^材料 vs 野生型比较$/, "Line vs. WT Compare"],
    [/^全部染色体$/, "All Chromosomes"],
    [/^全部表型大类$/, "All Trait Categories"],
    [/^关闭$/, "Close"],
    [/^水稻$/, "Rice"],
    [/^拟南芥$/, "Arabidopsis"],
    [/^玉米$/, "Maize"],
    [/^番茄$/, "Tomato"],
    [/^大豆$/, "Soybean"],
    [/^抽穗与开花期$/, "Heading & Flowering"],
    [/^产量与粒型$/, "Yield & Grain Size"],
    [/^株型与分蘖$/, "Plant Architecture"],
    [/^品质与营养$/, "Grain Quality & Nutrition"],
    [/^抗病虫害$/, "Biotic Stress Resistance"],
    [/^非生物逆境抗性$/, "Abiotic Stress Tolerance"],
    [/^育性与生殖发育$/, "Fertility & Reproduction"],
    [/^叶片与光合色素$/, "Leaf & Photosynthesis"],
    [/^根系与养分吸收$/, "Nutrient Use, Nodulation & Hormones"],
    [/^养分高效、共生与激素调控$/, "Nutrient Use, Nodulation & Hormones"],
    [/^叶片形态与叶绿素\/衰老$/, "Leaf, Chloroplast & Senescence"],
    [/^粒型\/果实与产量性状$/, "Yield, Grain & Fruit Size"],
    [/^株型与生长发育$/, "Plant Architecture & Growth"],
    [/^抽穗\/开花与生育期$/, "Heading, Flowering & Maturity"],
    [/^育性与花器官发育$/, "Fertility & Reproduction"],
    [/^抗病与抗虫性$/, "Disease & Pest Resistance"],
    [/^抗逆与环境适应$/, "Abiotic Stress Tolerance"],
    [/^品质、成熟与次生代谢$/, "Quality, Ripening & Metabolism"],
    [/^其他已克隆功能基因$/, "Other Cloned Genes"],
    [/性状关键词[：:]/g, "Keywords:"],
    [/^未命中内置克隆库（可在表型页查看或导入自定义库）$/, "Not in built-in cloned-gene KB (import custom CSV in Phenotype tab)"],
    [/^未命中内置克隆库$/, "Not in built-in KB"],
    [/^当前已导入自定义条目[：:]\s*(\d+)\s*条$/, "Custom imported entries: $1"],
  ];

  // UI text only. Never write localized strings to input values, studies or result files.
  const catalog = window.PhenoCatalog;
  Object.assign(HTML_ID_EN, catalog.rich);
  delete HTML_ID_EN["up-card1-desc"];
  delete HTML_ID_EN["up-fastp-desc"];
  const exact = new Map();
  const paired = new Map(), reverse = new Map();
  const cjk = /[\u3400-\u9fff]/;
  const norm = value => value.trim().replace(/\s+/g, " ");
  for (const group of [SPECIES_EN, TRAIT_EN, EXACT_TEXT_EN, PLACEHOLDER_EN, catalog.labels]) {
    for (const [zh, en] of Object.entries(group)) {
      if (cjk.test(zh)) exact.set(norm(zh), en);
    }
  }
  // Match complete message templates with a linear scan for literal separators.
  // No regular expressions assembled from sample names or from input files.
  const patterns = catalog.templates.map(([source, target]) => {
    const parts = source.split("⁂");
    const key = parts.reduce((a,b) => a.length >= b.length ? a : b, "");
    return {parts, key, target, size:source.length - parts.length};
  }).sort((a,b) => b.size - a.size);

  function renderTemplate(value, depth) {
    for (const {parts, key, target} of patterns) {
      const end = parts.length - 1;
      if (!value.includes(key) || !value.startsWith(parts[0]) || !value.endsWith(parts[end])) continue;
      let from = parts[0].length;
      const captures = [];
      for (let i=1; i<=end; i++) {
        const at = i === end ? value.length - parts[i].length : value.indexOf(parts[i], from);
        if (at < from) break;
        captures.push(value.slice(from,at));
        from = at + parts[i].length;
      }
      if (captures.length === end) {
        return target.replace(/@(\d+)/g, (_,n) => {
          const arg = captures[Number(n)] || "";
          return cjk.test(arg) && depth < 4 ? convert(arg, depth+1) : arg;
        });
      }
    }
    return null;
  }

  function convert(value, depth=0) {
    if (!cjk.test(value) || depth > 5) return value;
    const key = norm(value);
    let out = exact.get(key) || paired.get(key);
    if (!out && !value.includes("\n") && /, (纯合|杂合|对照)\]/.test(value)) {
      return value.replace(/, (纯合|杂合|对照)\]/g, (_,zygosity)=>", "+exact.get(zygosity)+"]");
    }
    if (!out && !value.includes("\n") && key.includes(" + ") && key.split(" + ").some(s=>exact.has(s))) {
      return key.split(" + ").map(s=>convert(s,depth+1)).join(" + ");
    }
    if (!out && value.includes("\n")) return value.split("\n").map(line => convert(line,depth)).join("\n");
    if (!out) out = renderTemplate(value.trim(),depth);
    if (!out) {
      const file=key.match(/^(.+?) (\([^()]+\.(?:png|svg|pdf|jpe?g)\))$/i);
      if (file && exact.has(file[1])) return exact.get(file[1])+" "+file[2];
      // Common wrappers added by tables, QC cards and status badges.
      const match = key.match(/^([↓↑·—✓▸⚠↻→]+\s*|\[\d+\/\d+\]\s+)(.+)$/u);
      if (match) return value.replace(value.trim(),()=>match[1]+convert(match[2],depth+1));
      if (key.endsWith(" ↗")) return value.replace(value.trim(),()=>convert(key.slice(0,-2),depth+1)+" ↗");
      if (key.endsWith("。") && key.indexOf("。")===key.length-1) {
        const core=key.slice(0,-1), translated=convert(core,depth+1);
        if (core!==translated) return value.replace(value.trim(),()=>translated.replace(/\.$/,"")+".");
      }
      const counted=key.match(/^(.+?)( \([\d,]+\)| [\d,]+)$/);
      if (counted && exact.has(counted[1])) return value.replace(value.trim(),()=>exact.get(counted[1])+counted[2]);
      const source=key.match(/^(.+) \((水稻|玉米|拟南芥|番茄|大豆)\)(: [\d,]+)$/);
      if (source) return convert(source[1],depth+1)+" ("+exact.get(source[2])+")"+source[3];
    }
    if (!out) {
      for (const [re, rep] of REGEX_EN) {
        re.lastIndex=0;
        if (re.test(key)) { out=key.replace(re,rep); break; }
      }
    }
    if (!out) {
      // Retain punctuation, counts and identifiers around translated labels.
      const parts = key.match(/^((?:[✓✔⚡✦✕↻🧬🧪⚠→•▸🔄📂✨🎉⚙]+\s*|\[\d\d:\d\d:\d\d\]\s*)+)(.+)$/u);
      if (parts) out = parts[1] + convert(parts[2],depth+1);
      else if (key.includes(" · ") || key.includes("；") || key.includes("。")) {
        out=key.split(/( · |；|。)/).map(s=>convert(s,depth+1)).join("");
        if (out!==key) out=out.replace(/。/g,". ").replace(/\.\. /g,". ").replace(/；/g," · ").trim();
      }
    }
    if (!out || out===key) return value;
    return value.replace(value.trim(), () => out);
  }

  function translateStringToEn(raw) {
    return raw && typeof raw==="string" && cjk.test(raw) ? convert(raw) : raw;
  }

  const textCache = new WeakMap(), attributeCache = new WeakMap(), richCache = new WeakMap();
  const skip = "script,style,textarea,[contenteditable=true],[data-i18n-skip='1'],.mail-att-name,.reusable-bam-chip,#genome-storage-path";
  const attributes = ["title","placeholder","aria-label","aria-description","alt","label","data-tooltip","data-zoom-title"];
  function switchValue(raw, saved, lang, put) {
    if (!raw || !raw.trim()) return;
    if (saved && (raw===saved.zh || raw===saved.en)) {
      if (raw!==saved[lang]) put(saved[lang], saved);
      return;
    }
    const source = reverse.get(norm(raw));
    const zh = source ? raw.replace(raw.trim(),()=>source) : raw;
    const en = translateStringToEn(raw);
    if (zh===en) return;
    const pair = {zh,en};
    put(pair[lang], pair);
  }

  function localizeText(node,lang) {
    const el=node.parentElement;
    const raw=node.nodeValue;
    if (!el || !raw || !raw.trim() || el.closest(skip)) return;
    if (el.matches("option") && !el.hasAttribute("value")) el.setAttribute("value",el.value);
    if (el.id==="up-script-preview") {
      const prev=textCache.get(node);
      const zh=prev && raw===prev.en ? prev.zh : raw;
      const en=prev && zh===prev.zh ? prev.en : scriptPreview(zh);
      textCache.set(node,{zh,en});
      if (raw!==(lang==="en"?en:zh)) node.nodeValue=lang==="en"?en:zh;
      return;
    }
    switchValue(raw, textCache.get(node),lang,(v,pair)=>{
      textCache.set(node,pair);
      if (v!==raw) node.nodeValue=v;
    });
  }

  function scriptPreview(raw) {
    // Only translate comments and the program's status messages in the display copy.
    return raw.split("\n").map(line=>{
      if (!cjk.test(line) || !/^\s*#|(?:echo|printf) "/.test(line)) return line;
      for (const [zh,en] of catalog.script) if (line.includes(zh)) line=line.replaceAll(zh,()=>en);
      return line;
    }).join("\n");
  }

  function localizeAttributes(el,lang) {
    if (el.closest(skip)) return;
    let cache=attributeCache.get(el);
    for (const attr of attributes) {
      if (!el.hasAttribute(attr)) continue;
      const raw=el.getAttribute(attr);
      switchValue(raw,cache?.[attr],lang,(v,pair)=>{
        if (!cache) { cache={}; attributeCache.set(el,cache); }
        cache[attr]=pair;
        if (v!==raw) el.setAttribute(attr,v);
      });
    }
  }

  function walk(root,lang) {
    if (root.nodeType===Node.TEXT_NODE) {localizeText(root,lang);return;}
    if (root.nodeType!==Node.ELEMENT_NODE || root.closest(skip)) return;
    localizeAttributes(root,lang);
    const walker=document.createTreeWalker(root, NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT, {
      acceptNode(node) {
        if (node.nodeType===Node.ELEMENT_NODE && node.matches(skip)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    let n;
    while ((n=walker.nextNode())) {
      if (n.nodeType===Node.TEXT_NODE) localizeText(n,lang);
      else if (n.hasAttributes()) localizeAttributes(n,lang);
    }
  }

  function applyDom(lang) {
    if (!document.body) return;
    document.documentElement.lang=lang==="en"?"en":"zh-CN";
    document.title=lang==="en"?"PhenoBSA · Genetic mapping and variant analysis":"PhenoBSA · 基因定位与变异分析工作台";
    for (const b of document.querySelectorAll("#btn-lang-toggle,.dialog-language")) {
      const label=b.querySelector(".lang-toggle-label")||b;
      label.textContent=lang==="en"?"ZH":"EN";
      b.title=lang==="en"?"Switch to Simplified Chinese":"切换到英文";
      b.setAttribute("aria-label",b.title);
    }
    for (const [id,en] of Object.entries(HTML_ID_EN)) {
      const el=document.getElementById(id);
      if (!el) continue;
      if (!richCache.has(el)) richCache.set(el, {zh:el.innerHTML,en});
      const wanted=richCache.get(el)[lang];
      if (el.innerHTML!==wanted) el.innerHTML=wanted;
    }
    walk(document.body,lang);
  }

  // Begin at changed nodes only. SSE log appends do not trigger a page scan.
  function startObserver() {
    if (observer || !window.MutationObserver) return;
    observer=new MutationObserver(records=>{
      if (currentLang!=="en") return;
      const roots=new Set();
      for (const r of records) {
        if (r.type==="attributes") localizeAttributes(r.target,"en");
        else if (r.type==="characterData") roots.add(r.target);
        else r.addedNodes.forEach(n=>roots.add(n));
      }
      for (const node of roots) {
        if (node.isConnected && !roots.has(node.parentNode)) walk(node,"en");
      }
    });
    observer.observe(document.body,{childList:true,subtree:true,characterData:true,
      attributes:true,attributeFilter:attributes});
  }
  let preferenceWrite = Promise.resolve();
  function setLang(lang) {
    if (!["zh","en"].includes(lang) || currentLang===lang) return;
    currentLang=lang;
    try { localStorage.setItem(STORAGE_KEY,lang); } catch {}
    preferenceWrite=preferenceWrite.then(()=>fetch("/api/settings/ui-language",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({language:lang}),keepalive:true
    })).then(r=>{if(!r.ok) throw new Error(String(r.status));})
      .catch(()=>console.warn("Could not save the package language. Browser preference retained."));
    applyDom(lang);
    window.dispatchEvent(new CustomEvent("phenobsa:langchange",{detail:{lang}}));
  }
  function toggleLang() { setLang(currentLang==="en"?"zh":"en"); }
  function t(zh,en) {
    if (typeof zh==="string" && typeof en==="string" && zh!==en && zh.trim() && en.trim() &&
        zh.length<1024 && cjk.test(zh) && !/<[a-z]/i.test(zh)) {
      if (paired.size>2048) { paired.clear(); reverse.clear(); }
      paired.set(norm(zh),en.trim());
      reverse.set(norm(en),zh.trim());
    }
    return currentLang==="en"?en:zh;
  }


  function speciesLabel(speciesCode, zhFallback) {
    if (currentLang !== "en") return zhFallback || speciesCode || "通用作物";
    const key = String(speciesCode || "").trim().toLowerCase();
    return SPECIES_EN[key] || SPECIES_EN[zhFallback] || speciesCode || "Crop";
  }

  function traitLabel(catId, zhFallback) {
    if (currentLang !== "en") return zhFallback || catId || "";
    const key = String(catId || "").trim().toLowerCase();
    return TRAIT_EN[key] || TRAIT_EN[zhFallback] || zhFallback || catId || "";
  }

  window.PhenoI18n = {
    getLang: () => currentLang,
    isEn: () => currentLang === "en",
    setLang,
    toggleLang,
    applyDom: () => applyDom(currentLang),
    t,
    speciesLabel,
    traitLabel,
    translateStringToEn,
    message: text => currentLang === "en" ? translateStringToEn(text) : text,
  };
  window.t = t;

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".dialog-language").forEach(el=>el.addEventListener("click",toggleLang));
    const btn = document.getElementById("btn-lang-toggle");
    if (btn) {
      btn.addEventListener("click", toggleLang);
    }
    applyDom(currentLang);
    startObserver();
  });
})();
