"""构建轻量级 Windows 自动安装分发压缩包（MutMap-Studio-Windows-Lite.zip）。"""

from __future__ import annotations

import os
import zipfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_ZIP = os.path.join(os.path.dirname(PROJECT_ROOT), "MutMap-Studio-Windows-Lite.zip")
ARCHIVE_ROOT = "MutMap-Studio"

# 需要完整打包的根目录单文件
ROOT_FILES = [
    "MutMapStudio.exe",
    "pyproject.toml",
    "README.md",
    "LICENSE",
    "THIRD_PARTY_LICENSES.md",
    "CITATION.cff",
    "使用说明.txt",
    "启动 MutMap 可视化工作台.bat",
    "重置与修复环境.bat",
]

# 需要打包的目录及其过滤规则
INCLUDE_DIRS = [
    "app",
    "scripts",
    "tests",
    os.path.join("vendor", "MutMap-master", "mutmap"),
]

# 仅保留 MutMap 引擎元数据与最小示例基因组/GFF3（跳过 4MB+ 原始 FASTQ 与宣传图片）
EXTRA_FILES = [
    os.path.join("vendor", "MutMap-master", "pyproject.toml"),
    os.path.join("vendor", "MutMap-master", "LICENSE"),
    os.path.join("vendor", "MutMap-master", "README.md"),
    os.path.join("vendor", "MutMap-master", "example", "mutmap_ref.fasta"),
    os.path.join("vendor", "MutMap-master", "example", "mutmap_genes.gff3"),
]

EXCLUDE_DIR_NAMES = {"__pycache__", ".venv", "runs", "sample_data", ".git", ".pytest_cache"}
EXCLUDE_EXTS = {".pyc", ".pyo", ".pyd", ".zip"}


def ensure_utf8_bom(file_path: str) -> None:
    """确保 PowerShell 5.1 读取脚本时中文绝对不乱码。"""
    with open(file_path, "rb") as fh:
        raw = fh.read()
    if not raw.startswith(b"\xef\xbb\xbf"):
        with open(file_path, "wb") as fh:
            fh.write(b"\xef\xbb\xbf" + raw)


def build_zip() -> tuple[str, int, int]:
    ensure_utf8_bom(os.path.join(PROJECT_ROOT, "scripts", "bootstrap.ps1"))

    added = 0
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        def _add_file(abs_path: str) -> None:
            nonlocal added
            if not os.path.isfile(abs_path):
                raise FileNotFoundError(f"缺少打包文件：{abs_path}")
            rel = os.path.relpath(abs_path, PROJECT_ROOT).replace("\\", "/")
            if rel == "scripts/build_lite_zip.py":
                return
            arcname = f"{ARCHIVE_ROOT}/{rel}"
            zf.write(abs_path, arcname)
            added += 1

        for fname in ROOT_FILES:
            _add_file(os.path.join(PROJECT_ROOT, fname))

        for rel_file in EXTRA_FILES:
            _add_file(os.path.join(PROJECT_ROOT, rel_file))

        for rel_dir in INCLUDE_DIRS:
            abs_dir = os.path.join(PROJECT_ROOT, rel_dir)
            for root, dirs, files in os.walk(abs_dir):
                dirs[:] = [
                    d for d in sorted(dirs)
                    if d not in EXCLUDE_DIR_NAMES and not d.endswith(".egg-info")
                ]
                for fname in sorted(files):
                    if any(fname.lower().endswith(ext) for ext in EXCLUDE_EXTS):
                        continue
                    _add_file(os.path.join(root, fname))

    size_bytes = os.path.getsize(OUT_ZIP)
    return OUT_ZIP, added, size_bytes


if __name__ == "__main__":
    zip_path, count, size = build_zip()
    print(f"ZIP_PATH={zip_path}")
    print(f"FILE_COUNT={count}")
    print(f"SIZE_KB={size / 1024:.1f} KB ({size / (1024 * 1024):.2f} MB)")
