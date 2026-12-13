"""Tests for script export and the actual generated Linux/WSL pipeline."""

import gzip
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

from app.upstream_pipeline import generate_upstream_bundle


class TestFastExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = {
            "ref_path": r"F:\水稻 2026\$1\ref.fa",
            "sample1_r1": "WT_1.fq.gz", "sample1_r2": "WT_2.fq.gz",
            "sample2_r1": "F2_1.fq.gz", "sample2_r2": "F2_2.fq.gz",
            "use_native_fast_tmp": False,
        }

    def bundle(self, **cfg):
        return generate_upstream_bundle(str(self.root), {**self.cfg, **cfg})

    def test_defaults_and_overrides(self):
        clean = self.bundle(data_type="clean", run_fastp=None)
        self.assertFalse(clean["run_fastp"])
        self.assertTrue(clean["parallel_samples"])
        self.assertIn(r'REF_FASTA="/mnt/f/水稻 2026/\$1/ref.fa"', clean["script_content"])
        raw = self.bundle(data_type="raw")
        self.assertTrue(raw["run_fastp"])
        self.assertFalse(raw["keep_clean_fastq"])
        custom = self.bundle(data_type="clean", run_fastp=True, keep_clean_fastq=True,
                             parallel_samples=False, sort_mem="1g", threads=6)
        for field in ('KEEP_CLEAN="true"', 'PARALLEL_SAMPLES="false"',
                      'SORT_MEM="1G"', 'REQ_THREADS=6'):
            self.assertIn(field, custom["script_content"])
        self.assertNotIn(b"\r", Path(custom["run_script_path"]).read_bytes())

    def test_express_checks_both_samples_and_raw_label(self):
        from app.express_helper import analyze_express_attachments

        def pair(label, quality):
            paths = []
            for end in (1, 2):
                f = self.root / f"{label}_R{end}.fq"
                f.write_text(f"@read/{end}\n{'A'*100}\n+\n{quality*100}\n", encoding="ascii")
                paths.append(str(f))
            return paths

        def recommend(other):
            return analyze_express_attachments(
                paths=[], wt_paths=wt, mut_paths=other)["recommendation"]["run_fastp"]

        wt = pair("parent_clean", "I")
        self.assertFalse(recommend(pair("bulk_clean", "I")))
        self.assertTrue(recommend(pair("bulk_raw", "I")))
        self.assertTrue(recommend(pair("bulk", "!")))

    def test_bad_values_rejected(self):
        for kw in (dict(sort_mem="0M"), dict(aligner="unknown"), dict(sample2_r1="x\ny")):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.bundle(**kw)

    @unittest.skipUnless(shutil.which("bash") and os.name == "posix", "Needs a POSIX Bash")
    def test_syntax_and_literal_filenames(self):
        name = '/tmp/a $1 "z" \x60true\x60 @@@TITLE@@@.fq.gz'
        for aligner in ("bwa", "bwa-mem2", "minibwa"):
            for kind in ("raw", "clean"):
                b = self.bundle(data_type=kind, sample2_r1=name, aligner=aligner)
                subprocess.run(["bash", "-n", b["run_script_path"]], check=True)
                line = next(x for x in b["script_content"].splitlines() if x.startswith("S2_R1="))
                self.assertEqual(subprocess.check_output(
                    ["bash", "-c", line + '\nprintf "%s" "$S2_R1"'], text=True), name)


BINARIES = ("bash", "flock", "samtools", "bcftools", "tabix", "minibwa", "fastp")


@unittest.skipUnless(sys.platform.startswith("linux") and all(map(shutil.which, BINARIES)),
                     "Needs the Linux upstream tools")
class TestFastRun(unittest.TestCase):
    def test_stream_failure_resume_and_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "测试 $1"
            root.mkdir()
            out = root / "work"
            rng = random.Random(8293)
            dna = "".join(rng.choices("ACGT", k=45000))
            ref = root / "tiny.fa"
            ref.write_text(">test\n" + dna + "\n", encoding="ascii")
            rc = str.maketrans("ACGT", "TGCA")
            files = [root / f"S_{i}.fq.gz" for i in (1, 2)]
            with gzip.open(files[0], "wt") as a, gzip.open(files[1], "wt") as b:
                for i in range(3000):
                    pos = rng.randrange(len(dna)-400)
                    frag = dna[pos:pos+rng.randrange(320, 399)]
                    for j, (dest, seq) in enumerate(((a, frag[:150]), (b, frag[-150:].translate(rc)[::-1])), 1):
                        dest.write(f"@sim{i}/{j}\n{seq}\n+\n{'I'*150}\n")
            cfg = dict(data_type="raw", threads=2, target_env="linux_server",
                       remote_out_dir=str(out), ref_path=str(ref), single_bulk_vs_ref=True,
                       sample2_r1=str(files[0]), sample2_r2=str(files[1]))
            bundle = generate_upstream_bundle(str(root), cfg)
            run = bundle["run_script_path"]
            env = dict(os.environ, HOME=str(root), LC_ALL="C")
            fake = root / "bin"
            fake.mkdir()
            wrapper = fake / "fastp"
            # Simulate a producer failing after output, while downstream programs succeed.
            wrapper.write_text('#!/bin/bash\n"$REAL_FASTP" "$@"\nexit 47\n', encoding="ascii")
            wrapper.chmod(0o755)

            def execute(**overrides):
                return subprocess.run(["bash", run], env={**env, **overrides},
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      encoding="utf-8", errors="replace", timeout=120)

            failure = execute(REAL_FASTP=shutil.which("fastp"), PATH=f"{fake}:{env['PATH']}")
            bam = out / "bam" / "mutant_bulk.markdup.bam"
            vcf = out / "vcf" / bundle["vcf_filename"]
            self.assertNotEqual(failure.returncode, 0)
            self.assertFalse(bam.exists() or Path(f"{bam}.complete").exists() or vcf.exists())
            ok = execute()
            self.assertEqual(ok.returncode, 0, ok.stdout)
            self.assertTrue(Path(f"{bam}.complete").is_file() and Path(f"{vcf}.tbi").is_file())
            self.assertTrue((out / "qc/performance.tsv").exists())
            count = subprocess.check_output(["samtools", "view", "-c", str(bam), "test:1-40000"])
            self.assertGreater(int(count), 0)
            again = execute()
            self.assertEqual(again.returncode, 0, again.stdout)
            self.assertIn("[续跑跳过] mutant_bulk", again.stdout)
            self.assertIn("[续跑跳过] VCF", again.stdout)
            files[0].touch()
            updated = execute()
            self.assertEqual(updated.returncode, 0, updated.stdout)
            self.assertNotIn("[续跑跳过] mutant_bulk", updated.stdout)
            self.assertNotIn("[续跑跳过] VCF", updated.stdout)


if __name__ == "__main__":
    unittest.main()
