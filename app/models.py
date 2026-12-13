"""后端请求与响应的数据模型定义（Pydantic）。"""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class VcfInspectRequest(BaseModel):
    path: str = Field(..., description="本地 VCF / VCF.GZ 文件绝对路径")


class FileDialogRequest(BaseModel):
    language: Literal["zh", "en"] = "zh"
    kind: Literal["vcf", "fastq", "fasta", "gff", "csv", "bam", "folder"] = "vcf"
    initial_dir: Optional[str] = None


class FastqInspectRequest(BaseModel):
    r1_path: str = Field(..., description="R1 FASTQ / FQ.GZ 文件路径")
    r2_path: str = Field(..., description="R2 FASTQ / FQ.GZ 文件路径")
    data_type: Literal["raw", "clean"] = Field(default="raw", description="测序数据类型：raw（原始下机）或 clean（已去接头）")


class UpstreamConfigRequest(BaseModel):
    name: str = Field(default="", description="上游流程任务名称")
    data_type: Literal["raw", "clean"] = Field(default="raw", description="测序数据类型：raw 或 clean")
    mode: Literal["mutmap", "mutmap_plus", "compare"] = "mutmap"
    ref_path: str = Field(..., description="参考基因组 FASTA 路径")
    gff_path: Optional[str] = Field(default=None, description="基因注释 GFF3/GTF 路径（可选，供下游自动衔接）")
    sample1_r1: str = Field(default="", description="野生型亲本 / WT 混池 R1 FASTQ（复用 WT BAM 或无亲本单混池模式可留空）")
    sample1_r2: str = Field(default="", description="野生型亲本 / WT 混池 R2 FASTQ（复用 WT BAM 或无亲本单混池模式可留空）")
    wt_bam_path: Optional[str] = Field(default=None, description="可选：直接复用已比对好的野生型 BAM 文件，跳过 WT 比对与去重")
    single_bulk_vs_ref: bool = Field(default=False, description="无亲本单混池 MutMap (vs Reference) 模式：仅比对突变体混池并与参考基因组比较")
    ems_only: bool = Field(default=False, description="单混池 MutMap 下仅保留经典 EMS 转换 (G>A / C>T) 以抑制非 EMS 背景噪音")
    sample2_r1: str = Field(..., description="突变体混池 R1 FASTQ")
    sample2_r2: str = Field(..., description="突变体混池 R2 FASTQ")
    run_fastp: Optional[bool] = Field(default=None, description="留空按数据类型决定，Raw 开启，Clean 跳过")
    keep_clean_fastq: bool = Field(default=False, description="需要保留 fastp 清洗后的双端 FASTQ 时分步处理")
    parallel_samples: bool = Field(default=True, description="资源充足时允许两样本并行")
    aligner: Literal["minibwa", "bwa-mem2", "bwa"] = "minibwa"
    threads: int = Field(default=0, ge=0, le=256, description="0 表示自动按本机 CPU 核数自适应拉满多线程")
    sort_mem: str = Field(default="auto", pattern=r"(?i)^(auto|[1-9][0-9]{0,5}[MG])$")
    min_mq: int = Field(default=40, ge=0, le=60)
    min_bq: int = Field(default=18, ge=0, le=40)
    adjust_mq: int = Field(default=50, ge=0, le=100)
    skip_indels: bool = Field(default=False)
    fastp_strict_order: bool = Field(
        default=False,
        description="是否强制 fastp 流式单线程以保证严格比特级读段顺序；关闭时启用多线程流式提速",
    )
    use_wsl_ref_cache: bool = Field(
        default=True,
        description="WSL2 下将位于 /mnt/ 的参考基因组与索引热缓存到 Linux 原生 ext4 提速",
    )
    target_env: Literal["wsl", "linux_server"] = "linux_server"
    remote_prefix: str = Field(default="", description="远程 Linux 服务器数据目录前缀（可选）")
    remote_out_dir: str = Field(default="./mutmap_upstream_out", description="远程服务器输出目录")
    conda_env: str = Field(default="mutmap")
    wsl_distro: Optional[str] = None
    work_drive: Optional[str] = Field(
        default=None,
        description="可选：手动指定上游大文件工作盘符（如 'F:' 或 'auto'），留空/auto 时自动避开 C 盘并选空间最充裕的可用硬盘",
    )
    vcf_name: Optional[str] = Field(
        default=None,
        description="可选：自定义输出 VCF 文件名（留空时自动按材料名与对照/参考基因组名生成，如 M12_vs_WT.NIP.vcf.gz）",
    )
    # 下游衔接参数（WSL2 端到端运行时自动传给下游分析）
    n_bulk: int = Field(default=20, ge=1, le=5000)
    n_wt_bulk: Optional[int] = Field(default=20, ge=1, le=5000)
    include_indel: bool = Field(default=False)
    multi_method: bool = Field(default=True)


class OpenExplorerRequest(BaseModel):
    path: str


class GenomeStorageRequest(BaseModel):
    storage_dir: str = Field(..., description="参考基因组本地保存根目录")


class VcfArchiveDirRequest(BaseModel):
    archive_dir: str = Field(..., description="上游生成 VCF 的集中保存目录")


class PhenotypeImportRequest(BaseModel):
    file_path: Optional[str] = Field(default=None, description="本地自定义克隆基因 CSV/TSV 文件路径")
    csv_text: Optional[str] = Field(default=None, description="或直接传入 CSV/TSV 文本内容")
    db_name: str = Field(default="自定义克隆库", description="自定义数据库名称标签")
    replace: bool = Field(default=False, description="是否替换已有自定义条目（默认追加合并）")


class ExpressAnalyzeRequest(BaseModel):
    paths: list[str] = Field(default_factory=list, description="用户添加/拖入的通用附件本地路径列表")
    wt_paths: list[str] = Field(default_factory=list, description="用户显式指定的野生型亲本/对照文件路径列表（支持 FASTQ / VCF / 复用 BAM）")
    mut_paths: list[str] = Field(default_factory=list, description="用户显式指定的 F2 突变株混池/待测材料文件路径列表")
    intent: Literal["mutmap", "mutmap_plus", "compare"] = Field(
        default="mutmap",
        description="用户一键选择的大白话分析目标：mutmap / mutmap_plus / compare",
    )
    single_bulk_vs_ref: bool = Field(
        default=False,
        description="是否启用无亲本单混池 MutMap (vs Reference) 模式",
    )


class MultiFileDialogRequest(BaseModel):
    language: Literal["zh", "en"] = "zh"
    initial_dir: Optional[str] = None
    title: Optional[str] = None


class JobCreateRequest(BaseModel):
    name: str = Field(default="", description="任务显示名称")
    vcf_path: str = Field(..., description="输入 VCF / VCF.GZ 路径（材料对比 two_vcf 模式下为待测材料 VCF）")
    mode: Literal["mutmap", "mutmap_plus", "compare"] = Field(
        default="mutmap",
        description="mutmap（亲本 vs 突变池）、mutmap_plus（野生型池 vs 突变池）或 compare（任意材料/品种 vs 野生型对比突变分析）",
    )
    sample1_index: int = Field(default=0, ge=0, description="亲本 / 野生型对照所在样本列索引（0-based）")
    sample2_index: int = Field(default=1, ge=0, description="突变体池 / 待测材料所在样本列索引（0-based）")
    sample1_name: Optional[str] = None
    sample2_name: Optional[str] = None

    # 材料对比模式专属参数（mode == 'compare' 时生效）
    compare_input_mode: Literal["joint_vcf", "two_vcf", "single_vcf_vs_ref"] = Field(
        default="joint_vcf",
        description="joint_vcf（多样本 VCF 选两列）/ two_vcf（两个独立 VCF）/ single_vcf_vs_ref（单样本对比参考基因组）",
    )
    wt_vcf_path: Optional[str] = Field(default=None, description="two_vcf 模式下的野生型对照 VCF 路径")
    compare_min_depth: int = Field(default=5, ge=0, le=5000, description="材料对比最小测序深度过滤")
    compare_min_qual: float = Field(default=20.0, ge=0.0, description="材料对比最小 QUAL 过滤")
    compare_min_alt_af: float = Field(default=0.2, ge=0.0, le=1.0, description="待测材料最小 ALT 支持率")
    compare_wt_max_alt_af: float = Field(default=0.1, ge=0.0, le=1.0, description="野生型 0/0 位点允许的最大噪声 ALT 比例")
    compare_zygosity: Literal["all", "hom_only", "het_only"] = Field(default="all", description="保留基因型：all / hom_only / het_only")
    compare_diff_scope: Literal["target_mutations", "all_diff"] = Field(
        default="target_mutations",
        description="target_mutations（待测材料新增突变）/ all_diff（包含野生型独有差异）",
    )
    compare_ems_only: bool = Field(default=False, description="是否仅保留经典 EMS 诱变类型（G>A / C>T）")

    # 可选基因注释输入
    ref_path: Optional[str] = Field(default=None, description="参考基因组 FASTA 路径（GFF 注释时必需）")
    gff_path: Optional[str] = Field(default=None, description="GFF3 / GTF 基因注释文件路径")

    # 可选无亲本单混池 MutMap (vs Reference) 参数
    single_bulk_vs_ref: bool = Field(
        default=False,
        description="是否启用无亲本单混池 MutMap 模式（将参考基因组作为虚拟 0/0 野生型亲本）",
    )
    ems_only: bool = Field(
        default=False,
        description="是否仅保留经典 EMS 诱变转换（G>A / C>T），推荐用于无亲本单混池 MutMap 降噪",
    )

    # 核心生物学参数
    n_bulk: int = Field(default=20, ge=1, le=5000, description="突变体池个体数")
    n_wt_bulk: Optional[int] = Field(default=None, ge=1, le=5000, description="野生型池个体数（MutMap+）")

    # 自动参数与统计参数
    auto_params: bool = Field(default=True, description="是否启用 v3.0 智能自动调参")
    window: str = Field(default="auto", description="滑窗大小 (kb) 或 auto")
    step: str = Field(default="auto", description="滑窗步长 (kb) 或 auto")
    min_depth: str = Field(default="auto", description="最小测序深度或 auto")
    max_depth: str = Field(default="auto", description="最大测序深度或 auto")
    min_contig_len: str = Field(default="auto", description="最短参与绘图的 contig 长度 (bp) 或 auto")

    min_snpindex: float = Field(default=0.3, ge=0.0, lt=1.0, description="最小 SNP-index 阈值")
    strand_bias: int = Field(default=7, ge=0, description="链偏好性过滤阈值（0 表示关闭）")
    null_method: Literal["exact", "sim"] = Field(default="exact", description="显著性空分布算法")
    n_rep: int = Field(default=5000, ge=100, le=100000, description="蒙特卡洛模拟次数（sim 模式）")
    seed: int = Field(default=42, description="随机种子")
    include_indel: bool = Field(default=False, description="是否在滑窗和绘图中包含 INDEL")

    # 绘图与导出选项
    chroms: Optional[str] = Field(default=None, description="仅绘制指定染色体（逗号分隔）")
    max_contigs: int = Field(default=50, ge=1, le=500, description="最多显示的 contig 数量")
    out_format: Literal["png", "svg", "pdf"] = Field(default="png", description="静态图输出格式")
    dpi: int = Field(default=200, ge=72, le=600, description="静态图分辨率 DPI")
    line_colors: str = Field(default="#007AFF,#FF9500,#FF3B30", description="均值,p95,p99 曲线颜色")
    dot_color: str = Field(default="#8E9AAF", description="散点颜色")
    igv: bool = Field(default=False, description="是否额外导出 .igv 轨道文件")
    html_report: bool = Field(default=True, description="是否生成离线交互式 report.html")
    multi_method: bool = Field(default=True, description="是否并行运行 G'-value 与 ED^4 多算法交叉验证")


class PrimerDesignRequest(BaseModel):
    job_id: Optional[str] = Field(default=None, description="关联任务 ID（自动读取任务参考基因组 FASTA）")
    fasta_path: Optional[str] = Field(default=None, description="显式指定参考基因组 FASTA 路径（优先于 job_id）")
    chrom: str = Field(..., description="染色体/Contig 名称")
    pos: int = Field(..., ge=1, description="变异 1-based 物理位置")
    ref: str = Field(..., min_length=1, description="参考等位基因 REF")
    alt: str = Field(..., min_length=1, description="突变等位基因 ALT")
    flank_bp: int = Field(default=250, ge=100, le=1000, description="上下游侧翼序列提取长度 (bp)")
    min_prod: int = Field(default=150, ge=80, le=1500, description="Sanger 扩增产物最小长度 (bp)")
    max_prod: int = Field(default=450, ge=120, le=2000, description="Sanger 扩增产物最大长度 (bp)")
    opt_tm: float = Field(default=60.0, ge=50.0, le=70.0, description="目标引物退火温度 Tm (°C)")
    gene: Optional[str] = None
    effect: Optional[str] = None


class BatchPrimerVariant(BaseModel):
    chrom: str = Field(..., description="染色体/Contig 名称")
    pos: int = Field(..., ge=1, description="变异 1-based 物理位置")
    ref: str = Field(..., min_length=1, description="参考等位基因 REF")
    alt: str = Field(..., min_length=1, description="突变等位基因 ALT")
    gene: Optional[str] = None
    effect: Optional[str] = None


class BatchPrimerDesignRequest(BaseModel):
    job_id: Optional[str] = Field(default=None, description="关联任务 ID")
    fasta_path: Optional[str] = Field(default=None, description="显式指定参考基因组 FASTA 路径")
    variants: list[BatchPrimerVariant] = Field(..., min_length=1, max_length=20, description="待批量设计的候选变异列表（最多 20 个）")
    flank_bp: int = Field(default=250, ge=100, le=1000)
    min_prod: int = Field(default=150, ge=80, le=1500)
    max_prod: int = Field(default=450, ge=120, le=2000)
    opt_tm: float = Field(default=60.0, ge=50.0, le=70.0)


class JobSummaryResponse(BaseModel):
    id: str
    name: str
    mode: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    stage: str
    stage_label: str
    progress: int
    created_at: str
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_sec: Optional[float] = None
    error: Optional[str] = None
    vcf_name: str
    has_gff: bool
    n_variants_kept: Optional[int] = None
    n_candidate_regions: Optional[int] = None
    n_mutated_genes: Optional[int] = None
    n_coding_genes: Optional[int] = None
    n_high_impact: Optional[int] = None
    has_report: bool = False
    out_dir: str
    config: dict[str, Any]
