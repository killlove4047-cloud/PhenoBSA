"""Raw Data (FASTQ -> VCF) 上游处理引擎：FASTQ 原生体检、WSL2/Docker 检测、标准生信脚本生成与端到端调度。"""

from __future__ import annotations

from datetime import datetime
import gzip
import os
import re
import shlex
import shutil
import subprocess
import sys
from typing import Any, Optional

# 常见 Illumina / MGI 接头核心片段（用于快速抽检 Raw Data 接头残留）
_ADAPTER_MOTIFS = (
    "AGATCGGAAGAGC",      # Illumina TruSeq / Universal
    "CTGTCTCTTATACAC",    # Nextera Transposase
    "AAGTCGGAGGCCAAGC",   # BGI / MGI DNBSEQ
)


def _get_fixed_windows_drives() -> list[tuple[str, int]]:
    """枚举本机 Windows 固定硬盘分区及剩余字节数 [(drive_root, free_bytes), ...]。"""
    drives: list[tuple[str, int]] = []
    if sys.platform != "win32":
        return drives
    try:
        import ctypes
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for idx in range(26):
            if not (bitmask & (1 << idx)):
                continue
            letter = chr(ord("A") + idx)
            root = f"{letter}:\\"
            # DRIVE_FIXED = 3
            dtype = ctypes.windll.kernel32.GetDriveTypeW(root)
            if dtype != 3:
                continue
            try:
                usage = shutil.disk_usage(root)
                drives.append((root, int(usage.free)))
            except OSError:
                continue
    except Exception:
        pass
    return drives


def detect_wsl_host_drive_free_gb(distro: Optional[str] = None) -> tuple[str, float]:
    """查询 WSL2 虚拟磁盘 (ext4.vhdx) 所在 Windows 真实分区的剩余空间（GB），防止原生 /tmp 撑爆宿主机盘。"""
    if sys.platform != "win32":
        try:
            u = shutil.disk_usage("/tmp")
            return "/", round(u.free / (1024 ** 3), 1)
        except OSError:
            return "/", 0.0
    drv = "C:"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Lxss") as root:
            n_sub = winreg.QueryInfoKey(root)[0]
            for i in range(n_sub):
                sub_name = winreg.EnumKey(root, i)
                with winreg.OpenKey(root, sub_name) as sk:
                    try:
                        dname, _ = winreg.QueryValueEx(sk, "DistributionName")
                        bpath, _ = winreg.QueryValueEx(sk, "BasePath")
                    except OSError:
                        continue
                    if not distro or str(dname).lower() == str(distro).lower():
                        clean_p = str(bpath).replace("\\\\?\\", "")
                        d = os.path.splitdrive(clean_p)[0].upper()
                        if d:
                            drv = d
                            break
    except Exception:
        pass
    try:
        free_gb = shutil.disk_usage(drv + "\\").free / (1024 ** 3)
        return drv, round(free_gb, 1)
    except OSError:
        return drv, 0.0


def can_use_wsl_fast_tmp(
    sample1_paths: list[str],
    sample2_paths: list[str],
    distro: Optional[str] = None,
) -> tuple[bool, str]:
    """判断 WSL2 宿主机分区是否有充足余量在 Linux 原生 ext4 (/tmp) 中暂存单样本排序临时块（提速 5-10x）。"""
    def _pair_gb(paths: list[str]) -> float:
        tot = 0
        for p in paths:
            if p and os.path.isfile(p):
                try:
                    tot += os.path.getsize(p)
                except OSError:
                    pass
        return tot / (1024 ** 3)

    max_sample_gb = max(_pair_gb(sample1_paths), _pair_gb(sample2_paths))
    # 压缩排序临时块峰值约为单个样本未压缩 FASTQ 体积的 0.6~1.0x，额外预留 15 GB 安全缓冲
    need_gb = max(20.0, max_sample_gb * 1.15 + 15.0)
    drv, free_gb = detect_wsl_host_drive_free_gb(distro=distro)
    if free_gb >= need_gb:
        return True, (
            f"[多核极速加速] 检测到 WSL2 宿主机 {drv} 盘剩余 {free_gb:.1f} GB（单样本峰值约需 {need_gb:.0f} GB），"
            "已启用 Linux 原生 ext4 (/tmp) 高速排序缓存 + 全核自适应并发，单样本完成后立即清空零残留！"
        )
    return False, (
        f"[空间保护] WSL2 宿主机 {drv} 盘剩余 {free_gb:.1f} GB（低于安全阈值 {need_gb:.0f} GB），"
        "排序临时块保留在数据工作盘以策安全。"
    )


def choose_upstream_work_dir(
    default_work_dir: str,
    job_id: str,
    hint_paths: Optional[list[str]] = None,
) -> tuple[str, Optional[str]]:
    """
    智能选择上游大文件比对/排序工作目录（严防撑爆 C 盘）：
    - 估算所需临时空间：max(60 GB, 输入 FASTQ 总体积 × 2.5)；
    - 若默认目录所在磁盘不是 C 盘且剩余空间充裕，则直接使用默认目录；
    - 否则自动切到剩余空间充足的非 C 盘（优先选择输入 FASTQ 所在大空间数据盘），
      使用纯 ASCII 路径 `<Drive>:\\MutMapStudio_Work\\<job_id>`，规避中文路径与 C 盘爆盘风险。
    返回 (chosen_work_dir, notice_or_none)。
    """
    if sys.platform != "win32":
        return default_work_dir, None

    total_input_bytes = 0
    hint_drives: list[str] = []
    for hp in hint_paths or []:
        if hp and os.path.isfile(hp):
            try:
                total_input_bytes += os.path.getsize(hp)
            except OSError:
                pass
            drv = os.path.splitdrive(os.path.abspath(hp))[0].upper()
            if drv and drv not in hint_drives:
                hint_drives.append(drv)

    # 45 GB 双样本未压缩 FASTQ 排序与 BAM 约需 60~110 GB 临时峰值空间；小示例保持 >= 20 GB 门槛
    min_need_gb = 60.0 if total_input_bytes >= 500 * 1024 * 1024 else 20.0
    required_bytes = max(int(min_need_gb * (1024 ** 3)), int(total_input_bytes * 2.5))

    def_abs = os.path.abspath(default_work_dir)
    def_drv = os.path.splitdrive(def_abs)[0].upper()
    try:
        def_free = int(shutil.disk_usage(def_drv + "\\" if def_drv else def_abs).free)
    except OSError:
        def_free = 0

    # 若默认目录不在 C 盘且空间足够，或者连 C 盘都有 >= 120 GB 且远超所需空间，可直接原地跑
    if def_drv != "C:" and def_free >= required_bytes:
        return default_work_dir, None
    if def_drv == "C:" and total_input_bytes < 500 * 1024 * 1024 and def_free >= required_bytes:
        return default_work_dir, None

    # 候选磁盘：所有非 C 固定分区（加上输入文件所在盘，即使其是移动硬盘/大容量盘）
    candidates: dict[str, int] = {}
    for root, free_b in _get_fixed_windows_drives():
        d = root[:2].upper()
        if d != "C:":
            candidates[d] = free_b
    for d in hint_drives:
        if d != "C:" and d not in candidates:
            try:
                candidates[d] = int(shutil.disk_usage(d + "\\").free)
            except OSError:
                pass

    if not candidates:
        return default_work_dir, None

    # 优先选输入 FASTQ 所在数据盘（如其空间 >= required_bytes），否则选剩余空间最大的非 C 盘
    best_drv = None
    for d in hint_drives:
        if d in candidates and candidates[d] >= required_bytes:
            best_drv = d
            break
    if not best_drv:
        best_drv = max(candidates.items(), key=lambda kv: kv[1])[0]

    best_free = candidates[best_drv]
    if best_free <= def_free:
        return default_work_dir, None

    safe_jid = re.sub(r"[^A-Za-z0-9._-]+", "_", job_id or "run")
    chosen = os.path.join(best_drv + "\\", "MutMapStudio_Work", safe_jid)
    notice = (
        f"[空间保护] 当前 {def_drv or '默认盘'} 仅剩 {def_free / (1024**3):.1f} GB"
        f"（输入数据总计 {total_input_bytes / (1024**3):.1f} GB，排序与 BAM 需要充裕临时空间），"
        f"已自动将上游大文件工作目录切换至 {chosen}（所在盘剩余 {best_free / (1024**3):.1f} GB），"
        f"完成后将自动把标准 VCF 回传到任务目录！"
    )
    return chosen, notice


def win_to_wsl_path(win_path: str) -> str:
    """将 Windows 绝对路径转换为 WSL2 /mnt/<drive>/... 路径；若已是 POSIX 路径则原样返回。"""
    p = (win_path or "").strip().strip('"').strip("'")
    if not p:
        return ""
    if p.startswith("/"):
        return p
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    if m:
        drive = m.group(1).lower()
        rest = m.group(2).replace("\\", "/")
        return f"/mnt/{drive}/{rest}"
    return p.replace("\\", "/")


def map_path_for_target(path: str, target_env: str = "wsl", remote_prefix: str = "") -> str:
    """按目标执行环境映射文件路径（本机 WSL2 映射 /mnt/x/...，远程 Linux 服务器使用文件名或前缀）。"""
    p = (path or "").strip().strip('"').strip("'")
    if not p:
        return ""
    if target_env == "wsl":
        return win_to_wsl_path(p)
    # 远程 Linux 服务器：如果用户填了远程目录前缀则拼接文件名，否则保留原路径/相对路径
    prefix = (remote_prefix or "").strip().rstrip("/")
    if prefix:
        return f"{prefix}/{os.path.basename(p)}"
    if re.match(r"^[A-Za-z]:[\\/]", p):
        return f"./data/{os.path.basename(p)}"
    return p.replace("\\", "/")


def _decode_wsl_output(raw: bytes) -> str:
    """wsl.exe 在 Windows 下经常输出 UTF-16LE（带空字节），需安全自动解码。"""
    if not raw:
        return ""
    if b"\x00" in raw:
        try:
            return raw.decode("utf-16-le", errors="replace").lstrip("\ufeff")
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def detect_upstream_env(conda_env: str = "mutmap") -> dict[str, Any]:
    """检测本机 Windows 的 WSL2 发行版、生信工具链与 Docker 就绪状态。"""
    wsl_exe = shutil.which("wsl")
    docker_exe = shutil.which("docker")
    distros: list[str] = []
    wsl_ready = False
    tools_status: dict[str, bool] = {
        "fastp": False,
        "minibwa": False,
        "bwa-mem2": False,
        "bwa": False,
        "samtools": False,
        "bcftools": False,
        "tabix": False,
        "mutmap": False,
    }
    default_distro: Optional[str] = None

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if wsl_exe and sys.platform == "win32":
        try:
            proc = subprocess.run(
                [wsl_exe, "-l", "-q"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=8,
                creationflags=creationflags,
            )
            txt = _decode_wsl_output(proc.stdout)
            if proc.returncode == 0 and "wsl.exe" not in txt.lower():
                for line in txt.splitlines():
                    name = line.strip().replace("\x00", "")
                    if name and not name.startswith("Windows") and not name.startswith("适用于"):
                        distros.append(name)
        except Exception:
            distros = []

    if distros:
        wsl_ready = True
        default_distro = distros[0]
        # 探测默认 WSL 发行版中的生信工具（通过 bash -s 标准输入传脚本，彻底避免 Windows/WSL 引号转义死锁）
        env_q = shlex.quote(conda_env)
        probe_script = (
            'export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"\n'
            f'for b in "$HOME/miniforge3/envs/{env_q}/bin" "$HOME/miniconda3/envs/{env_q}/bin" '
            f'"$HOME/mambaforge/envs/{env_q}/bin" "$HOME/anaconda3/envs/{env_q}/bin"; do\n'
            '  [ -d "$b" ] && export PATH="$b:$PATH"\n'
            'done\n'
            'if ! command -v samtools >/dev/null 2>&1; then\n'
            '  for c in "$HOME/miniforge3/etc/profile.d/conda.sh" '
            '"$HOME/miniconda3/etc/profile.d/conda.sh" '
            '"$HOME/mambaforge/etc/profile.d/conda.sh" '
            '"$HOME/anaconda3/etc/profile.d/conda.sh"; do\n'
            '    [ -f "$c" ] && . "$c" && break\n'
            '  done\n'
            f'  command -v conda >/dev/null 2>&1 && conda activate {env_q} >/dev/null 2>&1 || true\n'
            'fi\n'
            'for t in fastp minibwa bwa-mem2 bwa samtools bcftools tabix mutmap; do\n'
            '  command -v "$t" >/dev/null 2>&1 && echo "OK:$t" || echo "NO:$t"\n'
            'done\n'
        ).encode("utf-8")
        try:
            p2 = subprocess.run(
                [wsl_exe, "-d", default_distro, "--", "bash", "-s"],
                input=probe_script,
                capture_output=True,
                timeout=25,
                creationflags=creationflags,
            )
            out_txt = _decode_wsl_output(p2.stdout)
            for line in out_txt.splitlines():
                s = line.strip()
                if s.startswith("OK:"):
                    tname = s[3:].strip()
                    if tname in tools_status:
                        tools_status[tname] = True
        except Exception:
            pass

    has_aligner = tools_status["minibwa"] or tools_status["bwa-mem2"] or tools_status["bwa"]
    can_run_wsl = wsl_ready and has_aligner and tools_status["samtools"] and tools_status["bcftools"]

    return {
        "has_wsl_binary": bool(wsl_exe),
        "wsl_distros": distros,
        "default_distro": default_distro,
        "wsl_ready": wsl_ready,
        "docker_available": bool(docker_exe),
        "conda_env": conda_env,
        "tools": tools_status,
        "can_run_wsl": can_run_wsl,
        "install_guide": {
            "step1_wsl": "wsl --install -d Ubuntu",
            "step2_env": "bash setup_bioenv.sh",
            "note": (
                "当前 Windows 尚未安装可用的 Linux 发行版或上游生信工具。"
                "您现在即可直接体检本地 Raw Data 并生成完整的 Linux / WSL2 上游脚本包，"
                "拷贝到实验室 Linux 服务器执行，或安装 WSL2 Ubuntu 后直接在工作台一键运行。"
                if not can_run_wsl
                else f"已检测到 WSL2 ({default_distro}) 及完整生信工具链，可直接在工作台一键端到端运行！"
            ),
        },
    }


def _open_fastq(path: str):
    if path.lower().endswith((".gz", ".bgz")):
        return gzip.open(path, "rt", encoding="ascii", errors="replace")
    return open(path, "r", encoding="ascii", errors="replace")


def _scan_single_fastq(path: str, max_reads: int = 2000) -> dict[str, Any]:
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"找不到 FASTQ 文件：{path}")

    size_bytes = os.path.getsize(path)
    n_reads = 0
    total_bases = 0
    gc_bases = 0
    n_bases = 0
    q20_bases = 0
    q30_bases = 0
    adapter_hits = 0
    min_len = 10**9
    max_len = 0
    first_ids: list[str] = []

    with _open_fastq(path) as fh:
        while n_reads < max_reads:
            h = fh.readline()
            if not h:
                break
            seq = fh.readline()
            plus = fh.readline()
            qual = fh.readline()
            if not (seq and plus and qual):
                break
            h = h.strip()
            seq = seq.strip().upper()
            plus = plus.strip()
            qual = qual.strip()
            if not h.startswith("@") or not plus.startswith("+"):
                raise ValueError(f"文件 {os.path.basename(path)} 不符合标准 FASTQ 4 行格式（首字符应为 @ / +）。")
            if len(seq) != len(qual):
                raise ValueError(f"文件 {os.path.basename(path)} 中序列长度与质量值长度不一致。")

            n_reads += 1
            if len(first_ids) < 5:
                rid = h[1:].split()[0]
                rid = re.sub(r"/[12]$", "", rid)
                first_ids.append(rid)

            rlen = len(seq)
            if rlen < min_len:
                min_len = rlen
            if rlen > max_len:
                max_len = rlen
            total_bases += rlen
            gc_bases += seq.count("G") + seq.count("C")
            n_bases += seq.count("N")
            for m in _ADAPTER_MOTIFS:
                if m in seq:
                    adapter_hits += 1
                    break

            for ch in qual:
                q = ord(ch) - 33
                if q >= 20:
                    q20_bases += 1
                if q >= 30:
                    q30_bases += 1

    if n_reads == 0 or total_bases == 0:
        raise ValueError(f"FASTQ 文件为空：{os.path.basename(path)}")

    return {
        "path": os.path.abspath(path),
        "filename": os.path.basename(path),
        "size_bytes": size_bytes,
        "sampled_reads": n_reads,
        "min_read_len": int(min_len),
        "max_read_len": int(max_len),
        "mean_read_len": round(total_bases / n_reads, 1),
        "gc_pct": round(100.0 * gc_bases / total_bases, 2),
        "n_pct": round(100.0 * n_bases / total_bases, 3),
        "q20_pct": round(100.0 * q20_bases / total_bases, 2),
        "q30_pct": round(100.0 * q30_bases / total_bases, 2),
        "adapter_hit_pct": round(100.0 * adapter_hits / n_reads, 2),
        "first_ids": first_ids,
    }


def inspect_fastq_pair(r1_path: str, r2_path: str, data_type: str = "raw") -> dict[str, Any]:
    """纯 Python 原生快速体检一对双端 Raw / Clean Data FASTQ 文件（无需 WSL）。"""
    dtype = "clean" if str(data_type).lower() == "clean" else "raw"
    r1 = _scan_single_fastq(r1_path)
    r2 = _scan_single_fastq(r2_path)

    paired_ok = bool(r1["first_ids"] and r1["first_ids"] == r2["first_ids"])
    checks: list[dict[str, str]] = []

    if paired_ok:
        checks.append({
            "level": "ok",
            "title": "双端 Read ID 配对完全一致",
            "detail": f"前 {len(r1['first_ids'])} 条双端序列名称严格匹配，R1 均长 {r1['mean_read_len']} bp，R2 均长 {r2['mean_read_len']} bp。",
        })
    else:
        checks.append({
            "level": "error",
            "title": "R1 与 R2 序列 ID 不匹配",
            "detail": "抽检的前 5 条 Read ID 不一致，请核对是否误选了不同样本的 R1/R2 文件。",
        })

    min_q30 = min(r1["q30_pct"], r2["q30_pct"])
    max_n_pct = max(r1["n_pct"], r2["n_pct"])
    max_ad = max(r1["adapter_hit_pct"], r2["adapter_hit_pct"])

    if min_q30 >= 85.0:
        checks.append({
            "level": "ok",
            "title": f"碱基质量优良（抽检 Q30: R1 {r1['q30_pct']}% / R2 {r2['q30_pct']}%）",
            "detail": f"Q20 达 {min(r1['q20_pct'], r2['q20_pct'])}%，N 碱基 {max_n_pct}%，GC 含量约 {round((r1['gc_pct'] + r2['gc_pct']) / 2, 1)}%。",
        })
    elif min_q30 >= 75.0:
        checks.append({
            "level": "warn",
            "title": f"碱基质量中等（最低 Q30 {min_q30}%）",
            "detail": (
                "虽为 Clean Data，但 Q30 略低于 85%，建议勾选「开启 fastp 复检清洗」裁切低质量末端。"
                if dtype == "clean"
                else "强烈建议开启 fastp 自动滑窗质控裁切低质量末端。"
            ),
        })
    else:
        checks.append({
            "level": "warn",
            "title": f"检测到偏低质量碱基（最低 Q30 {min_q30}%）",
            "detail": "请开启 fastp 过滤（-q 20 --cut_front --cut_tail），并检查测序公司质控报告。",
        })

    if dtype == "clean":
        if max_ad >= 0.5:
            recommend_trim = True
            checks.append({
                "level": "warn",
                "title": f"Clean Data 复核警告：仍检出约 {max_ad}% 接头残留",
                "detail": "该 Clean Data 疑似仍有少量接头未除净，强烈建议勾选下方「开启 fastp 复检清洗」后再比对。",
            })
        elif min_q30 < 85.0 or max_n_pct >= 1.0:
            recommend_trim = True
            checks.append({
                "level": "warn",
                "title": "Clean Data 建议进行轻度 fastp 复检",
                "detail": f"接头残留极低（{max_ad}%），但质量或 N 比例略偏临界，建议开启 fastp 复检以保证变异检出精度。",
            })
        else:
            recommend_trim = False
            checks.append({
                "level": "ok",
                "title": f"Clean Data 核验通过（接头残留 {max_ad}% < 0.5%）",
                "detail": "序列质量与去接头状态达标，可直接跳过 fastp 极速进入基因组比对，节省约 35% 耗时与磁盘空间！",
            })
    else:
        recommend_trim = True
        if max_ad >= 0.5:
            checks.append({
                "level": "warn",
                "title": f"检测到测序接头特征（约 {max_ad}% reads 含常见接头片段）",
                "detail": "属于典型的未过滤 Raw Data，建议保持开启 fastp（--detect_adapter_for_pe）自动去接头。",
            })
        else:
            checks.append({
                "level": "ok",
                "title": "接头污染极低（< 0.5%）",
                "detail": "对于原始 Raw Data 仍建议保留 fastp 统一质控；若确认已为测序公司去接头后的 Clean Data，可切换至「Clean Data 直连比对」模式提速。",
            })

    return {
        "data_type": dtype,
        "r1": r1,
        "r2": r2,
        "paired_ok": paired_ok,
        "total_size_bytes": r1["size_bytes"] + r2["size_bytes"],
        "recommend_trim": recommend_trim,
        "clean_ready": bool(paired_ok and not recommend_trim),
        "checks": checks,
    }


ENVIRONMENT_UPSTREAM_YML = """name: mutmap
channels:
  - conda-forge
  - bioconda
  - defaults
dependencies:
  - python>=3.10,<3.13
  - fastp>=0.23
  - minibwa
  - bwa-mem2
  - bwa
  - samtools>=1.19
  - bcftools>=1.19
  - htslib>=1.19
  - numpy
  - pandas
  - matplotlib
"""

SETUP_BIOENV_SH = """#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# MutMap Studio · 上游生信工具链一键配置脚本（适用于 Linux 服务器 / WSL2 Ubuntu）
# 安装：fastp, minibwa, bwa-mem2, bwa, samtools, bcftools, htslib
# ==============================================================================

ENV_NAME="${1:-mutmap}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[1/3] 检查基础工具与 Conda / Mamba..."
if ! command -v curl >/dev/null 2>&1; then
    if command -v apt-get >/dev/null 2>&1 && [ "$(id -u)" -eq 0 ]; then
        apt-get update -qq && apt-get install -y -qq curl ca-certificates bzip2 >/dev/null
    fi
fi

if ! command -v conda >/dev/null 2>&1; then
    for c in "$HOME/miniforge3/etc/profile.d/conda.sh" "$HOME/miniconda3/etc/profile.d/conda.sh" "$HOME/mambaforge/etc/profile.d/conda.sh"; do
        [ -f "$c" ] && source "$c" && break
    done
fi
for m in "$HOME/miniforge3/etc/profile.d/mamba.sh" "$HOME/mambaforge/etc/profile.d/mamba.sh"; do
    [ -f "$m" ] && source "$m" && break
done

if ! command -v conda >/dev/null 2>&1; then
    echo "未检测到 Conda，正在自动安装轻量 Miniforge3 到 $HOME/miniforge3 ..."
    if [ -s "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" ]; then
        echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        bash "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" -b -p "$HOME/miniforge3"
    else
        curl -fsSL "https://mirrors.tuna.tsinghua.edu.cn/github-release/conda-forge/miniforge/LatestRelease/Miniforge3-Linux-x86_64.sh" -o /tmp/miniforge.sh \
            || curl -fsSL "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh" -o /tmp/miniforge.sh
        bash /tmp/miniforge.sh -b -p "$HOME/miniforge3"
        rm -f /tmp/miniforge.sh
    fi
    source "$HOME/miniforge3/etc/profile.d/conda.sh"
    [ -f "$HOME/miniforge3/etc/profile.d/mamba.sh" ] && source "$HOME/miniforge3/etc/profile.d/mamba.sh"
fi

# 若国内清华镜像可达且尚未配置自定义源，则启用清华 conda-forge / bioconda 加速
if [ ! -f "$HOME/.condarc" ] && curl -fsSLI --max-time 4 "https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/bioconda/linux-64/repodata.json" >/dev/null 2>&1; then
    echo "检测到清华 Bioconda 镜像高速可用，写入 ~/.condarc 加速装包..."
    cat > "$HOME/.condarc" <<'EOF'
channels:
  - conda-forge
  - bioconda
  - defaults
show_channel_urls: true
default_channels:
  - https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main
  - https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/r
custom_channels:
  conda-forge: https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud
  bioconda: https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud
EOF
fi

echo "[2/3] 创建/更新生信环境: $ENV_NAME ..."
if command -v mamba >/dev/null 2>&1; then
    mamba env create -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME" || mamba env update -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME"
else
    conda env create -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME" || conda env update -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME"
fi

echo "[3/3] 验证核心上游工具版本..."
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "$ENV_NAME"
fastp --version
samtools --version | head -n 1
bcftools --version | head -n 1
command -v minibwa || command -v bwa-mem2 || command -v bwa

echo ""
echo "[完成] 上游环境 $ENV_NAME 已就绪！现在可在 MutMap Studio 点击「重新检测环境」并一键端到端运行。"
"""


def generate_upstream_bundle(
    out_script_dir: str,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """
    根据图形界面表单参数，生成标准化、可复现、带断点续跑的上游处理脚本包：
    - run_upstream_bsa.sh（Raw Data -> fastp -> align -> samtools markdup -> bcftools VCF）
    - setup_bioenv.sh（Conda/Miniforge 一键装环境脚本）
    - environment_upstream.yml
    """
    os.makedirs(out_script_dir, exist_ok=True)
    data_type = "clean" if str(cfg.get("data_type", "raw")).lower() == "clean" else "raw"
    target_env = cfg.get("target_env", "wsl")
    remote_prefix = cfg.get("remote_prefix", "")
    mode = cfg.get("mode", "mutmap")
    aligner = cfg.get("aligner", "minibwa")
    raw_threads = int(cfg.get("threads", 0))
    threads = max(0, raw_threads)
    sort_mem = str(cfg.get("sort_mem", "512M")).strip() or "512M"
    use_native_fast_tmp = bool(cfg.get("use_native_fast_tmp", target_env == "wsl"))
    default_fastp = data_type != "clean"
    run_fastp = bool(cfg.get("run_fastp", default_fastp))
    min_mq = int(cfg.get("min_mq", 40))
    min_bq = int(cfg.get("min_bq", 18))
    adjust_mq = int(cfg.get("adjust_mq", 50))
    skip_indels = bool(cfg.get("skip_indels", False))
    conda_env = str(cfg.get("conda_env", "mutmap")).strip() or "mutmap"

    if mode == "mutmap_plus":
        s1_label, s2_label = "wt_bulk", "mutant_bulk"
    elif mode == "compare":
        s1_label, s2_label = "wildtype", "material"
    else:
        s1_label, s2_label = "cultivar", "mutant_bulk"

    ref_p = map_path_for_target(cfg["ref_path"], target_env, remote_prefix)
    s1_r1 = map_path_for_target(cfg["sample1_r1"], target_env, remote_prefix)
    s1_r2 = map_path_for_target(cfg["sample1_r2"], target_env, remote_prefix)
    s2_r1 = map_path_for_target(cfg["sample2_r1"], target_env, remote_prefix)
    s2_r2 = map_path_for_target(cfg["sample2_r2"], target_env, remote_prefix)

    out_work_dir = cfg.get("out_dir") or os.path.join(out_script_dir, "upstream_output")
    out_work_mapped = map_path_for_target(out_work_dir, target_env, "" if target_env == "wsl" else "")
    if target_env == "linux_server":
        out_work_mapped = (cfg.get("remote_out_dir") or "./mutmap_upstream_out").strip()

    # 按比对器生成对应的建索引和比对命令（严格遵循 MutMap v3.0.0 官方 align.py / preprocess.py 语法）
    if aligner == "minibwa":
        idx_check = '[ -f "$REF_LINK.${ALIGNER}.done" ] && [ -s "$REF_LINK.mbw" ]'
        idx_cmd = 'minibwa index -t "$THREADS" "$REF_LINK" && date > "$REF_LINK.${ALIGNER}.done"'
        align_cmd_tpl = 'minibwa map -t "$THREADS" "$REF_LINK" "$IN_R1" "$IN_R2"'
    elif aligner == "bwa-mem2":
        idx_check = '[ -f "$REF_LINK.${ALIGNER}.done" ] && [ -s "$REF_LINK.0123" ]'
        idx_cmd = 'bwa-mem2 index "$REF_LINK" && date > "$REF_LINK.${ALIGNER}.done"'
        align_cmd_tpl = 'bwa-mem2 mem -t "$THREADS" "$REF_LINK" "$IN_R1" "$IN_R2"'
    else:
        idx_check = '[ -f "$REF_LINK.${ALIGNER}.done" ] && [ -s "$REF_LINK.bwt" ]'
        idx_cmd = 'bwa index "$REF_LINK" && date > "$REF_LINK.${ALIGNER}.done"'
        align_cmd_tpl = 'bwa mem -t "$THREADS" "$REF_LINK" "$IN_R1" "$IN_R2"'

    indel_flag = " -I" if skip_indels else ""
    fastp_flag_str = "true" if run_fastp else "false"
    fast_tmp_flag_str = "true" if use_native_fast_tmp else "false"
    created_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if data_type == "clean" and not run_fastp:
        pipeline_title = "MutMap Studio · 标准化 BSA-seq Clean Data 直连比对流水线（跳过 fastp，支持断点续跑）"
        data_desc = "Clean Data（跳过 fastp 去接头，直连参考基因组比对，节省约 35% 耗时与中间空间）"
        step_total = 4
        s_idx, s_aln, s_call, s_done = "[1/4]", "[2/4]", "[3/4]", "[4/4]"
    elif data_type == "clean" and run_fastp:
        pipeline_title = "MutMap Studio · 标准化 BSA-seq Clean Data（含 fastp 复检清洗）流水线"
        data_desc = "Clean Data（已开启 fastp 复检清洗，确保彻底无接头与低质量末端）"
        step_total = 5
        s_idx, s_aln, s_call, s_done = "[1/5]", "[3/5]", "[4/5]", "[5/5]"
    else:
        pipeline_title = "MutMap Studio · 标准化 BSA-seq Raw Data 上游处理流水线（支持断点续跑）"
        data_desc = "Raw Data（原始下机双端 FASTQ，启用 fastp 自动去接头与滑窗质控）" if run_fastp else "Raw Data（已手动关闭 fastp，直连参考基因组比对）"
        step_total = 5 if run_fastp else 4
        s_idx = "[1/5]" if run_fastp else "[1/4]"
        s_aln = "[3/5]" if run_fastp else "[2/4]"
        s_call = "[4/5]" if run_fastp else "[3/4]"
        s_done = "[5/5]" if run_fastp else "[4/4]"

    script_content = f"""#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# {pipeline_title}
# 生成时间：{created_str}
# 输入类型：{data_desc}
# 分析模式：{"MutMap+ / QTL-seq (双混池)" if mode == "mutmap_plus" else "标准 MutMap (亲本 vs 突变池)"}
# 对齐标准：100% 遵循 MutMap v3.0.0 官方 preprocess / align / calling 参数规范
# 产出目标：标准双样本 VCF（含 GT:AD:ADF:ADR 与 ##contig，直接导入 MutMap Studio）
# ==============================================================================

DATA_TYPE="{data_type}"
REQ_THREADS={threads}
HOST_NPROC=$(nproc 2>/dev/null || echo 8)
[ "${{HOST_NPROC:-0}}" -ge 1 ] || HOST_NPROC=8
# 0 表示自动按 CPU 逻辑核数自适应拉满多线程（保留 1 核保障 Windows 桌面流畅不卡顿）
if [ "$REQ_THREADS" -le 0 ]; then
    THREADS=$(( HOST_NPROC >= 4 ? HOST_NPROC - 1 : HOST_NPROC ))
    [ "$THREADS" -le 32 ] || THREADS=32
else
    THREADS=$(( REQ_THREADS <= HOST_NPROC ? REQ_THREADS : HOST_NPROC ))
fi
[ "$THREADS" -ge 1 ] || THREADS=1
FASTP_THREADS=$(( THREADS > 16 ? 16 : THREADS ))
SORT_MEM="{sort_mem}"
USE_NATIVE_FAST_TMP="{fast_tmp_flag_str}"
CONDA_ENV="{conda_env}"
RUN_FASTP="{fastp_flag_str}"
ALIGNER="{aligner}"
MIN_MQ={min_mq}
MIN_BQ={min_bq}
ADJUST_MQ={adjust_mq}

REF_FASTA="{ref_p}"
S1_NAME="{s1_label}"
S1_R1="{s1_r1}"
S1_R2="{s1_r2}"
S2_NAME="{s2_label}"
S2_R1="{s2_r1}"
S2_R2="{s2_r2}"
OUT_DIR="{out_work_mapped}"

# 自动激活 Conda 环境（如已安装）
for c in "$HOME/miniforge3/etc/profile.d/conda.sh" "$HOME/miniconda3/etc/profile.d/conda.sh" "$HOME/mambaforge/etc/profile.d/conda.sh" "$HOME/anaconda3/etc/profile.d/conda.sh"; do
    if [ -f "$c" ]; then
        source "$c"
        conda activate "$CONDA_ENV" >/dev/null 2>&1 || true
        break
    fi
done

mkdir -p "$OUT_DIR"/{{ref,clean_fastq,qc/fastp,qc/bam,bam,vcf,logs}}
FAST_TMP_ROOT=""
if [ "$USE_NATIVE_FAST_TMP" = "true" ] && [ -w "/tmp" ]; then
    FAST_TMP_ROOT="/tmp/mutmap_fasttmp_$$"
    mkdir -p "$FAST_TMP_ROOT"
fi

cleanup_fast_tmp() {{
    if [ -n "${{FAST_TMP_ROOT:-}}" ] && [ -d "$FAST_TMP_ROOT" ]; then
        rm -rf "$FAST_TMP_ROOT" 2>/dev/null || true
    fi
}}
trap 'cleanup_fast_tmp' EXIT

# 异常自动诊断：任何阶段出错立即打印磁盘剩余、可用内存及各阶段真实错误日志尾部
dump_error_diagnostics() {{
    local rc=$?
    echo "[ERROR] 上游流水线在第 ${{BASH_LINENO[0]:-?}} 行异常中断（退出码: $rc），正在汇总磁盘、内存与各阶段日志：" >&2
    df -h "$OUT_DIR" /tmp 2>/dev/null | sed 's/^/  [磁盘] /' >&2 || true
    free -h 2>/dev/null | sed 's/^/  [内存] /' >&2 || true
    for lf in "$OUT_DIR"/logs/*.log; do
        if [ -s "$lf" ]; then
            echo "  --- 日志尾部: $(basename "$lf") ---" >&2
            tail -n 12 "$lf" | sed 's/^/    /' >&2
        fi
    done
    cleanup_fast_tmp
    exit "$rc"
}}
trap 'dump_error_diagnostics' ERR

# 根据本机实时可用内存与 CPU 核数自动分配比对/排序/IO 并发，兼顾全核提速与零 OOM
parse_mem_mb() {{
    local raw
    raw="$(echo "$1" | tr '[:lower:]' '[:upper:]' | tr -d ' ')"
    if [[ "$raw" =~ ^([0-9]+)G$ ]]; then
        echo $(( ${{BASH_REMATCH[1]}} * 1024 ))
    elif [[ "$raw" =~ ^([0-9]+)M$ ]]; then
        echo "${{BASH_REMATCH[1]}}"
    else
        echo 512
    fi
}}
AVAIL_RAM_MB=$(awk '/MemAvailable:/ {{printf "%d", $2/1024}}' /proc/meminfo 2>/dev/null || echo 8192)
[ "${{AVAIL_RAM_MB:-0}}" -gt 512 ] || AVAIL_RAM_MB=8192
SORT_THREADS=$(( HOST_NPROC >= 6 ? 4 : (HOST_NPROC >= 2 ? 2 : 1) ))
IO_THREADS=$(( HOST_NPROC >= 8 ? 4 : (HOST_NPROC >= 4 ? 2 : 1) ))
if [ "$AVAIL_RAM_MB" -lt 6144 ]; then
    SORT_THREADS=2
    IO_THREADS=2
fi
case "$ALIGNER" in
    bwa-mem2) ALIGNER_RESERVE_MB=6500 ;;
    minibwa)  ALIGNER_RESERVE_MB=5000 ;;
    *)        ALIGNER_RESERVE_MB=2500 ;;
esac
USER_SORT_MB=$(parse_mem_mb "$SORT_MEM")
REMAIN_MB=$(( AVAIL_RAM_MB - ALIGNER_RESERVE_MB ))
[ "$REMAIN_MB" -ge 1024 ] || REMAIN_MB=1024
AUTO_SORT_MB=$(( (REMAIN_MB * 50 / 100) / SORT_THREADS ))
[ "$AUTO_SORT_MB" -ge 256 ] || AUTO_SORT_MB=256
MAX_CAP_MB=$(( AVAIL_RAM_MB < 24576 ? 512 : 1024 ))
[ "$AUTO_SORT_MB" -le "$MAX_CAP_MB" ] || AUTO_SORT_MB="$MAX_CAP_MB"
SAFE_SORT_MB=$(( USER_SORT_MB < AUTO_SORT_MB ? USER_SORT_MB : AUTO_SORT_MB ))
[ "$SAFE_SORT_MB" -ge 256 ] || SAFE_SORT_MB=256
SAFE_SORT_MEM="${{SAFE_SORT_MB}}M"

echo "@@UPSTAGE:check@@ 检查依赖工具与输入文件（数据类型: $DATA_TYPE, fastp: $RUN_FASTP, CPU: ${{THREADS}}/${{HOST_NPROC}}核, 可用内存: ${{AVAIL_RAM_MB}}MB, sort: ${{SORT_THREADS}}×${{SAFE_SORT_MEM}}, IO: ${{IO_THREADS}}核, 高速tmp: ${{FAST_TMP_ROOT:-关闭}}）..."
for tool in samtools bcftools tabix "$ALIGNER"; do
    command -v "$tool" >/dev/null 2>&1 || {{ echo "[ERROR] 缺少命令: $tool（请先运行 bash setup_bioenv.sh）" >&2; exit 1; }}
done
if [ "$RUN_FASTP" = "true" ]; then
    command -v fastp >/dev/null 2>&1 || {{ echo "[ERROR] 缺少命令: fastp（请先运行 bash setup_bioenv.sh）" >&2; exit 1; }}
fi
for f in "$REF_FASTA" "$S1_R1" "$S1_R2" "$S2_R1" "$S2_R2"; do
    [ -s "$f" ] || {{ echo "[ERROR] 输入文件不存在或为空: $f" >&2; exit 1; }}
done

# 记录输入 FASTQ 溯源审计信息（Clean Data 直连模式下保留完整文件大小与时间记录）
{{
    echo "Generated: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "DataType: $DATA_TYPE | RunFastp: $RUN_FASTP | Aligner: $ALIGNER"
    echo "AvailRAM_MB: $AVAIL_RAM_MB | SortThreads: $SORT_THREADS | SafeSortMem: $SAFE_SORT_MEM"
    echo "WorkDir: $OUT_DIR"
    ls -lh "$REF_FASTA" "$S1_R1" "$S1_R2" "$S2_R1" "$S2_R2"
}} > "$OUT_DIR/qc/input_fastq_audit.txt"

# ------------------------------------------------------------------------------
# Step 1: 参考基因组持久化共享索引（若基因组目录可写则直接复用，后续分析 0 秒跳过建索引）
# ------------------------------------------------------------------------------
echo "@@UPSTAGE:index@@ {s_idx} 准备参考基因组 FASTA 索引 ($ALIGNER + samtools faidx)..."
REF_REAL="$(readlink -f "$REF_FASTA" 2>/dev/null || echo "$REF_FASTA")"
REF_DIR="$(dirname "$REF_REAL")"
REF_DIR_FREE_MB=$(df -Pm "$REF_DIR" 2>/dev/null | awk 'NR==2 {{print $4}}' || echo 0)
if [ -w "$REF_DIR" ] && [ "${{REF_DIR_FREE_MB:-0}}" -ge 3072 ]; then
    REF_LINK="$REF_REAL"
else
    REF_LINK="$OUT_DIR/ref/$(basename "$REF_FASTA")"
    ln -sf "$REF_REAL" "$REF_LINK"
fi
if [ ! -s "$REF_LINK.fai" ]; then
    samtools faidx "$REF_LINK"
fi
if ({idx_check}); then
    echo "[索引秒复用] 已检测到就绪的 $ALIGNER 持久化索引，跳过建索引：$REF_LINK"
else
    {idx_cmd} 2>&1 | tee "$OUT_DIR/logs/ref_index.log"
fi

# ------------------------------------------------------------------------------
# Step 2: 封装单样本处理（Raw 模式先 fastp；Clean 直连模式跳过 fastp 直接比对排序去重）
# ------------------------------------------------------------------------------
process_sample() {{
    local SM="$1"
    local RAW_R1="$2"
    local RAW_R2="$3"
    local IN_R1="$RAW_R1"
    local IN_R2="$RAW_R2"
    local FINAL_BAM="$OUT_DIR/bam/${{SM}}.markdup.bam"

    if [ -s "$FINAL_BAM" ] && [ -s "$FINAL_BAM.bai" ]; then
        echo "[续跑跳过] 已检测到完成的 BAM: $FINAL_BAM"
        return 0
    fi

    if [ "$RUN_FASTP" = "true" ]; then
        local CLN_R1="$OUT_DIR/clean_fastq/${{SM}}.clean.R1.fq.gz"
        local CLN_R2="$OUT_DIR/clean_fastq/${{SM}}.clean.R2.fq.gz"
        if [ ! -s "$CLN_R1" ] || [ ! -s "$CLN_R2" ]; then
            echo "@@UPSTAGE:fastp@@ [2/{step_total}] 正在使用 fastp 对样本 ${{SM}} 进行质控与去接头..."
            fastp \\
                -i "$RAW_R1" -I "$RAW_R2" \\
                -o "$CLN_R1" -O "$CLN_R2" \\
                -q 20 -l 50 --cut_front --cut_tail --cut_window_size 4 --cut_mean_quality 15 \\
                --detect_adapter_for_pe \\
                -w "$FASTP_THREADS" \\
                -h "$OUT_DIR/qc/fastp/${{SM}}.fastp.html" \\
                -j "$OUT_DIR/qc/fastp/${{SM}}.fastp.json" \\
                2>&1 | tee "$OUT_DIR/logs/${{SM}}.fastp.log"
        else
            echo "[续跑跳过] 已存在 Clean FASTQ: ${{SM}}"
        fi
        IN_R1="$CLN_R1"
        IN_R2="$CLN_R2"
    else
        echo "[Clean Data 直连] 样本 ${{SM}} 跳过 fastp 清洗，直接使用输入的 Clean FASTQ 进入比对。"
    fi

    local TMP_BASE="$OUT_DIR/bam"
    if [ -n "${{FAST_TMP_ROOT:-}}" ] && [ -d "$FAST_TMP_ROOT" ]; then
        TMP_BASE="$FAST_TMP_ROOT"
    fi
    echo "@@UPSTAGE:align@@ {s_aln} 正在使用 $ALIGNER (${{THREADS}} 线程) 比对样本 ${{SM}} 并进行坐标排序、PCR 去重与极速过滤（临时排序盘: $TMP_BASE）..."
    local TMP_PREFIX="$TMP_BASE/${{SM}}.tmp"
    rm -f "${{FINAL_BAM}}.partial" "${{TMP_PREFIX}}_sort"*.bam "${{TMP_PREFIX}}_markdup"*

    {{
        {align_cmd_tpl} \\
            2> >(tee "$OUT_DIR/logs/${{SM}}.align.log" | awk -v sm="$SM" '
                /mapped [0-9]+ bp/ {{
                    for (i=1; i<=NF; i++) if ($i=="mapped") {{ bp += $(i+1); break }}
                    n++
                    if (n==1 || n%5==0) {{
                        printf "[比对进度] %s 已完成 %.2f Gb 序列比对...\\n", sm, bp/1e9
                        fflush()
                    }}
                }}
            ' >&3) \\
            | samtools fixmate -u -m -@ "$IO_THREADS" - - 2> "$OUT_DIR/logs/${{SM}}.fixmate.log" \\
            | samtools sort -u -m "$SAFE_SORT_MEM" -@ "$SORT_THREADS" -T "${{TMP_PREFIX}}_sort" - 2> "$OUT_DIR/logs/${{SM}}.sort.log" \\
            | samtools markdup -u -r -f "$OUT_DIR/qc/bam/${{SM}}.markdup.stats" -@ "$IO_THREADS" -T "${{TMP_PREFIX}}_markdup" - - 2> "$OUT_DIR/logs/${{SM}}.markdup.log" \\
            | samtools view -b -@ "$IO_THREADS" -f 2 -F 2048 -1 -o "${{FINAL_BAM}}.partial" - 2> "$OUT_DIR/logs/${{SM}}.view.log"
    }} 3>&1

    mv -f "${{FINAL_BAM}}.partial" "$FINAL_BAM"
    rm -f "${{TMP_PREFIX}}_sort"*.bam "${{TMP_PREFIX}}_markdup"*

    samtools index -@ "$IO_THREADS" "$FINAL_BAM"
    samtools flagstat -@ "$IO_THREADS" "$FINAL_BAM" > "$OUT_DIR/qc/bam/${{SM}}.flagstat.txt"
    echo "[完成] 样本 ${{SM}} 比对去重完成：$FINAL_BAM"
}}

process_sample "$S1_NAME" "$S1_R1" "$S1_R2"
process_sample "$S2_NAME" "$S2_R1" "$S2_R2"

# ------------------------------------------------------------------------------
# Step 3: 双样本联合变异检测（按染色体并行加速 5~6 倍，严格保持 Sample1 在前、Sample2 在后）
# ------------------------------------------------------------------------------
FINAL_VCF="$OUT_DIR/vcf/mutmap_input.vcf.gz"
if [ ! -s "$FINAL_VCF" ] || [ ! -s "$FINAL_VCF.tbi" ]; then
    N_CONTIGS=$(wc -l < "$REF_LINK.fai" | tr -d ' ')
    # 每个单染色体 mpileup 进程内存仅 ~0.3–0.6 GB，按 1 GB/路与本机 CPU 核数充分并行（12 核一次跑完水稻全部 12 条染色体）
    RAM_CALL_CAP=$(( AVAIL_RAM_MB / 1024 ))
    [ "$RAM_CALL_CAP" -ge 1 ] || RAM_CALL_CAP=1
    CALL_JOBS=$(( HOST_NPROC < 16 ? HOST_NPROC : 16 ))
    [ "$CALL_JOBS" -le "$N_CONTIGS" ] || CALL_JOBS="$N_CONTIGS"
    [ "$CALL_JOBS" -le "$RAM_CALL_CAP" ] || CALL_JOBS="$RAM_CALL_CAP"
    [ "$CALL_JOBS" -ge 1 ] || CALL_JOBS=1

    if [ "$N_CONTIGS" -ge 2 ] && [ "$N_CONTIGS" -le 64 ] && [ "$CALL_JOBS" -ge 2 ]; then
        echo "@@UPSTAGE:call@@ {s_call} 正在按染色体并行执行 bcftools mpileup + call + filter（共 ${{N_CONTIGS}} 条序列，${{CALL_JOBS}} 路并行，保留 GT:AD:ADF:ADR）..."
        mkdir -p "$OUT_DIR/vcf/chunks"
        : > "$OUT_DIR/logs/bcftools_mpileup.log"
        : > "$OUT_DIR/logs/bcftools_call.log"
        : > "$OUT_DIR/logs/bcftools_filter.log"

        call_one_contig() {{
            local IDX="$1"
            local CTG="$2"
            local CHUNK_BCF="$OUT_DIR/vcf/chunks/${{IDX}}.bcf"
            local DONE_FLAG="$OUT_DIR/vcf/chunks/${{IDX}}.done"
            if [ -s "$CHUNK_BCF" ] && [ -f "$DONE_FLAG" ]; then
                return 0
            fi
            rm -f "$CHUNK_BCF" "${{CHUNK_BCF}}.tmp" "$DONE_FLAG"
            bcftools mpileup \\
                --threads 1 \\
                -r "$CTG" \\
                -a AD,ADF,ADR -B -d 500 \\
                -q "$MIN_MQ" -Q "$MIN_BQ" -C "$ADJUST_MQ"{indel_flag} \\
                --ignore-RG -Ou -f "$REF_LINK" \\
                "$OUT_DIR/bam/${{S1_NAME}}.markdup.bam" "$OUT_DIR/bam/${{S2_NAME}}.markdup.bam" \\
                2>> "$OUT_DIR/logs/bcftools_mpileup.log" \\
            | bcftools call \\
                --threads 1 \\
                -vm -Ou \\
                2>> "$OUT_DIR/logs/bcftools_call.log" \\
            | bcftools filter \\
                --threads 1 \\
                -i "INFO/MQ>=$MIN_MQ && N_ALT==1" \\
                -Ob -o "${{CHUNK_BCF}}.tmp" \\
                2>> "$OUT_DIR/logs/bcftools_filter.log"
            mv -f "${{CHUNK_BCF}}.tmp" "$CHUNK_BCF"
            touch "$DONE_FLAG"
            echo "[变异检测进度] 序列 ${{CTG}} 检测完成"
        }}
        export -f call_one_contig
        export OUT_DIR REF_LINK S1_NAME S2_NAME MIN_MQ MIN_BQ ADJUST_MQ

        awk '{{printf "%04d\\t%s\\n", NR, $1}}' "$REF_LINK.fai" \\
            | xargs -P "$CALL_JOBS" -n 2 bash -euo pipefail -c 'call_one_contig "$1" "$2"' _

        ls -1 "$OUT_DIR/vcf/chunks/"*.bcf | sort > "$OUT_DIR/vcf/chunks/list.txt"
        bcftools concat --threads "$IO_THREADS" -f "$OUT_DIR/vcf/chunks/list.txt" -Oz -o "${{FINAL_VCF}}.tmp" \\
            2> "$OUT_DIR/logs/bcftools_concat.log"
        mv -f "${{FINAL_VCF}}.tmp" "$FINAL_VCF"
        tabix -f -p vcf "$FINAL_VCF"
        rm -rf "$OUT_DIR/vcf/chunks"
    else
        echo "@@UPSTAGE:call@@ {s_call} 正在使用 bcftools mpileup + call + filter 进行联合变异检测（保留 GT:AD:ADF:ADR）..."
        bcftools mpileup \\
            --threads "$IO_THREADS" \\
            -a AD,ADF,ADR -B -d 500 \\
            -q "$MIN_MQ" -Q "$MIN_BQ" -C "$ADJUST_MQ"{indel_flag} \\
            --ignore-RG -Ou -f "$REF_LINK" \\
            "$OUT_DIR/bam/${{S1_NAME}}.markdup.bam" "$OUT_DIR/bam/${{S2_NAME}}.markdup.bam" \\
            2> "$OUT_DIR/logs/bcftools_mpileup.log" \\
        | bcftools call \\
            --threads "$IO_THREADS" \\
            -vm -Ou \\
            2> "$OUT_DIR/logs/bcftools_call.log" \\
        | bcftools filter \\
            --threads "$IO_THREADS" \\
            -i "INFO/MQ>=$MIN_MQ && N_ALT==1" \\
            -Oz -o "${{FINAL_VCF}}.tmp" \\
            2> "$OUT_DIR/logs/bcftools_filter.log"
        mv -f "${{FINAL_VCF}}.tmp" "$FINAL_VCF"
        tabix -f -p vcf "$FINAL_VCF"
    fi
else
    echo "[续跑跳过] 已存在标准双样本 VCF: $FINAL_VCF"
fi

echo "@@UPSTAGE:done@@ {s_done} 上游 $DATA_TYPE 数据全部处理完毕！"
echo "=============================================================================="
echo "  标准双样本 VCF 已生成：$FINAL_VCF"
echo "  样本列顺序：第 1 列 = $S1_NAME | 第 2 列 = $S2_NAME"
echo "  现在可直接将该 VCF 导入 MutMap Studio 完成多算法定位、交互图谱与引物设计！"
echo "=============================================================================="
"""

    run_sh_path = os.path.join(out_script_dir, "run_upstream_bsa.sh")
    setup_sh_path = os.path.join(out_script_dir, "setup_bioenv.sh")
    yml_path = os.path.join(out_script_dir, "environment_upstream.yml")

    # 强制使用 LF 换行符（\n），确保在 Linux / WSL2 中直接 bash 执行绝不报 \r 错误！
    with open(run_sh_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(script_content)
    with open(setup_sh_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(SETUP_BIOENV_SH)
    with open(yml_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(ENVIRONMENT_UPSTREAM_YML)

    expected_vcf_win = os.path.join(out_work_dir, "vcf", "mutmap_input.vcf.gz")
    return {
        "data_type": data_type,
        "run_fastp": run_fastp,
        "script_dir": os.path.abspath(out_script_dir),
        "run_script_path": os.path.abspath(run_sh_path),
        "setup_script_path": os.path.abspath(setup_sh_path),
        "env_yml_path": os.path.abspath(yml_path),
        "expected_vcf_path": os.path.abspath(expected_vcf_win),
        "script_content": script_content,
        "setup_content": SETUP_BIOENV_SH,
        "wsl_run_command": f'wsl bash "{win_to_wsl_path(run_sh_path)}"',
        "linux_run_command": "bash run_upstream_bsa.sh",
    }
