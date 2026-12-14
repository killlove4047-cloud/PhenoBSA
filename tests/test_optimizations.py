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


if __name__ == "__main__":
    unittest.main()
