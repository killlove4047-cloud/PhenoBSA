"""独立子进程分析执行器：安全运行 VCF 样本抽取与 mutmap.run_plot_pipeline。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import traceback

from app.upstream_pipeline import (
    can_use_wsl_fast_tmp,
    choose_upstream_work_dir,
    generate_upstream_bundle,
    win_to_wsl_path,
)
from app.vcf_utils import prepare_two_sample_vcf


def _parse_auto_int(value: str | int) -> object:
    if isinstance(value, int):
        return value
    s = str(value).strip().lower()
    if s == "" or s == "auto":
        return "auto"
    return int(float(s))


def emit_stage(stage: str, message: str) -> None:
    print(f"@@STAGE:{stage}@@ {message}", flush=True)


def main() -> int:
    if len(sys.argv) < 2:
        sys.stderr.write("Usage: python -m app.worker <job_payload.json>\n")
        return 2

    payload_path = sys.argv[1]
    with open(payload_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    cfg = payload["config"]
    job_dir = payload["job_dir"]
    out_dir = payload["out_dir"]
    os.makedirs(out_dir, exist_ok=True)

    # 若为 WSL2 端到端 Raw/Clean Data 任务，先在 WSL2 中跑完上游 FASTQ -> VCF
    if cfg.get("job_type") == "fastq_wsl":
        emit_stage("prepare", "正在生成上游测序脚本并通过 WSL2 执行（FASTQ → VCF）...")
        up_dir = os.path.join(job_dir, "upstream")
        default_work = os.path.join(up_dir, "work")
        hint_paths = [
            cfg.get("sample1_r1"),
            cfg.get("sample1_r2"),
            cfg.get("sample2_r1"),
            cfg.get("sample2_r2"),
            cfg.get("ref_path"),
        ]
        chosen_work, space_notice = choose_upstream_work_dir(
            default_work_dir=default_work,
            job_id=payload.get("job_id") or os.path.basename(job_dir),
            hint_paths=[p for p in hint_paths if p],
        )
        if space_notice:
            print(space_notice, flush=True)

        use_fast_tmp, fast_tmp_notice = can_use_wsl_fast_tmp(
            sample1_paths=[p for p in (cfg.get("sample1_r1"), cfg.get("sample1_r2")) if p],
            sample2_paths=[p for p in (cfg.get("sample2_r1"), cfg.get("sample2_r2")) if p],
            distro=(cfg.get("wsl_distro") or "").strip() or None,
        )
        print(fast_tmp_notice, flush=True)

        up_cfg = dict(cfg)
        up_cfg["target_env"] = "wsl"
        up_cfg["out_dir"] = chosen_work
        up_cfg["use_native_fast_tmp"] = use_fast_tmp
        bundle = generate_upstream_bundle(up_dir, up_cfg)
        wsl_script = win_to_wsl_path(bundle["run_script_path"])
        distro = (cfg.get("wsl_distro") or "").strip()
        wsl_cmd = ["wsl"]
        if distro:
            wsl_cmd.extend(["-d", distro])
        wsl_cmd.extend(["--", "bash", wsl_script])

        print(f"[上游 WSL2] 执行命令: {' '.join(wsl_cmd)}", flush=True)
        proc = subprocess.Popen(
            wsl_cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line.rstrip("\r\n"), flush=True)
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"WSL2 上游流程执行失败（退出码 {rc}），请检查上方详细诊断日志。")

        produced_vcf = bundle["expected_vcf_path"]
        if not os.path.isfile(produced_vcf):
            raise FileNotFoundError(f"上游运行完成但未找到产出 VCF：{produced_vcf}")

        # 若上游在大容量非 C 盘运行，将轻量标准 VCF、索引与质控日志镜像回任务目录，方便归档与复用
        if os.path.normcase(os.path.abspath(chosen_work)) != os.path.normcase(os.path.abspath(default_work)):
            local_vcf_dir = os.path.join(default_work, "vcf")
            os.makedirs(local_vcf_dir, exist_ok=True)
            local_vcf = os.path.join(local_vcf_dir, os.path.basename(produced_vcf))
            shutil.copy2(produced_vcf, local_vcf)
            if os.path.isfile(produced_vcf + ".tbi"):
                shutil.copy2(produced_vcf + ".tbi", local_vcf + ".tbi")
            for sub in ("qc", "logs"):
                src_sub = os.path.join(chosen_work, sub)
                dst_sub = os.path.join(default_work, sub)
                if os.path.isdir(src_sub):
                    shutil.copytree(src_sub, dst_sub, dirs_exist_ok=True)
            produced_vcf = local_vcf
            print(f"[空间保护] 已将最终标准 VCF 回传归档至：{produced_vcf}（中间 BAM 保留于 {chosen_work} 便于断点续跑）", flush=True)

        cfg["vcf_path"] = produced_vcf
        cfg["sample1_index"] = 0
        cfg["sample2_index"] = 1
        print(f"[上游 WSL2] 已产出标准双样本 VCF，开始无缝衔接下游全可视化分析：{produced_vcf}", flush=True)

    # 分支 A：任意材料 / 品种 vs 野生型比较突变与受累基因分析模式
    if cfg.get("mode") == "compare":
        from app.compare_analyzer import run_compare_pipeline
        from app.phenotype_linker import PhenotypeKnowledgeBase, build_genotype_phenotype_analysis

        res = run_compare_pipeline(cfg=cfg, out_dir=out_dir, stage_cb=emit_stage)
        try:
            proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            runs_root = os.path.dirname(os.path.abspath(job_dir))
            kb = PhenotypeKnowledgeBase(project_root=proj_root, runs_dir=runs_root)
            ph = build_genotype_phenotype_analysis(
                out_dir=out_dir,
                mode="compare",
                kb=kb,
                out_format=str(cfg.get("out_format", "png")),
                dpi=int(cfg.get("dpi", 200)),
            )
            pk = ph.get("kpi") or {}
            print(
                f"[基因型-表型克隆库关联] 完成：命中 {pk.get('n_cloned_genes', 0)} 个已克隆/性状基因"
                f"（S/A 级高关联 {pk.get('n_sa_genes', 0)} 个，覆盖 {pk.get('n_trait_categories_hit', 0)} 个农艺表型大类）。",
                flush=True,
            )
        except Exception as exc:
            print(f"[基因型-表型克隆库关联] 非致命警告：{exc}", flush=True)
        kpi = res.get("kpi") or {}
        emit_stage("done", "材料对比突变分析与基因型-表型关联汇总完毕！")
        meta_out = os.path.join(job_dir, "worker_result.json")
        with open(meta_out, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "mode": "compare",
                    "n_variants_kept": kpi.get("n_variants", 0),
                    "n_mutated_genes": kpi.get("n_mutated_genes", 0),
                    "n_coding_genes": kpi.get("n_coding_genes", 0),
                    "n_high_impact": kpi.get("n_high_variants", 0),
                },
                fh,
                ensure_ascii=False,
                indent=2,
            )
        return 0

    # 分支 B：MutMap / MutMap+ BSA-seq 阶段 1：VCF 预处理与样本列抽取
    emit_stage("prepare", "正在校验输入 VCF 并检查样本列映射...")
    prepared_vcf_path = os.path.join(job_dir, "prepared_input.vcf.gz")
    active_vcf, extracted, prep_msg = prepare_two_sample_vcf(
        src_vcf=cfg["vcf_path"],
        sample1_idx=int(cfg.get("sample1_index", 0)),
        sample2_idx=int(cfg.get("sample2_index", 1)),
        dst_vcf_gz=prepared_vcf_path,
    )
    print(f"[预处理] {prep_msg}", flush=True)

    # 导入 MutMap 引擎（在子进程中隔离 matplotlib 和 sys.exit）
    from mutmap import PlotConfig, run_plot_pipeline

    mutmap_plus = cfg.get("mode") == "mutmap_plus"
    no_auto = not bool(cfg.get("auto_params", True))

    gff_path = (cfg.get("gff_path") or "").strip() or None
    ref_path = (cfg.get("ref_path") or "").strip() or None
    if gff_path and not ref_path:
        raise ValueError("启用 GFF3/GTF 基因注释时，必须同时指定参考基因组 FASTA 文件。")

    if not gff_path:
        emit_stage("annotate_skip", "未提供 GFF3/GTF，跳过内置基因注释步骤。")

    plot_cfg = PlotConfig(
        vcf=active_vcf,
        out=out_dir,
        ref=ref_path,
        gff=gff_path,
        n_bulk=int(cfg.get("n_bulk", 20)),
        n_wt_bulk=int(cfg["n_wt_bulk"]) if (mutmap_plus and cfg.get("n_wt_bulk")) else None,
        mutmap_plus=mutmap_plus,
        window=_parse_auto_int(cfg.get("window", "auto")),
        step=_parse_auto_int(cfg.get("step", "auto")),
        min_depth=_parse_auto_int(cfg.get("min_depth", "auto")),
        max_depth=_parse_auto_int(cfg.get("max_depth", "auto")),
        min_contig_len=_parse_auto_int(cfg.get("min_contig_len", "auto")),
        no_auto_params=no_auto,
        min_snpindex=float(cfg.get("min_snpindex", 0.3)),
        strand_bias=int(cfg.get("strand_bias", 7)),
        null_method=str(cfg.get("null_method", "exact")),
        n_rep=int(cfg.get("n_rep", 5000)),
        seed=int(cfg.get("seed", 42)),
        indel=bool(cfg.get("include_indel", False)),
        chroms=(cfg.get("chroms") or "").strip() or None,
        max_contigs=int(cfg.get("max_contigs", 50)),
        out_format=str(cfg.get("out_format", "png")),
        dpi=int(cfg.get("dpi", 200)),
        line_colors=str(cfg.get("line_colors", "#007AFF,#FF9500,#FF3B30")),
        dot_color=str(cfg.get("dot_color", "#8E9AAF")),
        igv=bool(cfg.get("igv", False)),
        html_report=bool(cfg.get("html_report", True)),
    )

    summary = run_plot_pipeline(plot_cfg)

    # 按染色体汇总统计全部 SNP-index 位点并生成 Excel 友好导出表
    try:
        from app.chrom_stats import build_chrom_snp_index_stats

        cs = build_chrom_snp_index_stats(
            out_dir=out_dir,
            mode=cfg.get("mode", "mutmap"),
            vcf_path=active_vcf,
        )
        tot = cs.get("total") or {}
        print(
            f"[染色体 SNP 系数统计] 完成：共统计 {len(cs.get('chroms') or [])} 条染色体、"
            f"{tot.get('n_sites', 0)} 个位点（≥p95: {tot.get('n_p95', 0)}，≥p99: {tot.get('n_p99', 0)}），"
            f"已导出 chrom_snp_index_summary.csv 与 snp_index_sites_by_chrom.csv。",
            flush=True,
        )
    except Exception as exc:
        print(f"[染色体 SNP 系数统计] 非致命警告：{exc}", flush=True)

    n_consensus_3 = 0
    if bool(cfg.get("multi_method", True)):
        emit_stage("multi_method", "正在运行多算法 BSA 交叉验证（G'-value · ED⁴ · 三算法共识区间）...")
        try:
            from app.bsa_algorithms import run_multi_method_cross_validation
            mm_res = run_multi_method_cross_validation(
                vcf_path=active_vcf,
                out_dir=out_dir,
                summary=summary,
                out_format=str(cfg.get("out_format", "png")),
                dpi=int(cfg.get("dpi", 200)),
            )
            mc = mm_res.get("method_counts") or {}
            n_consensus_3 = int(mc.get("consensus_3_of_3", 0))
            print(
                f"[多算法交叉验证] 完成：SNP-index 区间 {mc.get('snp_index_regions', 0)} 个，"
                f"G'-value 区间 {mc.get('g_prime_regions', 0)} 个，"
                f"ED⁴ 区间 {mc.get('ed4_regions', 0)} 个，"
                f"三算法高置信共识区 {n_consensus_3} 个。",
                flush=True,
            )
        except Exception as exc:
            print(f"[多算法交叉验证] 跳过或出现非致命警告：{exc}", flush=True)
    else:
        emit_stage("multi_method_skip", "未启用多算法交叉验证，跳过。")

    # 自动关联内置克隆基因功能库（FunRiceGenes + Oryzabase + 自定义库），生成基因型-表型总览
    try:
        from app.phenotype_linker import PhenotypeKnowledgeBase, build_genotype_phenotype_analysis

        proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        runs_root = os.path.dirname(os.path.abspath(job_dir))
        kb = PhenotypeKnowledgeBase(project_root=proj_root, runs_dir=runs_root)
        ph = build_genotype_phenotype_analysis(
            out_dir=out_dir,
            mode=cfg.get("mode", "mutmap"),
            kb=kb,
            out_format=str(cfg.get("out_format", "png")),
            dpi=int(cfg.get("dpi", 200)),
        )
        pk = ph.get("kpi") or {}
        print(
            f"[基因型-表型克隆库关联] 完成：命中 {pk.get('n_cloned_genes', 0)} 个已克隆/性状基因"
            f"（S/A 级高关联 {pk.get('n_sa_genes', 0)} 个，覆盖 {pk.get('n_trait_categories_hit', 0)} 个农艺表型大类）。",
            flush=True,
        )
    except Exception as exc:
        print(f"[基因型-表型克隆库关联] 非致命警告：{exc}", flush=True)

    emit_stage("done", "全部分析与可视化报告生成完毕！")
    meta_out = os.path.join(job_dir, "worker_result.json")
    with open(meta_out, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "extracted_vcf": extracted,
                "active_vcf": active_vcf,
                "n_variants_kept": summary.get("n_variants_kept", 0),
                "n_candidate_regions": len(summary.get("candidate_regions") or []),
                "n_consensus_3": n_consensus_3,
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )
    return 0


if __name__ == "__main__":
    try:
        code = main()
        sys.exit(code)
    except SystemExit as exc:
        if isinstance(exc.code, int):
            sys.exit(exc.code)
        sys.exit(1 if exc.code else 0)
    except Exception as exc:
        sys.stderr.write(f"[ERROR] {exc}\n")
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
