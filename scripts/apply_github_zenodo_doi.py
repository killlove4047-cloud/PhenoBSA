"""将真实 GitHub 仓库地址与 Zenodo 永久 DOI 一键回填至全部论文正文、投稿信、代码声明、README 与 CITATION.cff，并重建投稿压缩包。"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\mutmap-studio")
PKG_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\MutMap-Studio-Submission-Package")


def replace_in_file(path: Path, replacements: list[tuple[str, str]]) -> bool:
    if not path.is_file():
        return False
    orig = path.read_text(encoding="utf-8")
    txt = orig
    for old, new in replacements:
        txt = txt.replace(old, new)
    if txt != orig:
        path.write_text(txt, encoding="utf-8")
        print(f"UPDATED: {path}")
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="回填 GitHub 仓库链接与 Zenodo DOI 并重建 Word 投稿包")
    parser.add_argument("--repo-url", required=True, help="公开 GitHub 仓库地址，如 https://github.com/username/mutmap-studio")
    parser.add_argument("--doi", required=True, help="Zenodo 永久 DOI，如 10.5281/zenodo.12345678")
    args = parser.parse_args()

    repo_url = args.repo_url.strip().rstrip("/")
    doi = re.sub(r"^https?://doi\.org/", "", args.doi.strip())
    doi_url = f"https://doi.org/{doi}"

    replacements = [
        ("[https://github.com/your-org/mutmap-studio]", repo_url),
        ("https://github.com/your-org/mutmap-studio", repo_url),
        ("[DOI: 10.5281/zenodo.xxxxxxx]", f"DOI: {doi}"),
        ("[https://doi.org/10.5281/zenodo.xxxxxxx]", doi_url),
        ("https://doi.org/10.5281/zenodo.xxxxxxx", doi_url),
        ("10.5281/zenodo.xxxxxxx", doi),
    ]

    targets = [
        PKG_DIR / "01_Manuscript" / "Manuscript_Main_EN.md",
        PKG_DIR / "01_Manuscript" / "Manuscript_Main_ZH.md",
        PKG_DIR / "02_Cover_Letter_and_Highlights" / "Cover_Letter_iMeta.md",
        PKG_DIR / "02_Cover_Letter_and_Highlights" / "Cover_Letter_Plant_Communications.md",
        PKG_DIR / "06_Ethics_Code_and_Data_Availability" / "Code_and_Data_Availability_Statement.md",
        SRC_DIR / "README.md",
    ]
    for t in targets:
        replace_in_file(t, replacements)

    # 同步更新 CITATION.cff 添加 repository-code 与 doi 字段
    cff = SRC_DIR / "CITATION.cff"
    if cff.is_file():
        txt = cff.read_text(encoding="utf-8")
        if "repository-code:" not in txt:
            txt = txt.replace(
                'license: "GPL-3.0-or-later"',
                f'license: "GPL-3.0-or-later"\nrepository-code: "{repo_url}"\ndoi: "{doi}"',
            )
        else:
            txt = re.sub(r'repository-code:\s*"[^"]*"', f'repository-code: "{repo_url}"', txt)
            txt = re.sub(r'doi:\s*"10\.5281/zenodo\.[^"]*"', f'doi: "{doi}"', txt)
        cff.write_text(txt, encoding="utf-8")
        print(f"UPDATED: {cff}")

    # 自动重编全部 Word (.docx) 与最终投稿压缩包 MutMap-Studio-Submission-Package.zip
    py = str(SRC_DIR / ".venv" / "Scripts" / "python.exe")
    proc = subprocess.run([py, str(SRC_DIR / "scripts" / "build_submission_package.py")], cwd=str(SRC_DIR))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
