"""MutMap Studio 自动化单元测试套件（涵盖 VCF 预处理、G'/ED4 交叉验证与热力学引物设计）。

可使用以下任一命令运行：
    python -m unittest discover -s tests -v
    pytest -v
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest

import numpy as np

from app.bsa_algorithms import (
    _bh_fdr,
    _compute_g_stat,
    _tricube_window_smooth,
    run_multi_method_cross_validation,
)
from app.chrom_stats import (
    build_chrom_snp_index_stats,
    export_filtered_chrom_sites_csv,
    query_chrom_sites,
)
from app.compare_analyzer import (
    export_compare_genes_csv,
    export_compare_variants_csv,
    query_compare_genes,
    query_compare_variants,
    run_compare_pipeline,
)
from app.express_helper import (
    analyze_express_attachments,
    classify_attachment_role,
    guess_sample_pair,
    pair_fastq_files,
    sanitize_upload_filename,
)
from app.genome_hub import GENOME_CATALOG, GenomeHubManager
from app.hardware_check import (
    evaluate_hardware_profile,
    format_terminal_report,
    inspect_system_hardware,
)
from app.phenotype_linker import (
    CUSTOM_TEMPLATE_CSV,
    PhenotypeKnowledgeBase,
    build_genotype_phenotype_analysis,
    export_phenotype_correlations_csv,
    query_phenotype_correlations,
)
from app.primer_designer import (
    KASP_FAM_TAIL,
    KASP_HEX_TAIL,
    calc_tm_nn,
    design_variant_markers,
    extract_fasta_region,
    revcomp,
)
from app.upstream_pipeline import (
    can_use_wsl_fast_tmp,
    choose_upstream_work_dir,
    generate_upstream_bundle,
    inspect_fastq_pair,
    map_path_for_target,
    win_to_wsl_path,
)
from app.vcf_utils import ensure_demo_dataset, inspect_vcf, prepare_two_sample_vcf
from app.wsl_installer import (
    WslAutoInstaller,
    build_elevated_enable_wsl_script,
    choose_best_wsl_drive,
    find_cached_file,
)


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_DIR = os.path.join(PROJECT_ROOT, "sample_data")
EXAMPLE_DIR = os.path.join(PROJECT_ROOT, "vendor", "MutMap-master", "example")


class TestBsaAlgorithms(unittest.TestCase):
    def test_g_stat_zero_for_identical_proportions(self):
        g = _compute_g_stat(
            np.array([20, 10]),
            np.array([20, 30]),
            np.array([20, 10]),
            np.array([20, 30]),
        )
        self.assertTrue(np.allclose(g, [0.0, 0.0], atol=1e-9))

    def test_g_stat_high_for_divergent_bulks(self):
        g = _compute_g_stat(
            np.array([40]),
            np.array([2]),
            np.array([0]),
            np.array([38]),
        )
        self.assertGreater(float(g[0]), 60.0)

    def test_tricube_smooth_and_bh_fdr(self):
        pos = np.array([1000, 2000, 3000, 4000, 5000], dtype=np.float64)
        vals = np.array([1.0, 2.0, 10.0, 2.0, 1.0], dtype=np.float64)
        sm = _tricube_window_smooth(pos, vals, np.array([3000.0]), 2500.0)
        # Tricube 中心加权平均 (~4.704) 应显著高于简单算术平均 (3.2) 且小于峰值 (10.0)
        self.assertGreater(float(sm[0]), 4.5)
        self.assertLess(float(sm[0]), 10.0)

        q = _bh_fdr(np.array([0.001, 0.01, 0.2, 0.8]))
        self.assertTrue(np.all(np.diff(q) >= -1e-12))
        self.assertLess(float(q[0]), 0.01)

    def test_cross_validation_handles_nan_centromere_windows_without_index_error(self):
        # 回归测试：真实大基因组着丝粒区域 sliding_window.tsv 含 NaN 空窗时，dropna 后须重置索引，不得越界
        with tempfile.TemporaryDirectory() as tmp:
            vcf_p = os.path.join(tmp, "mini.vcf")
            with open(vcf_p, "w", encoding="utf-8") as fh:
                fh.write("##fileformat=VCFv4.2\n")
                fh.write("##contig=<ID=Chr1,length=500000>\n")
                fh.write("##contig=<ID=Chr3,length=500000>\n")
                fh.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tcultivar\tmutant_bulk\n")
                for pos in range(50000, 450000, 20000):
                    fh.write(f"Chr1\t{pos}\t.\tC\tT\t99\tPASS\t.\tGT:AD\t0/0:30,0\t0/1:15,15\n")
                    fh.write(f"Chr3\t{pos}\t.\tC\tT\t99\tPASS\t.\tGT:AD\t0/0:30,0\t1/1:1,29\n")

            tables_dir = os.path.join(tmp, "tables")
            os.makedirs(tables_dir, exist_ok=True)
            sw_p = os.path.join(tables_dir, "sliding_window.tsv")
            with open(sw_p, "w", encoding="utf-8") as fh:
                fh.write("CHROM\tPOSI\tmean_p99\tmean_p95\tmean_SNPindex\n")
                # 故意插入多行 NaN 空窗，使 dropna 后长度小于原始行号
                fh.write("Chr1\t100000\tNaN\tNaN\tNaN\n")
                fh.write("Chr1\t200000\t0.80\t0.70\t0.50\n")
                fh.write("Chr1\t300000\tNaN\tNaN\tNaN\n")
                fh.write("Chr3\t100000\t0.80\t0.70\t0.95\n")
                fh.write("Chr3\t200000\t0.80\t0.70\t0.98\n")
                fh.write("Chr3\t300000\t0.80\t0.70\t0.96\n")

            summary = {
                "parameters": {"mutmap_plus": False, "min_snpindex": 0.3, "strand_bias": 0, "indel": False},
                "parameters_resolved": {"min_depth": 5, "max_depth": 200, "window": 100},
            }
            res = run_multi_method_cross_validation(vcf_p, tmp, summary, out_format="png", dpi=100)
            self.assertTrue(res["enabled"])
            self.assertEqual(res["n_windows"], 4)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "plots", "multi_method_comparison.png")))


class TestPrimerAndMarkerDesigner(unittest.TestCase):
    def test_santalucia_tm_and_revcomp(self):
        self.assertEqual(revcomp("ATGCNN"), "NNGCAT")
        # 经典 20bp 50% GC 引物 Tm 应在 54–64 °C 合理热力学区间
        tm = calc_tm_nn("GCTAGCTAGCATCGATCGAT")
        self.assertGreater(tm, 50.0)
        self.assertLess(tm, 68.0)

    def test_design_markers_on_official_demo_gene01(self):
        demos = ensure_demo_dataset(SAMPLE_DIR, EXAMPLE_DIR)
        ref_fa = demos["mutmap"]["ref_path"]
        # chr1:80000 A->G (Gene01 start_lost 因果突变)
        res = design_variant_markers(
            fasta_path=ref_fa,
            chrom="chr1",
            pos_1=80000,
            ref_allele="A",
            alt_allele="G",
            flank_bp=250,
            min_prod=150,
            max_prod=450,
            opt_tm=60.0,
            gene_name="Gene01",
            effect="start_lost",
        )
        self.assertTrue(res["context"]["ref_matches_fasta"])
        self.assertEqual(res["context"]["extracted_ref"], "A")
        self.assertIn("[A/G]", res["context"]["bracketed_seq"])
        self.assertGreaterEqual(len(res["sanger_primers"]), 1)
        top = res["sanger_primers"][0]
        self.assertTrue(150 <= top["product_size"] <= 450)
        self.assertGreaterEqual(top["var_offset_in_product"], 45)
        self.assertIsNotNone(res["kasp_primers"])
        self.assertTrue(res["kasp_primers"]["allele1_ref"]["full_seq_with_tail"].startswith(KASP_FAM_TAIL))
        self.assertTrue(res["kasp_primers"]["allele2_alt"]["full_seq_with_tail"].startswith(KASP_HEX_TAIL))

    def test_caps_detection_ecori_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            fa = os.path.join(tmp, "test.fa")
            # 植入清晰 EcoRI (GAATTC) 识别位点于第 200 bp 处
            left = ("ACGTGCAT" * 30)[:199]
            right = ("TGCATGCA" * 30)[:200]
            seq = left + "GAATTC" + right
            with open(fa, "w", encoding="utf-8") as fh:
                fh.write(">chrT\n")
                for i in range(0, len(seq), 80):
                    fh.write(seq[i : i + 80] + "\n")
            ext, _, _, _ = extract_fasta_region(fa, "chrT", 200, 205)
            self.assertEqual(ext, "GAATTC")
            # 将第 200 位 G -> A，破坏 EcoRI 切点
            res = design_variant_markers(fa, "chrT", 200, "G", "A", flank_bp=180)
            enzymes = {c["enzyme"]: c["change_type"] for c in res["caps_enzymes"]}
            self.assertEqual(enzymes.get("EcoRI"), "LOSS")


class TestEndToEndMultiMethodPipeline(unittest.TestCase):
    def test_multisample_vcf_extract_and_multi_method_consensus(self):
        demos = ensure_demo_dataset(SAMPLE_DIR, EXAMPLE_DIR)
        std = demos["mutmap"]
        insp = inspect_vcf(std["vcf_path"])
        self.assertTrue(insp["can_run"])
        self.assertEqual(len(insp["samples"]), 3)

        with tempfile.TemporaryDirectory() as tmp:
            dst_vcf = os.path.join(tmp, "two.vcf.gz")
            active_vcf, extracted, _ = prepare_two_sample_vcf(std["vcf_path"], 0, 1, dst_vcf)
            self.assertTrue(extracted)
            out_dir = os.path.join(tmp, "out")
            from mutmap import PlotConfig, run_plot_pipeline

            summary = run_plot_pipeline(
                PlotConfig(
                    vcf=active_vcf,
                    out=out_dir,
                    ref=std["ref_path"],
                    gff=std["gff_path"],
                    n_bulk=20,
                    indel=True,
                    html_report=False,
                    dpi=100,
                )
            )
            mm = run_multi_method_cross_validation(active_vcf, out_dir, summary, out_format="png", dpi=100)
            self.assertTrue(mm["enabled"])
            self.assertGreaterEqual(mm["method_counts"]["consensus_3_of_3"], 1)
            cons0 = mm["consensus_regions"][0]
            self.assertEqual(cons0["CHROM"], "chr1")
            self.assertEqual(cons0["N_METHODS"], 3)
            self.assertIn("Gene01", cons0["CANDIDATE_GENES"])
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "plots", "multi_method_comparison.png")))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "multi_method", "consensus_regions.tsv")))

            # 同步验证按染色体 SNP 系数汇总统计、分页检索与单染色体 CSV 导出
            cs = build_chrom_snp_index_stats(out_dir, mode="mutmap", vcf_path=active_vcf)
            self.assertTrue(cs["enabled"])
            self.assertGreaterEqual(len(cs["chroms"]), 3)
            self.assertEqual(cs["total"]["n_sites"], summary.get("n_variants_kept", 0))
            chr1_row = next(r for r in cs["chroms"] if r["chrom"] == "chr1")
            self.assertGreater(chr1_row["n_p99"], 0)
            self.assertEqual(sum(chr1_row["bins"].values()), chr1_row["n_sites"])
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "tables", "chrom_snp_index_summary.csv")))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "tables", "snp_index_sites_by_chrom.csv")))
            # 验证 Excel UTF-8 BOM
            with open(os.path.join(out_dir, "tables", "chrom_snp_index_summary.csv"), "rb") as fh:
                self.assertTrue(fh.read(3) == b"\xef\xbb\xbf")

            q_chr1 = query_chrom_sites(out_dir, mode="mutmap", chrom="chr1", sig="p99", sort_by="snp_index", sort_dir="desc")
            self.assertEqual(q_chr1["total"], chr1_row["n_p99"])
            self.assertGreaterEqual(len(q_chr1["items"]), 1)
            self.assertEqual(q_chr1["items"][0]["chrom"], "chr1")
            self.assertEqual(q_chr1["items"][0]["sig"], "p99")

            fname, csv_bytes = export_filtered_chrom_sites_csv(out_dir, mode="mutmap", chrom="chr1", sig="p99")
            self.assertEqual(fname, "snp_index_sites_chr1.csv")
            self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
            self.assertIn(b"Gene01", csv_bytes)


class TestUpstreamPipeline(unittest.TestCase):
    def test_path_mapping_win_wsl_and_linux_server(self):
        self.assertEqual(
            win_to_wsl_path(r"D:\测序 数据\sample 1\R1.fq.gz"),
            "/mnt/d/测序 数据/sample 1/R1.fq.gz",
        )
        self.assertEqual(win_to_wsl_path("/data/raw/a.fq.gz"), "/data/raw/a.fq.gz")
        self.assertEqual(
            map_path_for_target(r"E:\raw\cultivar_1.fq.gz", "linux_server", "/cluster/bsa/raw/"),
            "/cluster/bsa/raw/cultivar_1.fq.gz",
        )
        self.assertEqual(
            map_path_for_target(r"E:\raw\cultivar_1.fq.gz", "linux_server", ""),
            "./data/cultivar_1.fq.gz",
        )

    def test_inspect_fastq_pair_on_official_raw_data(self):
        r1 = os.path.join(EXAMPLE_DIR, "mutmap_cultivar.1.fastq.gz")
        r2 = os.path.join(EXAMPLE_DIR, "mutmap_cultivar.2.fastq.gz")
        if not (os.path.isfile(r1) and os.path.isfile(r2)):
            self.skipTest("轻量环境不含示例 fastq.gz，跳过官方 Raw Data 体检测试")
        res = inspect_fastq_pair(r1, r2)
        self.assertTrue(res["paired_ok"])
        self.assertGreater(res["r1"]["sampled_reads"], 100)
        self.assertGreater(res["r1"]["q30_pct"], 50.0)
        self.assertGreater(res["r1"]["mean_read_len"], 50.0)

    def test_inspect_fastq_pair_detects_mismatched_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, "s1_R1.fq")
            p2 = os.path.join(tmp, "s1_R2.fq")
            with open(p1, "w", encoding="ascii") as fh:
                fh.write("@READ_001/1\nACGTACGTAC\n+\nIIIIIIIIII\n")
            with open(p2, "w", encoding="ascii") as fh:
                fh.write("@READ_999/2\nTGCATGCATG\n+\nIIIIIIIIII\n")
            res = inspect_fastq_pair(p1, p2)
            self.assertFalse(res["paired_ok"])

    def test_generate_upstream_bundle_lf_and_mutmap_v3_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = generate_upstream_bundle(
                tmp,
                {
                    "mode": "mutmap_plus",
                    "ref_path": r"D:\genome\ref.fa",
                    "sample1_r1": r"D:\raw\wt_1.fq.gz",
                    "sample1_r2": r"D:\raw\wt_2.fq.gz",
                    "sample2_r1": r"D:\raw\mut_1.fq.gz",
                    "sample2_r2": r"D:\raw\mut_2.fq.gz",
                    "run_fastp": True,
                    "aligner": "minibwa",
                    "threads": 16,
                    "sort_mem": "2G",
                    "min_mq": 40,
                    "min_bq": 18,
                    "target_env": "linux_server",
                    "remote_prefix": "/data/bsa",
                    "remote_out_dir": "./out_bsa",
                },
            )
            for key in ("run_script_path", "setup_script_path", "env_yml_path"):
                with open(bundle[key], "rb") as fh:
                    raw_bytes = fh.read()
                self.assertNotIn(b"\r", raw_bytes, f"{key} 包含非法的 CRLF 回车符")

            sc = bundle["script_content"]
            self.assertIn('mkdir -p "$OUT_DIR"/{ref,clean_fastq,qc/fastp,qc/bam,bam,vcf,logs}', sc)
            self.assertNotIn("{{", sc)
            self.assertNotIn("}}", sc)
            self.assertIn('S1_NAME="wt_bulk"', sc)
            self.assertIn('S2_NAME="mutant_bulk"', sc)
            self.assertIn('REF_FASTA="/data/bsa/ref.fa"', sc)
            self.assertIn('minibwa map -t "$THREADS"', sc)
            self.assertIn('samtools view -b -@ "$IO_THREADS" -f 2 -F 2048', sc)
            self.assertIn('SAFE_SORT_MEM="${SAFE_SORT_MB}M"', sc)
            self.assertIn("call_one_chunk", sc)
            self.assertIn("dump_error_diagnostics", sc)
            self.assertIn("-a AD,ADF,ADR -B -d 500", sc)
            self.assertIn("N_ALT==1", sc)
            self.assertIn("tabix -f -p vcf", sc)

    def test_clean_data_inspection_and_fastpath_script(self):
        # 1. 官方高质量无接头 PE100 作为 Clean Data 应核验通过且推荐跳过 fastp
        r1 = os.path.join(EXAMPLE_DIR, "mutmap_cultivar.1.fastq.gz")
        r2 = os.path.join(EXAMPLE_DIR, "mutmap_cultivar.2.fastq.gz")
        if os.path.isfile(r1) and os.path.isfile(r2):
            res_clean = inspect_fastq_pair(r1, r2, data_type="clean")
            self.assertEqual(res_clean["data_type"], "clean")
            self.assertTrue(res_clean["clean_ready"])
            self.assertFalse(res_clean["recommend_trim"])

        # 2. 若 Clean Data 仍有 Illumina 接头残留，应触发复核警告并建议开启 fastp
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, "cln_R1.fq")
            p2 = os.path.join(tmp, "cln_R2.fq")
            with open(p1, "w", encoding="ascii") as fh:
                fh.write("@R1/1\nACGTACGTAGATCGGAAGAGCACACGT\n+\nIIIIIIIIIIIIIIIIIIIIIIIIIII\n")
            with open(p2, "w", encoding="ascii") as fh:
                fh.write("@R1/2\nTGCATGCATGCATGCATGCATGCATGC\n+\nIIIIIIIIIIIIIIIIIIIIIIIIIII\n")
            res_dirty = inspect_fastq_pair(p1, p2, data_type="clean")
            self.assertTrue(res_dirty["paired_ok"])
            self.assertTrue(res_dirty["recommend_trim"])
            self.assertFalse(res_dirty["clean_ready"])

            # 3. Clean Data 直连脚本：DATA_TYPE="clean", RUN_FASTP="false", 4 步直连与溯源审计
            bundle = generate_upstream_bundle(
                tmp,
                {
                    "data_type": "clean",
                    "mode": "mutmap",
                    "ref_path": r"D:\genome\ref.fa",
                    "sample1_r1": p1,
                    "sample1_r2": p2,
                    "sample2_r1": p1,
                    "sample2_r2": p2,
                    "run_fastp": False,
                    "aligner": "minibwa",
                    "target_env": "linux_server",
                },
            )
            self.assertEqual(bundle["data_type"], "clean")
            self.assertFalse(bundle["run_fastp"])
            sc = bundle["script_content"]
            self.assertIn('DATA_TYPE="clean"', sc)
            self.assertIn('RUN_FASTP="false"', sc)
            self.assertIn("[1/4]", sc)
            self.assertIn("[4/4]", sc)
            self.assertIn("input_fastq_audit.txt", sc)
            self.assertIn("Clean Data 直连", sc)

    def test_choose_upstream_work_dir_protects_c_drive(self):
        # 在 Windows 上，若 C 盘空间有限且存在大空间非 C 盘，应自动避开 C 盘
        chosen, notice = choose_upstream_work_dir(
            default_work_dir=r"C:\Users\Administrator\.gemini\antigravity\scratch\runs\test_job\upstream\work",
            job_id="test_job_001",
            hint_paths=[],
        )
        self.assertTrue(bool(chosen))
        if notice:
            self.assertIn("MutMapStudio_Work", chosen)
            self.assertFalse(chosen.upper().startswith("C:"))

    def test_auto_cpu_threads_and_wsl_fast_tmp_optimization(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = generate_upstream_bundle(
                tmp,
                {
                    "data_type": "clean",
                    "mode": "mutmap",
                    "ref_path": r"D:\genome\ref.fa",
                    "sample1_r1": r"F:\a_1.fq",
                    "sample1_r2": r"F:\a_2.fq",
                    "sample2_r1": r"F:\b_1.fq",
                    "sample2_r2": r"F:\b_2.fq",
                    "run_fastp": False,
                    "threads": 0,
                    "target_env": "wsl",
                    "use_native_fast_tmp": True,
                },
            )
            sc = bundle["script_content"]
            self.assertIn("REQ_THREADS=0", sc)
            self.assertIn("HOST_NPROC=$(nproc", sc)
            self.assertIn('USE_NATIVE_FAST_TMP="true"', sc)
            self.assertIn("cleanup_fast_tmp", sc)
            self.assertIn("-f 2 -F 2048 -1", sc)

        ok, msg = can_use_wsl_fast_tmp([], [])
        self.assertIsInstance(ok, bool)
        self.assertTrue(len(msg) > 5)


class TestGenomeHub(unittest.TestCase):
    def test_catalog_structure_and_local_detection(self):
        self.assertGreaterEqual(len(GENOME_CATALOG), 23)
        ids = {g["id"] for g in GENOME_CATALOG}
        for required in (
            "nip_msu7",
            "nip_rapdb",
            "r498",
            "mh63rs3",
            "zs97rs3",
            "zh11",
            "maize_b73",
            "wheat_iwgsc",
            "sorghum_v3",
            "barley_morex3",
            "foxtail_v2",
            "soybean_w82",
            "rapeseed_bnapus",
            "cotton_tm1",
            "peanut_tifrunner",
            "tomato_sl3",
            "cucumber_v2",
            "cabbage_brapa",
            "potato_v3",
            "pepper_v2",
            "arabidopsis_tair10",
        ):
            self.assertIn(required, ids)

        crops = {g.get("crop") for g in GENOME_CATALOG}
        for c in ("rice", "cereal", "oilseed", "vegetable", "model"):
            self.assertIn(c, crops)

        for g in GENOME_CATALOG:
            self.assertTrue(g["fasta_url"].startswith(("http://", "https://")), g["id"])
            self.assertTrue(g["gff_url"].startswith(("http://", "https://")), g["id"])
            self.assertTrue(bool(g.get("crop_label")), g["id"])
            self.assertTrue(bool(g.get("species")), g["id"])

        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = os.path.join(tmp, "runs")
            os.makedirs(runs_dir, exist_ok=True)
            hub = GenomeHubManager(project_root=tmp, runs_dir=runs_dir)
            custom_dir = os.path.join(tmp, "my_genomes")
            saved = hub.set_storage_dir(custom_dir)
            self.assertEqual(os.path.abspath(custom_dir), saved)
            listing = hub.list_genomes()
            self.assertEqual(listing["total_count"], len(GENOME_CATALOG))
            self.assertEqual(listing["storage_dir"], saved)
            cat_ids = [c["id"] for c in listing.get("categories", [])]
            self.assertEqual(cat_ids, ["ALL", "ready", "rice", "cereal", "oilseed", "vegetable", "model"])
            self.assertGreaterEqual(len(listing.get("portals", [])), 6)

    def test_unpack_gz_and_targz(self):
        import gzip
        import io
        import tarfile

        with tempfile.TemporaryDirectory() as tmp:
            hub = GenomeHubManager(project_root=tmp, runs_dir=os.path.join(tmp, "runs"))
            gz_src = os.path.join(tmp, "test.fa.gz")
            with gzip.open(gz_src, "wb") as f:
                f.write(b">Chr1\nACGTACGT\n")
            fa_out = os.path.join(tmp, "test.fa")
            hub._unpack_file(gz_src, "gz", fa_out)
            self.assertTrue(os.path.isfile(fa_out))
            with open(fa_out, "r", encoding="utf-8") as fh:
                self.assertIn(">Chr1", fh.read())

            tgz_src = os.path.join(tmp, "ann.tar.gz")
            with tarfile.open(tgz_src, "w:gz") as tf:
                payload = b"chr01\tRAP\tmRNA\t1\t100\t.\t+\t.\tID=Os01t01\n"
                ti = tarfile.TarInfo(name="IRGSP-1.0_representative/transcripts.gff")
                ti.size = len(payload)
                tf.addfile(ti, io.BytesIO(payload))
            gff_out = os.path.join(tmp, "out.gff3")
            hub._unpack_file(tgz_src, "tar.gz:transcripts.gff", gff_out)
            self.assertTrue(os.path.isfile(gff_out))
            with open(gff_out, "r", encoding="utf-8") as fh:
                self.assertIn("Os01t01", fh.read())


class TestCompareAnalyzer(unittest.TestCase):
    def test_joint_vcf_compare_on_official_demo_and_gene_aggregation(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample_dir = os.path.join(tmp, "sample")
            out_dir = os.path.join(tmp, "out")
            demos = ensure_demo_dataset(sample_dir, EXAMPLE_DIR)
            demo = demos["mutmap"]
            res = run_compare_pipeline(
                cfg={
                    "mode": "compare",
                    "compare_input_mode": "joint_vcf",
                    "vcf_path": demo["vcf_path"],
                    "ref_path": demo["ref_path"],
                    "gff_path": demo["gff_path"],
                    "sample1_index": demo["sample1_index"],
                    "sample2_index": demo["sample2_index"],
                    "compare_min_depth": 5,
                    "compare_min_qual": 0,
                    "compare_min_alt_af": 0.2,
                    "compare_zygosity": "all",
                    "compare_diff_scope": "target_mutations",
                    "include_indel": True,
                    "out_format": "png",
                    "dpi": 120,
                },
                out_dir=out_dir,
            )
            kpi = res["kpi"]
            self.assertGreater(kpi["n_variants"], 0)
            self.assertGreater(kpi["n_mutated_genes"], 0)
            self.assertGreater(kpi["n_high_variants"], 0)
            self.assertTrue(os.path.isfile(os.path.join(out_dir, res["genes_csv_rel"])))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, res["vars_csv_rel"])))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, res["chrom_csv_rel"])))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "compare", "differential_annotated.vcf.gz")))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "plots", "compare_chrom_distribution.png")))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "plots", "compare_spectrum_and_impact.png")))

            # 验证后端基因分页与筛选查询
            q_genes = query_compare_genes(out_dir, impact="HIGH")
            self.assertGreater(q_genes["total"], 0)
            gene_names = {g["gene_name"] for g in q_genes["items"]}
            self.assertIn("Gene01", gene_names)

            # 验证按基因锁定查询差异位点及导出 CSV
            q_vars = query_compare_variants(out_dir, gene="Gene01")
            self.assertGreater(q_vars["total"], 0)
            fname_g, bytes_g = export_compare_genes_csv(out_dir, impact="HIGH")
            self.assertTrue(fname_g.endswith(".csv"))
            self.assertIn("Gene01", bytes_g.decode("utf-8-sig"))
            fname_v, bytes_v = export_compare_variants_csv(out_dir, gene="Gene01")
            self.assertTrue(fname_v.endswith(".csv"))
            self.assertIn("Gene01", bytes_v.decode("utf-8-sig"))

    def test_two_vcf_subtraction_and_single_vs_ref_with_gff_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            fa_path = os.path.join(tmp, "mini.fa")
            gff_path = os.path.join(tmp, "mini.gff3")
            wt_vcf = os.path.join(tmp, "wt.vcf")
            mat_vcf = os.path.join(tmp, "mat.vcf")

            # 构造一条 60 bp 迷你染色体与 1 个蛋白编码基因（含 Note 功能描述）：
            # pos 10..27 为 CDS: ATG CAA GCT TGG GTT TAA (M Q A W V *)
            seq = "AAAAAAAAA" + "ATGCAAGCTTGGGTTTAA" + "CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC"
            with open(fa_path, "w", encoding="utf-8") as fh:
                fh.write(f">Chr1\n{seq}\n")
            with open(gff_path, "w", encoding="utf-8") as fh:
                fh.write(
                    "##gff-version 3\n"
                    "Chr1\ttest\tgene\t10\t27\t.\t+\t.\tID=OsTest01;Name=TEST1;Note=Grain%20size%20regulator\n"
                    "Chr1\ttest\tmRNA\t10\t27\t.\t+\t.\tID=OsTest01.1;Parent=OsTest01;Name=TEST1\n"
                    "Chr1\ttest\texon\t10\t27\t.\t+\t.\tID=OsTest01.1.ex1;Parent=OsTest01.1\n"
                    "Chr1\ttest\tCDS\t10\t27\t.\t+\t0\tID=OsTest01.1.cds1;Parent=OsTest01.1\n"
                )
            # 野生型 VCF 含背景多态位点 pos 16 (G>A)
            with open(wt_vcf, "w", encoding="utf-8") as fh:
                fh.write(
                    "##fileformat=VCFv4.2\n"
                    "##FORMAT=<ID=GT,Number=1,Type=String,Description=\"Genotype\">\n"
                    "##FORMAT=<ID=DP,Number=1,Type=Integer,Description=\"Depth\">\n"
                    "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tWT_Line\n"
                    "Chr1\t16\t.\tG\tA\t99\tPASS\t.\tGT:DP\t1/1:30\n"
                )
            # 待测材料 VCF 含：
            # 1) pos 16 G>A (1/1，与 WT 相同背景，应被自动剔除)
            # 2) pos 13 C>T (1/1，CAA->TAA，stop_gained HIGH! 且为 EMS C>T 纯合新突变)
            # 3) pos 22 G>T (0/1，GTT->TTT，missense MODERATE 杂合新突变)
            with open(mat_vcf, "w", encoding="utf-8") as fh:
                fh.write(
                    "##fileformat=VCFv4.2\n"
                    "##FORMAT=<ID=GT,Number=1,Type=String,Description=\"Genotype\">\n"
                    "##FORMAT=<ID=DP,Number=1,Type=Integer,Description=\"Depth\">\n"
                    "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tMutant_Line\n"
                    "Chr1\t13\t.\tC\tT\t99\tPASS\t.\tGT:DP\t1/1:35\n"
                    "Chr1\t16\t.\tG\tA\t99\tPASS\t.\tGT:DP\t1/1:32\n"
                    "Chr1\t22\t.\tG\tT\t85\tPASS\t.\tGT:DP\t0/1:28\n"
                )

            # 1) 测试 two_vcf 模式（应剔除共享背景 pos 16，保留 pos 13 stop_gained 与 pos 22 missense）
            out_two = os.path.join(tmp, "out_two")
            res_two = run_compare_pipeline(
                cfg={
                    "mode": "compare",
                    "compare_input_mode": "two_vcf",
                    "vcf_path": mat_vcf,
                    "wt_vcf_path": wt_vcf,
                    "ref_path": fa_path,
                    "gff_path": gff_path,
                    "compare_min_depth": 5,
                    "compare_min_qual": 20,
                    "compare_zygosity": "all",
                    "include_indel": True,
                },
                out_dir=out_two,
            )
            self.assertEqual(res_two["kpi"]["n_variants"], 2)
            self.assertEqual(res_two["kpi"]["n_high_variants"], 1)
            self.assertEqual(res_two["kpi"]["n_moderate_variants"], 1)
            self.assertEqual(res_two["kpi"]["n_mutated_genes"], 1)
            top_gene = res_two["top_genes_preview"][0]
            self.assertEqual(top_gene["gene_name"], "TEST1")
            self.assertEqual(top_gene["description"], "Grain size regulator")
            self.assertEqual(top_gene["max_impact"], "HIGH")

            # 2) 测试 single_vcf_vs_ref + hom_only + ems_only（应仅保留 pos 13 C>T 与 pos 16 G>A 两个纯合 EMS 位点）
            out_single = os.path.join(tmp, "out_single")
            res_single = run_compare_pipeline(
                cfg={
                    "mode": "compare",
                    "compare_input_mode": "single_vcf_vs_ref",
                    "vcf_path": mat_vcf,
                    "ref_path": fa_path,
                    "gff_path": gff_path,
                    "compare_min_depth": 5,
                    "compare_zygosity": "hom_only",
                    "compare_ems_only": True,
                },
                out_dir=out_single,
            )
            self.assertEqual(res_single["kpi"]["n_variants"], 2)
            self.assertAlmostEqual(res_single["kpi"]["ems_pct"], 100.0)


class TestPhenotypeLinker(unittest.TestCase):
    def test_builtin_kb_lookup_and_custom_crop_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            kb = PhenotypeKnowledgeBase(project_root=PROJECT_ROOT, runs_dir=tmp)
            st = kb.get_status()
            self.assertGreater(st["total_builtin_genes"], 40000)
            self.assertGreater(st["rap_msu_pairs"], 20000)
            sp_cnt = st["species_counts"]
            self.assertGreater(sp_cnt.get("rice", 0), 15000)
            self.assertGreater(sp_cnt.get("arabidopsis", 0), 10000)
            self.assertGreater(sp_cnt.get("maize", 0), 10000)
            self.assertGreater(sp_cnt.get("tomato", 0), 1800)
            self.assertGreater(sp_cnt.get("soybean", 0), 200)

            # 1) 水稻：MSU / RAP 转录本编号跨体系精准命中
            hit_sd1 = kb.lookup("LOC_Os01g66100.1")
            self.assertIsNotNone(hit_sd1)
            self.assertEqual(hit_sd1["species"], "rice")
            self.assertEqual(hit_sd1["symbol"].lower(), "sd1")
            self.assertIn("FunRiceGenes", hit_sd1["sources"])

            hit_sd1_rap = kb.lookup("Os01t0883800-01")
            self.assertIsNotNone(hit_sd1_rap)
            self.assertEqual(hit_sd1_rap["msu_id"], "LOC_Os01g66100")

            hit_gs3 = kb.lookup("Os03g0407400")
            self.assertIsNotNone(hit_gs3)
            self.assertEqual(hit_gs3["symbol"].upper(), "GS3")
            self.assertIn("yield_grain", hit_gs3["trait_categories"])

            hit_wx = kb.lookup("LOC_Os06g04200")
            self.assertIsNotNone(hit_wx)
            self.assertEqual(hit_wx["primary_category"], "grain_quality")

            # 2) 拟南芥 (TAIR / Araport11)
            hit_ft = kb.lookup("AT1G65480.1")
            self.assertIsNotNone(hit_ft)
            self.assertEqual(hit_ft["species"], "arabidopsis")
            self.assertEqual(hit_ft["symbol"], "FT")
            self.assertEqual(hit_ft["primary_category"], "heading_flower")
            self.assertTrue(any(lk["name"] == "TAIR" for lk in hit_ft["external_links"]))

            hit_clv3 = kb.lookup("AT2G27250")
            self.assertIsNotNone(hit_clv3)
            self.assertEqual(hit_clv3["symbol"], "CLV3")
            self.assertEqual(hit_clv3["primary_category"], "plant_arch")

            # 3) 玉米 (MaizeGDB B73 v5 + v4/v3 跨版本兼容)
            hit_tb1 = kb.lookup("Zm00001eb054440_T001")
            self.assertIsNotNone(hit_tb1)
            self.assertEqual(hit_tb1["species"], "maize")
            self.assertEqual(hit_tb1["symbol"], "tb1")
            self.assertEqual(hit_tb1["primary_category"], "plant_arch")
            self.assertTrue(any(lk["name"] == "MaizeGDB" for lk in hit_tb1["external_links"]))

            hit_ra1_v4 = kb.lookup("Zm00001d020430")
            hit_ra1_v3 = kb.lookup("GRMZM2G003927")
            self.assertIsNotNone(hit_ra1_v4)
            self.assertIsNotNone(hit_ra1_v3)
            self.assertEqual(hit_ra1_v4["symbol"], "ra1")
            self.assertEqual(hit_ra1_v3["symbol"], "ra1")

            hit_o2 = kb.lookup("Zm00001eb301570")
            self.assertIsNotNone(hit_o2)
            self.assertEqual(hit_o2["primary_category"], "grain_quality")

            # 4) 番茄 (Sol Genomics Network SGN)
            hit_rin = kb.lookup("Solyc05g012020.3.1")
            self.assertIsNotNone(hit_rin)
            self.assertEqual(hit_rin["species"], "tomato")
            self.assertEqual(hit_rin["symbol"], "rin")
            self.assertEqual(hit_rin["primary_category"], "grain_quality")
            self.assertTrue(any(lk["name"] == "Sol Genomics" for lk in hit_rin["external_links"]))

            hit_fas = kb.lookup("Solyc11g071810.2")
            self.assertIsNotNone(hit_fas)
            self.assertEqual(hit_fas["symbol"], "fas")
            self.assertEqual(hit_fas["primary_category"], "yield_grain")

            # 5) 大豆 (SoyBase Curated + Ensembl GLYMA_ / Wm82 v1 同义兼容)
            hit_dt2 = kb.lookup("Glyma.18G273600.1")
            hit_dt2_ens = kb.lookup("GLYMA_18G273600")
            hit_dt2_v1 = kb.lookup("Glyma18g50910")
            for h in (hit_dt2, hit_dt2_ens, hit_dt2_v1):
                self.assertIsNotNone(h)
                self.assertEqual(h["species"], "soybean")
                self.assertEqual(h["symbol"], "GmDT2")
                self.assertEqual(h["primary_category"], "plant_arch")
            self.assertTrue(any(lk["name"] == "SoyBase" for lk in hit_dt2["external_links"]))

            # 6) 跨物种符号防碰撞：拟南芥不存在的编号不会借符号误连水稻基因
            self.assertIsNone(kb.lookup("AT5G99999", "sd1"))

            # 7) 验证导入小麦/油菜/辣椒自定义克隆基因 CSV 模板并立刻命中
            imp_res = kb.import_custom_csv(csv_text=CUSTOM_TEMPLATE_CSV, db_name="多作物示范库")
            self.assertEqual(imp_res["imported_count"], 4)
            hit_rht = kb.lookup("TraesCS4B02G043100")
            self.assertIsNotNone(hit_rht)
            self.assertEqual(hit_rht["symbol"], "Rht-B1")
            self.assertIn("多作物示范库", hit_rht["sources"])
            self.assertIn("plant_arch", hit_rht["trait_categories"])

            kb.clear_custom_db()
            self.assertEqual(kb.get_status()["custom_genes_count"], 0)

    def test_multicrop_five_species_phenotype_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "out")
            cmp_dir = os.path.join(out_dir, "compare")
            os.makedirs(cmp_dir, exist_ok=True)
            # 构造覆盖水稻/拟南芥/玉米/番茄/大豆五大物种纯合 HIGH 突变的标准化差异变异集
            synthetic_vars = [
                {"chrom": "Chr1", "pos": 38383400, "ref": "G", "alt": "A", "var_type": "SNP", "impact": "HIGH", "effect": "stop_gained", "effect_zh": "无义突变", "gene_id": "LOC_Os01g66100.1", "gene_name": "sd1", "hgvs_c": "c.298C>T", "hgvs_p": "p.Gln100*", "wt_gt": "0/0", "mat_gt": "1/1", "mat_zyg": "hom", "diff_type": "hom_novel", "diff_label": "新发纯合突变", "wt_dp": 28, "mat_dp": 32, "mat_af": 1.0},
                {"chrom": "1", "pos": 24331500, "ref": "C", "alt": "T", "var_type": "SNP", "impact": "HIGH", "effect": "stop_gained", "effect_zh": "无义突变", "gene_id": "AT1G65480.1", "gene_name": "FT", "hgvs_c": "c.150C>T", "hgvs_p": "p.Arg50*", "wt_gt": "0/0", "mat_gt": "1/1", "mat_zyg": "hom", "diff_type": "hom_novel", "diff_label": "新发纯合突变", "wt_dp": 30, "mat_dp": 35, "mat_af": 1.0},
                {"chrom": "chr1", "pos": 270554000, "ref": "G", "alt": "A", "var_type": "SNP", "impact": "HIGH", "effect": "frameshift_variant", "effect_zh": "移码突变", "gene_id": "Zm00001eb054440_T001", "gene_name": "tb1", "hgvs_c": "c.210delG", "hgvs_p": "p.Ala70fs", "wt_gt": "0/0", "mat_gt": "1/1", "mat_zyg": "hom", "diff_type": "hom_novel", "diff_label": "新发纯合突变", "wt_dp": 25, "mat_dp": 29, "mat_af": 1.0},
                {"chrom": "SL4.0ch05", "pos": 5492000, "ref": "A", "alt": "T", "var_type": "SNP", "impact": "HIGH", "effect": "stop_gained", "effect_zh": "无义突变", "gene_id": "Solyc05g012020.3.1", "gene_name": "rin", "hgvs_c": "c.312A>T", "hgvs_p": "p.Lys104*", "wt_gt": "0/0", "mat_gt": "1/1", "mat_zyg": "hom", "diff_type": "hom_novel", "diff_label": "新发纯合突变", "wt_dp": 22, "mat_dp": 26, "mat_af": 1.0},
                {"chrom": "Gm18", "pos": 55638000, "ref": "C", "alt": "T", "var_type": "SNP", "impact": "HIGH", "effect": "stop_gained", "effect_zh": "无义突变", "gene_id": "GLYMA_18G273600", "gene_name": "Dt2", "hgvs_c": "c.400C>T", "hgvs_p": "p.Gln134*", "wt_gt": "0/0", "mat_gt": "1/1", "mat_zyg": "hom", "diff_type": "hom_novel", "diff_label": "新发纯合突变", "wt_dp": 24, "mat_dp": 28, "mat_af": 1.0},
            ]
            with open(os.path.join(cmp_dir, "differential_variants.json"), "w", encoding="utf-8") as fh:
                json.dump(synthetic_vars, fh, ensure_ascii=False)

            kb = PhenotypeKnowledgeBase(project_root=PROJECT_ROOT, runs_dir=tmp)
            ph = build_genotype_phenotype_analysis(out_dir=out_dir, mode="compare", kb=kb, dpi=120)
            self.assertEqual(ph["kpi"]["n_cloned_genes"], 5)
            self.assertEqual(ph["kpi"]["n_s_tier"], 5)

            # 逐一验证五物种数据库 source_scope 筛选精准有效
            for scope, expect_sym in [
                ("funrice", "sd1"),
                ("tair", "FT"),
                ("maizegdb", "tb1"),
                ("sgn", "rin"),
                ("soybase", "GmDT2"),
            ]:
                q = query_phenotype_correlations(out_dir, source_scope=scope)
                self.assertEqual(q["total"], 1, f"source_scope={scope} should match 1")
                self.assertEqual(q["items"][0]["symbol"].lower(), expect_sym.lower())

            _fname, csv_bytes = export_phenotype_correlations_csv(out_dir, tier="S")
            txt = csv_bytes.decode("utf-8-sig")
            for zh_sp in ("水稻", "拟南芥", "玉米", "番茄", "大豆"):
                self.assertIn(zh_sp, txt)

    def test_end_to_end_rice_cloned_phenotype_demo(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample_dir = os.path.join(tmp, "sample")
            out_dir = os.path.join(tmp, "out")
            demos = ensure_demo_dataset(sample_dir, EXAMPLE_DIR)
            demo = demos["rice_cloned_pheno"]
            self.assertTrue(os.path.isfile(demo["vcf_path"]))

            run_compare_pipeline(
                cfg={
                    "mode": "compare",
                    "compare_input_mode": "joint_vcf",
                    "vcf_path": demo["vcf_path"],
                    "sample1_index": 0,
                    "sample2_index": 1,
                    "compare_min_depth": 5,
                    "compare_min_qual": 20,
                    "include_indel": True,
                    "dpi": 120,
                },
                out_dir=out_dir,
            )

            kb = PhenotypeKnowledgeBase(project_root=PROJECT_ROOT, runs_dir=tmp)
            ph = build_genotype_phenotype_analysis(out_dir=out_dir, mode="compare", kb=kb, dpi=120)
            kpi = ph["kpi"]
            self.assertGreaterEqual(kpi["n_cloned_genes"], 10)
            self.assertGreaterEqual(kpi["n_s_tier"], 4)
            self.assertGreaterEqual(kpi["n_trait_categories_hit"], 5)
            self.assertTrue(os.path.isfile(os.path.join(out_dir, ph["corr_csv_rel"])))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, ph["gene_csv_rel"])))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, ph["plot_rel"])))

            q_s = query_phenotype_correlations(out_dir, tier="S")
            self.assertGreaterEqual(q_s["total"], 4)
            syms_s = {r["symbol"].upper() for r in q_s["items"]}
            self.assertTrue({"SD1", "GS3", "GW2", "WX"}.issubset(syms_s))

            fname, data = export_phenotype_correlations_csv(out_dir, tier="SA")
            self.assertTrue(fname.endswith(".csv"))
            self.assertIn("FunRiceGenes", data.decode("utf-8-sig"))


class TestExpressMailMode(unittest.TestCase):
    def test_role_detection_filename_sanitize_and_sample_guessing(self):
        self.assertEqual(classify_attachment_role("rice_f2.vcf.gz"), "vcf")
        self.assertEqual(classify_attachment_role("IRGSP.gff3"), "gff")
        self.assertEqual(classify_attachment_role("NIP.fasta"), "fasta")
        self.assertEqual(classify_attachment_role("reads_R1.fq.gz"), "fastq")
        self.assertEqual(sanitize_upload_filename("../../evil/../sample 1.vcf.gz"), "sample_1.vcf.gz")

        # 即使突变池排在第 1 列、野生型排在第 2 列，也能自动纠正
        s1, s2, _reason, is_plus = guess_sample_pair(["mutant_bulk", "cultivar"])
        self.assertEqual((s1, s2), (1, 0))
        self.assertFalse(is_plus)

        # 双混池自动推荐 MutMap+
        s1p, s2p, _reason2, is_plus2 = guess_sample_pair(["WT_bulk", "Mut_bulk"])
        self.assertEqual((s1p, s2p), (0, 1))
        self.assertTrue(is_plus2)

    def test_express_single_vcf_automatch_and_two_vcf_auto_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            demos = ensure_demo_dataset(tmp, EXAMPLE_DIR)
            # 1) 仅拖入 1 个官方示例 VCF：应自动配对野生型/突变体样本，并自动匹配本地参考基因组 FASTA + GFF3
            res = analyze_express_attachments(
                paths=[demos["mutmap"]["vcf_path"]],
                intent="mutmap",
                genome_hub=None,
                demo_dir=EXAMPLE_DIR,
            )
            self.assertTrue(res["ready"])
            rec = res["recommendation"]
            self.assertEqual(rec["mode"], "mutmap")
            self.assertIsNotNone(res["auto_genome"])
            self.assertTrue(os.path.isfile(rec["ref_path"]))
            self.assertTrue(os.path.isfile(rec["gff_path"]))
            self.assertEqual(rec["sample1_index"], 0)
            self.assertEqual(rec["sample2_index"], 1)

            # 2) 拖入 2 个独立 VCF（乱序传入）：自动识别 two_vcf 且正确区分 WT 与 Mutant
            wt_vcf = os.path.join(tmp, "WT_parent.vcf")
            mut_vcf = os.path.join(tmp, "EMS_mutant.vcf")
            vcf_hdr = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1\n"
            with open(wt_vcf, "w", encoding="utf-8") as fh:
                fh.write(vcf_hdr + "Chr1\t100\t.\tA\tG\t99\tPASS\t.\tGT:DP:AD\t1/1:30:0,30\n")
            with open(mut_vcf, "w", encoding="utf-8") as fh:
                fh.write(vcf_hdr + "Chr1\t200\t.\tC\tT\t99\tPASS\t.\tGT:DP:AD\t1/1:30:0,30\n")

            res2 = analyze_express_attachments(paths=[mut_vcf, wt_vcf], intent="mutmap")
            self.assertTrue(res2["ready"])
            self.assertEqual(res2["recommendation"]["mode"], "compare")
            self.assertEqual(res2["recommendation"]["compare_input_mode"], "two_vcf")
            self.assertEqual(res2["recommendation"]["wt_vcf_path"], wt_vcf)
            self.assertEqual(res2["recommendation"]["vcf_path"], mut_vcf)

            # 3) 仅拖入 1 个单样本 VCF：自动转 single_vcf_vs_ref，不报错卡住
            res3 = analyze_express_attachments(paths=[mut_vcf], intent="mutmap")
            self.assertTrue(res3["ready"])
            self.assertEqual(res3["recommendation"]["mode"], "compare")
            self.assertEqual(res3["recommendation"]["compare_input_mode"], "single_vcf_vs_ref")

    def test_express_clean_and_raw_fastq_auto_pairing_and_recommend(self):
        # 1) 测试国内测序公司常见命名（含 SC247_1_clean.fq.gz / _2_clean.fq.gz）自动成对归组
        fake_paths = [
            "/data/SC247_2_clean.fq.gz",
            "/data/SC248_1_clean.fq.gz",
            "/data/SC247_1_clean.fq.gz",
            "/data/SC248_2_clean.fq.gz",
        ]
        pairs, unpaired = pair_fastq_files(fake_paths)
        self.assertEqual(len(pairs), 2)
        self.assertEqual(unpaired, [])
        self.assertEqual({p["sample"] for p in pairs}, {"SC247", "SC248"})

        # 2) 测试显式 wt_paths / mut_paths 100% 按用户卡槽分组（绝不靠猜），且自动匹配官方示范基因组
        c1 = os.path.join(EXAMPLE_DIR, "mutmap_cultivar.1.fastq.gz")
        c2 = os.path.join(EXAMPLE_DIR, "mutmap_cultivar.2.fastq.gz")
        b1 = os.path.join(EXAMPLE_DIR, "mutmap_bulk.1.fastq.gz")
        b2 = os.path.join(EXAMPLE_DIR, "mutmap_bulk.2.fastq.gz")
        if all(os.path.isfile(p) for p in (c1, c2, b1, b2)):
            res = analyze_express_attachments(
                paths=[],
                wt_paths=[b1, b2],   # 故意把 bulk 放进 WT 槽位，检验后端 100% 尊重用户显式分组
                mut_paths=[c1, c2],
                intent="mutmap",
                genome_hub=None,
                demo_dir=EXAMPLE_DIR,
            )
            self.assertTrue(res["ready"])
            self.assertEqual(res["input_kind"], "fastq")
            rec = res["recommendation"]
            self.assertEqual(rec["sample1_r1"], b1)
            self.assertEqual(rec["sample2_r1"], c1)
            self.assertTrue(os.path.isfile(rec["ref_path"]))
            self.assertTrue(os.path.isfile(rec["gff_path"]))


class TestWslAutoInstaller(unittest.TestCase):
    def test_smart_drive_selection_protects_c_drive(self):
        # C 盘紧张、D 盘充裕时优先选 D 盘
        drv, free = choose_best_wsl_drive({"C": 12.0, "D": 73.0, "F": 1500.0})
        self.assertEqual(drv, "D:")
        self.assertEqual(free, 73.0)

        # D 盘空间不足 20 GB 但 F 盘空间极大时，自动选 F 盘保护 C/D 盘
        drv2, free2 = choose_best_wsl_drive({"C": 80.0, "D": 10.0, "F": 500.0})
        self.assertEqual(drv2, "F:")
        self.assertEqual(free2, 500.0)

        # 只有 C 盘时安全回退 C 盘
        drv3, _ = choose_best_wsl_drive({"C": 45.0})
        self.assertEqual(drv3, "C:")

    def test_cached_file_discovery_and_runonce_script_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = os.path.join(tmp, "wsl_offline_cache")
            os.makedirs(cache_dir, exist_ok=True)
            fake_tar = os.path.join(cache_dir, "test_ubuntu.tar.gz")
            with open(fake_tar, "wb") as fh:
                fh.write(b"0" * 2048)
            found = find_cached_file("test_ubuntu.tar.gz", 1024, extra_dirs=[cache_dir])
            self.assertEqual(found, fake_tar)
            self.assertIsNone(find_cached_file("test_ubuntu.tar.gz", 4096, extra_dirs=[cache_dir]))

            script = build_elevated_enable_wsl_script(
                r"D:\MutMap\scripts\wsl_setup\post_reboot_setup_wsl.ps1",
                studio_exe=r"D:\MutMap\MutMapStudio.exe",
            )
            self.assertIn("Microsoft-Windows-Subsystem-Linux", script)
            self.assertIn("VirtualMachinePlatform", script)
            self.assertIn("RunOnce", script)
            self.assertIn("MutMapStudioWslSetup", script)
            self.assertIn("AutoLaunchExe", script)

            inst = WslAutoInstaller(project_root=PROJECT_ROOT, runs_dir=tmp)
            st = inst.get_status()
            self.assertEqual(st["state"], "idle")
            self.assertEqual(len(st["stages"]), 5)


class TestHardwareCheck(unittest.TestCase):
    def test_evaluate_8gb_laptop_recommends_vcf_and_server(self):
        rep = evaluate_hardware_profile(
            cpu_cores=4,
            total_ram_gb=8.0,
            avail_ram_gb=3.5,
            wsl_ram_gb=4.0,
            wsl_ram_custom=False,
            drives=[
                {"drive": "C:", "root": "C:\\", "total_gb": 250.0, "used_gb": 225.0, "free_gb": 25.0, "used_pct": 90.0, "is_system_c": True, "is_app_drive": True, "is_best_work_drive": False},
            ],
            app_dir=r"C:\MutMap",
        )
        self.assertEqual(rep["overall_grade"], "vcf_recommended")
        caps = {c["id"]: c["status"] for c in rep["capabilities"]}
        self.assertEqual(caps["vcf"], "optimal")
        self.assertEqual(caps["fastq_small"], "unsupported")
        self.assertEqual(caps["fastq_large"], "unsupported")

    def test_evaluate_16gb_laptop_capable_with_safe_sort_mem(self):
        rep = evaluate_hardware_profile(
            cpu_cores=8,
            total_ram_gb=16.0,
            avail_ram_gb=9.0,
            wsl_ram_gb=8.0,
            wsl_ram_custom=False,
            drives=[
                {"drive": "C:", "root": "C:\\", "total_gb": 120.0, "used_gb": 105.0, "free_gb": 15.0, "used_pct": 87.5, "is_system_c": True, "is_app_drive": False, "is_best_work_drive": False},
                {"drive": "D:", "root": "D:\\", "total_gb": 500.0, "used_gb": 400.0, "free_gb": 100.0, "used_pct": 80.0, "is_system_c": False, "is_app_drive": True, "is_best_work_drive": False},
            ],
            app_dir=r"D:\MutMap",
        )
        self.assertEqual(rep["overall_grade"], "good")
        self.assertEqual(rep["recommended_params"]["sort_mem"], "256M")
        self.assertEqual(rep["best_work_drive"]["drive"], "D:")
        self.assertTrue(any(r["level"] == "warn" and "C 盘" in r["title"] for r in rep["recommendations"]))

    def test_evaluate_32gb_workstation_and_live_inspect(self):
        rep = evaluate_hardware_profile(
            cpu_cores=12,
            total_ram_gb=31.8,
            avail_ram_gb=20.0,
            wsl_ram_gb=15.9,
            wsl_ram_custom=False,
            drives=[
                {"drive": "C:", "root": "C:\\", "total_gb": 100.0, "used_gb": 85.0, "free_gb": 15.0, "used_pct": 85.0, "is_system_c": True, "is_app_drive": True, "is_best_work_drive": False},
                {"drive": "F:", "root": "F:\\", "total_gb": 3700.0, "used_gb": 2100.0, "free_gb": 1600.0, "used_pct": 56.8, "is_system_c": False, "is_app_drive": False, "is_best_work_drive": False},
            ],
            app_dir=r"C:\MutMap",
        )
        self.assertEqual(rep["overall_grade"], "excellent")
        self.assertEqual(rep["best_work_drive"]["drive"], "F:")
        self.assertEqual(rep["recommended_params"]["sort_mem"], "512M")

        live = inspect_system_hardware(app_dir=PROJECT_ROOT)
        self.assertGreaterEqual(live["cpu_cores"], 1)
        self.assertGreater(live["ram"]["total_gb"], 1.0)
        self.assertGreaterEqual(len(live["drives"]), 1)
        txt = format_terminal_report(live)
        self.assertIn("本机内存与硬盘容量评估报告", txt)
        self.assertIn("VCF 定位克隆", txt)


class TestReuseWtBamAndSingleBulkMutMap(unittest.TestCase):
    def test_single_bulk_ref_parent_synthesis_ems_filter_and_bg_warning(self):
        from app.vcf_utils import inspect_vcf, synthesize_ref_parent_vcf
        from mutmap import PlotConfig, run_plot_pipeline

        with tempfile.TemporaryDirectory() as tmp:
            # 1. 构建高背景固定 ALT 比例的单样本 VCF（模拟非同源品种相对参考基因组）
            hi_vcf = os.path.join(tmp, "non_iso_bulk.vcf")
            lines = [
                "##fileformat=VCFv4.2",
                "##contig=<ID=chr1,length=200000>",
                '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
                '##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Allelic depths">',
                '##FORMAT=<ID=ADF,Number=R,Type=Integer,Description="Forward depths">',
                '##FORMAT=<ID=ADR,Number=R,Type=Integer,Description="Reverse depths">',
                "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSC_BULK",
            ]
            for i in range(1, 61):
                pos = i * 2000
                # 前 50 个全为纯合固定 1/1（非同源背景），后 10 个为杂合；含非 EMS 与 EMS 混合
                ref, alt = ("C", "T") if i % 2 == 0 else ("A", "T")
                if i <= 50:
                    sample_s = "1/1:0,20:0,10:0,10"
                else:
                    sample_s = "0/1:10,10:5,5:5,5"
                lines.append(f"chr1\t{pos}\t.\t{ref}\t{alt}\t100\tPASS\t.\tGT:AD:ADF:ADR\t{sample_s}")
            with open(hi_vcf, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")

            insp = inspect_vcf(hi_vcf)
            self.assertFalse(insp["can_run"])
            self.assertTrue(insp["can_run_single_bulk"])

            out_all = os.path.join(tmp, "syn_all.vcf.gz")
            _, audit_all, _ = synthesize_ref_parent_vcf(hi_vcf, 0, out_all, ems_only=False)
            self.assertEqual(audit_all["kept_records"], 60)
            self.assertTrue(audit_all["high_background_warning"])
            self.assertGreater(audit_all["fixed_alt_ratio"], 0.8)
            self.assertIn("背景", audit_all["warning_zh"])
            self.assertIn("Background mismatch", audit_all["warning_en"])

            # EMS 过滤应精准剔除全部 A>T（30 条），仅保留 C>T（30 条）
            out_ems = os.path.join(tmp, "syn_ems.vcf.gz")
            _, audit_ems, _ = synthesize_ref_parent_vcf(hi_vcf, 0, out_ems, ems_only=True)
            self.assertEqual(audit_ems["kept_records"], 30)
            self.assertEqual(audit_ems["ems_filtered_out"], 30)

            # 2. 用官方示例 VCF 抽取单列 mutant_bulk，跑完整无亲本单混池合成 -> MutMap v3 端到端定位
            demo_dir = os.path.join(PROJECT_ROOT, "vendor", "MutMap-master", "example")
            sample_dir = os.path.join(tmp, "demo")
            demos = ensure_demo_dataset(sample_dir, demo_dir)
            syn_demo = os.path.join(tmp, "syn_demo.vcf.gz")
            _, audit_demo, _ = synthesize_ref_parent_vcf(demos["mutmap"]["vcf_path"], 2, syn_demo, ems_only=False)
            self.assertGreater(audit_demo["kept_records"], 300)
            self.assertFalse(audit_demo["high_background_warning"])

            out_run = os.path.join(tmp, "mutmap_out")
            cfg = PlotConfig(
                vcf=syn_demo,
                out=out_run,
                ref=demos["mutmap"]["ref_path"],
                gff=demos["mutmap"]["gff_path"],
                n_bulk=20,
                html_report=False,
            )
            summary = run_plot_pipeline(cfg)
            self.assertGreater(summary["n_variants_kept"], 200)
            self.assertGreaterEqual(len(summary.get("candidate_regions") or []), 1)

    def test_upstream_script_reuse_wt_bam_and_single_bulk_modes(self):
        from app.upstream_pipeline import generate_upstream_bundle

        with tempfile.TemporaryDirectory() as tmp:
            # 1. 复用野生型 BAM 模式
            b_bam = generate_upstream_bundle(
                os.path.join(tmp, "reuse_bam"),
                {
                    "data_type": "clean",
                    "mode": "mutmap",
                    "ref_path": r"D:\genome\NIP_MSU7\NIP_MSU7.fa",
                    "wt_bam_path": r"F:\MutMapStudio_Work\job1\bam\cultivar.markdup.bam",
                    "sample2_r1": r"D:\data\SC248_1_clean.fq.gz",
                    "sample2_r2": r"D:\data\SC248_2_clean.fq.gz",
                    "run_fastp": False,
                    "target_env": "wsl",
                },
            )
            sc_bam = b_bam["script_content"]
            self.assertNotIn("\r\n", sc_bam)
            self.assertIn('S1_REUSED_BAM="/mnt/f/MutMapStudio_Work/job1/bam/cultivar.markdup.bam"', sc_bam)
            self.assertIn('SINGLE_BULK_MODE="false"', sc_bam)
            self.assertIn("samtools view -H", sc_bam)
            self.assertIn('BAM_ARGS=("$BAM1" "$BAM2")', sc_bam)

            # 2. 无亲本单混池模式
            b_sb = generate_upstream_bundle(
                os.path.join(tmp, "single_bulk"),
                {
                    "data_type": "clean",
                    "mode": "mutmap",
                    "ref_path": r"D:\genome\NIP_MSU7\NIP_MSU7.fa",
                    "single_bulk_vs_ref": True,
                    "ems_only": True,
                    "sample2_r1": r"D:\data\NIP_mut_1_clean.fq.gz",
                    "sample2_r2": r"D:\data\NIP_mut_2_clean.fq.gz",
                    "run_fastp": False,
                    "target_env": "wsl",
                },
            )
            sc_sb = b_sb["script_content"]
            self.assertIn('SINGLE_BULK_MODE="true"', sc_sb)
            self.assertIn('BAM_ARGS=("$BAM2")', sc_sb)

    def test_express_helper_reuse_wt_bam_and_single_bulk_modes(self):
        from app.express_helper import analyze_express_attachments, classify_attachment_role

        self.assertEqual(classify_attachment_role("cultivar.markdup.bam"), "bam")

        with tempfile.TemporaryDirectory() as tmp:
            fa = os.path.join(tmp, "ref.fa")
            bam = os.path.join(tmp, "cultivar.markdup.bam")
            r1 = os.path.join(tmp, "SC248_1_clean.fq.gz")
            r2 = os.path.join(tmp, "SC248_2_clean.fq.gz")
            single_vcf = os.path.join(tmp, "single_bulk.vcf")
            for p, content in (
                (fa, ">Chr1\n" + "ACGT" * 25 + "\n"),
                (bam, "FAKEBAMDATA" * 100),
                (
                    single_vcf,
                    "##fileformat=VCFv4.2\n##contig=<ID=Chr1,length=10000>\n"
                    "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tMUT_BULK\n"
                    "Chr1\t100\t.\tC\tT\t99\tPASS\t.\tGT:AD\t1/1:0,20\n",
                ),
            ):
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(content)
            import gzip as _gz
            for p in (r1, r2):
                with _gz.open(p, "wt", encoding="utf-8") as fh:
                    fh.write("@read1/1\n" + "A" * 100 + "\n+\n" + "I" * 100 + "\n")

            # 1. 复用 WT BAM + 1 组突变池 FASTQ
            res_bam = analyze_express_attachments(
                paths=[fa],
                wt_paths=[bam],
                mut_paths=[r1, r2],
                intent="mutmap",
                single_bulk_vs_ref=False,
            )
            self.assertTrue(res_bam["ready"])
            self.assertTrue(res_bam["reused_wt_bam"])
            self.assertEqual(res_bam["recommendation"]["wt_bam_path"], bam)

            # 2. 无亲本单混池 FASTQ
            res_sb_fq = analyze_express_attachments(
                paths=[fa],
                wt_paths=[],
                mut_paths=[r1, r2],
                intent="mutmap",
                single_bulk_vs_ref=True,
            )
            self.assertTrue(res_sb_fq["ready"])
            self.assertTrue(res_sb_fq["single_bulk_vs_ref"])
            self.assertTrue(res_sb_fq["recommendation"]["single_bulk_vs_ref"])
            self.assertTrue(res_sb_fq["recommendation"]["ems_only"])

            # 3. 无亲本单混池 VCF
            res_sb_vcf = analyze_express_attachments(
                paths=[single_vcf, fa],
                intent="mutmap",
                single_bulk_vs_ref=True,
            )
            self.assertTrue(res_sb_vcf["ready"])
            self.assertEqual(res_sb_vcf["recommendation"]["mode"], "mutmap")
            self.assertTrue(res_sb_vcf["recommendation"]["single_bulk_vs_ref"])

    def test_discover_reusable_wt_bams_prioritizes_cultivar(self):
        from app.upstream_pipeline import discover_reusable_wt_bams

        with tempfile.TemporaryDirectory() as tmp:
            bam_dir = os.path.join(tmp, "job_demo", "upstream", "work", "bam")
            os.makedirs(bam_dir, exist_ok=True)
            wt_bam = os.path.join(bam_dir, "cultivar.markdup.bam")
            mut_bam = os.path.join(bam_dir, "mutant_bulk.markdup.bam")
            with open(wt_bam, "wb") as fh:
                fh.write(b"0" * 4096)
            with open(wt_bam + ".bai", "wb") as fh:
                fh.write(b"1" * 256)
            with open(mut_bam, "wb") as fh:
                fh.write(b"0" * 4096)

            found = discover_reusable_wt_bams(tmp, max_items=20)
            local_hits = [b for b in found if os.path.abspath(b["path"]).startswith(os.path.abspath(tmp))]
            # 自动过滤 mutant_bulk.markdup.bam，仅推荐真正的野生型 WT BAM，防止误挂载突变池
            self.assertEqual(len(local_hits), 1)
            self.assertEqual(local_hits[0]["filename"], "cultivar.markdup.bam")
            self.assertTrue(local_hits[0]["is_wt_preferred"])
            self.assertTrue(local_hits[0]["has_bai"])

    def test_list_available_work_drives_and_preferred_drive_override(self):
        from app.upstream_pipeline import (
            choose_upstream_work_dir,
            list_available_work_drives,
            normalize_drive_letter,
        )

        self.assertEqual(normalize_drive_letter("f"), "F:")
        self.assertEqual(normalize_drive_letter("D:\\"), "D:")
        self.assertIsNone(normalize_drive_letter("auto"))
        self.assertIsNone(normalize_drive_letter(""))

        info = list_available_work_drives(os.getcwd())
        self.assertTrue(len(info["drives"]) >= 1)
        self.assertTrue(bool(info["auto_default_drive"]))
        self.assertTrue(any(d["recommended"] for d in info["drives"]))

        if os.name == "nt":
            # 显式指定一个真实存在的本机盘符时，应路由到 <Drive>:\MutMapStudio_Work\<job_id>
            target_drv = info["drives"][0]["drive"]
            chosen, notice = choose_upstream_work_dir(
                default_work_dir=os.path.join(os.getcwd(), "work"),
                job_id="unit_drive_override",
                preferred_drive=target_drv,
            )
            self.assertTrue(chosen.upper().startswith(target_drv + "\\MUTMAPSTUDIO_WORK\\"))
            self.assertIn("工作盘指定", notice or "")


if __name__ == "__main__":
    unittest.main()
