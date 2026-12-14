"""专项回归测试：覆盖上游提速管线、工程可靠性/缓存清理、手动 WSL 选盘、向量化正态尾概率、dCAPS 与引物特异性。"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import random
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from app import main as app_main
from app import wsl_installer as wi
from app.bsa_algorithms import _norm_sf
from app.models import BatchPrimerDesignRequest, BatchPrimerVariant
from app.primer_designer import (
    _check_primer_specificity,
    _design_dcaps_primers,
    design_batch_variant_markers,
    design_variant_markers,
)
from app.runner import JobManager
from app.upstream_pipeline import (
    archive_vcf_file,
    derive_vcf_filename,
    generate_upstream_bundle,
    list_archived_vcfs,
    set_vcf_archive_dir,
)


class TestUpstreamPipelineSpeedups(unittest.TestCase):
    def test_generated_script_contains_speedups_and_lf_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = generate_upstream_bundle(
                tmp,
                {
                    "data_type": "raw",
                    "target_env": "wsl",
                    "ref_path": r"D:\genome\ref.fa",
                    "sample1_r1": r"D:\data\WT_1.fq.gz",
                    "sample1_r2": r"D:\data\WT_2.fq.gz",
                    "sample2_r1": r"D:\data\M_1.fq.gz",
                    "sample2_r2": r"D:\data\M_2.fq.gz",
                    "fastp_strict_order": False,
                    "use_wsl_ref_cache": True,
                },
            )
            script = bundle["script_content"]
            raw_bytes = Path(bundle["run_script_path"]).read_bytes()
            self.assertNotIn(b"\r", raw_bytes)
            self.assertIn('FASTP_STRICT_ORDER="false"', script)
            self.assertIn('USE_WSL_REF_CACHE="true"', script)
            self.assertIn("samtools fixmate -@ \"$PIPE_THREADS\"", script)
            self.assertIn("samtools markdup -@ \"$PIPE_THREADS\"", script)
            self.assertIn("samtools flagstat -@ \"$PIPE_THREADS\"", script)
            self.assertIn("call_one_chunk", script)
            self.assertIn(".phenobsa.pid", script)
            self.assertIn("@@UPMETA:input_mb=", script)
            self.assertIn("phenobsa_ref", script)

            strict = generate_upstream_bundle(
                tmp,
                {
                    "data_type": "raw",
                    "target_env": "linux_server",
                    "ref_path": "/data/ref.fa",
                    "sample1_r1": "wt_1.fq.gz",
                    "sample1_r2": "wt_2.fq.gz",
                    "sample2_r1": "m_1.fq.gz",
                    "sample2_r2": "m_2.fq.gz",
                    "fastp_strict_order": True,
                },
            )
            self.assertIn('FASTP_STRICT_ORDER="true"', strict["script_content"])
            self.assertIn('USE_WSL_REF_CACHE="false"', strict["script_content"])


class TestVectorizedNormSf(unittest.TestCase):
    def test_accuracy_against_math_erfc(self):
        zs = np.array([-8.0, -4.5, -2.0, -1.0, -0.25, 0.0, 0.25, 1.0, 1.96, 3.5, 6.0, 10.0, 30.0])
        got = _norm_sf(zs)
        expected = np.array([0.5 * math.erfc(float(v) / math.sqrt(2.0)) for v in zs])
        self.assertTrue(np.allclose(got, expected, atol=2e-7))

        special = _norm_sf(np.array([np.nan, np.inf, -np.inf, 0.0]))
        self.assertEqual(special[0], 1.0)
        self.assertEqual(special[1], 1.0)
        self.assertEqual(special[2], 1.0)
        self.assertAlmostEqual(float(special[3]), 0.5, places=6)


class TestRunnerReliabilityAndCache(unittest.TestCase):
    def test_queued_cancel_and_wsl_kill_hook(self):
        with tempfile.TemporaryDirectory() as tmp:
            jm = JobManager(project_root=tmp, runs_dir=os.path.join(tmp, "runs"))
            jid = "20261213_000001_abc123"
            job_dir = os.path.join(jm.runs_dir, jid)
            os.makedirs(job_dir, exist_ok=True)
            with open(os.path.join(job_dir, "wsl_runtime.json"), "w", encoding="utf-8") as fh:
                json.dump({"distro": "Ubuntu", "pid_file": "/mnt/d/MutMapStudio_Work/test/.phenobsa.pid"}, fh)
            jm._jobs[jid] = {
                "id": jid,
                "name": "Queued FASTQ",
                "mode": "mutmap",
                "status": "queued",
                "stage": "queued",
                "stage_label": "等待启动",
                "progress": 2,
                "config": {"job_type": "fastq_wsl"},
                "out_dir": os.path.join(job_dir, "out"),
            }
            with patch("app.runner.subprocess.run") as mock_run:
                ok = jm.cancel_job(jid)
                self.assertTrue(ok)
                self.assertEqual(jm.get_job(jid)["status"], "cancelled")
                if os.name == "nt":
                    mock_run.assert_called_once()
                    self.assertEqual(mock_run.call_args.args[0][0], "wsl")

    def test_heavy_job_semaphore_serializes_fastq_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            jm = JobManager(project_root=tmp, runs_dir=os.path.join(tmp, "runs"))
            active = 0
            peak = 0
            lock = threading.Lock()

            def fake_inner(job_id, job_dir, out_dir, payload_path):
                nonlocal active, peak
                with lock:
                    active += 1
                    peak = max(peak, active)
                time.sleep(0.08)
                with lock:
                    active -= 1

            with patch.object(jm, "_run_worker_inner", side_effect=fake_inner):
                j1 = jm.create_and_start_job({"mode": "mutmap", "job_type": "fastq_wsl", "vcf_path": "a.fq.gz"})
                j2 = jm.create_and_start_job({"mode": "mutmap", "job_type": "fastq_wsl", "vcf_path": "b.fq.gz"})
                time.sleep(0.35)
            self.assertEqual(peak, 1)
            self.assertIn(j1["id"], jm._jobs)
            self.assertIn(j2["id"], jm._jobs)

    def test_upstream_progress_eta_and_work_dir_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = os.path.join(tmp, "runs")
            jm = JobManager(project_root=tmp, runs_dir=runs)
            work_root = os.path.join(tmp, "MutMapStudio_Work")
            os.makedirs(work_root, exist_ok=True)

            jid_done = "20261213_100000_done01"
            jid_run = "20261213_100001_run002"
            jid_orph = "20261213_090000_orph99"
            for name in (jid_done, jid_run, jid_orph):
                d = os.path.join(work_root, name)
                os.makedirs(d, exist_ok=True)
                Path(os.path.join(d, "sample.bam")).write_bytes(b"0" * 4096)

            jm._jobs[jid_done] = {
                "id": jid_done, "name": "Done Job", "mode": "mutmap", "status": "completed",
                "stage": "done", "stage_label": "分析完成", "progress": 100,
                "upstream_work_dir": os.path.join(work_root, jid_done),
                "config": {"job_type": "fastq_wsl", "sample2_r1": "m.fq.gz"},
                "out_dir": os.path.join(runs, jid_done, "out"),
            }
            jm._jobs[jid_run] = {
                "id": jid_run, "name": "Running Job", "mode": "mutmap", "status": "running",
                "stage": "prepare", "stage_label": "上游基因组比对与去重", "progress": 5,
                "config": {"job_type": "fastq_wsl", "sample2_r1": "m.fq.gz"},
                "out_dir": os.path.join(runs, jid_run, "out"),
            }
            jm._job_meta[jid_run] = {"start_ts": time.time() - 30.0}

            # 验证上游进度与 ETA 解析
            self.assertTrue(jm._update_upstream_progress(jid_run, f"@@WORK_DIR:{os.path.join(work_root, jid_run)}@@"))
            self.assertTrue(jm._update_upstream_progress(jid_run, "@@UPMETA:input_mb=1024@@"))
            jm._update_upstream_progress(jid_run, "[比对进度] mutant_bulk 0.80 Gb")
            self.assertGreater(jm._jobs[jid_run]["progress"], 20)
            self.assertIsNotNone(jm._jobs[jid_run]["eta_sec"])
            jm._update_upstream_progress(jid_run, "[变异检测进度] (4/8) chr1:1-5000000 完成")
            self.assertGreaterEqual(jm._jobs[jid_run]["progress"], 66)

            # 验证缓存扫描与安全清理（不删运行中）
            with patch.object(jm, "_work_cache_roots", return_value=[work_root]):
                info = jm.inspect_work_drive_cache()
                states = {i["job_id"]: i["state"] for i in info["items"]}
                self.assertEqual(states[jid_orph], "orphan")
                self.assertEqual(states[jid_done], "completed")
                self.assertEqual(states[jid_run], "running")

                res = jm.clean_work_drive_cache(include_completed=False)
                self.assertEqual(res["removed"], 1)
                self.assertFalse(os.path.exists(os.path.join(work_root, jid_orph)))
                self.assertTrue(os.path.exists(os.path.join(work_root, jid_done)))
                self.assertTrue(os.path.exists(os.path.join(work_root, jid_run)))

                # delete_job(clean_work_dir=True) 应清理对应工作盘目录
                self.assertTrue(jm.delete_job(jid_done, clean_work_dir=True))
                self.assertFalse(os.path.exists(os.path.join(work_root, jid_done)))


class TestManualWslInstallDrive(unittest.TestCase):
    def test_manual_drive_bypasses_auto_selector(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = wi.WslAutoInstaller(tmp, os.path.join(tmp, "runs"))
            initial = {"can_run_wsl": False, "wsl_ready": False, "wsl_distros": [], "tools": {}}
            fake_usage = SimpleNamespace(free=120 * (1024 ** 3), total=500 * (1024 ** 3), used=380 * (1024 ** 3))
            with patch.object(wi, "sys", SimpleNamespace(platform="win32")), \
                    patch.object(wi, "detect_upstream_env", return_value=initial), \
                    patch.object(wi, "probe_bios_virtualization", return_value={"enabled": True}), \
                    patch.object(wi, "choose_best_wsl_drive") as mock_choose, \
                    patch.object(wi.os.path, "isdir", return_value=True), \
                    patch.object(wi.shutil, "disk_usage", return_value=fake_usage), \
                    patch.object(wi, "probe_windows_wsl_features", side_effect=RuntimeError("stop-here")):
                setup._worker("mutmap", install_drive="E:")
                mock_choose.assert_not_called()
                st = setup.get_status()
                self.assertEqual(st["target_dir"], os.path.join("E:\\", "WSL", "Ubuntu"))


class TestPrimerSpecificityDcapsAndBatch(unittest.TestCase):
    def _build_synthetic_fasta(self, tmpdir: str) -> tuple[str, int]:
        rng = random.Random(20261213)
        # 在 400 bp 处构造一个天然无 EcoRI 切点但引入 1-bp 错配即可生成 EcoRI (GAATTC) 的 SNP：
        # 模板上游末尾为 ...GCAAT，SNP 为 T(ref)/C(alt)，下游开头为 C...
        # 正常序列：GCAAT[T/C]C（无 GAATTC），在倒数第 4 位将 C->A 得 GAAAT? 不对：
        # 要使上游 5 bp + REF(C) 构成 GAATTC：上游末尾为 GAATT -> 需要错配 1 位，例如 GCATT + C -> 错配 C->A 得 GAATT + C = GAATTC (仅 REF=C 可切，ALT=T 不可切！)
        up = "".join(rng.choices("ACGT", k=395)) + "GCATT"
        dn = "".join(rng.choices("ACGT", k=400))
        # 故意把某段非目标区复制一份到 chr2，测试重复检测
        dup_block = up[240:320]
        fa = os.path.join(tmpdir, "syn.fa")
        with open(fa, "w", encoding="ascii") as fh:
            fh.write(">chr1\n" + up + "C" + dn + "\n")
            fh.write(">chr2\n" + ("A" * 100) + dup_block + ("T" * 100) + dup_block + "\n")
        return fa, 401  # 1-based pos of 'C'

    def test_dcaps_specificity_and_batch_design(self):
        with tempfile.TemporaryDirectory() as tmp:
            fa, pos = self._build_synthetic_fasta(tmp)
            res = design_variant_markers(
                fasta_path=fa,
                chrom="chr1",
                pos_1=pos,
                ref_allele="C",
                alt_allele="T",
                gene_name="OsDemo1",
                effect="missense_variant",
            )
            self.assertTrue(res["specificity_checked"])
            self.assertTrue(res["sanger_primers"])
            p0 = res["sanger_primers"][0]
            self.assertIn("genome_hits_15bp", p0["forward"])
            self.assertIn(p0["forward"]["specificity_status"], ("unique", "low_repeat", "multi_copy"))

            # dCAPS 应命中 EcoRI（将上游 GCATT 的 C 错配为 A -> GAATT + C = GAATTC）
            self.assertTrue(res["dcaps_primers"], "Expected at least one dCAPS enzyme design")
            enzymes = {d["enzyme"] for d in res["dcaps_primers"]}
            self.assertTrue(len(enzymes) >= 1)

            # 单独校验重复 15-mer 检出能力（upstream 为 pos 前 250 bp，dup_block 落在 upstream[90:170]）
            checked, counts = _check_primer_specificity(fa, [res["context"]["upstream"][100:120]])
            self.assertTrue(checked)
            self.assertGreaterEqual(next(iter(counts.values())), 3)

            # 批量设计与 CSV 输出
            batch = design_batch_variant_markers(
                fasta_path=fa,
                variants=[{"chrom": "chr1", "pos": pos, "ref": "C", "alt": "T", "gene": "OsDemo1"}],
            )
            self.assertEqual(batch["count"], 1)
            self.assertIn("OsDemo1_chr1_401_C_T_Sanger_F", batch["csv_text"])
            self.assertIn("Genome_15mer_Hits", batch["csv_text"])

            # FastAPI 路由直接校验
            req = BatchPrimerDesignRequest(
                fasta_path=fa,
                variants=[BatchPrimerVariant(chrom="chr1", pos=pos, ref="C", alt="T", gene="OsDemo1")],
            )
            api_res = app_main.api_design_primers_batch(req)
            self.assertEqual(api_res["count"], 1)
            cache_res = app_main.api_upstream_cache()
            self.assertIn("total_gb", cache_res)


class TestWorkerSingleBulkVarInitialized(unittest.TestCase):
    def test_worker_initializes_extracted_before_branch(self):
        src = Path(app_main.PROJECT_ROOT, "app", "worker.py").read_text(encoding="utf-8")
        self.assertIn("extracted = False", src)


class TestMultiMaterialVcfNamingAndArchive(unittest.TestCase):
    def test_semantic_and_custom_vcf_naming(self):
        # 1. 双样本 Clean Data：自动剥离 _clean/_R1/.fq.gz
        name1 = derive_vcf_filename({
            "sample1_r1": r"D:\seq\NIP_WT_clean_R1.fq.gz",
            "sample2_r1": r"D:\seq\dw12_clean_R1.fq.gz",
            "ref_path": r"D:\genome\MSU7.fa",
        })
        self.assertEqual(name1, "dw12_vs_NIP_WT.MSU7.vcf.gz")

        # 2. 单材料直比参考基因组
        name2 = derive_vcf_filename({
            "sample2_r1": r"D:\seq\M08_trimmed_1.fastq.gz",
            "ref_path": r"D:\genome\IRGSP1.fasta.gz",
            "single_bulk_vs_ref": True,
        })
        self.assertEqual(name2, "M08_vs_IRGSP1.vcf.gz")

        # 3. 复用野生型 BAM
        name3 = derive_vcf_filename({
            "wt_bam_path": r"F:\MutMapStudio_Work\job1\bam\cultivar.markdup.bam",
            "sample2_r1": r"D:\seq\Line15_R1.fq.gz",
            "ref_path": r"D:\genome\NIP.fa",
        })
        self.assertEqual(name3, "Line15_vs_cultivar.NIP.vcf.gz")

        # 4. 用户自定义命名（清洗空格/特殊字符，不重复拼接 .vcf.gz）
        name4 = derive_vcf_filename({
            "vcf_name": "Zhefu802 dwarf #1.vcf.gz",
            "sample2_r1": "x_1.fq.gz",
        })
        self.assertEqual(name4, "Zhefu802_dwarf_1.vcf.gz")

    def test_archive_dir_collision_protection_and_bundle_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = os.path.join(tmp, "runs")
            custom_archive = os.path.join(tmp, "all_material_vcfs")
            os.makedirs(runs, exist_ok=True)
            set_vcf_archive_dir(runs, custom_archive)

            src1 = os.path.join(tmp, "dw12_vs_WT.MSU7.vcf.gz")
            Path(src1).write_bytes(b"vcf-v1")
            Path(src1 + ".tbi").write_bytes(b"idx-v1")

            saved1 = archive_vcf_file(src1, runs)
            self.assertEqual(os.path.basename(saved1), "dw12_vs_WT.MSU7.vcf.gz")
            self.assertTrue(os.path.isfile(saved1 + ".tbi"))

            # 再次归档同名材料时绝不覆盖旧文件，自动追加时间戳
            src2 = os.path.join(tmp, "second", "dw12_vs_WT.MSU7.vcf.gz")
            os.makedirs(os.path.dirname(src2), exist_ok=True)
            Path(src2).write_bytes(b"vcf-v2")
            Path(src2 + ".tbi").write_bytes(b"idx-v2")
            saved2 = archive_vcf_file(src2, runs)
            self.assertNotEqual(saved1, saved2)
            self.assertTrue(os.path.basename(saved2).startswith("dw12_vs_WT.MSU7_"))
            self.assertTrue(os.path.isfile(saved2 + ".tbi"))
            self.assertEqual(Path(saved1).read_bytes(), b"vcf-v1")
            self.assertEqual(Path(saved2).read_bytes(), b"vcf-v2")

            listed = list_archived_vcfs(runs)
            self.assertEqual(listed["count"], 2)
            self.assertEqual(listed["archive_dir"], os.path.abspath(custom_archive))

            # 脚本生成应包含自定义 VCF_FILENAME 且 expected_vcf_path 一致
            bundle = generate_upstream_bundle(
                os.path.join(tmp, "scripts"),
                {
                    "data_type": "clean",
                    "target_env": "wsl",
                    "ref_path": r"D:\genome\MSU7.fa",
                    "sample1_r1": r"D:\seq\WT_clean_R1.fq.gz",
                    "sample1_r2": r"D:\seq\WT_clean_R2.fq.gz",
                    "sample2_r1": r"D:\seq\M21_clean_R1.fq.gz",
                    "sample2_r2": r"D:\seq\M21_clean_R2.fq.gz",
                },
            )
            self.assertEqual(bundle["vcf_filename"], "M21_vs_WT.MSU7.vcf.gz")
            self.assertIn('VCF_FILENAME="M21_vs_WT.MSU7.vcf.gz"', bundle["script_content"])
            self.assertTrue(bundle["expected_vcf_path"].endswith("M21_vs_WT.MSU7.vcf.gz"))


class TestSpeciesAwarePhenotypeLookup(unittest.TestCase):
    def test_arabidopsis_symbols_do_not_collide_with_rice(self):
        from app.phenotype_linker import PhenotypeKnowledgeBase, _infer_run_species

        with tempfile.TemporaryDirectory() as tmp:
            kb = PhenotypeKnowledgeBase(app_main.PROJECT_ROOT, tmp)

            hit_big = kb.lookup("BIG", "BIG", preferred_species="arabidopsis")
            self.assertIsNotNone(hit_big)
            self.assertEqual(hit_big["species"], "arabidopsis")
            self.assertEqual(hit_big["locus_id"], "AT3G02260")

            hit_ppc3 = kb.lookup("PPC3", "PPC3", preferred_species="arabidopsis")
            self.assertIsNotNone(hit_ppc3)
            self.assertEqual(hit_ppc3["species"], "arabidopsis")
            self.assertEqual(hit_ppc3["locus_id"], "AT3G14940")

            hit_gs2_at = kb.lookup("GS2", "GS2", preferred_species="arabidopsis")
            self.assertIsNotNone(hit_gs2_at)
            self.assertEqual(hit_gs2_at["species"], "arabidopsis")
            self.assertEqual(hit_gs2_at["locus_id"], "AT5G35630")

            hit_gs2_rice = kb.lookup("GS2", "GS2", preferred_species="rice")
            self.assertIsNotNone(hit_gs2_rice)
            self.assertEqual(hit_gs2_rice["species"], "rice")

            # 自动推断任务物种：从混合 AT3G* + 符号列表推断为 arabidopsis
            sp_from_vars = _infer_run_species(tmp, [
                {"gene_id": "BIG", "gene_name": "BIG"},
                {"gene_id": "AT3G03070", "gene_name": "AT3G03070"},
                {"gene_id": "AT3G02330", "gene_name": "AT3G02330"},
            ])
            self.assertEqual(sp_from_vars, "arabidopsis")

            # 从 summary.json 的参考基因组文件名回退推断
            with open(os.path.join(tmp, "summary.json"), "w", encoding="utf-8") as fh:
                json.dump({"parameters": {"ref": r"D:\genomes\Arabidopsis_TAIR10.fa"}}, fh)
            sp_from_meta = _infer_run_species(tmp, [{"gene_id": "BIG", "gene_name": "BIG"}])
            self.assertEqual(sp_from_meta, "arabidopsis")


class TestSlidingWindowsAndKpiDrilldown(unittest.TestCase):
    def test_query_and_export_sliding_windows(self):
        from app.chrom_stats import export_filtered_sliding_windows_csv, query_sliding_windows

        with tempfile.TemporaryDirectory() as tmp:
            tables_dir = os.path.join(tmp, "tables")
            os.makedirs(tables_dir, exist_ok=True)
            with open(os.path.join(tmp, "summary.json"), "w", encoding="utf-8") as fh:
                json.dump({"parameters_resolved": {"window": 2000, "step": 200}}, fh)

            # Headerless 5-column MutMap sliding_window.tsv
            sw_path = os.path.join(tables_dir, "sliding_window.tsv")
            with open(sw_path, "w", encoding="utf-8") as fh:
                fh.write("Chr1\t1000000\t0.8000\t0.6500\t0.5000\n")
                fh.write("Chr1\t1200000\t0.8000\t0.6500\t0.7000\n")
                fh.write("Chr3\t1000000\t0.8000\t0.6500\t0.8800\n")
                fh.write("Chr3\t1200000\t0.8000\t0.6500\tNaN\n")

            res_all = query_sliding_windows(tmp, mode="mutmap", sort_by="snp_index", sort_dir="desc")
            self.assertEqual(res_all["total_all"], 3)
            self.assertEqual(res_all["total"], 3)
            self.assertEqual(res_all["n_p95"], 2)
            self.assertEqual(res_all["n_p99"], 1)
            self.assertEqual(res_all["window_kb"], 2000.0)
            self.assertEqual(res_all["step_kb"], 200.0)
            self.assertEqual(len(res_all["chroms"]), 2)
            self.assertEqual(res_all["items"][0]["chrom"], "Chr3")
            self.assertEqual(res_all["items"][0]["sig"], "p99")
            self.assertEqual(res_all["items"][0]["start"], 1)
            self.assertEqual(res_all["items"][0]["end"], 2000000)

            res_p95 = query_sliding_windows(tmp, mode="mutmap", sig="p95")
            self.assertEqual(res_p95["total"], 2)
            res_p99 = query_sliding_windows(tmp, mode="mutmap", sig="p99")
            self.assertEqual(res_p99["total"], 1)
            res_min = query_sliding_windows(tmp, mode="mutmap", min_index=0.69)
            self.assertEqual(res_min["total"], 2)

            fname, csv_bytes = export_filtered_sliding_windows_csv(tmp, mode="mutmap", chrom="Chr3", sig="p99")
            self.assertEqual(fname, "sliding_windows_Chr3.csv")
            self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
            csv_text = csv_bytes.decode("utf-8-sig")
            self.assertIn("WINDOW_START,WINDOW_END,SNP-index,P95,P99,SIGNIFICANCE", csv_text)
            self.assertIn("Chr3,1000000,1,2000000,0.88", csv_text)
            self.assertNotIn("Chr1", csv_text)

    def test_sliding_windows_mutmap_plus_headered(self):
        from app.chrom_stats import query_sliding_windows

        with tempfile.TemporaryDirectory() as tmp:
            tables_dir = os.path.join(tmp, "tables")
            os.makedirs(tables_dir, exist_ok=True)
            with open(os.path.join(tables_dir, "sliding_window.tsv"), "w", encoding="utf-8") as fh:
                fh.write("CHROM\tPOSI\tmean_p99\tmean_p95\tmean_SNPindex\n")
                fh.write("Chr2\t500000\t0.45\t0.30\t-0.52\n")
                fh.write("Chr2\t700000\t0.45\t0.30\t0.15\n")

            res = query_sliding_windows(tmp, mode="mutmap_plus", sig="p99")
            self.assertEqual(res["metric_name"], "ΔSNP-index")
            self.assertEqual(res["total"], 1)
            self.assertEqual(res["items"][0]["snp_index"], -0.52)
            self.assertEqual(res["items"][0]["sig"], "p99")

    def test_sliding_windows_fastapi_routes(self):
        from fastapi import HTTPException
        import app.main as main_mod

        route_paths = {getattr(r, "path", "") for r in main_mod.app.routes}
        self.assertIn("/api/jobs/{job_id}/sliding-windows", route_paths)
        self.assertIn("/api/jobs/{job_id}/sliding-windows/export", route_paths)

        with tempfile.TemporaryDirectory() as tmp:
            tables_dir = os.path.join(tmp, "tables")
            os.makedirs(tables_dir, exist_ok=True)
            with open(os.path.join(tables_dir, "sliding_window.tsv"), "w", encoding="utf-8") as fh:
                fh.write("Chr1\t100000\t0.8\t0.6\t0.85\n")

            fake_job = {"id": "job_sw_test", "out_dir": tmp, "mode": "mutmap"}
            orig_get_job = main_mod.job_manager.get_job
            main_mod.job_manager.get_job = lambda jid: fake_job if jid == "job_sw_test" else None
            try:
                res1 = main_mod.api_job_sliding_windows("job_sw_test")
                self.assertEqual(res1["total"], 1)
                self.assertEqual(res1["items"][0]["snp_index"], 0.85)

                resp = main_mod.api_job_sliding_windows_export("job_sw_test")
                self.assertEqual(resp.status_code, 200)
                self.assertIn("sliding_windows_all_chroms.csv", resp.headers.get("content-disposition", ""))

                with self.assertRaises(HTTPException) as ctx:
                    main_mod.api_job_sliding_windows("missing_job")
                self.assertEqual(ctx.exception.status_code, 404)
            finally:
                main_mod.job_manager.get_job = orig_get_job

    def test_frontend_kpi_drilldown_and_i18n(self):
        static_dir = Path(__file__).resolve().parents[1] / "app" / "static"
        html = (static_dir / "index.html").read_text(encoding="utf-8")
        js = (static_dir / "app.js").read_text(encoding="utf-8")
        i18n_js = (static_dir / "i18n.js").read_text(encoding="utf-8")

        for k in ("1", "2", "3", "4"):
            self.assertIn(f'data-kpi-card="{k}"', html)
        for k in ("chroms", "all", "p95", "p99"):
            self.assertIn(f'data-cs-kpi="{k}"', html)
        self.assertIn('id="subtab-windows"', html)
        self.assertIn("bindKpiCardDrilldownEvents", js)
        self.assertIn("loadSlidingWindowsTab", js)
        self.assertIn('"查看列表 ↘": "View list ↘"', i18n_js)
        self.assertIn('"滑动窗口明细表": "Sliding Windows Table"', i18n_js)


class TestSemanticBamNamingAndDiscovery(unittest.TestCase):
    def test_derive_bam_stem_and_bundle_names(self):
        from app.upstream_pipeline import derive_bam_stem, derive_vcf_filename, generate_upstream_bundle

        self.assertEqual(
            derive_bam_stem(r"D:\data\10079_1_clean.fq.gz", r"D:\ref\NIP_MSU7.fa", "cultivar"),
            "10079.NIP_MSU7.cultivar",
        )
        self.assertEqual(
            derive_bam_stem(r"D:\data\248-0_1_clean.fq.gz", r"D:\ref\NIP_MSU7.fa", "mutant_bulk"),
            "248-0.NIP_MSU7.mutant_bulk",
        )
        self.assertEqual(
            derive_bam_stem(r"D:\data\10079_1_clean.fq.gz", r"D:\ref\NIP_MSU7.fa", "material"),
            "10079.NIP_MSU7.material",
        )

        with tempfile.TemporaryDirectory() as tmp:
            bundle = generate_upstream_bundle(
                tmp,
                {
                    "mode": "mutmap",
                    "data_type": "clean",
                    "ref_path": r"D:\ref\NIP_MSU7.fa",
                    "sample1_r1": r"D:\data\10079_1_clean.fq.gz",
                    "sample1_r2": r"D:\data\10079_2_clean.fq.gz",
                    "sample2_r1": r"D:\data\248-0_1_clean.fq.gz",
                    "sample2_r2": r"D:\data\248-0_2_clean.fq.gz",
                    "target_env": "wsl",
                },
            )
            self.assertEqual(bundle["s1_bam_filename"], "10079.NIP_MSU7.cultivar.markdup.bam")
            self.assertEqual(bundle["s2_bam_filename"], "248-0.NIP_MSU7.mutant_bulk.markdup.bam")
            sc = bundle["script_content"]
            self.assertIn('S1_NAME="cultivar"', sc)
            self.assertIn('S1_BAM_STEM="10079.NIP_MSU7.cultivar"', sc)
            self.assertIn('S2_NAME="mutant_bulk"', sc)
            self.assertIn('S2_BAM_STEM="248-0.NIP_MSU7.mutant_bulk"', sc)

        vcf_name = derive_vcf_filename({
            "wt_bam_path": r"D:\work\job1\bam\10079.NIP_MSU7.cultivar.markdup.bam",
            "sample2_r1": r"D:\data\248-0_1_clean.fq.gz",
            "ref_path": r"D:\ref\NIP_MSU7.fa",
        })
        self.assertEqual(vcf_name, "248-0_vs_10079.NIP_MSU7.vcf.gz")

    def test_discover_reusable_wt_bams_recovers_legacy_and_disambiguates(self):
        from app.upstream_pipeline import discover_reusable_wt_bams

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Semantic BAM
            b1_dir = os.path.join(tmp, "job_sem", "upstream", "work", "bam")
            os.makedirs(b1_dir, exist_ok=True)
            b1 = os.path.join(b1_dir, "10079.NIP_MSU7.cultivar.markdup.bam")
            with open(b1, "wb") as fh:
                fh.write(b"0" * 4096)

            # 2. Legacy material.markdup.bam (Compare single sample vs NIP_MSU7) via input_fastq_audit.txt
            b2_work = os.path.join(tmp, "job_legacy_mat", "upstream", "work")
            os.makedirs(os.path.join(b2_work, "bam"), exist_ok=True)
            os.makedirs(os.path.join(b2_work, "qc"), exist_ok=True)
            b2 = os.path.join(b2_work, "bam", "material.markdup.bam")
            with open(b2, "wb") as fh:
                fh.write(b"0" * 4096)
            with open(os.path.join(b2_work, "qc", "input_fastq_audit.txt"), "w", encoding="utf-8") as fh:
                fh.write("-rw-r--r-- 1 u u 1G Dec 14 01:00 /mnt/d/fq/10079_1_clean.fq.gz\n")
                fh.write("-rw-r--r-- 1 u u 1G Dec 14 01:00 /mnt/d/fq/10079_2_clean.fq.gz\n")
                fh.write("-rw-r--r-- 1 u u 370M Dec 14 01:00 /mnt/d/ref/NIP_MSU7.fa\n")

            # 3. Legacy cultivar.markdup.bam via run_upstream_bsa.sh + skipped .reused.bam
            b3_up = os.path.join(tmp, "job_legacy_wt", "upstream")
            os.makedirs(os.path.join(b3_up, "work", "bam"), exist_ok=True)
            b3 = os.path.join(b3_up, "work", "bam", "cultivar.markdup.bam")
            b3_reused = os.path.join(b3_up, "work", "bam", "cultivar.reused.bam")
            with open(b3, "wb") as fh:
                fh.write(b"0" * 4096)
            with open(b3_reused, "wb") as fh:
                fh.write(b"0" * 4096)
            with open(os.path.join(b3_up, "run_upstream_bsa.sh"), "w", encoding="utf-8") as fh:
                fh.write('REF_FASTA="/mnt/d/ref/R498.fa"\nS1_R1="/mnt/d/fq/WT9311_1.fq.gz"\n')

            found = [
                b for b in discover_reusable_wt_bams(tmp, max_items=20)
                if os.path.abspath(b["path"]).startswith(os.path.abspath(tmp))
            ]
            # .reused.bam must be skipped -> exactly 3 real BAMs
            self.assertEqual(len(found), 3)
            by_fn = {b["filename"]: b for b in found}
            self.assertEqual(by_fn["10079.NIP_MSU7.cultivar.markdup.bam"]["wt_sample"], "10079")
            self.assertEqual(by_fn["10079.NIP_MSU7.cultivar.markdup.bam"]["ref_name"], "NIP_MSU7")
            self.assertEqual(by_fn["material.markdup.bam"]["wt_sample"], "10079")
            self.assertEqual(by_fn["material.markdup.bam"]["ref_name"], "NIP_MSU7.fa")
            self.assertEqual(by_fn["cultivar.markdup.bam"]["wt_sample"], "WT9311")
            self.assertEqual(by_fn["cultivar.markdup.bam"]["ref_name"], "R498.fa")

            # Duplicate (wt_sample, ref_name) disambiguation
            b4_dir = os.path.join(tmp, "job_sem_dup", "upstream", "work", "bam")
            os.makedirs(b4_dir, exist_ok=True)
            b4 = os.path.join(b4_dir, "10079.NIP_MSU7.cultivar.markdup.bam")
            with open(b4, "wb") as fh:
                fh.write(b"0" * 4096)
            found2 = [
                b for b in discover_reusable_wt_bams(tmp, max_items=20)
                if os.path.abspath(b["path"]).startswith(os.path.abspath(tmp))
            ]
            dups = [b for b in found2 if b["filename"] == "10079.NIP_MSU7.cultivar.markdup.bam"]
            self.assertEqual(len(dups), 2)
            self.assertTrue(all(d["needs_disambig"] for d in dups))


class TestWslBioenvExit127Hardening(unittest.TestCase):
    def test_setup_bioenv_lf_only_and_isolated_path(self):
        from app.upstream_pipeline import SETUP_BIOENV_SH

        root = Path(__file__).resolve().parents[1]
        setup_path = root / "scripts" / "wsl_setup" / "setup_bioenv.sh"
        raw_bytes = setup_path.read_bytes()
        self.assertNotIn(b"\r", raw_bytes, "setup_bioenv.sh must use LF-only line endings")
        setup_text = raw_bytes.decode("utf-8")

        for label, txt in (("scripts/wsl_setup/setup_bioenv.sh", setup_text), ("SETUP_BIOENV_SH", SETUP_BIOENV_SH)):
            self.assertNotIn("\r", txt, label)
            self.assertIn('export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"', txt, label)
            self.assertIn("for sys_cmd in curl bzip2 tar; do", txt, label)
            self.assertIn('bash "$MINIFORGE_CACHE_SH" -b -u -p "$HOME/miniforge3"' if label == "SETUP_BIOENV_SH" else '-b -u -p "$HOME/miniforge3"', txt, label)
            self.assertIn('"$SOLVER_BIN" env create -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME"', txt, label)
            self.assertIn('export PATH="$CONDA_ROOT/envs/$ENV_NAME/bin:$PATH"', txt, label)
            self.assertIn("trap 'rc=$?; echo \"[ERROR] setup_bioenv.sh", txt, label)

        installer_text = (root / "app" / "wsl_installer.py").read_text(encoding="utf-8")
        self.assertIn('export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"', installer_text)


class TestCloningSummaryHtmlReport(unittest.TestCase):
    def test_bsa_and_compare_summary_report_generation_and_route(self):
        from app.summary_report import build_cloning_summary_report_html, write_cloning_summary_report
        import app.main as main_mod

        with tempfile.TemporaryDirectory() as tmp:
            plots_dir = os.path.join(tmp, "plots")
            os.makedirs(plots_dir, exist_ok=True)
            # Minimal 1x1 PNG
            png_bytes = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc````\x00\x00\x00\x05\x00\x01"
                b"\xa5\xf6E@\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            with open(os.path.join(plots_dir, "snp_index_manhattan.png"), "wb") as fh:
                fh.write(png_bytes)

            bsa_res = {
                "job": {
                    "id": "job_sc247",
                    "name": "SC247_CleanData_MutMap",
                    "mode": "mutmap",
                    "finished_at": "2026-12-14T10:33:10",
                    "duration_sec": 2656.83,
                },
                "summary": {
                    "n_variants_kept": 2044,
                    "n_windows": 3472,
                    "parameters_resolved": {"window": 2000, "step": 200},
                    "reproducible_command": "mutmap -v input.vcf.gz -o out",
                },
                "filter_summary": {"kept_variants": 2044, "kept_snps": 1908, "kept_indels": 136, "total_vcf_records": 24500},
                "candidate_regions": [
                    {"CHROM": "Chr3", "START": 27500000, "END": 36300000, "SIGNIFICANCE": "p99", "PEAK_SNPINDEX": "0.9911", "N_P95_SNPS": 33}
                ],
                "candidate_variants": [
                    {
                        "CHROM": "Chr3",
                        "POSI": 33002798,
                        "REF": "C",
                        "ALT": "T",
                        "IMPACT": "MODERATE",
                        "EFFECT": "missense_variant",
                        "HGVS_P": "p.Ala331Val",
                        "GENE": "LOC_Os03g57940",
                        "SNPINDEX": "1.000",
                        "SIGNIFICANCE": "p99",
                    }
                ],
                "multi_method": {
                    "consensus_regions": [{"CHROM": "Chr3", "START": 27500000, "END": 36300000, "N_METHODS": 3}]
                },
                "phenotype": {
                    "top_highlights": [
                        {
                            "locus_id": "LOC_Os03g57940",
                            "symbol": "CKI",
                            "best_tier": "S",
                            "best_score": 96,
                            "species": "rice",
                            "primary_category_id": "heading_flower",
                            "primary_category_zh": "抽穗与开花期",
                            "phenotype_summary": "Under long day treatment, Hd16/CKI regulates heading date.",
                        }
                    ]
                },
                "plots": [{"filename": "snp_index_manhattan.png", "title": "Manhattan", "is_image": True}],
            }

            html_en = build_cloning_summary_report_html(bsa_res, tmp, lang="en")
            self.assertIn("SC247_CleanData_MutMap", html_en)
            self.assertIn("Retained variants", html_en)
            self.assertIn("Candidate intervals", html_en)
            self.assertIn("data:image/png;base64,", html_en)
            self.assertIn("3/3 Consensus", html_en)
            self.assertIn("LOC_Os03g57940 (CKI)", html_en)
            self.assertIn("Tier S", html_en)
            self.assertIn("window.print()", html_en)

            written = write_cloning_summary_report(bsa_res, tmp, lang="zh")
            self.assertTrue(os.path.isfile(written))
            zh_text = Path(written).read_text(encoding="utf-8")
            self.assertIn("保留有效变异", zh_text)
            self.assertIn("三算法共识", zh_text)

            # Compare mode HTML check
            cmp_res = {
                "job": {"id": "job_cmp", "name": "10079_vs_NIP", "mode": "compare"},
                "compare": {"kpi": {"n_variants": 120, "n_snps": 110, "n_indels": 10, "n_mutated_genes": 45, "n_coding_genes": 12, "n_high_variants": 2, "n_high_genes": 2, "n_moderate_variants": 10, "n_hom": 100, "n_het": 20}},
                "phenotype": {"kpi": {"n_cloned_genes": 1}, "top_candidate": {"symbol": "Hd16"}},
                "plots": [],
            }
            cmp_html = build_cloning_summary_report_html(cmp_res, tmp, lang="zh")
            self.assertIn("存在突变的基因", cmp_html)
            self.assertIn("10079_vs_NIP", cmp_html)

            # FastAPI route check
            route_paths = {getattr(r, "path", "") for r in main_mod.app.routes}
            self.assertIn("/api/jobs/{job_id}/summary-report", route_paths)
            fake_job = {"id": "job_sc247", "name": "SC247_CleanData_MutMap", "out_dir": tmp, "mode": "mutmap"}
            orig_get_job = main_mod.job_manager.get_job
            orig_get_res = main_mod.job_manager.get_job_results
            main_mod.job_manager.get_job = lambda jid: fake_job if jid == "job_sc247" else None
            main_mod.job_manager.get_job_results = lambda jid: bsa_res if jid == "job_sc247" else None
            try:
                r_inline = main_mod.api_job_summary_report("job_sc247", download=False, lang="en")
                self.assertEqual(r_inline.status_code, 200)
                self.assertIn("SC247_CleanData_MutMap", r_inline.body.decode("utf-8"))

                r_dl = main_mod.api_job_summary_report("job_sc247", download=True, lang="zh")
                self.assertEqual(r_dl.status_code, 200)
                self.assertIn("attachment;", r_dl.headers.get("content-disposition", ""))
                self.assertIn("SC247_CleanData_MutMap_cloning_report.html", r_dl.headers.get("content-disposition", ""))
            finally:
                main_mod.job_manager.get_job = orig_get_job
                main_mod.job_manager.get_job_results = orig_get_res


class TestDockerDesktopWslDistroFilter(unittest.TestCase):
    def test_docker_desktop_and_container_distros_excluded(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from app.upstream_pipeline import _probe_wsl_distros, filter_usable_wsl_distros

        self.assertEqual(filter_usable_wsl_distros(["docker-desktop", "docker-desktop-data"]), [])
        self.assertEqual(
            filter_usable_wsl_distros(["docker-desktop", "rancher-desktop", "Debian", "Ubuntu-24.04"]),
            ["Ubuntu-24.04", "Debian"],
        )

        # Mock wsl -l -q returning UTF-16-LE docker-desktop only -> must return [] immediately (1 call)
        utf16_out = "docker-desktop\r\ndocker-desktop-data\r\n".encode("utf-16-le")
        with patch("app.upstream_pipeline.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=utf16_out)) as mock_run:
            res = _probe_wsl_distros("wsl.exe", 0, max_attempts=3)
            self.assertEqual(res, [])
            self.assertEqual(mock_run.call_count, 1)

        ps1_text = (Path(__file__).resolve().parents[1] / "scripts" / "wsl_setup" / "post_reboot_setup_wsl.ps1").read_text(encoding="utf-8")
        self.assertIn("docker-desktop", ps1_text)

    def test_windows_paths_parsed_identically_under_posix_basename(self):
        import posixpath
        from unittest.mock import patch
        from app.upstream_pipeline import derive_bam_stem, derive_vcf_filename

        with patch("os.path.basename", side_effect=posixpath.basename):
            self.assertEqual(
                derive_vcf_filename({
                    "sample1_r1": r"D:\seq\NIP_WT_clean_R1.fq.gz",
                    "sample2_r1": r"D:\seq\dw12_clean_R1.fq.gz",
                    "ref_path": r"D:\genome\MSU7.fa",
                }),
                "dw12_vs_NIP_WT.MSU7.vcf.gz",
            )
            self.assertEqual(
                derive_bam_stem(r"D:\data\10079_1_clean.fq.gz", r"D:\ref\NIP_MSU7.fa", "cultivar"),
                "10079.NIP_MSU7.cultivar",
            )
            self.assertEqual(
                derive_vcf_filename({
                    "wt_bam_path": r"F:\MutMapStudio_Work\job1\bam\10079.NIP_MSU7.cultivar.markdup.bam",
                    "sample2_r1": r"D:\seq\248-0_1_clean.fq.gz",
                    "ref_path": r"D:\ref\NIP_MSU7.fa",
                }),
                "248-0_vs_10079.NIP_MSU7.vcf.gz",
            )

    def test_express_multi_crop_genome_selector_wired(self):
        static_dir = Path(__file__).resolve().parents[1] / "app" / "static"
        html = (static_dir / "index.html").read_text(encoding="utf-8")
        js = (static_dir / "app.js").read_text(encoding="utf-8")
        i18n_js = (static_dir / "i18n.js").read_text(encoding="utf-8")

        self.assertNotIn("openGenomeHubModal(", js)
        self.assertNotIn("readyList.slice(0, 5)", js)
        self.assertIn("maize_b73", js)
        self.assertIn("wheat_iwgsc", js)
        self.assertIn("arabidopsis_tair10", js)
        self.assertIn('id="btn-express-ref-open-hub"', js)
        self.assertIn('id="btn-express-ref-pick-local"', js)
        self.assertIn('id="btn-express-fq-pick-local"', js)
        self.assertIn('id="btn-express-vcf-open-hub"', html)
        self.assertIn('id="btn-express-vcf-pick-local"', html)
        self.assertIn('openGenomeModal("express_wt")', js)
        self.assertIn('target === "express" || target === "express_wt"', js)
        self.assertIn('"＋ 切换/下载其他作物…": "+ Switch / Download Crop…"', i18n_js)
        self.assertIn('"📂 选本机 FASTA/GFF3": "📂 Local FASTA/GFF3"', i18n_js)


class TestRunnerCompletionNoDeadlockAndGranularProgress(unittest.TestCase):
    def test_live_job_completes_without_96_percent_deadlock_and_writes_summary_html(self):
        import time
        from app.phenotype_linker import PhenotypeKnowledgeBase
        from app.runner import JobManager

        root = Path(__file__).resolve().parents[1]
        sample_dir = root / "sample_data"
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = os.path.join(tmp, "runs")
            kb = PhenotypeKnowledgeBase(project_root=str(root), runs_dir=runs_dir)
            mgr = JobManager(project_root=str(root), runs_dir=runs_dir, phenotype_kb=kb)
            job = mgr.create_and_start_job({
                "mode": "mutmap",
                "name": "deadlock_regression_demo",
                "vcf_path": str(sample_dir / "demo_mutmap_3samples.vcf.gz"),
                "ref_path": str(sample_dir / "mutmap_ref.fasta"),
                "gff_path": str(sample_dir / "mutmap_genes.gff3"),
                "sample1_index": 0,
                "sample2_index": 1,
                "multi_method": True,
                "html_report": True,
                "auto_params": True,
            })
            job_id = job["id"]
            deadline = time.time() + 45.0
            cur = None
            while time.time() < deadline:
                cur = mgr.get_job(job_id)
                if cur and cur.get("status") in ("completed", "failed", "cancelled"):
                    break
                time.sleep(0.2)

            self.assertIsNotNone(cur)
            self.assertEqual(cur["status"], "completed", f"Job failed/hung: {cur}")
            self.assertEqual(cur["progress"], 100)
            for sid in ("multi_method", "phenotype", "phenotype_plot", "finalize"):
                self.assertEqual(cur["stage_states"].get(sid), "done")

            out_dir = Path(cur["out_dir"])
            self.assertTrue((out_dir / "cloning_report.html").is_file())
            self.assertGreater((out_dir / "cloning_report.html").stat().st_size, 1024)
            self.assertTrue((out_dir.parent / "worker_result.json").is_file())

            logs_joined = "\n".join(mgr.get_logs(job_id))
            self.assertIn("正在关联候选变异：", logs_joined)

    def test_infer_stage_updates_live_phenotype_counter(self):
        from app.runner import JobManager

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            mgr = JobManager(project_root=str(root), runs_dir=tmp)
            mgr._jobs["j1"] = {
                "id": "j1",
                "mode": "mutmap",
                "status": "running",
                "stage": "phenotype",
                "stage_label": "克隆库关联",
                "stage_states": {"phenotype": "running"},
                "progress": 97,
            }
            mgr._infer_stage_from_line("j1", "[克隆库关联] 正在关联候选变异：1250 / 5000")
            j = mgr.get_job("j1")
            self.assertEqual(j["stage_label"], "克隆库关联 (1250 / 5000)")
            self.assertGreater(j["progress"], 97.0)
            self.assertLess(j["progress"], 98.0)


if __name__ == "__main__":
    unittest.main()
