"""Windows 原生文件/目录选择弹窗与资源管理器交互工具。"""

import os
import subprocess
import sys
from typing import Optional


_FILTERS = {
    "vcf": "VCF 变异文件 (*.vcf;*.vcf.gz;*.vcf.bgz)|*.vcf;*.vcf.gz;*.vcf.bgz|所有文件 (*.*)|*.*",
    "fastq": "FASTQ 原始测序文件 (*.fastq;*.fq;*.fastq.gz;*.fq.gz)|*.fastq;*.fq;*.fastq.gz;*.fq.gz|所有文件 (*.*)|*.*",
    "fasta": "参考基因组 FASTA (*.fa;*.fasta;*.fna;*.fa.gz;*.fasta.gz)|*.fa;*.fasta;*.fna;*.fa.gz;*.fasta.gz|所有文件 (*.*)|*.*",
    "gff": "基因注释 GFF3/GTF (*.gff;*.gff3;*.gtf;*.gff.gz;*.gff3.gz;*.gtf.gz)|*.gff;*.gff3;*.gtf;*.gff.gz;*.gff3.gz;*.gtf.gz|所有文件 (*.*)|*.*",
    "csv": "克隆基因表格 (*.csv;*.tsv;*.txt)|*.csv;*.tsv;*.txt|所有文件 (*.*)|*.*",
}

_TITLES = {
    "vcf": "选择 VCF / VCF.GZ 变异文件",
    "fastq": "选择 FASTQ / FQ.GZ 测序文件",
    "fasta": "选择参考基因组 FASTA 文件",
    "gff": "选择基因注释 GFF3 / GTF 文件",
    "csv": "选择自定义克隆基因功能表 (CSV / TSV)",
    "folder": "选择输出目录",
}


def _ps_escape(text: str) -> str:
    return text.replace("'", "''")


def open_native_file_dialog(kind: str = "vcf", initial_dir: Optional[str] = None) -> Optional[str]:
    """调用 Windows 原生 WinForms 文件/文件夹选择框（置顶显示，避免被浏览器遮挡）。"""
    if sys.platform != "win32":
        return None

    title = _TITLES.get(kind, "选择文件")
    init_dir = initial_dir if (initial_dir and os.path.isdir(initial_dir)) else ""

    if kind == "folder":
        ps_script = f"""
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.StartPosition = 'CenterScreen'
$owner.Width = 1
$owner.Height = 1
$owner.ShowInTaskbar = $false
$owner.Opacity = 0
$owner.Show()
$owner.Activate()
$dlg = New-Object System.Windows.Forms.FolderBrowserDialog
$dlg.Description = '{_ps_escape(title)}'
if ('{_ps_escape(init_dir)}' -ne '') {{ $dlg.SelectedPath = '{_ps_escape(init_dir)}' }}
$res = $dlg.ShowDialog($owner)
$owner.Close()
$owner.Dispose()
if ($res -eq [System.Windows.Forms.DialogResult]::OK) {{
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    Write-Output $dlg.SelectedPath
}}
"""
    else:
        flt = _FILTERS.get(kind, "所有文件 (*.*)|*.*")
        ps_script = f"""
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.StartPosition = 'CenterScreen'
$owner.Width = 1
$owner.Height = 1
$owner.ShowInTaskbar = $false
$owner.Opacity = 0
$owner.Show()
$owner.Activate()
$dlg = New-Object System.Windows.Forms.OpenFileDialog
$dlg.Title = '{_ps_escape(title)}'
$dlg.Filter = '{_ps_escape(flt)}'
$dlg.RestoreDirectory = $true
if ('{_ps_escape(init_dir)}' -ne '') {{ $dlg.InitialDirectory = '{_ps_escape(init_dir)}' }}
$res = $dlg.ShowDialog($owner)
$owner.Close()
$owner.Dispose()
if ($res -eq [System.Windows.Forms.DialogResult]::OK) {{
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    Write-Output $dlg.FileName
}}
"""

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            creationflags=creationflags,
            env=env,
        )
        selected = (proc.stdout or "").strip()
        return selected if selected else None
    except Exception:
        return None


def open_native_multi_file_dialog(initial_dir: Optional[str] = None, title: Optional[str] = None) -> list[str]:
    """调用 Windows 原生多选文件框，一次性框选双端 FASTQ / VCF / GFF3 / FASTA（大文件零拷贝直挂载）。"""
    if sys.platform != "win32":
        return []

    init_dir = initial_dir if (initial_dir and os.path.isdir(initial_dir)) else ""
    dlg_title = (title or "选择分析附件（支持按 Ctrl / Shift 一次多选 R1/R2、VCF、GFF3、FASTA）").strip()
    flt = (
        "基因组分析附件 (*.fq.gz;*.fastq.gz;*.vcf;*.vcf.gz;*.gff3;*.gff;*.gtf;*.fa;*.fasta)"
        "|*.fq.gz;*.fastq.gz;*.fq;*.fastq;*.vcf;*.vcf.gz;*.vcf.bgz;*.gff3;*.gff;*.gtf;*.gff3.gz;*.fa;*.fasta;*.fna"
        "|Clean / Raw FASTQ (*.fq.gz;*.fastq.gz)|*.fq.gz;*.fastq.gz;*.fq;*.fastq"
        "|VCF 变异文件 (*.vcf;*.vcf.gz)|*.vcf;*.vcf.gz;*.vcf.bgz"
        "|所有文件 (*.*)|*.*"
    )
    ps_script = f"""
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.StartPosition = 'CenterScreen'
$owner.Width = 1
$owner.Height = 1
$owner.ShowInTaskbar = $false
$owner.Opacity = 0
$owner.Show()
$owner.Activate()
$dlg = New-Object System.Windows.Forms.OpenFileDialog
$dlg.Title = '{_ps_escape(dlg_title)}'
$dlg.Filter = '{_ps_escape(flt)}'
$dlg.Multiselect = $true
$dlg.RestoreDirectory = $true
if ('{_ps_escape(init_dir)}' -ne '') {{ $dlg.InitialDirectory = '{_ps_escape(init_dir)}' }}
$res = $dlg.ShowDialog($owner)
$owner.Close()
$owner.Dispose()
if ($res -eq [System.Windows.Forms.DialogResult]::OK) {{
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    foreach ($f in $dlg.FileNames) {{ Write-Output $f }}
}}
"""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            creationflags=creationflags,
            env=env,
        )
        return [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    except Exception:
        return []


def open_in_explorer(path: str) -> bool:
    """在 Windows 资源管理器中打开指定目录，或定位到指定文件。"""
    if not path or not os.path.exists(path):
        return False
    norm = os.path.normpath(os.path.abspath(path))
    try:
        if sys.platform == "win32":
            if os.path.isfile(norm):
                subprocess.Popen(["explorer", "/select,", norm])
            else:
                os.startfile(norm)  # type: ignore[attr-defined]
            return True
    except Exception:
        return False
    return False
