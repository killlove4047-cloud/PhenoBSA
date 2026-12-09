"""任务队列、子进程调度、日志流式推送、进度阶段追踪与结果汇总管理器。"""

from __future__ import annotations

import asyncio
import csv
from datetime import datetime
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from typing import Any, Optional
import uuid


PIPELINE_STAGES = [
    {"id": "prepare", "label": "VCF 预处理", "progress": 10},
    {"id": "annotate", "label": "GFF3 注释", "progress": 24},
    {"id": "depth", "label": "深度与调参", "progress": 38},
    {"id": "index", "label": "SNP-index", "progress": 54},
    {"id": "window", "label": "滑窗候选区", "progress": 68},
    {"id": "plot", "label": "出版级绘图", "progress": 80},
    {"id": "report", "label": "交互报告", "progress": 89},
    {"id": "multi_method", "label": "多算法验证", "progress": 96},
]

COMPARE_STAGES = [
    {"id": "prepare", "label": "读取与质控", "progress": 16},
    {"id": "compare", "label": "差异位点检出", "progress": 42},
    {"id": "annotate", "label": "GFF3 基因注释", "progress": 68},
    {"id": "genes", "label": "突变基因汇总", "progress": 84},
    {"id": "plot", "label": "图表与文件导出", "progress": 94},
]

STAGE_LABELS = {s["id"]: s["label"] for s in PIPELINE_STAGES}
for _cs in COMPARE_STAGES:
    STAGE_LABELS.setdefault(_cs["id"], _cs["label"])
STAGE_LABELS["queued"] = "等待启动"
STAGE_LABELS["done"] = "分析完成"
STAGE_LABELS["failed"] = "运行失败"
STAGE_LABELS["cancelled"] = "已手动终止"


def stages_for_mode(mode: Optional[str]) -> list[dict[str, Any]]:
    return COMPARE_STAGES if mode == "compare" else PIPELINE_STAGES


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class JobManager:
    def __init__(self, project_root: str, runs_dir: str, phenotype_kb: Any = None):
        self.project_root = project_root
        self.runs_dir = runs_dir
        self.phenotype_kb = phenotype_kb
        os.makedirs(self.runs_dir, exist_ok=True)
        self.index_path = os.path.join(self.runs_dir, "jobs.json")
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._procs: dict[str, subprocess.Popen] = {}
        self._logs: dict[str, list[str]] = {}
        self._load_index()

    def _load_index(self) -> None:
        if not os.path.isfile(self.index_path):
            return
        try:
            with open(self.index_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                for jid, job in data.items():
                    # 服务重启后，之前处于运行中的任务标记为中断
                    if job.get("status") in ("queued", "running"):
                        job["status"] = "failed"
                        job["stage"] = "failed"
                        job["stage_label"] = "上次运行因服务关闭中断"
                        job["error"] = "任务在后台执行期间服务已关闭，请重新提交运行。"
                    self._jobs[jid] = job
        except Exception:
            self._jobs = {}

    def _save_index(self) -> None:
        tmp = self.index_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self._jobs, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.index_path)

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._jobs.values())
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def get_logs(self, job_id: str) -> list[str]:
        with self._lock:
            if job_id in self._logs:
                return list(self._logs[job_id])
        log_path = os.path.join(self.runs_dir, job_id, "job.log")
        if os.path.isfile(log_path):
            with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
                return [line.rstrip("\r\n") for line in fh]
        return []

    def create_and_start_job(self, config: dict[str, Any]) -> dict[str, Any]:
        job_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        job_dir = os.path.join(self.runs_dir, job_id)
        out_dir = os.path.join(job_dir, "out")
        os.makedirs(out_dir, exist_ok=True)

        mode = config.get("mode", "mutmap")
        vcf_name = os.path.basename(config.get("vcf_path", ""))
        display_name = (config.get("name") or "").strip()
        if not display_name:
            if mode == "compare":
                mode_tag = "材料对比"
            elif mode == "mutmap_plus":
                mode_tag = "MutMap+"
            else:
                mode_tag = "MutMap"
            base = vcf_name.replace(".vcf.gz", "").replace(".vcf.bgz", "").replace(".vcf", "")
            display_name = f"{mode_tag} - {base}"

        has_gff = bool((config.get("gff_path") or "").strip())
        has_mm = bool(config.get("multi_method", True))
        active_stages = stages_for_mode(mode)
        job = {
            "id": job_id,
            "name": display_name,
            "mode": mode,
            "stages": active_stages,
            "status": "queued",
            "stage": "queued",
            "stage_label": STAGE_LABELS["queued"],
            "stage_states": {
                s["id"]: (
                    "skipped"
                    if (s["id"] == "annotate" and not has_gff and mode != "compare")
                    or (s["id"] == "multi_method" and not has_mm)
                    else "pending"
                )
                for s in active_stages
            },
            "progress": 2,
            "created_at": _now_iso(),
            "started_at": None,
            "finished_at": None,
            "duration_sec": None,
            "error": None,
            "vcf_name": vcf_name,
            "has_gff": has_gff,
            "n_variants_kept": None,
            "n_candidate_regions": None,
            "n_mutated_genes": None,
            "n_coding_genes": None,
            "n_high_impact": None,
            "has_report": False,
            "out_dir": out_dir,
            "config": config,
        }

        payload_path = os.path.join(job_dir, "payload.json")
        with open(payload_path, "w", encoding="utf-8") as fh:
            json.dump(
                {"job_id": job_id, "job_dir": job_dir, "out_dir": out_dir, "config": config},
                fh,
                ensure_ascii=False,
                indent=2,
            )

        with self._lock:
            self._jobs[job_id] = job
            self._logs[job_id] = []
            self._save_index()

        thread = threading.Thread(
            target=self._run_worker_thread,
            args=(job_id, job_dir, out_dir, payload_path),
            daemon=True,
        )
        thread.start()
        return dict(job)

    def _set_stage(self, job_id: str, stage_id: str, mark_prev_done: bool = True) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            active_stages = stages_for_mode(job.get("mode"))
            order = [s["id"] for s in active_stages]
            states = job.setdefault("stage_states", {})
            if stage_id == "annotate_skip":
                states["annotate"] = "skipped"
                return
            if stage_id == "multi_method_skip":
                states["multi_method"] = "skipped"
                return
            if stage_id == "done":
                for sid in order:
                    if states.get(sid) != "skipped":
                        states[sid] = "done"
                job["stage"] = "done"
                job["stage_label"] = STAGE_LABELS["done"]
                job["progress"] = 100
                return
            if stage_id in order:
                idx = order.index(stage_id)
                if mark_prev_done:
                    for prev_id in order[:idx]:
                        if states.get(prev_id) != "skipped":
                            states[prev_id] = "done"
                if states.get(stage_id) != "skipped":
                    states[stage_id] = "running"
                job["stage"] = stage_id
                job["stage_label"] = next(
                    (s["label"] for s in active_stages if s["id"] == stage_id),
                    STAGE_LABELS.get(stage_id, stage_id),
                )
                prog = next((s["progress"] for s in active_stages if s["id"] == stage_id), job["progress"])
                job["progress"] = max(job["progress"], prog)

    def _infer_stage_from_line(self, job_id: str, line: str) -> None:
        if line.startswith("@@UPSTAGE:"):
            parts = line.split("@@", 2)
            if len(parts) >= 2:
                up = parts[1].replace("UPSTAGE:", "").strip()
                up_labels = {
                    "check": "上游环境核查",
                    "index": "参考基因组建索引",
                    "fastp": "上游 fastp 质控去接头",
                    "align": "上游基因组比对与去重",
                    "call": "上游 bcftools 联合检出",
                    "done": "上游 VCF 已生成",
                }
                self._set_stage(job_id, "prepare")
                if up in up_labels:
                    with self._lock:
                        job = self._jobs.get(job_id)
                        if job:
                            job["stage_label"] = up_labels[up]
            return
        if line.startswith("@@STAGE:"):
            parts = line.split("@@", 2)
            if len(parts) >= 2:
                st = parts[1].replace("STAGE:", "").strip()
                self._set_stage(job_id, st)
            return

        low = line.lower()
        if "annotating variants using gff" in low:
            self._set_stage(job_id, "annotate")
        elif "auto-parameter:" in low or "resolved parameters:" in low:
            self._set_stage(job_id, "depth")
        elif "calculating " in low and "snp-index" in low:
            self._set_stage(job_id, "index")
        elif "computing exact analytical" in low or "simulating monte carlo" in low:
            self._set_stage(job_id, "index")
        elif "sliding window" in low or "snp-index calculation completed" in low:
            self._set_stage(job_id, "window")
        elif "generating plots" in low:
            self._set_stage(job_id, "plot")
        elif "interactive html report" in low:
            self._set_stage(job_id, "report")

    def _run_worker_thread(self, job_id: str, job_dir: str, out_dir: str, payload_path: str) -> None:
        start_ts = time.time()
        log_path = os.path.join(job_dir, "job.log")

        with self._lock:
            job = self._jobs[job_id]
            job["status"] = "running"
            job["started_at"] = _now_iso()
            self._save_index()

        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"
        env["MPLBACKEND"] = "Agg"

        cmd = [sys.executable, "-m", "app.worker", payload_path]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        proc = subprocess.Popen(
            cmd,
            cwd=self.project_root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
            creationflags=creationflags,
        )
        with self._lock:
            self._procs[job_id] = proc

        last_err_lines: list[str] = []
        with open(log_path, "w", encoding="utf-8") as log_fh:
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                self._infer_stage_from_line(job_id, line)
                display_line = line
                if line.startswith("@@STAGE:") or line.startswith("@@UPSTAGE:"):
                    parts = line.split("@@", 2)
                    display_line = "▸ " + (parts[2].strip() if len(parts) >= 3 else line)
                log_fh.write(display_line + "\n")
                log_fh.flush()
                if "error" in line.lower() or "traceback" in line.lower() or "exception" in line.lower():
                    last_err_lines.append(display_line)
                with self._lock:
                    self._logs.setdefault(job_id, []).append(display_line)

        ret = proc.wait()
        duration = round(time.time() - start_ts, 2)

        with self._lock:
            self._procs.pop(job_id, None)
            job = self._jobs.get(job_id)
            if not job:
                return
            job["finished_at"] = _now_iso()
            job["duration_sec"] = duration

            if job.get("status") == "cancelled":
                job["stage"] = "cancelled"
                job["stage_label"] = STAGE_LABELS["cancelled"]
            elif ret == 0:
                self._enrich_completed_job_unlocked(job, out_dir)
                job["status"] = "completed"
                for sid in [s["id"] for s in stages_for_mode(job.get("mode"))]:
                    if job["stage_states"].get(sid) != "skipped":
                        job["stage_states"][sid] = "done"
                job["stage"] = "done"
                job["stage_label"] = STAGE_LABELS["done"]
                job["progress"] = 100
            else:
                job["status"] = "failed"
                cur_st = job.get("stage")
                if cur_st in job.get("stage_states", {}):
                    job["stage_states"][cur_st] = "failed"
                job["stage"] = "failed"
                job["stage_label"] = STAGE_LABELS["failed"]
                job["error"] = (
                    "\n".join(last_err_lines[-4:]) if last_err_lines else f"分析进程异常退出（退出码 {ret}），请查看详细日志。"
                )
            self._save_index()

    def _enrich_completed_job_unlocked(self, job: dict[str, Any], out_dir: str) -> None:
        summary_path = os.path.join(out_dir, "summary.json")
        if os.path.isfile(summary_path):
            try:
                with open(summary_path, "r", encoding="utf-8") as fh:
                    summary = json.load(fh)
                job["n_variants_kept"] = summary.get("n_variants_kept", 0)
                if job.get("mode") == "compare":
                    job["n_mutated_genes"] = summary.get("n_mutated_genes", 0)
                    job["n_coding_genes"] = summary.get("n_coding_genes", 0)
                    job["n_high_impact"] = summary.get("n_high_impact", 0)
                    job["n_candidate_regions"] = 0
                else:
                    job["n_candidate_regions"] = len(summary.get("candidate_regions") or [])
            except Exception:
                pass

        if job.get("mode") != "compare":
            cand_var_path = os.path.join(out_dir, "candidates", "candidate_variants.tsv")
            if os.path.isfile(cand_var_path):
                high_cnt = 0
                try:
                    with open(cand_var_path, "r", encoding="utf-8", errors="replace") as fh:
                        reader = csv.DictReader(fh, delimiter="\t")
                        for row in reader:
                            if (row.get("IMPACT") or row.get("impact") or "").upper() == "HIGH":
                                high_cnt += 1
                    job["n_high_impact"] = high_cnt
                except Exception:
                    pass

        job["has_report"] = os.path.isfile(os.path.join(out_dir, "report.html"))

        mm_path = os.path.join(out_dir, "multi_method", "multi_method_summary.json")
        if os.path.isfile(mm_path):
            try:
                with open(mm_path, "r", encoding="utf-8") as fh:
                    mm = json.load(fh)
                job["n_consensus_3"] = (mm.get("method_counts") or {}).get("consensus_3_of_3", 0)
            except Exception:
                pass

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            proc = self._procs.get(job_id)
            job = self._jobs.get(job_id)
            if not job or not proc:
                return False
            job["status"] = "cancelled"
            job["stage"] = "cancelled"
            job["stage_label"] = STAGE_LABELS["cancelled"]
            self._save_index()
        try:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
        except Exception:
            pass
        return True

    def delete_job(self, job_id: str) -> bool:
        self.cancel_job(job_id)
        with self._lock:
            if job_id not in self._jobs:
                return False
            self._jobs.pop(job_id, None)
            self._logs.pop(job_id, None)
            self._save_index()
        job_dir = os.path.join(self.runs_dir, job_id)
        if os.path.isdir(job_dir):
            shutil.rmtree(job_dir, ignore_errors=True)
        return True

    def get_job_results(self, job_id: str) -> Optional[dict[str, Any]]:
        job = self.get_job(job_id)
        if not job:
            return None
        out_dir = job["out_dir"]

        def _read_json(rel: str) -> Any:
            p = os.path.join(out_dir, rel)
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8", errors="replace") as fh:
                    return json.load(fh)
            return None

        def _read_tsv(rel: str, limit: int = 2000) -> list[dict[str, str]]:
            p = os.path.join(out_dir, rel)
            if not os.path.isfile(p):
                return []
            rows: list[dict[str, str]] = []
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                reader = csv.DictReader(fh, delimiter="\t")
                for idx, row in enumerate(reader):
                    if idx >= limit:
                        break
                    rows.append(dict(row))
            return rows

        summary = _read_json("summary.json") or {}
        qc = _read_json(os.path.join("qc", "qc_metrics.json")) or summary.get("qc") or {}
        is_compare = job.get("mode") == "compare"

        compare_data = None
        multi_method = None
        chrom_stats = None
        if is_compare:
            compare_data = _read_json(os.path.join("compare", "compare_summary.json")) or None
            if compare_data:
                compare_data = dict(compare_data)
                compare_data["genes_csv_url"] = f"/runs/{job_id}/out/{compare_data['genes_csv_rel']}"
                compare_data["genes_tsv_url"] = f"/runs/{job_id}/out/{compare_data['genes_tsv_rel']}"
                compare_data["vars_csv_url"] = f"/runs/{job_id}/out/{compare_data['vars_csv_rel']}"
                compare_data["vars_tsv_url"] = f"/runs/{job_id}/out/{compare_data['vars_tsv_rel']}"
                compare_data["chrom_csv_url"] = f"/runs/{job_id}/out/{compare_data['chrom_csv_rel']}"
                ann_vcf = os.path.join(out_dir, "compare", "differential_annotated.vcf.gz")
                if os.path.isfile(ann_vcf):
                    compare_data["ann_vcf_url"] = f"/runs/{job_id}/out/compare/differential_annotated.vcf.gz"
        else:
            multi_method = _read_json(os.path.join("multi_method", "multi_method_summary.json")) or None
            from app.chrom_stats import load_or_build_chrom_stats
            chrom_stats = load_or_build_chrom_stats(out_dir, mode=job.get("mode", "mutmap"))
            if chrom_stats:
                chrom_stats = dict(chrom_stats)
                chrom_stats["summary_csv_url"] = f"/runs/{job_id}/out/{chrom_stats['summary_csv_rel']}"
                chrom_stats["summary_tsv_url"] = f"/runs/{job_id}/out/{chrom_stats['summary_tsv_rel']}"
                chrom_stats["sites_csv_url"] = f"/runs/{job_id}/out/{chrom_stats['sites_csv_rel']}"
        # 自动读取或按需补算基因型-表型克隆基因关联结果（支持新旧历史任务）
        phenotype_data = None
        if self.phenotype_kb is not None:
            from app.phenotype_linker import load_or_build_phenotype_analysis

            ph = load_or_build_phenotype_analysis(out_dir, mode=job.get("mode", "mutmap"), kb=self.phenotype_kb)
            if ph:
                phenotype_data = dict(ph)
                phenotype_data["corr_csv_url"] = f"/runs/{job_id}/out/{ph['corr_csv_rel']}"
                phenotype_data["gene_csv_url"] = f"/runs/{job_id}/out/{ph['gene_csv_rel']}"
                if ph.get("plot_rel"):
                    phenotype_data["plot_url"] = f"/runs/{job_id}/out/{ph['plot_rel']}"

        filter_rows = _read_tsv(os.path.join("tables", "filter_summary.tsv"), limit=100)
        candidate_regions = _read_tsv(os.path.join("candidates", "candidate_regions.tsv"), limit=500)
        candidate_variants = _read_tsv(os.path.join("candidates", "candidate_variants.tsv"), limit=2000)

        plots: list[dict[str, Any]] = []
        plots_dir = os.path.join(out_dir, "plots")
        if os.path.isdir(plots_dir):
            for fname in sorted(os.listdir(plots_dir)):
                fpath = os.path.join(plots_dir, fname)
                if os.path.isfile(fpath):
                    low = fname.lower()
                    if "genotype_phenotype" in low:
                        title = "基因型-表型农艺性状富集与高优先靶点总览图"
                    elif "compare_chrom" in low:
                        title = "按染色体差异突变与受累基因分布图"
                    elif "compare_spectrum" in low:
                        title = "功能影响分类与碱基替换谱 (Ti/Tv · EMS)"
                    elif "multi_method" in low:
                        title = "多算法三轨交叉验证图 (SNP-index · G' · ED⁴)"
                    elif "manhattan" in low:
                        title = "全基因组曼哈顿图"
                    else:
                        title = "分染色体 SNP-index 分布图"
                    plots.append({
                        "filename": fname,
                        "title": title,
                        "is_image": low.endswith((".png", ".svg", ".jpg", ".jpeg")),
                        "url": f"/runs/{job_id}/out/plots/{fname}",
                        "size_bytes": os.path.getsize(fpath),
                    })

        # 收集所有核心导出文件供下载
        export_files: list[dict[str, Any]] = []
        for root, _dirs, files in os.walk(out_dir):
            for fname in sorted(files):
                fpath = os.path.join(root, fname)
                rel = os.path.relpath(fpath, out_dir).replace("\\", "/")
                export_files.append({
                    "rel_path": rel,
                    "filename": fname,
                    "size_bytes": os.path.getsize(fpath),
                    "url": f"/runs/{job_id}/out/{rel}",
                })

        report_url = f"/runs/{job_id}/out/report.html" if os.path.isfile(os.path.join(out_dir, "report.html")) else None

        return {
            "job": job,
            "summary": summary,
            "qc": qc,
            "compare": compare_data,
            "phenotype": phenotype_data,
            "multi_method": multi_method,
            "chrom_stats": chrom_stats,
            "filter_summary": filter_rows,
            "candidate_regions": candidate_regions,
            "candidate_variants": candidate_variants,
            "plots": plots,
            "report_url": report_url,
            "files": export_files,
        }

    async def stream_job_events(self, job_id: str):
        """SSE 异步生成器：实时向前端推送任务状态、步骤进度与新增日志行。"""
        sent_log_idx = 0
        last_snapshot = ""
        while True:
            job = self.get_job(job_id)
            if not job:
                yield f"data: {json.dumps({'type': 'not_found'}, ensure_ascii=False)}\n\n"
                break

            logs = self.get_logs(job_id)
            new_logs = logs[sent_log_idx:]
            sent_log_idx = len(logs)

            snapshot = json.dumps(
                {
                    "status": job["status"],
                    "stage": job["stage"],
                    "stage_label": job["stage_label"],
                    "stage_states": job.get("stage_states", {}),
                    "progress": job["progress"],
                    "error": job.get("error"),
                    "duration_sec": job.get("duration_sec"),
                },
                ensure_ascii=False,
            )

            if new_logs or snapshot != last_snapshot:
                last_snapshot = snapshot
                payload = {
                    "type": "update",
                    "job": job,
                    "new_logs": new_logs,
                }
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            if job["status"] in ("completed", "failed", "cancelled"):
                yield f"data: {json.dumps({'type': 'done', 'job': job}, ensure_ascii=False)}\n\n"
                break

            await asyncio.sleep(0.35)
