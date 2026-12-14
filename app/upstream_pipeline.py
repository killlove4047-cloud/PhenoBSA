"""Raw Data (FASTQ -> VCF) 上游处理引擎：FASTQ 原生体检、WSL2/Docker 检测、标准生信脚本生成与端到端调度。"""

from __future__ import annotations

import copy
from datetime import datetime
import gzip
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from typing import Any, Optional

# WSL2 环境探测线程安全缓存：仅缓存已确认就绪（can_run_wsl=True）的结果，避免空闲休眠冷启动误报
_UPSTREAM_ENV_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_UPSTREAM_ENV_LOCK = threading.Lock()
_UPSTREAM_ENV_READY_TTL_SEC = 600.0


def invalidate_upstream_env_cache(conda_env: Optional[str] = None) -> None:
    """清除已缓存的 WSL2 上游环境探测结果。"""
    with _UPSTREAM_ENV_LOCK:
        if conda_env:
            _UPSTREAM_ENV_CACHE.pop(conda_env, None)
        else:
            _UPSTREAM_ENV_CACHE.clear()

# 常见 Illumina / MGI 接头核心片段（用于快速抽检 Raw Data 接头残留）
_ADAPTER_MOTIFS = (
    "AGATCGGAAGAGC",      # Illumina TruSeq / Universal
    "CTGTCTCTTATACAC",    # Nextera Transposase
    "AAGTCGGAGGCCAAGC",   # BGI / MGI DNBSEQ
)


def _get_fixed_windows_drives(include_removable: bool = False) -> list[tuple[str, int]]:
    """枚举本机 Windows 固定硬盘（可选含大容量外置盘）分区及剩余字节数 [(drive_root, free_bytes), ...]。"""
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
            # DRIVE_REMOVABLE = 2, DRIVE_FIXED = 3
            dtype = ctypes.windll.kernel32.GetDriveTypeW(root)
            if dtype != 3 and not (include_removable and dtype == 2):
                continue
            try:
                usage = shutil.disk_usage(root)
                if dtype == 2 and usage.total < 8 * (1024 ** 3):
                    continue
                drives.append((root, int(usage.free)))
            except OSError:
                continue
    except Exception:
        pass
    return drives


def normalize_drive_letter(raw: Optional[str]) -> Optional[str]:
    """规范化用户指定的 Windows 盘符（如 'f', 'F:', 'F:\\' -> 'F:'）；'auto' 或空值返回 None。"""
    s = (raw or "").strip().strip('"').strip("'")
    if not s or s.lower() == "auto":
        return None
    m = re.match(r"^([A-Za-z]):?[\\/]?$", s)
    if m:
        return f"{m.group(1).upper()}:"
    return None


def list_available_work_drives(default_work_dir: str = "") -> dict[str, Any]:
    """列出本机所有可用于存放上游大文件（BAM / 排序缓存）的可用硬盘分区，并标明自动默认盘符。"""
    drives_info: list[dict[str, Any]] = []
    def_drv = os.path.splitdrive(os.path.abspath(default_work_dir))[0].upper() if default_work_dir else ""
    if sys.platform != "win32":
        try:
            u = shutil.disk_usage(default_work_dir or "/")
            drives_info.append({
                "drive": "/",
                "root": "/",
                "total_gb": round(u.total / (1024 ** 3), 1),
                "free_gb": round(u.free / (1024 ** 3), 1),
                "used_pct": round(((u.total - u.free) / u.total * 100.0), 1) if u.total else 0.0,
                "is_system": True,
                "is_removable": False,
                "is_app_drive": True,
                "recommended": True,
            })
        except OSError:
            pass
        return {
            "drives": drives_info,
            "auto_default_drive": "/",
            "auto_default_free_gb": drives_info[0]["free_gb"] if drives_info else 0.0,
            "app_drive": "/",
        }

    try:
        import ctypes
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for idx in range(26):
            if not (bitmask & (1 << idx)):
                continue
            letter = chr(ord("A") + idx)
            drv = f"{letter}:"
            root = f"{letter}:\\"
            dtype = ctypes.windll.kernel32.GetDriveTypeW(root)
            if dtype not in (2, 3):
                continue
            try:
                u = shutil.disk_usage(root)
                # 忽略极小的 U 盘 (< 8 GB)
                if dtype == 2 and u.total < 8 * (1024 ** 3):
                    continue
            except OSError:
                continue
            total_gb = round(u.total / (1024 ** 3), 1)
            free_gb = round(u.free / (1024 ** 3), 1)
            used_pct = round(((u.total - u.free) / u.total * 100.0), 1) if u.total else 0.0
            drives_info.append({
                "drive": drv,
                "root": root,
                "total_gb": total_gb,
                "free_gb": free_gb,
                "used_pct": used_pct,
                "is_system": drv == "C:",
                "is_removable": dtype == 2,
                "is_app_drive": drv == def_drv,
                "recommended": False,
            })
    except Exception:
        pass

    # 决定“自动选择”时的默认盘符：优先最大剩余空间的非系统固定盘，其次最大空间任意盘
    non_sys = [d for d in drives_info if not d["is_system"] and not d["is_removable"]]
    if not non_sys:
        non_sys = [d for d in drives_info if not d["is_system"]]
    best = max(non_sys, key=lambda d: d["free_gb"]) if non_sys else (max(drives_info, key=lambda d: d["free_gb"]) if drives_info else None)
    if best:
        best["recommended"] = True

    # 排序：推荐盘最前 → 其他非 C 盘按剩余空间降序 → C 盘最后
    drives_info.sort(key=lambda d: (0 if d["recommended"] else (2 if d["is_system"] else 1), -d["free_gb"]))
    return {
        "drives": drives_info,
        "auto_default_drive": best["drive"] if best else (def_drv or "C:"),
        "auto_default_free_gb": best["free_gb"] if best else 0.0,
        "app_drive": def_drv or "C:",
    }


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
    """判断 WSL2 宿主机分区是否有充足余量在 Linux 原生 ext4 (/tmp) 中暂存两个样本的排序临时块。"""
    def _pair_gb(paths: list[str]) -> float:
        tot = 0
        for p in paths:
            if p and os.path.isfile(p):
                try:
                    tot += os.path.getsize(p)
                except OSError:
                    pass
        return tot / (1024 ** 3)

    total_sample_gb = _pair_gb(sample1_paths) + _pair_gb(sample2_paths)
    # 并行时两份临时文件可能并存。按输入总大小保守预留空间，另给宿主系统留 15 GiB。
    need_gb = max(20.0, total_sample_gb * 2.5 + 15.0)
    drv, free_gb = detect_wsl_host_drive_free_gb(distro=distro)
    if free_gb >= need_gb:
        return True, (
            f"[多核极速加速] 检测到 WSL2 宿主机 {drv} 盘剩余 {free_gb:.1f} GB（预计安全余量 {need_gb:.0f} GB），"
            "将复核 Linux /tmp 可用空间后选择排序目录。"
        )
    return False, (
        f"[空间保护] WSL2 宿主机 {drv} 盘剩余 {free_gb:.1f} GB（低于安全阈值 {need_gb:.0f} GB），"
        "排序临时块保留在数据工作盘以策安全。"
    )


def choose_upstream_work_dir(
    default_work_dir: str,
    job_id: str,
    hint_paths: Optional[list[str]] = None,
    preferred_drive: Optional[str] = None,
) -> tuple[str, Optional[str]]:
    """
    智能选择上游大文件比对/排序工作目录（支持用户手动指定盘符，默认严防撑爆 C 盘）：
    - 若用户显式指定了有效盘符（如 'D:' / 'F:'），则优先使用 `<Drive>:\\MutMapStudio_Work\\<job_id>` 并报告剩余空间；
    - 否则（留空或 'auto'）：估算所需临时空间 max(60 GB, 输入 FASTQ 总体积 × 2.5)，
      自动切到剩余空间充足的非 C 盘（优先选择输入 FASTQ 所在大空间数据盘），规避中文路径与 C 盘爆盘风险。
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
    safe_jid = re.sub(r"[^A-Za-z0-9._-]+", "_", job_id or "run")

    # 0. 若用户手动指定了可用盘符（非 auto），优先尊重用户指定
    req_drv = normalize_drive_letter(preferred_drive)
    if req_drv:
        req_root = req_drv + "\\"
        if os.path.isdir(req_root):
            try:
                req_free = int(shutil.disk_usage(req_root).free)
            except OSError:
                req_free = 0
            chosen = os.path.join(req_root, "MutMapStudio_Work", safe_jid)
            req_free_gb = req_free / (1024 ** 3)
            need_gb = required_bytes / (1024 ** 3)
            if req_free < required_bytes:
                notice = (
                    f"[工作盘指定 · 空间提醒] 已按您指定将上游大文件工作目录设为 {chosen}（{req_drv} 剩余 {req_free_gb:.1f} GB，"
                    f"低于推荐安全余量 {need_gb:.0f} GB，请留意磁盘剩余空间）；完成后将自动回传标准 VCF！"
                )
            else:
                notice = (
                    f"[工作盘指定] 已按您指定将上游大文件工作目录设为 {chosen}（{req_drv} 剩余 {req_free_gb:.1f} GB），"
                    "完成后将自动把标准 VCF 回传到任务目录！"
                )
            return chosen, notice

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
    filename = p.replace("\\", "/").rsplit("/", 1)[-1]
    if prefix:
        return f"{prefix}/{filename}"
    if re.match(r"^[A-Za-z]:[\\/]", p):
        return f"./data/{filename}"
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


_EXCLUDED_WSL_DISTRO_PREFIXES = (
    "docker-desktop",
    "rancher-desktop",
    "podman-machine",
    "k3d-",
    "minikube",
)


def is_usable_wsl_distro(name: str) -> bool:
    """判断 WSL 发行版名称是否为用户可用 Linux 系统（排除 docker-desktop 等容器内部发行版）。"""
    clean = (name or "").strip().replace("\x00", "").replace("\ufeff", "").strip()
    if not clean:
        return False
    low = clean.lower()
    if any(low.startswith(p) for p in ("windows", "适用于", "the windows subsystem", "wsl")):
        return False
    if any(low.startswith(p) for p in _EXCLUDED_WSL_DISTRO_PREFIXES):
        return False
    return True


def filter_usable_wsl_distros(names: list[str]) -> list[str]:
    """过滤非用户态容器 WSL 发行版并优先排序 Ubuntu / Debian。"""
    usable: list[str] = []
    seen: set[str] = set()
    for raw in names or []:
        clean = (raw or "").strip().replace("\x00", "").replace("\ufeff", "").strip()
        if not is_usable_wsl_distro(clean):
            continue
        low = clean.lower()
        if low in seen:
            continue
        seen.add(low)
        usable.append(clean)

    def _prio(n: str) -> tuple[int, str]:
        l = n.lower()
        if l == "ubuntu":
            return (0, l)
        if l.startswith("ubuntu"):
            return (1, l)
        if l.startswith("debian"):
            return (2, l)
        return (3, l)

    usable.sort(key=_prio)
    return usable


def _probe_wsl_distros(
    wsl_exe: str,
    creationflags: int,
    max_attempts: int = 3,
    timeout_sec: int = 20,
) -> list[str]:
    """枚举本机已安装的用户态 WSL2 发行版（自动过滤 docker-desktop 等容器发行版，并容忍冷启动抖动）。"""
    skip_prefixes = ("windows", "适用于", "the windows subsystem", "wsl")
    for attempt in range(1, max(1, max_attempts) + 1):
        try:
            proc = subprocess.run(
                [wsl_exe, "-l", "-q"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout_sec,
                creationflags=creationflags,
            )
            txt = _decode_wsl_output(proc.stdout)
            if proc.returncode == 0 and "wsl.exe" not in txt.lower():
                raw_found: list[str] = []
                for line in txt.splitlines():
                    name = line.strip().replace("\x00", "").replace("\ufeff", "").strip()
                    if not name:
                        continue
                    low = name.lower()
                    if any(low.startswith(p) for p in skip_prefixes):
                        continue
                    raw_found.append(name)
                usable = filter_usable_wsl_distros(raw_found)
                if usable:
                    return usable
                if raw_found:
                    return []
        except subprocess.TimeoutExpired:
            pass
        except Exception:
            pass
        if attempt < max_attempts:
            time.sleep(1.5)
    return []


def _probe_wsl_tools(
    wsl_exe: str,
    distro: str,
    probe_script: bytes,
    creationflags: int,
    max_attempts: int = 3,
    timeout_sec: int = 45,
) -> tuple[dict[str, bool], int]:
    """在指定 WSL2 发行版内探测生信工具链；若首次撞上虚拟机休眠冷启动，自动唤醒并重试。"""
    base_keys = ("fastp", "minibwa", "bwa-mem2", "bwa", "samtools", "bcftools", "tabix", "mutmap")
    attempts_used = 0
    for attempt in range(1, max(1, max_attempts) + 1):
        attempts_used = attempt
        tools_status = {k: False for k in base_keys}
        try:
            p2 = subprocess.run(
                [wsl_exe, "-d", distro, "--", "bash", "-s"],
                input=probe_script,
                capture_output=True,
                timeout=timeout_sec,
                creationflags=creationflags,
            )
            out_txt = _decode_wsl_output(p2.stdout)
            parsed_any = False
            for line in out_txt.splitlines():
                s = line.strip()
                if s.startswith("OK:"):
                    parsed_any = True
                    tname = s[3:].strip()
                    if tname in tools_status:
                        tools_status[tname] = True
                elif s.startswith("NO:"):
                    parsed_any = True
            has_aligner = tools_status["minibwa"] or tools_status["bwa-mem2"] or tools_status["bwa"]
            if has_aligner and tools_status["samtools"] and tools_status["bcftools"] and tools_status["tabix"]:
                return tools_status, attempts_used
            # 若脚本已正常跑完并明确返回 OK:/NO:，且仅缺部分工具（非冷启动中断），直接返回无需重复等待
            if p2.returncode == 0 and parsed_any:
                return tools_status, attempts_used
        except subprocess.TimeoutExpired:
            pass
        except Exception:
            pass

        if attempt < max_attempts:
            # 轻量化唤醒 WSL2 虚拟机后再重试，避免首次冷启动失败导致前端误报
            try:
                subprocess.run(
                    [wsl_exe, "-d", distro, "--", "true"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=20,
                    creationflags=creationflags,
                )
            except Exception:
                pass
            time.sleep(1.5)

    return {k: False for k in base_keys}, attempts_used


def detect_upstream_env(
    conda_env: str = "mutmap",
    force_refresh: bool = False,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """检测本机 Windows 的 WSL2 发行版、生信工具链与 Docker 就绪状态（内置冷启动自动重试与就绪态缓存）。"""
    now = time.monotonic()
    if not force_refresh:
        with _UPSTREAM_ENV_LOCK:
            cached = _UPSTREAM_ENV_CACHE.get(conda_env)
            if cached and (now - cached[0]) < _UPSTREAM_ENV_READY_TTL_SEC and cached[1].get("can_run_wsl"):
                res_copy = copy.deepcopy(cached[1])
                res_copy["cached"] = True
                return res_copy

    # 串行化冷启动探测，避免并发请求同时冲击正在唤醒的 WSL2 虚拟机
    with _UPSTREAM_ENV_LOCK:
        if not force_refresh:
            cached = _UPSTREAM_ENV_CACHE.get(conda_env)
            if cached and (time.monotonic() - cached[0]) < _UPSTREAM_ENV_READY_TTL_SEC and cached[1].get("can_run_wsl"):
                res_copy = copy.deepcopy(cached[1])
                res_copy["cached"] = True
                return res_copy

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
        probe_attempts = 0

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if wsl_exe and sys.platform == "win32":
            distros = _probe_wsl_distros(
                wsl_exe=wsl_exe,
                creationflags=creationflags,
                max_attempts=max_attempts,
                timeout_sec=20,
            )

        if distros:
            wsl_ready = True
            default_distro = distros[0]
            # 探测默认 WSL 发行版中的生信工具（通过 bash -s 标准输入传脚本，彻底避免 Windows/WSL 引号转义死锁）
            env_q = shlex.quote(conda_env)
            probe_script = (
                'export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"\n'
                f'env_name={env_q}\n'
                'for b in "$HOME/miniforge3/envs/$env_name/bin" "$HOME/miniconda3/envs/$env_name/bin" '
                '"$HOME/mambaforge/envs/$env_name/bin" "$HOME/anaconda3/envs/$env_name/bin"; do\n'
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
            tools_status, probe_attempts = _probe_wsl_tools(
                wsl_exe=wsl_exe,
                distro=default_distro,
                probe_script=probe_script,
                creationflags=creationflags,
                max_attempts=max_attempts,
                timeout_sec=45,
            )

        has_aligner = tools_status["minibwa"] or tools_status["bwa-mem2"] or tools_status["bwa"]
        can_run_wsl = wsl_ready and has_aligner and tools_status["samtools"] and tools_status["bcftools"] and tools_status["tabix"]

        result: dict[str, Any] = {
            "has_wsl_binary": bool(wsl_exe),
            "wsl_distros": distros,
            "default_distro": default_distro,
            "wsl_ready": wsl_ready,
            "docker_available": bool(docker_exe),
            "conda_env": conda_env,
            "tools": tools_status,
            "can_run_wsl": can_run_wsl,
            "cached": False,
            "probe_attempts": probe_attempts,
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
        # 仅在确认完整就绪时写入缓存；未就绪或瞬态异常绝不缓存，确保随时可重新唤醒
        if can_run_wsl:
            _UPSTREAM_ENV_CACHE[conda_env] = (time.monotonic(), copy.deepcopy(result))
        else:
            _UPSTREAM_ENV_CACHE.pop(conda_env, None)
        return result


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
                "detail": "序列质量与去接头状态达标，可直接跳过 fastp 极速进入基因组比对！",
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
set -E

# ==============================================================================
# MutMap Studio · 上游生信工具链一键配置脚本（适用于 Linux 服务器 / WSL2 Ubuntu）
# 安装：fastp, minibwa, bwa-mem2, bwa, samtools, bcftools, htslib
# ==============================================================================

# 隔离宿主机 Windows PATH 污染，避免非交互式 WSL 下调用到 Windows 版 conda/curl/tar
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL="${LC_ALL:-C.UTF-8}"

ENV_NAME="${1:-mutmap}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONDA_ROOT=""
SOLVER_BIN=""

trap 'rc=$?; echo "[ERROR] setup_bioenv.sh line ${BASH_LINENO[0]:-?} failed (rc=$rc): ${BASH_COMMAND} | CONDA_ROOT=${CONDA_ROOT:-none} | PATH=$PATH" >&2; exit "$rc"' ERR

echo "[1/3] 检查基础工具与 Conda / Mamba..."
missing_sys=()
for sys_cmd in curl bzip2 tar; do
    command -v "$sys_cmd" >/dev/null 2>&1 || missing_sys+=("$sys_cmd")
done
if [ "${#missing_sys[@]}" -gt 0 ]; then
    if command -v apt-get >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            DEBIAN_FRONTEND=noninteractive apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates bzip2 tar >/dev/null
        elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
            sudo -n env DEBIAN_FRONTEND=noninteractive apt-get update -qq && sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates bzip2 tar >/dev/null
        else
            echo "[ERROR] 缺少基础系统工具: ${missing_sys[*]}，且当前无免密 apt-get 权限。" >&2
            exit 127
        fi
    else
        echo "[ERROR] 缺少基础系统工具: ${missing_sys[*]}。" >&2
        exit 127
    fi
fi

download_file() {
    local url="$1" dest="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$url" -o "$dest"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$dest" "$url"
    else
        echo "[ERROR] 缺少 curl 与 wget，无法下载 $url" >&2
        return 127
    fi
}

find_linux_conda() {
    local cand
    for cand in "$HOME/miniforge3" "$HOME/miniconda3" "$HOME/mambaforge" "$HOME/anaconda3" "/opt/conda" "/root/miniforge3"; do
        if [ -x "$cand/bin/conda" ]; then
            printf '%s\\n' "$cand"
            return 0
        fi
    done
    return 1
}

CONDA_ROOT="$(find_linux_conda || true)"

if [ -z "$CONDA_ROOT" ]; then
    echo "未检测到 Conda，正在自动安装轻量 Miniforge3 到 $HOME/miniforge3 ..."
    if [ -n "${MINIFORGE_CACHE_SH:-}" ] && [ -s "$MINIFORGE_CACHE_SH" ]; then
        echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        bash "$MINIFORGE_CACHE_SH" -b -u -p "$HOME/miniforge3"
    elif [ -s "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" ]; then
        echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        bash "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" -b -u -p "$HOME/miniforge3"
    else
        download_file "https://mirrors.tuna.tsinghua.edu.cn/github-release/conda-forge/miniforge/LatestRelease/Miniforge3-Linux-x86_64.sh" /tmp/miniforge.sh \\
            || download_file "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh" /tmp/miniforge.sh
        bash /tmp/miniforge.sh -b -u -p "$HOME/miniforge3"
        rm -f /tmp/miniforge.sh
    fi
    CONDA_ROOT="$HOME/miniforge3"
fi

if [ ! -x "$CONDA_ROOT/bin/conda" ]; then
    echo "[ERROR] Miniforge3/Conda 安装不完整：未找到可执行文件 $CONDA_ROOT/bin/conda" >&2
    exit 127
fi

export PATH="$CONDA_ROOT/bin:$CONDA_ROOT/condabin:$PATH"
[ -f "$CONDA_ROOT/etc/profile.d/conda.sh" ] && source "$CONDA_ROOT/etc/profile.d/conda.sh"
[ -f "$CONDA_ROOT/etc/profile.d/mamba.sh" ] && source "$CONDA_ROOT/etc/profile.d/mamba.sh"

if [ -x "$CONDA_ROOT/bin/mamba" ]; then
    SOLVER_BIN="$CONDA_ROOT/bin/mamba"
else
    SOLVER_BIN="$CONDA_ROOT/bin/conda"
fi

# 若国内清华镜像可达且尚未配置自定义源，则启用清华 conda-forge / bioconda 加速
if [ ! -f "$HOME/.condarc" ] && command -v curl >/dev/null 2>&1 && curl -fsSLI --max-time 4 "https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/bioconda/linux-64/repodata.json" >/dev/null 2>&1; then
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
"$SOLVER_BIN" env create -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME" \\
    || "$SOLVER_BIN" env update -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME"

echo "[3/3] 验证核心上游工具版本..."
export PATH="$CONDA_ROOT/envs/$ENV_NAME/bin:$PATH"
conda activate "$ENV_NAME" >/dev/null 2>&1 || true
fastp --version
samtools --version | head -n 1
bcftools --version | head -n 1
command -v tabix
command -v minibwa || command -v bwa-mem2 || command -v bwa

echo ""
echo "[完成] 上游环境 $ENV_NAME 已就绪！现在可在 MutMap Studio 点击「重新检测环境」并一键端到端运行。"
"""


def _parse_run_script_vars(script_path: str) -> dict[str, str]:
    """从历史 run_upstream_bsa.sh 中提取 S1_R1 / S2_R1 / REF_FASTA 等原始路径。"""
    vals: dict[str, str] = {}
    if not script_path or not os.path.isfile(script_path):
        return vals
    try:
        with open(script_path, "r", encoding="utf-8", errors="ignore") as fh:
            for idx, ln in enumerate(fh):
                if idx > 80:
                    break
                m = re.match(r'^(S1_R1|S2_R1|REF_FASTA|S1_NAME|S2_NAME)="([^"]*)"', ln.strip())
                if m:
                    vals[m.group(1)] = m.group(2)
    except Exception:
        pass
    return vals


def _parse_audit_metadata(audit_path: str) -> dict[str, Any]:
    """从 qc/input_fastq_audit.txt 解析参考基因组、样本路径及唯一 FASTQ 材料名列表。"""
    info: dict[str, Any] = {"ref_name": "", "s1_r1": "", "s2_r1": "", "fq_tokens": []}
    if not audit_path or not os.path.isfile(audit_path):
        return info
    fq_seen: set[str] = set()
    try:
        with open(audit_path, "r", encoding="utf-8", errors="ignore") as af:
            for ln in af:
                s = ln.strip()
                if not s:
                    continue
                if s.startswith("Sample1Name:"):
                    m1 = re.search(r"Sample1R1:\s*(\S+)", s)
                    if m1 and m1.group(1) != "none":
                        info["s1_r1"] = m1.group(1)
                    continue
                if s.startswith("Sample2Name:"):
                    m2 = re.search(r"Sample2R1:\s*(\S+)", s)
                    if m2 and m2.group(1) != "none":
                        info["s2_r1"] = m2.group(1)
                    continue
                if s.startswith("RefFasta:"):
                    rf = s.split(":", 1)[1].strip()
                    if rf:
                        info["ref_name"] = _any_basename(rf)
                    continue
                tok = s.split()[-1]
                low_tok = tok.lower()
                if low_tok.endswith((".fa", ".fasta", ".fna")):
                    if not info["ref_name"]:
                        info["ref_name"] = _any_basename(tok)
                elif re.search(r"\.(?:fastq|fq)(?:\.(?:gz|bgz))?$", low_tok):
                    clean_tok = _extract_clean_sample_token(tok)
                    if clean_tok and clean_tok.lower() not in fq_seen:
                        fq_seen.add(clean_tok.lower())
                        info["fq_tokens"].append(clean_tok)
    except Exception:
        pass
    return info


def discover_reusable_wt_bams(runs_dir: str, max_items: int = 10) -> list[dict[str, Any]]:
    """自动扫描本机历史任务与工作盘中已比对去重完成的野生型 BAM 文件，供用户一键复用。"""
    import glob as _glob
    import json as _json

    search_roots: list[str] = []
    if runs_dir and os.path.isdir(runs_dir):
        search_roots.append(runs_dir)

    # 扫描所有本地固定盘的 MutMapStudio_Work / PhenoBSA_Work 缓存目录
    if sys.platform == "win32":
        import string as _string
        for drv in _string.ascii_uppercase:
            for folder in ("PhenoBSA_Work", "MutMapStudio_Work"):
                cand = f"{drv}:\\{folder}"
                if os.path.isdir(cand):
                    search_roots.append(cand)

    # 读取 jobs.json 以便把 job_id 关联到可读任务名、参考基因组与样本名
    job_meta: dict[str, dict[str, Any]] = {}
    jobs_json = os.path.join(runs_dir, "jobs.json") if runs_dir else ""
    if jobs_json and os.path.isfile(jobs_json):
        try:
            with open(jobs_json, "r", encoding="utf-8") as fh:
                jlist = _json.load(fh)
            if isinstance(jlist, list):
                for j in jlist:
                    if isinstance(j, dict) and j.get("id"):
                        job_meta[str(j["id"])] = j
        except Exception:
            pass

    found: list[dict[str, Any]] = []
    seen_norm: set[str] = set()

    def _inspect_bam(bam_path: str, job_id_hint: str = "") -> None:
        nk = os.path.normcase(os.path.realpath(bam_path))
        if nk in seen_norm:
            return
        try:
            sz = os.path.getsize(bam_path)
            if sz < 1024:
                return
            mtime = os.path.getmtime(bam_path)
        except OSError:
            return
        seen_norm.add(nk)

        bn = os.path.basename(bam_path)
        low = bn.lower()
        if low.endswith(".reused.bam"):
            return
        sem_sample, sem_ref, sem_role = _parse_semantic_bam_filename(bn)
        # 跳过明显的突变体混池 BAM，避免在野生型复选卡槽中误导用户
        if any(k in low for k in ("mutant", "mut_bulk", "mutbulk", "f2_mut")) and not any(
            k in low for k in ("cultivar", "wt_bulk", "wildtype")
        ):
            return
        is_s2_material = sem_role == "material" or "material" in low
        is_wt = any(k in low for k in ("cultivar", "wt", "wildtype", "parent", "control")) and "mutant" not in low

        # 从 jobs.json、run_upstream_bsa.sh 与 qc/input_fastq_audit.txt 提取参考基因组和真实材料名
        jinfo = job_meta.get(job_id_hint) or {}
        jcfg = jinfo.get("config") or {}
        ref_path = jcfg.get("ref_path") or ""
        ref_name = _any_basename(ref_path) if ref_path else ""

        work_root = os.path.dirname(os.path.dirname(bam_path))
        script_vars: dict[str, str] = {}
        for sc_cand in (
            os.path.join(runs_dir, job_id_hint, "upstream", "run_upstream_bsa.sh") if (runs_dir and job_id_hint) else "",
            os.path.join(os.path.dirname(work_root), "run_upstream_bsa.sh"),
        ):
            if sc_cand and os.path.isfile(sc_cand):
                script_vars = _parse_run_script_vars(sc_cand)
                if script_vars:
                    break

        audit_meta = _parse_audit_metadata(os.path.join(work_root, "qc", "input_fastq_audit.txt"))

        if not ref_name and sem_ref:
            ref_name = sem_ref
        if not ref_name and script_vars.get("REF_FASTA"):
            ref_name = _any_basename(script_vars["REF_FASTA"])
        if not ref_name and audit_meta.get("ref_name"):
            ref_name = audit_meta["ref_name"]

        wt_sample = sem_sample
        if not wt_sample:
            if is_s2_material:
                wt_sample = _extract_clean_sample_token(str(jcfg.get("sample2_r1") or ""))
            elif is_wt:
                wt_sample = _extract_clean_sample_token(str(jcfg.get("sample1_r1") or ""))
        if not wt_sample:
            if is_s2_material and script_vars.get("S2_R1"):
                wt_sample = _extract_clean_sample_token(script_vars["S2_R1"])
            elif is_wt and script_vars.get("S1_R1"):
                wt_sample = _extract_clean_sample_token(script_vars["S1_R1"])
        if not wt_sample:
            if is_s2_material and audit_meta.get("s2_r1"):
                wt_sample = _extract_clean_sample_token(audit_meta["s2_r1"])
            elif is_wt and audit_meta.get("s1_r1"):
                wt_sample = _extract_clean_sample_token(audit_meta["s1_r1"])
            elif len(audit_meta.get("fq_tokens") or []) == 1:
                wt_sample = audit_meta["fq_tokens"][0]

        if not wt_sample:
            if is_wt and "cultivar" in low:
                wt_sample = "cultivar"
            else:
                wt_sample = _extract_clean_sample_token(bn) or os.path.splitext(bn)[0]

        role_tag = "WT" if is_wt else ("Material" if is_s2_material else "BAM")
        mtime_label = datetime.fromtimestamp(mtime).strftime("%m-%d %H:%M")

        found.append({
            "path": os.path.abspath(bam_path),
            "filename": bn,
            "size_bytes": sz,
            "size_gb": round(sz / (1024 ** 3), 2),
            "has_bai": os.path.isfile(bam_path + ".bai") or os.path.isfile(bam_path[:-4] + ".bai") or os.path.isfile(bam_path + ".csi"),
            "is_wt_preferred": is_wt,
            "job_id": job_id_hint,
            "job_name": jinfo.get("name") or job_id_hint or bn,
            "wt_sample": wt_sample,
            "display_label": wt_sample,
            "role_tag": role_tag,
            "mtime_label": mtime_label,
            "needs_disambig": False,
            "ref_name": ref_name,
            "ref_path": ref_path if (ref_path and os.path.isfile(ref_path)) else "",
            "mtime": mtime,
        })

    for root in search_roots:
        for pat in (
            os.path.join(root, "*", "bam", "*.bam"),
            os.path.join(root, "*", "upstream", "work", "bam", "*.bam"),
        ):
            for bp in _glob.glob(pat):
                if bp.lower().endswith((".partial", ".partial.bam", ".tmp.bam", ".reused.bam")) or ".tmp_sort." in bp.lower():
                    continue
                # 提取 job_id 目录名
                rel_parts = os.path.relpath(bp, root).split(os.sep)
                jid = rel_parts[0] if rel_parts else ""
                _inspect_bam(bp, jid)

    # 优先展示野生型亲本 BAM，其次按修改时间倒序
    found.sort(key=lambda x: (0 if x["is_wt_preferred"] else 1, -x["mtime"]))
    selected = found[:max_items]
    key_counts: dict[tuple[str, str], int] = {}
    for item in selected:
        k = (item["wt_sample"].lower(), item["ref_name"].lower())
        key_counts[k] = key_counts.get(k, 0) + 1
    for item in selected:
        k = (item["wt_sample"].lower(), item["ref_name"].lower())
        if key_counts.get(k, 0) > 1:
            item["needs_disambig"] = True
    return selected


def _any_basename(path: str) -> str:
    """跨 Windows/Linux 安全提取文件名（兼容含反斜杠的 Windows 盘符路径在 POSIX 下解析）。"""
    p = (path or "").strip().strip('"').strip("'").replace("\\", "/").rstrip("/")
    return p.rsplit("/", 1)[-1] if p else ""


def _sanitize_file_token(raw: str, max_len: int = 40) -> str:
    """将样本/基因组/自定义前缀清洗为跨 Windows/WSL 安全的文件名片段。"""
    s = (raw or "").strip()
    s = re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fa5]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("._-")
    return s[:max_len].strip("._-")


def _extract_clean_sample_token(path: str, max_len: int = 36) -> str:
    """从 FASTQ / BAM / FASTA 路径提取干净的材料名或参考名（自动剥离 _R1/_1/clean/fq.gz 等后缀）。"""
    bn = _any_basename(path)
    if not bn:
        return ""
    s = bn
    # 剥离压缩与生信文件扩展名
    for pat in (
        r"\.(?:fastq|fq|fasta|fa|fna|vcf|bam)(?:\.(?:gz|bgz))?$",
        r"\.(?:gz|bgz)$",
    ):
        s = re.sub(pat, "", s, flags=re.IGNORECASE)
    # 迭代剥离双端编号、测序泳道与质控状态后缀
    prev = None
    while prev != s:
        prev = s
        s = re.sub(
            r"(?:[._-](?:R?[12]|read[12]|pair[12]|clean|raw|trimmed|filtered|markdup|reused|sorted|L\d{3}|001))+$",
            "",
            s,
            flags=re.IGNORECASE,
        )
    return _sanitize_file_token(s, max_len=max_len)


def _parse_semantic_bam_filename(filename: str) -> tuple[str, str, str]:
    """从语义化 BAM 文件名（如 10079.NIP_MSU7.cultivar.markdup.bam）中提取 (材料名, 参考名, 角色)。"""
    stem = re.sub(r"\.bam$", "", _any_basename(filename), flags=re.IGNORECASE)
    stem = re.sub(r"(?:\.(?:markdup|reused|sorted))+$", "", stem, flags=re.IGNORECASE)
    parts = [p for p in stem.split(".") if p]
    known_roles = {"cultivar", "wt", "wt_bulk", "wildtype", "material", "mutant_bulk"}
    if len(parts) >= 3 and parts[-1].lower() in known_roles:
        return parts[0], ".".join(parts[1:-1]), parts[-1].lower()
    if len(parts) == 2 and parts[-1].lower() in known_roles:
        return parts[0], "", parts[-1].lower()
    return "", "", stem.lower()


def derive_bam_stem(sample_r1: str, ref_path: str, role_label: str) -> str:
    """为上游比对输出的 .markdup.bam 推导包含真实材料名与参考基因组的语义化前缀。"""
    sample_tok = _extract_clean_sample_token(sample_r1, max_len=36)
    ref_tok = _extract_clean_sample_token(ref_path, max_len=24)
    role = _sanitize_file_token(role_label, max_len=20) or "sample"
    if sample_tok and sample_tok.lower() != role.lower():
        if ref_tok and ref_tok.lower() not in (sample_tok.lower(), role.lower()):
            stem = f"{sample_tok}.{ref_tok}.{role}"
        else:
            stem = f"{sample_tok}.{role}"
    else:
        stem = role
    return _sanitize_file_token(stem, max_len=80) or role


def derive_vcf_filename(cfg: dict[str, Any]) -> str:
    """
    为上游比对检出的 VCF 生成有辨识度的安全文件名：
    1. 若用户填写了 vcf_name，则优先使用自定义名；
    2. 否则自动从待测材料 FASTQ、对照样本（或单样本参考基因组）推导，避免多材料全叫 mutmap_input.vcf.gz。
    """
    custom = (cfg.get("vcf_name") or "").strip()
    if custom:
        stem = re.sub(r"\.vcf(?:\.(?:gz|bgz))?$", "", custom, flags=re.IGNORECASE)
        stem = re.sub(r"\.(?:gz|bgz)$", "", stem, flags=re.IGNORECASE)
        clean = _sanitize_file_token(stem, max_len=80)
        if clean:
            return f"{clean}.vcf.gz"

    mut_tok = _extract_clean_sample_token(str(cfg.get("sample2_r1") or ""))
    ref_tok = _extract_clean_sample_token(str(cfg.get("ref_path") or ""), max_len=24)
    single_bulk = bool(cfg.get("single_bulk_vs_ref", False))

    if single_bulk:
        if mut_tok and ref_tok:
            stem = f"{mut_tok}_vs_{ref_tok}"
        else:
            stem = mut_tok or "mutmap_input"
    else:
        wt_src = str(cfg.get("wt_bam_path") or cfg.get("sample1_r1") or "")
        wt_tok = ""
        if wt_src.lower().endswith(".bam"):
            bam_sample, _, _ = _parse_semantic_bam_filename(_any_basename(wt_src))
            if bam_sample:
                wt_tok = _sanitize_file_token(bam_sample, max_len=36)
        if not wt_tok:
            wt_tok = _extract_clean_sample_token(wt_src)
        if mut_tok and wt_tok and mut_tok.lower() != wt_tok.lower():
            stem = f"{mut_tok}_vs_{wt_tok}" + (f".{ref_tok}" if ref_tok else "")
        elif mut_tok:
            stem = mut_tok + (f".{ref_tok}" if ref_tok else "")
        else:
            stem = "mutmap_input"

    stem = _sanitize_file_token(stem, max_len=84) or "mutmap_input"
    return f"{stem}.vcf.gz"


def get_vcf_archive_dir(runs_dir: str) -> str:
    """读取用户配置的上游 VCF 集中归档目录（默认 <runs_dir>/vcf_archive）。"""
    import json as _json

    cfg_p = os.path.join(runs_dir, "vcf_archive_config.json")
    if os.path.isfile(cfg_p):
        try:
            with open(cfg_p, "r", encoding="utf-8") as fh:
                saved = (str((_json.load(fh) or {}).get("archive_dir") or "")).strip()
            if saved:
                os.makedirs(saved, exist_ok=True)
                return os.path.abspath(saved)
        except Exception:
            pass
    default_dir = os.path.join(runs_dir, "vcf_archive")
    os.makedirs(default_dir, exist_ok=True)
    return os.path.abspath(default_dir)


def set_vcf_archive_dir(runs_dir: str, new_dir: str) -> str:
    """设置并持久化上游 VCF 集中归档目录。"""
    import json as _json

    clean = os.path.abspath((new_dir or "").strip().strip('"').strip("'"))
    if not clean:
        raise ValueError("VCF 归档目录路径不能为空。")
    os.makedirs(clean, exist_ok=True)
    os.makedirs(runs_dir, exist_ok=True)
    cfg_p = os.path.join(runs_dir, "vcf_archive_config.json")
    with open(cfg_p, "w", encoding="utf-8") as fh:
        _json.dump({"archive_dir": clean}, fh, ensure_ascii=False, indent=2)
    return clean


def archive_vcf_file(src_vcf: str, runs_dir: str, preferred_filename: Optional[str] = None) -> str:
    """将上游生成的 VCF 及索引(.tbi/.csi)集中归档到统一目录，重名时自动附加时间戳绝不覆盖旧材料。"""
    archive_dir = get_vcf_archive_dir(runs_dir)
    base = _any_basename(preferred_filename or src_vcf)
    if not base.lower().endswith(".vcf.gz"):
        base = _sanitize_file_token(re.sub(r"\.vcf(?:\.gz)?$", "", base, flags=re.I), max_len=84) + ".vcf.gz"
    dest = os.path.join(archive_dir, base)
    if os.path.exists(dest):
        try:
            if os.path.samefile(src_vcf, dest):
                return os.path.abspath(dest)
        except OSError:
            pass
        stem = re.sub(r"\.vcf\.gz$", "", base, flags=re.IGNORECASE)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cand = os.path.join(archive_dir, f"{stem}_{stamp}.vcf.gz")
        idx = 2
        while os.path.exists(cand):
            cand = os.path.join(archive_dir, f"{stem}_{stamp}_{idx}.vcf.gz")
            idx += 1
        dest = cand
    shutil.copy2(src_vcf, dest)
    for ext in (".tbi", ".csi"):
        if os.path.isfile(src_vcf + ext):
            shutil.copy2(src_vcf + ext, dest + ext)
    return os.path.abspath(dest)


def list_archived_vcfs(runs_dir: str) -> dict[str, Any]:
    """列出集中归档目录中保存的全部上游 VCF 文件。"""
    archive_dir = get_vcf_archive_dir(runs_dir)
    items: list[dict[str, Any]] = []
    try:
        for fn in os.listdir(archive_dir):
            if not fn.lower().endswith((".vcf.gz", ".vcf.bgz", ".vcf")):
                continue
            p = os.path.join(archive_dir, fn)
            if not os.path.isfile(p):
                continue
            st = os.stat(p)
            items.append({
                "filename": fn,
                "path": os.path.abspath(p),
                "size_mb": round(st.st_size / (1024 ** 2), 2),
                "has_index": os.path.isfile(p + ".tbi") or os.path.isfile(p + ".csi"),
                "mtime": st.st_mtime,
                "updated_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
    except OSError:
        pass
    items.sort(key=lambda x: -x["mtime"])
    return {"archive_dir": archive_dir, "count": len(items), "items": items}


def generate_upstream_bundle(
    out_script_dir: str,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """
    根据图形界面表单参数，生成标准化、可复现、带断点续跑的上游处理脚本包：
    - run_upstream_bsa.sh（支持标准双样本 FASTQ、⚡复用已有 WT BAM 跳过 WT 比对、🧪无亲本单混池 vs Reference）
    - setup_bioenv.sh（Conda/Miniforge 一键装环境脚本）
    - environment_upstream.yml
    """
    os.makedirs(out_script_dir, exist_ok=True)
    data_type = "clean" if str(cfg.get("data_type", "raw")).lower() == "clean" else "raw"
    target_env = cfg.get("target_env", "wsl")
    remote_prefix = cfg.get("remote_prefix", "")
    mode = cfg.get("mode", "mutmap")
    aligner = cfg.get("aligner", "minibwa")
    if aligner not in ("minibwa", "bwa-mem2", "bwa"):
        raise ValueError("未知比对器")
    threads = max(0, min(256, int(cfg.get("threads", 0))))
    sort_mem = str(cfg.get("sort_mem") or "auto").strip().upper()
    if not re.fullmatch(r"AUTO|[1-9][0-9]{0,5}[MG]", sort_mem):
        raise ValueError("排序内存请填写 auto、512M 或 2G 等正整数值。")
    use_native_fast_tmp = cfg.get("use_native_fast_tmp")
    if use_native_fast_tmp is None and target_env == "wsl":
        use_native_fast_tmp, _ = can_use_wsl_fast_tmp(
            [cfg.get("sample1_r1"), cfg.get("sample1_r2")],
            [cfg.get("sample2_r1"), cfg.get("sample2_r2")],
            distro=cfg.get("wsl_distro"),
        )
    run_fastp = data_type == "raw" if cfg.get("run_fastp") is None else bool(cfg["run_fastp"])
    keep_clean = bool(cfg.get("keep_clean_fastq", False)) and run_fastp
    parallel = bool(cfg.get("parallel_samples", True))
    min_mq = int(cfg.get("min_mq", 40))
    min_bq = int(cfg.get("min_bq", 18))
    adjust_mq = int(cfg.get("adjust_mq", 50))
    skip_indels = bool(cfg.get("skip_indels", False))
    fastp_strict_order = bool(cfg.get("fastp_strict_order", False))
    use_wsl_ref_cache = bool(cfg.get("use_wsl_ref_cache", target_env == "wsl")) and target_env == "wsl"
    conda_env = str(cfg.get("conda_env", "mutmap")).strip() or "mutmap"
    single_bulk_vs_ref = bool(cfg.get("single_bulk_vs_ref", False)) and mode in ("mutmap", "compare")
    raw_wt_bam = (cfg.get("wt_bam_path") or "").strip().strip('"').strip("'")
    reuse_wt_bam = bool(raw_wt_bam) and not single_bulk_vs_ref

    if mode == "mutmap_plus":
        s1_label, s2_label = "wt_bulk", "mutant_bulk"
    elif mode == "compare":
        s1_label, s2_label = "wildtype", "material"
    else:
        s1_label, s2_label = "cultivar", "mutant_bulk"

    ref_p = map_path_for_target(cfg["ref_path"], target_env, remote_prefix)
    s1_r1 = map_path_for_target(cfg.get("sample1_r1") or "", target_env, remote_prefix) if (not reuse_wt_bam and not single_bulk_vs_ref) else ""
    s1_r2 = map_path_for_target(cfg.get("sample1_r2") or "", target_env, remote_prefix) if (not reuse_wt_bam and not single_bulk_vs_ref) else ""
    s1_bam_mapped = map_path_for_target(raw_wt_bam, target_env, remote_prefix) if reuse_wt_bam else ""
    s2_r1 = map_path_for_target(cfg["sample2_r1"], target_env, remote_prefix)
    s2_r2 = map_path_for_target(cfg["sample2_r2"], target_env, remote_prefix)

    out_work_dir = cfg.get("out_dir") or os.path.join(out_script_dir, "upstream_output")
    out_work_mapped = map_path_for_target(out_work_dir, target_env, "" if target_env == "wsl" else "")
    if target_env == "linux_server":
        out_work_mapped = (cfg.get("remote_out_dir") or "./mutmap_upstream_out").strip()

    created_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if single_bulk_vs_ref and mode == "compare":
        mode_header = "单材料直比参考基因组 (Material vs Reference)"
    elif single_bulk_vs_ref:
        mode_header = "无亲本单混池 MutMap (Mutant Bulk vs Reference)"
    elif reuse_wt_bam:
        mode_header = "极速复用野生型 BAM + F2 突变池（跳过 WT 比对）"
    elif mode == "mutmap_plus":
        mode_header = "MutMap+ / QTL-seq (双混池)"
    elif mode == "compare":
        mode_header = "材料 vs 野生型比较基因组"
    else:
        mode_header = "标准 MutMap (亲本 vs 突变池)"

    if data_type == "clean" and not run_fastp:
        pipeline_title = "PhenoBSA · 标准化 BSA-seq Clean Data 直连比对流水线（跳过 fastp，支持断点续跑）"
        data_desc = "Clean Data（跳过 fastp 去接头，直连参考基因组比对）"
        step_total = 4
        s_idx, s_aln, s_call, s_done = "[1/4]", "[2/4]", "[3/4]", "[4/4]"
    elif data_type == "clean" and run_fastp:
        pipeline_title = "PhenoBSA · 标准化 BSA-seq Clean Data（含 fastp 复检清洗）流水线"
        data_desc = "Clean Data（已开启 fastp 复检清洗，确保彻底无接头与低质量末端）"
        step_total = 5
        s_idx, s_aln, s_call, s_done = "[1/5]", "[3/5]", "[4/5]", "[5/5]"
    else:
        pipeline_title = "PhenoBSA · 标准化 BSA-seq Raw Data 上游处理流水线（支持断点续跑）"
        data_desc = "Raw Data（原始下机双端 FASTQ，启用 fastp 自动去接头与滑窗质控）" if run_fastp else "Raw Data（已手动关闭 fastp，直连参考基因组比对）"
        step_total = 5 if run_fastp else 4
        s_idx = "[1/5]" if run_fastp else "[1/4]"
        s_aln = "[3/5]" if run_fastp else "[2/4]"
        s_call = "[4/5]" if run_fastp else "[3/4]"
        s_done = "[5/5]" if run_fastp else "[4/4]"

    # Single-pass substitution prevents reinterpreting token-like text inside filenames.
    def quoted(value: str) -> str:
        if any(ch in value for ch in ("\x00", "\r", "\n")):
            raise ValueError("文件路径或环境名包含无效换行符或空字符。")
        return '"' + re.sub(r'([\\"$`])', r'\\\1', value) + '"'

    vcf_filename = derive_vcf_filename(cfg)
    s1_bam_stem = (
        derive_bam_stem(str(cfg.get("sample1_r1") or ""), str(cfg.get("ref_path") or ""), s1_label)
        if (not reuse_wt_bam and not single_bulk_vs_ref)
        else s1_label
    )
    s2_bam_stem = derive_bam_stem(str(cfg.get("sample2_r1") or ""), str(cfg.get("ref_path") or ""), s2_label)
    config = {
        "DATA_TYPE": data_type, "SORT_MEM": sort_mem, "CONDA_ENV": conda_env,
        "USE_NATIVE_FAST_TMP": str(bool(use_native_fast_tmp)).lower(),
        "SINGLE_BULK_MODE": str(single_bulk_vs_ref).lower(),
        "RUN_FASTP": str(run_fastp).lower(), "KEEP_CLEAN": str(keep_clean).lower(),
        "FASTP_STRICT_ORDER": str(fastp_strict_order).lower(),
        "USE_WSL_REF_CACHE": str(use_wsl_ref_cache).lower(),
        "PARALLEL_SAMPLES": str(parallel).lower(), "ALIGNER": aligner,
        "REF_FASTA": ref_p, "S1_NAME": s1_label, "S1_BAM_STEM": s1_bam_stem, "S1_R1": s1_r1, "S1_R2": s1_r2,
        "S1_REUSED_BAM": s1_bam_mapped, "S2_NAME": s2_label, "S2_BAM_STEM": s2_bam_stem, "S2_R1": s2_r1,
        "S2_R2": s2_r2, "OUT_DIR": out_work_mapped, "VCF_FILENAME": vcf_filename,
    }
    settings = [f"{key}={quoted(value)}" for key, value in config.items()]
    settings.extend((f"REQ_THREADS={threads}", f"MIN_MQ={min_mq}", f"MIN_BQ={min_bq}",
                     f"ADJUST_MQ={adjust_mq}", "SKIP_INDELS=" + str(skip_indels).lower()))
    tokens = {
        "TITLE": pipeline_title, "CREATED": created_str, "DATA_DESC": data_desc,
        "MODE": mode_header, "CONFIG": "\n".join(settings),
        "STEP_INDEX": s_idx, "STEP_QC": f"[2/{step_total}]", "STEP_ALIGN": s_aln,
        "STEP_CALL": s_call, "STEP_DONE": s_done,
    }
    template = Path(__file__).with_name("upstream_fast.sh").read_text(encoding="utf-8")
    script_content = re.sub(r"@@@([A-Z_]+)@@@", lambda match: tokens[match[1]], template)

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

    expected_vcf_win = os.path.join(out_work_dir, "vcf", vcf_filename)
    return {
        "data_type": data_type,
        "run_fastp": run_fastp,
        "keep_clean_fastq": keep_clean,
        "parallel_samples": parallel,
        "vcf_filename": vcf_filename,
        "s1_bam_filename": f"{s1_bam_stem}.markdup.bam",
        "s2_bam_filename": f"{s2_bam_stem}.markdup.bam",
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
