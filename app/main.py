"""PhenoBSA —— FastAPI 主服务入口与本地启动器。"""

from __future__ import annotations

import argparse
import os
import platform
import re
import socket
import sys
import threading
import time
from typing import Optional
from urllib.parse import quote
import webbrowser

from app.ui_locale import LanguagePreference, read_language, write_language
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from app import __version__ as STUDIO_VERSION
from app.summary_report import build_cloning_summary_report_html, write_cloning_summary_report
from app.chrom_stats import (
    export_filtered_chrom_sites_csv,
    export_filtered_sliding_windows_csv,
    query_chrom_sites,
    query_sliding_windows,
)
from app.compare_analyzer import (
    export_compare_genes_csv,
    export_compare_variants_csv,
    query_compare_genes,
    query_compare_variants,
)
from app.express_helper import (
    analyze_express_attachments,
    classify_attachment_role,
    sanitize_upload_filename,
)
from app.genome_hub import GenomeHubManager
from app.hardware_check import inspect_system_hardware
from app.models import (
    ExpressAnalyzeRequest,
    FastqInspectRequest,
    FileDialogRequest,
    GenomeStorageRequest,
    JobCreateRequest,
    MultiFileDialogRequest,
    OpenExplorerRequest,
    PhenotypeImportRequest,
    BatchPrimerDesignRequest,
    PrimerDesignRequest,
    UpstreamConfigRequest,
    VcfArchiveDirRequest,
    VcfInspectRequest,
)
from app.phenotype_linker import (
    CUSTOM_TEMPLATE_CSV,
    PhenotypeKnowledgeBase,
    build_genotype_phenotype_analysis,
    export_phenotype_correlations_csv,
    query_phenotype_correlations,
)
from app.primer_designer import design_batch_variant_markers, design_variant_markers
from app.runner import COMPARE_STAGES, JobManager, PIPELINE_STAGES
from app.upstream_pipeline import (
    choose_upstream_work_dir,
    detect_upstream_env,
    discover_reusable_wt_bams,
    generate_upstream_bundle,
    inspect_fastq_pair,
    list_archived_vcfs,
    list_available_work_drives,
    set_vcf_archive_dir,
)
from app.vcf_utils import ensure_demo_dataset, inspect_vcf
from app.wsl_installer import WslAutoInstaller, probe_bios_virtualization, reboot_to_uefi_bios
from app.win_dialog import (
    open_in_explorer,
    open_native_file_dialog,
    open_native_multi_file_dialog,
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(PROJECT_ROOT, "app", "static")
RUNS_DIR = os.path.join(PROJECT_ROOT, "runs")
SAMPLE_DIR = os.path.join(PROJECT_ROOT, "sample_data")
MUTMAP_EXAMPLE_DIR = os.path.join(PROJECT_ROOT, "vendor", "MutMap-master", "example")

os.makedirs(RUNS_DIR, exist_ok=True)
os.makedirs(SAMPLE_DIR, exist_ok=True)

phenotype_kb = PhenotypeKnowledgeBase(project_root=PROJECT_ROOT, runs_dir=RUNS_DIR)
job_manager = JobManager(project_root=PROJECT_ROOT, runs_dir=RUNS_DIR, phenotype_kb=phenotype_kb)
genome_hub = GenomeHubManager(project_root=PROJECT_ROOT, runs_dir=RUNS_DIR)
wsl_installer = WslAutoInstaller(project_root=PROJECT_ROOT, runs_dir=RUNS_DIR)

app = FastAPI(
    title="PhenoBSA",
    version=STUDIO_VERSION,
    description="Windows 本地全可视化 BSA-seq 与表型关联基因克隆工作台（支持中英双语切换）",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_ui_cache(request: Request, call_next):
    """本地工作台 HTML/CSS/JS 禁用浏览器强缓存，确保每次升级后无需 Ctrl+F5 立即看到最新界面。"""
    response = await call_next(request)
    p = request.url.path
    if p == "/" or p.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/runs", StaticFiles(directory=RUNS_DIR), name="runs")


@app.get("/")
def serve_index():
    # A package setting also applies on a newly assigned localhost port.
    with open(os.path.join(STATIC_DIR, "index.html"), encoding="utf-8") as index:
        text = index.read()
    language = read_language(RUNS_DIR)
    if language:
        text = text.replace('<html lang="zh-CN">', f'<html lang="zh-CN" data-ui-language="{language}">', 1)
    return Response(content=text, media_type="text/html")


@app.post("/api/settings/ui-language")
def save_ui_language(preference: LanguagePreference, request: Request):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(status_code=403, detail="Local workspace only")
    try:
        write_language(RUNS_DIR, preference)
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Cannot save UI language") from exc
    return {"language": preference.language}


@app.get("/api/health")
def api_health():
    mutmap_ver = "unknown"
    try:
        import mutmap
        mutmap_ver = getattr(mutmap, "__version__", "3.0.0")
    except Exception:
        pass
    return {
        "status": "ok",
        "studio_version": STUDIO_VERSION,
        "guide_pending": not os.path.exists(os.path.join(RUNS_DIR, ".guide-v2-done")),
        "mutmap_version": mutmap_ver,
        "python_version": platform.python_version(),
        "os": f"{platform.system()} {platform.release()}",
        "project_root": PROJECT_ROOT,
        "runs_dir": RUNS_DIR,
        "stages": PIPELINE_STAGES,
        "compare_stages": COMPARE_STAGES,
    }


@app.post("/api/guide/seen")
def api_guide_seen():
    """Remember a skip or completion for this installation, even on a different local port."""
    try:
        with open(os.path.join(RUNS_DIR, ".guide-v2-done"), "a", encoding="ascii"):
            pass
    except OSError as exc:
        raise HTTPException(status_code=503, detail="无法保存使用向导状态") from exc
    return {"saved": True}


@app.get("/api/system/hardware")
def api_system_hardware():
    """实时检测本机 CPU、内存、WSL2 限额及各硬盘分区容量，并给出三档分析可行性与配置建议。"""
    try:
        return inspect_system_hardware(app_dir=PROJECT_ROOT)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"本机硬件体检失败：{exc}") from exc


@app.get("/api/demo")
def api_demo():
    try:
        demos = ensure_demo_dataset(SAMPLE_DIR, MUTMAP_EXAMPLE_DIR)
        return {"demos": demos}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"准备示例数据失败：{exc}") from exc


@app.post("/api/dialog/open")
def api_dialog_open(req: FileDialogRequest):
    selected = open_native_file_dialog(kind=req.kind, initial_dir=req.initial_dir, language=req.language)
    return {"path": selected, "cancelled": selected is None}


@app.post("/api/dialog/open-multi")
def api_dialog_open_multi(req: MultiFileDialogRequest):
    paths = open_native_multi_file_dialog(initial_dir=req.initial_dir, title=req.title, language=req.language)
    return {"paths": paths, "cancelled": len(paths) == 0}


@app.post("/api/express/upload")
async def api_express_upload(
    request: Request,
    filename: str = Query(..., min_length=1, max_length=260),
):
    """零依赖流式上传拖拽附件（如同邮箱添加附件，支持大文件分片落盘）。"""
    safe_name = sanitize_upload_filename(filename)
    upload_root = os.path.join(RUNS_DIR, "_uploads", time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(upload_root, exist_ok=True)
    dest_path = os.path.join(upload_root, safe_name)
    # 若同秒重名，自动附加序号
    idx = 1
    while os.path.exists(dest_path):
        dest_path = os.path.join(upload_root, f"{idx}_{safe_name}")
        idx += 1

    total_bytes = 0
    try:
        with open(dest_path, "wb") as out_fh:
            async for chunk in request.stream():
                if chunk:
                    out_fh.write(chunk)
                    total_bytes += len(chunk)
    except Exception as exc:
        try:
            if os.path.exists(dest_path):
                os.remove(dest_path)
        except OSError:
            pass
        raise HTTPException(status_code=500, detail=f"接收附件失败：{exc}") from exc

    if total_bytes == 0:
        try:
            os.remove(dest_path)
        except OSError:
            pass
        raise HTTPException(status_code=400, detail="上传的附件内容为空。")

    role = classify_attachment_role(safe_name)
    return {
        "path": dest_path,
        "name": safe_name,
        "role": role,
        "size_bytes": total_bytes,
    }


@app.post("/api/express/analyze")
def api_express_analyze(req: ExpressAnalyzeRequest):
    """一键剖析全部已附文件：自动分类、显式/自动 WT vs F2 突变池配对、VCF/FASTQ 体检、本机基因组自动匹配。"""
    try:
        return analyze_express_attachments(
            paths=req.paths,
            wt_paths=req.wt_paths,
            mut_paths=req.mut_paths,
            intent=req.intent,
            genome_hub=genome_hub,
            demo_dir=MUTMAP_EXAMPLE_DIR,
            single_bulk_vs_ref=req.single_bulk_vs_ref,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"解析附件失败：{exc}") from exc


@app.post("/api/explorer/open")
def api_explorer_open(req: OpenExplorerRequest):
    ok = open_in_explorer(req.path)
    if not ok:
        raise HTTPException(status_code=400, detail="无法打开指定路径，请确认文件或目录存在。")
    return {"ok": True}


@app.post("/api/vcf/inspect")
def api_vcf_inspect(req: VcfInspectRequest):
    path = req.path.strip().strip('"').strip("'")
    if not path or not os.path.isfile(path):
        raise HTTPException(status_code=404, detail=f"找不到指定 VCF 文件：{path}")
    try:
        return inspect_vcf(path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"解析 VCF 失败：{exc}") from exc


@app.get("/api/jobs")
def api_list_jobs():
    return {"jobs": job_manager.list_jobs(), "stages": PIPELINE_STAGES}


@app.post("/api/jobs")
def api_create_job(req: JobCreateRequest):
    vcf_path = req.vcf_path.strip().strip('"').strip("'")
    if not os.path.isfile(vcf_path):
        raise HTTPException(status_code=400, detail=f"VCF 文件不存在：{vcf_path}")

    wt_vcf_path = (req.wt_vcf_path or "").strip().strip('"').strip("'") or None
    if req.mode == "compare":
        if req.compare_input_mode == "joint_vcf" and req.sample1_index == req.sample2_index:
            raise HTTPException(status_code=400, detail="野生型对照与待测材料不能选择相同的样本列。")
        if req.compare_input_mode == "two_vcf":
            if not wt_vcf_path or not os.path.isfile(wt_vcf_path):
                raise HTTPException(status_code=400, detail=f"双独立 VCF 模式下必须提供有效的野生型对照 VCF 文件：{wt_vcf_path or '未指定'}")
    else:
        if not req.single_bulk_vs_ref and req.sample1_index == req.sample2_index:
            raise HTTPException(status_code=400, detail="亲本/野生型池与突变体池不能选择相同的样本列。")

    gff_path = (req.gff_path or "").strip().strip('"').strip("'") or None
    ref_path = (req.ref_path or "").strip().strip('"').strip("'") or None
    if gff_path:
        if not os.path.isfile(gff_path):
            raise HTTPException(status_code=400, detail=f"GFF3/GTF 文件不存在：{gff_path}")
        if not ref_path or not os.path.isfile(ref_path):
            raise HTTPException(status_code=400, detail="启用 GFF3/GTF 注释时必须提供有效的参考基因组 FASTA 文件。")
    if ref_path and not os.path.isfile(ref_path):
        raise HTTPException(status_code=400, detail=f"参考基因组 FASTA 文件不存在：{ref_path}")

    cfg = req.model_dump()
    cfg["vcf_path"] = vcf_path
    cfg["wt_vcf_path"] = wt_vcf_path
    cfg["gff_path"] = gff_path
    cfg["ref_path"] = ref_path

    job = job_manager.create_and_start_job(cfg)
    return {"job": job}


@app.get("/api/jobs/{job_id}")
def api_get_job(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return {"job": job, "logs": job_manager.get_logs(job_id)}


@app.get("/api/jobs/{job_id}/stream")
async def api_stream_job(job_id: str):
    if not job_manager.get_job(job_id):
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return StreamingResponse(
        job_manager.stream_job_events(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/jobs/{job_id}/cancel")
def api_cancel_job(job_id: str):
    ok = job_manager.cancel_job(job_id)
    if not ok:
        raise HTTPException(status_code=400, detail="任务未处于运行状态或不存在。")
    return {"ok": True}


@app.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: str, clean_work_dir: bool = False):
    ok = job_manager.delete_job(job_id, clean_work_dir=clean_work_dir)
    if not ok:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return {"ok": True}


@app.get("/api/jobs/{job_id}/results")
def api_job_results(job_id: str):
    res = job_manager.get_job_results(job_id)
    if not res:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return res


@app.get("/api/jobs/{job_id}/summary-report")
def api_job_summary_report(
    job_id: str,
    download: bool = False,
    lang: str = "",
):
    job = job_manager.get_job(job_id)
    res = job_manager.get_job_results(job_id)
    if not job or not res:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    effective_lang = "en" if (lang.lower() == "en" or (not lang and read_language(RUNS_DIR) == "en")) else "zh"
    html_text = build_cloning_summary_report_html(res, job["out_dir"], lang=effective_lang)
    try:
        write_cloning_summary_report(res, job["out_dir"], lang=effective_lang)
    except Exception:
        pass
    if download:
        raw_name = str(job.get("name") or job_id)
        safe_stem = re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fa5]+", "_", raw_name).strip("._-")[:64] or job_id
        fname = f"{safe_stem}_cloning_report.html"
        ascii_fb = re.sub(r"[^A-Za-z0-9._-]+", "_", fname).strip("_") or "cloning_report.html"
        return Response(
            content=html_text.encode("utf-8"),
            media_type="text/html; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{ascii_fb}"; filename*=UTF-8\'\'{quote(fname)}'
            },
        )
    return HTMLResponse(content=html_text)


@app.get("/api/jobs/{job_id}/chrom-sites")
def api_job_chrom_sites(
    job_id: str,
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: float | None = None,
    search: str = "",
    sort_by: str = "pos",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 100,
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return query_chrom_sites(
        out_dir=job["out_dir"],
        mode=job.get("mode", "mutmap"),
        chrom=chrom,
        sig=sig,
        min_index=min_index,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@app.get("/api/jobs/{job_id}/chrom-sites/export")
def api_job_chrom_sites_export(
    job_id: str,
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: float | None = None,
    search: str = "",
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    filename, data = export_filtered_chrom_sites_csv(
        out_dir=job["out_dir"],
        mode=job.get("mode", "mutmap"),
        chrom=chrom,
        sig=sig,
        min_index=min_index,
        search=search,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/jobs/{job_id}/sliding-windows")
def api_job_sliding_windows(
    job_id: str,
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: float | None = None,
    search: str = "",
    sort_by: str = "snp_index",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 100,
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return query_sliding_windows(
        out_dir=job["out_dir"],
        mode=job.get("mode", "mutmap"),
        chrom=chrom,
        sig=sig,
        min_index=min_index,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@app.get("/api/jobs/{job_id}/sliding-windows/export")
def api_job_sliding_windows_export(
    job_id: str,
    chrom: str = "ALL",
    sig: str = "ALL",
    min_index: float | None = None,
    search: str = "",
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    filename, data = export_filtered_sliding_windows_csv(
        out_dir=job["out_dir"],
        mode=job.get("mode", "mutmap"),
        chrom=chrom,
        sig=sig,
        min_index=min_index,
        search=search,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/jobs/{job_id}/compare/genes")
def api_job_compare_genes(
    job_id: str,
    impact: str = "ALL",
    chrom: str = "ALL",
    hom_only: bool = False,
    gene_body_only: bool = False,
    search: str = "",
    sort_by: str = "impact",
    page: int = 1,
    page_size: int = 50,
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return query_compare_genes(
        out_dir=job["out_dir"],
        impact=impact,
        chrom=chrom,
        hom_only=hom_only,
        gene_body_only=gene_body_only,
        search=search,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )


@app.get("/api/jobs/{job_id}/compare/genes/export")
def api_job_compare_genes_export(
    job_id: str,
    impact: str = "ALL",
    chrom: str = "ALL",
    hom_only: bool = False,
    gene_body_only: bool = False,
    search: str = "",
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    filename, data = export_compare_genes_csv(
        out_dir=job["out_dir"],
        impact=impact,
        chrom=chrom,
        hom_only=hom_only,
        gene_body_only=gene_body_only,
        search=search,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/jobs/{job_id}/compare/variants")
def api_job_compare_variants(
    job_id: str,
    chrom: str = "ALL",
    impact: str = "ALL",
    diff_type: str = "ALL",
    var_type: str = "ALL",
    gene: str = "",
    search: str = "",
    sort_by: str = "impact",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 80,
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return query_compare_variants(
        out_dir=job["out_dir"],
        chrom=chrom,
        impact=impact,
        diff_type=diff_type,
        var_type=var_type,
        gene=gene,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@app.get("/api/jobs/{job_id}/compare/variants/export")
def api_job_compare_variants_export(
    job_id: str,
    chrom: str = "ALL",
    impact: str = "ALL",
    diff_type: str = "ALL",
    var_type: str = "ALL",
    gene: str = "",
    search: str = "",
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    filename, data = export_compare_variants_csv(
        out_dir=job["out_dir"],
        chrom=chrom,
        impact=impact,
        diff_type=diff_type,
        var_type=var_type,
        gene=gene,
        search=search,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/primers/design")
def api_design_primers(req: PrimerDesignRequest):
    fasta_path = (req.fasta_path or "").strip().strip('"').strip("'") or None
    if not fasta_path and req.job_id:
        job = job_manager.get_job(req.job_id)
        if job:
            fasta_path = (job.get("config") or {}).get("ref_path") or None

    if not fasta_path or not os.path.isfile(fasta_path):
        raise HTTPException(
            status_code=400,
            detail="提取侧翼序列与设计引物需要有效的参考基因组 FASTA 文件。请在下方指定本地 FASTA 路径。",
        )

    try:
        return design_variant_markers(
            fasta_path=fasta_path,
            chrom=req.chrom,
            pos_1=req.pos,
            ref_allele=req.ref,
            alt_allele=req.alt,
            flank_bp=req.flank_bp,
            min_prod=req.min_prod,
            max_prod=req.max_prod,
            opt_tm=req.opt_tm,
            gene_name=req.gene,
            effect=req.effect,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"引物设计失败：{exc}") from exc


@app.post("/api/primers/design-batch")
def api_design_primers_batch(req: BatchPrimerDesignRequest):
    fasta_path = (req.fasta_path or "").strip().strip('"').strip("'") or None
    if not fasta_path and req.job_id:
        job = job_manager.get_job(req.job_id)
        if job:
            fasta_path = (job.get("config") or {}).get("ref_path") or None
    if not fasta_path or not os.path.isfile(fasta_path):
        raise HTTPException(
            status_code=400,
            detail="批量设计引物需要有效的参考基因组 FASTA 文件。请先指定本地 FASTA 路径。",
        )
    try:
        return design_batch_variant_markers(
            fasta_path=fasta_path,
            variants=[v.model_dump() for v in req.variants],
            flank_bp=req.flank_bp,
            min_prod=req.min_prod,
            max_prod=req.max_prod,
            opt_tm=req.opt_tm,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"批量引物设计失败：{exc}") from exc


@app.get("/api/upstream/env")
def api_upstream_env(conda_env: str = "mutmap", force: bool = False):
    return detect_upstream_env(conda_env=conda_env, force_refresh=force)


@app.get("/api/upstream/reusable-bams")
def api_upstream_reusable_bams():
    """自动扫描本机历史任务与工作盘中已比对去重的野生型 BAM 文件，供一键复用提速。"""
    return {"bams": discover_reusable_wt_bams(RUNS_DIR)}


@app.get("/api/upstream/drives")
def api_upstream_drives():
    """返回本机所有可用硬盘分区及剩余空间，以及自动模式默认选用的盘符。"""
    return list_available_work_drives(RUNS_DIR)


@app.get("/api/upstream/cache")
def api_upstream_cache():
    """统计各盘 MutMapStudio_Work 工作盘缓存占用（运行中 / 已完成 / 已删除任务残留）。"""
    return job_manager.inspect_work_drive_cache()


@app.post("/api/upstream/cache/clean")
def api_upstream_cache_clean(include_completed: bool = False):
    """清理工作盘缓存：默认只清已删除任务的残留，可选连同已完成任务；绝不触碰运行中任务。"""
    return job_manager.clean_work_drive_cache(include_completed=include_completed)


@app.get("/api/upstream/vcf-archive")
def api_upstream_vcf_archive():
    """列出上游比对集中保存目录中的全部材料 VCF 文件及目录路径。"""
    return list_archived_vcfs(RUNS_DIR)


@app.post("/api/upstream/vcf-archive/dir")
def api_set_upstream_vcf_archive_dir(req: VcfArchiveDirRequest):
    """自定义多材料上游比对生成 VCF 的集中保存目录。"""
    try:
        new_dir = set_vcf_archive_dir(RUNS_DIR, req.archive_dir)
        res = list_archived_vcfs(RUNS_DIR)
        res["archive_dir"] = new_dir
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"设置 VCF 保存目录失败：{exc}") from exc


@app.get("/api/upstream/setup/status")
def api_upstream_setup_status():
    return wsl_installer.get_status()


@app.post("/api/upstream/setup/start")
def api_upstream_setup_start(conda_env: str = "mutmap", install_drive: Optional[str] = None):
    return wsl_installer.start(conda_env=conda_env, install_drive=install_drive)


@app.post("/api/upstream/setup/cancel")
def api_upstream_setup_cancel():
    return wsl_installer.cancel()


@app.get("/api/upstream/setup/bios-check")
def api_upstream_setup_bios_check():
    return probe_bios_virtualization()


@app.post("/api/upstream/setup/reboot-bios")
def api_upstream_setup_reboot_bios(request: Request):
    # Only the confirmation button in this local workbench may request the UEFI restart.
    if (request.url.hostname not in {"127.0.0.1", "localhost", "::1"}
            or request.headers.get("origin") != f"{request.url.scheme}://{request.url.netloc}"
            or request.headers.get("x-phenobsa-confirm") != "uefi-restart"):
        raise HTTPException(status_code=403, detail="请在本机工作台确认是否重启进入 UEFI。")
    if wsl_installer.get_status().get("state") != "bios_required":
        raise HTTPException(status_code=409, detail="当前无需进入 UEFI，请重新检测环境。")
    try:
        return reboot_to_uefi_bios(delay_seconds=5)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/upstream/demo")
def api_upstream_demo():
    """返回官方自带的成对 FASTQ 示例（同时供 Raw Data 与 Clean Data 演示体验）。"""
    c_r1 = os.path.join(MUTMAP_EXAMPLE_DIR, "mutmap_cultivar.1.fastq.gz")
    c_r2 = os.path.join(MUTMAP_EXAMPLE_DIR, "mutmap_cultivar.2.fastq.gz")
    b_r1 = os.path.join(MUTMAP_EXAMPLE_DIR, "mutmap_bulk.1.fastq.gz")
    b_r2 = os.path.join(MUTMAP_EXAMPLE_DIR, "mutmap_bulk.2.fastq.gz")
    ref = os.path.join(MUTMAP_EXAMPLE_DIR, "mutmap_ref.fasta")
    gff = os.path.join(MUTMAP_EXAMPLE_DIR, "mutmap_genes.gff3")
    available = all(os.path.isfile(p) for p in (c_r1, c_r2, b_r1, b_r2, ref))
    base_demo = {
        "name": "官方 Raw Data 示例 (Cultivar vs Bulk PE100)",
        "data_type": "raw",
        "mode": "mutmap",
        "ref_path": ref if os.path.isfile(ref) else "",
        "gff_path": gff if os.path.isfile(gff) else "",
        "sample1_r1": c_r1 if os.path.isfile(c_r1) else "",
        "sample1_r2": c_r2 if os.path.isfile(c_r2) else "",
        "sample2_r1": b_r1 if os.path.isfile(b_r1) else "",
        "sample2_r2": b_r2 if os.path.isfile(b_r2) else "",
        "n_bulk": 20,
    }
    clean_demo = dict(
        base_demo,
        name="官方 Clean Data 直连示例 (Cultivar vs Bulk PE100)",
        data_type="clean",
    )
    return {
        "available": available,
        "demo": base_demo,
        "clean_demo": clean_demo,
    }


@app.post("/api/upstream/inspect-fastq")
def api_inspect_fastq(req: FastqInspectRequest):
    r1 = req.r1_path.strip().strip('"').strip("'")
    r2 = req.r2_path.strip().strip('"').strip("'")
    try:
        return inspect_fastq_pair(r1, r2, data_type=req.data_type)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"FASTQ 体检失败：{exc}") from exc


@app.post("/api/upstream/generate")
def api_generate_upstream(req: UpstreamConfigRequest):
    from datetime import datetime
    import re as _re

    default_tag = "cleandata_bsa" if req.data_type == "clean" else "rawdata_bsa"
    safe_tag = _re.sub(r"[^A-Za-z0-9_\u4e00-\u9fa5-]+", "_", (req.name or "").strip())[:36] or default_tag
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder_name = f"{stamp}_{safe_tag}"
    script_dir = os.path.join(RUNS_DIR, "upstream_scripts", folder_name)
    try:
        cfg_dict = req.model_dump()
        if req.target_env == "wsl" and req.work_drive:
            chosen_dir, _ = choose_upstream_work_dir(
                default_work_dir=os.path.join(script_dir, "work"),
                job_id=folder_name,
                preferred_drive=req.work_drive,
            )
            cfg_dict["out_dir"] = chosen_dir
        bundle = generate_upstream_bundle(script_dir, cfg_dict)
        bundle["run_script_url"] = f"/runs/upstream_scripts/{folder_name}/run_upstream_bsa.sh"
        bundle["setup_script_url"] = f"/runs/upstream_scripts/{folder_name}/setup_bioenv.sh"
        bundle["env_yml_url"] = f"/runs/upstream_scripts/{folder_name}/environment_upstream.yml"
        return bundle
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"生成上游脚本失败：{exc}") from exc


@app.post("/api/upstream/run-wsl")
def api_run_upstream_wsl(req: UpstreamConfigRequest):
    env_info = detect_upstream_env(conda_env=req.conda_env)
    if not env_info.get("can_run_wsl"):
        # 若命中了极少数冷启动抖动，再强制复检一次避免误拦截
        env_info = detect_upstream_env(conda_env=req.conda_env, force_refresh=True, max_attempts=3)
    if not env_info.get("can_run_wsl"):
        reason = (
            f"已检测到 WSL2 ({env_info.get('default_distro')})，但缺少 samtools / bcftools / 比对器"
            if env_info.get("wsl_ready")
            else "未能连接到本机 WSL2 发行版（请确认 WSL2 已安装且未处于系统更新挂起状态）"
        )
        raise HTTPException(
            status_code=400,
            detail=f"本机尚未检测到完整的 WSL2 与上游生信工具链（{reason}）。请先点击“一键自动配置本机环境”或“生成上游流程脚本包”。",
        )
    tools = env_info.get("tools") or {}
    need_qc = req.data_type == "raw" if req.run_fastp is None else req.run_fastp
    missing = [name for name in [req.aligner, "samtools", "bcftools", "tabix"] if not tools.get(name)]
    if need_qc and not tools.get("fastp"):
        missing.append("fastp")
    if missing:
        raise HTTPException(status_code=400, detail="本次任务缺少工具 " + ", ".join(missing) + "，请补齐环境或在工作台选择已安装的比对器。")
    wt_bam_clean = (req.wt_bam_path or "").strip().strip('"').strip("'") or None
    is_single_bulk = bool(req.single_bulk_vs_ref) and req.mode in ("mutmap", "compare")
    required_files = [
        ("参考基因组 FASTA", req.ref_path),
        ("突变体池 R1 FASTQ", req.sample2_r1),
        ("突变体池 R2 FASTQ", req.sample2_r2),
    ]
    if is_single_bulk:
        pass
    elif wt_bam_clean:
        required_files.append(("复用的野生型 BAM", wt_bam_clean))
    else:
        required_files.extend([
            ("样本 1 R1 FASTQ", req.sample1_r1),
            ("样本 1 R2 FASTQ", req.sample1_r2),
        ])
    for label, p in required_files:
        clean_p = (p or "").strip().strip('"').strip("'")
        if not clean_p or not os.path.isfile(clean_p):
            raise HTTPException(status_code=400, detail=f"{label} 文件不存在：{clean_p or '未指定'}")

    cfg = req.model_dump()
    cfg["run_fastp"] = need_qc
    cfg["wt_bam_path"] = wt_bam_clean if not is_single_bulk else None
    cfg["single_bulk_vs_ref"] = is_single_bulk
    if req.mode == "compare" and is_single_bulk:
        cfg["compare_input_mode"] = "single_vcf_vs_ref"
        cfg["ems_only"] = False
    cfg["job_type"] = "fastq_wsl"
    cfg["vcf_path"] = os.path.basename(req.sample2_r1)
    cfg["wsl_distro"] = req.wsl_distro or env_info.get("default_distro")
    cfg["auto_params"] = True
    cfg["html_report"] = True
    job = job_manager.create_and_start_job(cfg)
    return {"job": job}


@app.get("/api/genomes")
def api_list_genomes():
    return genome_hub.list_genomes()


@app.post("/api/genomes/{genome_id}/download")
def api_download_genome(genome_id: str):
    try:
        return genome_hub.start_download(genome_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"启动下载失败：{exc}") from exc


@app.post("/api/genomes/storage")
def api_set_genome_storage(req: GenomeStorageRequest):
    try:
        new_dir = genome_hub.set_storage_dir(req.storage_dir)
        res = genome_hub.list_genomes()
        res["storage_dir"] = new_dir
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"设置存储目录失败：{exc}") from exc


# ==================== 基因克隆功能数据库与基因型-表型关联 API ====================

@app.get("/api/pheno-db/status")
def api_pheno_db_status():
    return phenotype_kb.get_status()


@app.post("/api/pheno-db/sync")
def api_pheno_db_sync():
    return phenotype_kb.start_online_sync()


@app.post("/api/pheno-db/import")
def api_pheno_db_import(req: PhenotypeImportRequest):
    try:
        return phenotype_kb.import_custom_csv(
            file_path=(req.file_path or "").strip().strip('"').strip("'") or None,
            csv_text=req.csv_text,
            db_name=req.db_name,
            replace=req.replace,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"导入自定义克隆基因库失败：{exc}") from exc


@app.delete("/api/pheno-db/custom")
def api_pheno_db_clear_custom():
    return phenotype_kb.clear_custom_db()


@app.get("/api/pheno-db/template")
def api_pheno_db_template():
    return Response(
        content=CUSTOM_TEMPLATE_CSV.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="custom_cloned_genes_template.csv"'},
    )


@app.get("/api/jobs/{job_id}/phenotype/correlations")
def api_job_phenotype_correlations(
    job_id: str,
    tier: str = "ALL",
    trait_cat: str = "ALL",
    source_scope: str = "ALL",
    impact: str = "ALL",
    chrom: str = "ALL",
    search: str = "",
    sort_by: str = "score",
    page: int = 1,
    page_size: int = 60,
    species: str = "ALL",
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    return query_phenotype_correlations(
        out_dir=job["out_dir"],
        tier=tier,
        trait_cat=trait_cat,
        source_scope=source_scope,
        impact=impact,
        chrom=chrom,
        search=search,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
        species=species,
    )


@app.get("/api/jobs/{job_id}/phenotype/correlations/export")
def api_job_phenotype_correlations_export(
    job_id: str,
    tier: str = "ALL",
    trait_cat: str = "ALL",
    source_scope: str = "ALL",
    impact: str = "ALL",
    chrom: str = "ALL",
    search: str = "",
    species: str = "ALL",
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    filename, data = export_phenotype_correlations_csv(
        out_dir=job["out_dir"],
        tier=tier,
        trait_cat=trait_cat,
        source_scope=source_scope,
        impact=impact,
        chrom=chrom,
        search=search,
        species=species,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/jobs/{job_id}/phenotype/refresh")
def api_job_phenotype_refresh(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="找不到指定任务。")
    ph = build_genotype_phenotype_analysis(
        out_dir=job["out_dir"],
        mode=job.get("mode", "mutmap"),
        kb=phenotype_kb,
    )
    ph = dict(ph)
    ph["corr_csv_url"] = f"/runs/{job_id}/out/{ph['corr_csv_rel']}"
    ph["gene_csv_url"] = f"/runs/{job_id}/out/{ph['gene_csv_rel']}"
    if ph.get("plot_rel"):
        ph["plot_url"] = f"/runs/{job_id}/out/{ph['plot_rel']}"
    return {"phenotype": ph}


def _pick_free_port(preferred: int = 18765) -> int:
    for port in range(preferred, preferred + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return preferred


def main() -> None:
    parser = argparse.ArgumentParser(description="启动 PhenoBSA 本地可视化基因克隆工作台")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=0, help="监听端口（0 表示自动从 18765 起分配空闲端口）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开系统浏览器")
    args = parser.parse_args()

    port = args.port if args.port > 0 else _pick_free_port(18765)
    url = f"http://{args.host}:{port}"

    print("=" * 60, flush=True)
    print(f"  PhenoBSA v{STUDIO_VERSION} Ready (Bilingual EN / 中文)", flush=True)
    print(f"  Local URL: {url}", flush=True)
    print("  Press Ctrl+C to shut down safely", flush=True)
    print("=" * 60, flush=True)

    if not args.no_browser:
        def _open_later():
            time.sleep(1.1)
            try:
                webbrowser.open(url)
            except Exception:
                pass

        threading.Thread(target=_open_later, daemon=True).start()

    uvicorn.run(app, host=args.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
