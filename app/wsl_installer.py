r"""iPhone 级全自动 WSL2 + 上游生信工具链一键部署引擎（零命令行、自动选盘护 C 盘、重启自动续跑）。

设计原则（不给用户添任何麻烦）：
1. 智能磁盘选择：自动挑选剩余空间充裕的非 C 盘（如 D:\WSL\Ubuntu、E:\WSL\Ubuntu、F:\WSL\Ubuntu），绝不塞满 C 盘；
2. 本地缓存优先：优先复用同级目录 wsl_offline_cache\ 或 <盘>:\WSL\cache\ 预下载镜像，没有则自动走国内高速镜像（南大/清华）+ 官方源兜底断点续传；
3. 自动区分系统现状：
   - 若本机已启用 WSL2 与虚拟机平台：全程在后台静默自动完成 Ubuntu 24.04 导入、关闭 60s systemd 卡顿、安装 Miniforge3 与 fastp/minibwa/bwa-mem2/samtools/bcftools，完成后立刻绿灯解锁；
   - 若本机尚未开启 Windows WSL2 功能：自动拉起单次 Windows UAC 提权开启功能、注册一次性开机自动续跑（RunOnce）并同步预缓存镜像，用户只需重启电脑一次，登录后即自动续装完成并自动打开工作台！
"""

from __future__ import annotations

import os
import shutil
import shlex
import subprocess
import sys
import threading
import time
from typing import Any, Optional

from app.upstream_pipeline import (
    detect_upstream_env,
    filter_usable_wsl_distros,
    normalize_drive_letter,
    win_to_wsl_path,
)

SETUP_STAGES: list[dict[str, str]] = [
    {"id": "check", "label": "体检系统与选盘"},
    {"id": "ubuntu", "label": "部署 Ubuntu 系统"},
    {"id": "conda", "label": "安装轻量化 Conda"},
    {"id": "tools", "label": "安装生信工具链"},
    {"id": "verify", "label": "校验并绿灯解锁"},
]

UBUNTU_TAR_NAME = "ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz"
MINIFORGE_SH_NAME = "Miniforge3-Linux-x86_64.sh"
UBUNTU_MIRROR_URL = f"https://mirrors.nju.edu.cn/ubuntu-cloud-images/wsl/releases/24.04/current/{UBUNTU_TAR_NAME}"
UBUNTU_OFFICIAL_URL = f"https://cloud-images.ubuntu.com/wsl/releases/24.04/current/{UBUNTU_TAR_NAME}"
MINIFORGE_MIRROR_URL = f"https://mirrors.tuna.tsinghua.edu.cn/github-release/conda-forge/miniforge/LatestRelease/{MINIFORGE_SH_NAME}"
MINIFORGE_OFFICIAL_URL = f"https://github.com/conda-forge/miniforge/releases/latest/download/{MINIFORGE_SH_NAME}"


def choose_best_wsl_drive(drive_free_gb: Optional[dict[str, float]] = None) -> tuple[str, float]:
    """智能挑选最适合存放 WSL2 虚拟磁盘的盘符（优先选剩余 >= 15 GB 的非 C 盘，保护 C 盘空间）。"""
    if drive_free_gb is None:
        drive_free_gb = {}
        if sys.platform == "win32":
            for letter in "DEFGHIJKLMNOPQRSTUVWXYZC":
                root = f"{letter}:\\"
                if os.path.exists(root):
                    try:
                        usage = shutil.disk_usage(root)
                        drive_free_gb[letter] = round(usage.free / (1024 ** 3), 1)
                    except OSError:
                        pass

    if not drive_free_gb:
        return "C:", 0.0

    # 优先选择剩余 >= 15 GB 的非 C 盘（按剩余空间从大到小，若 D 盘已有 >= 20 GB 则优先 D 盘保持直观路径）
    non_c = [(k.upper(), float(v)) for k, v in drive_free_gb.items() if k.upper() != "C" and float(v) >= 15.0]
    if non_c:
        for k, v in non_c:
            if k == "D" and v >= 20.0:
                return "D:", v
        non_c.sort(key=lambda x: -x[1])
        return f"{non_c[0][0]}:", non_c[0][1]

    # 兜底选剩余空间最大的盘
    all_d = sorted([(k.upper(), float(v)) for k, v in drive_free_gb.items()], key=lambda x: -x[1])
    return f"{all_d[0][0]}:", all_d[0][1]


def find_cached_file(filename: str, min_bytes: int, extra_dirs: Optional[list[str]] = None) -> Optional[str]:
    """在便携包离线缓存目录及各盘 WSL\\cache 中查找已预下载的合法缓存文件。"""
    candidates: list[str] = []
    for d in extra_dirs or []:
        if d:
            candidates.append(os.path.join(d, filename))
    if sys.platform == "win32":
        for letter in "DEFGC":
            candidates.append(os.path.join(f"{letter}:\\", "WSL", "cache", filename))
    for p in candidates:
        try:
            if os.path.isfile(p) and os.path.getsize(p) >= min_bytes:
                return p
        except OSError:
            continue
    return None


def probe_windows_wsl_features() -> dict[str, Any]:
    """检测 Windows 的 WSL 与虚拟机平台可选功能是否已启用（无需管理员权限即可通过注册表/dism探测）。"""
    info = {
        "is_windows": sys.platform == "win32",
        "has_wsl_exe": bool(shutil.which("wsl")),
        "wsl_feature_enabled": False,
        "vmp_feature_enabled": False,
        "needs_enable_and_reboot": False,
    }
    if sys.platform != "win32":
        return info

    # 1. 先检查 wsl --status 是否已经正常可用（极快且无需管理员）
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if info["has_wsl_exe"]:
        try:
            p = subprocess.run(
                [shutil.which("wsl") or "wsl", "--status"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
                creationflags=creationflags,
            )
            if p.returncode == 0:
                info["wsl_feature_enabled"] = True
                info["vmp_feature_enabled"] = True
                return info
        except Exception:
            pass

    # 2. 尝试通过 PowerShell 查询可选功能状态（若当前已提权可精确判断）
    ps_cmd = (
        "$ErrorActionPreference='SilentlyContinue';"
        "$a=(Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Windows-Subsystem-Linux).State;"
        "$b=(Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform).State;"
        "Write-Output \"WSL=$a|VMP=$b\""
    )
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creationflags,
        )
        out = p.stdout or ""
        if "WSL=Enabled" in out:
            info["wsl_feature_enabled"] = True
        if "VMP=Enabled" in out:
            info["vmp_feature_enabled"] = True
    except Exception:
        pass

    info["needs_enable_and_reboot"] = not (info["wsl_feature_enabled"] and info["vmp_feature_enabled"])
    return info


def probe_bios_virtualization() -> dict[str, Any]:
    """前置检测主板 BIOS/UEFI 的 CPU 硬件虚拟化（Intel VT-x / AMD-V）是否已开启。

    注意：当 Windows 已启用 Hyper-V / VBS / WSL2 时，Win32_Processor.VirtualizationFirmwareEnabled
    可能返回 False，因此必须先判断 Win32_ComputerSystem.HypervisorPresent == True。
    若因权限或环境无法判定，返回 enabled=None（不误拦截）。
    """
    info: dict[str, Any] = {
        "is_windows": sys.platform == "win32",
        "checked": False,
        "enabled": None,
        "hypervisor_present": False,
        "cpu_vendor": "unknown",
        "is_uefi": None,
        "bios_option_hint": "Intel Virtualization Technology (VT-x) 或 AMD SVM Mode",
    }
    if sys.platform != "win32":
        return info

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ps_cmd = (
        "$ErrorActionPreference='SilentlyContinue';"
        "$cs = Get-CimInstance -ClassName Win32_ComputerSystem;"
        "$cpu = Get-CimInstance -ClassName Win32_Processor | Select-Object -First 1;"
        "$hv = $cs.HypervisorPresent;"
        "$vfe = $cpu.VirtualizationFirmwareEnabled;"
        "$mfr = $cpu.Manufacturer;"
        "$fw = $env:firmware_type;"
        "if (-not $fw) { try { $null = Confirm-SecureBootUEFI; $fw='UEFI' } catch { $fw='' } };"
        'Write-Output "HV=$hv|VFE=$vfe|MFR=$mfr|FW=$fw"'
    )
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creationflags,
        )
        out = (p.stdout or "").strip()
        kv: dict[str, str] = {}
        for part in out.split("|"):
            if "=" in part:
                k, v = part.split("=", 1)
                kv[k.strip().upper()] = v.strip()
        mfr_low = kv.get("MFR", "").lower()
        if "intel" in mfr_low:
            info["cpu_vendor"] = "intel"
            info["bios_option_hint"] = "Intel Virtualization Technology (VT-x)"
        elif "amd" in mfr_low:
            info["cpu_vendor"] = "amd"
            info["bios_option_hint"] = "SVM Mode (AMD-V)"

        fw_up = kv.get("FW", "").upper()
        if "UEFI" in fw_up:
            info["is_uefi"] = True
        elif "LEGACY" in fw_up or "BIOS" in fw_up:
            info["is_uefi"] = False

        hv_str = kv.get("HV", "").lower()
        vfe_str = kv.get("VFE", "").lower()
        if hv_str == "true":
            info["checked"] = True
            info["hypervisor_present"] = True
            info["enabled"] = True
        elif vfe_str == "true":
            info["checked"] = True
            info["enabled"] = True
        elif vfe_str == "false":
            info["checked"] = True
            info["enabled"] = False
    except Exception:
        pass
    return info


def reboot_to_uefi_bios(delay_seconds: int = 5) -> dict[str, Any]:
    """通过 Windows 管理员 UAC 授权调用 shutdown /r /fw，重启电脑并直接进入主板 UEFI/BIOS 设置界面。"""
    if sys.platform != "win32":
        raise RuntimeError("一键进入 UEFI/BIOS 仅支持 Windows 10 / 11 桌面系统。")
    bios = probe_bios_virtualization()
    if bios.get("is_uefi") is False:
        raise RuntimeError(
            "当前主板为传统 Legacy BIOS 模式，不支持从 Windows 一键直达 BIOS。"
            "请手动重启电脑，并在开机出现品牌 Logo 时连续按 F2 / Del / F10 进入 BIOS 开启虚拟化。"
        )
    sec = max(3, min(int(delay_seconds), 30))
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    uac_cmd = (
        "$ErrorActionPreference='Stop'; "
        "$p = Start-Process (Join-Path $env:SystemRoot 'System32\\shutdown.exe') -Verb RunAs -Wait -PassThru "
        f"-ArgumentList '/r','/fw','/t','{sec}'; "
        "exit $p.ExitCode"
    )
    p = subprocess.run(
        ["powershell", "-NoProfile", "-Command", uac_cmd],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=creationflags,
    )
    if p.returncode != 0:
        raise RuntimeError("未能获取管理员授权或主板不支持 /fw 快速引导，请手动重启并按 F2 / Del 进入 BIOS。")
    return {
        "ok": True,
        "delay_seconds": sec,
        "message": f"已获得授权！电脑将在 {sec} 秒后重启并自动进入 UEFI/BIOS 设置界面。",
    }


def build_elevated_enable_wsl_script(post_reboot_ps1: str, studio_exe: Optional[str] = None, language: str = "zh") -> str:
    """生成用于首次开启 WSL2 Windows 功能并写入开机自动续跑（RunOnce）的 PowerShell 脚本。"""
    ps1_esc = post_reboot_ps1.replace("'", "''")
    exe_arg = f" -AutoLaunchExe '{studio_exe.replace(chr(39), chr(39)*2)}'" if studio_exe else ""
    runonce_cmd = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{post_reboot_ps1}"{exe_arg}'
    runonce_esc = runonce_cmd.replace("'", "''")
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
        "Write-Host '正在为您开启 Windows WSL2 与虚拟机平台功能（无需手动敲命令）...' -ForegroundColor Cyan\n"
        "dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart | Out-Host\n"
        "dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart | Out-Host\n"
        "# 注册一次性开机自动续跑任务：电脑重启登录后自动装完 Ubuntu 与生信工具，并自动打开 MutMap Studio\n"
        "$runOnceKey = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\RunOnce'\n"
        "if (!(Test-Path $runOnceKey)) { New-Item -Path $runOnceKey -Force | Out-Null }\n"
        f"Set-ItemProperty -Path $runOnceKey -Name 'MutMapStudioWslSetup' -Value '{runonce_esc}'\n"
        f"Write-Host '已注册重启后自动续装脚本：{ps1_esc}' -ForegroundColor Green\n"
        "Write-Host '基础系统功能已开启！请重启一次电脑，重启后系统将全自动完成剩余配置。' -ForegroundColor Green\n"
    )
    if language == "en":
        script = script.replace("正在为您开启 Windows WSL2 与虚拟机平台功能（无需手动敲命令）...", "Enabling WSL2 and Virtual Machine Platform...")
        script = script.replace("已注册重启后自动续装脚本：", "Setup will resume after restart from ")
        script = script.replace("基础系统功能已开启！请重启一次电脑，重启后系统将全自动完成剩余配置。", "Features enabled. Restart once to resume setup.")
    return script


class WslAutoInstaller:
    """后台异步执行 iPhone 级「一键自动配置本机 FASTQ 分析环境」的状态管理器。"""

    def __init__(self, project_root: str, runs_dir: str):
        self.project_root = project_root
        self.runs_dir = runs_dir
        # A second start() can request the current status while holding this lock.
        self._lock = threading.RLock()
        self._running = False
        self._cancel_requested = False
        self._active_proc: Optional[subprocess.Popen] = None
        self._state: dict[str, Any] = {
            "state": "idle",  # idle | running | reboot_required | done | error | cancelled
            "stage": "check",
            "stage_label": "等待启动一键配置",
            "progress": 0,
            "target_dir": "",
            "message": "",
            "error": None,
            "needs_reboot": False,
            "stages": SETUP_STAGES,
            "stage_states": {s["id"]: "pending" for s in SETUP_STAGES},
            "logs": [],
            "started_at": None,
            "finished_at": None,
        }

    def _log(self, text: str) -> None:
        line = (text or "").rstrip()
        if not line:
            return
        with self._lock:
            logs = self._state["logs"]
            logs.append(line)
            if len(logs) > 250:
                del logs[: len(logs) - 250]

    def _set_stage(self, stage_id: str, progress: int, message: str) -> None:
        order = [s["id"] for s in SETUP_STAGES]
        with self._lock:
            self._state["stage"] = stage_id
            self._state["progress"] = max(0, min(100, int(progress)))
            self._state["message"] = message
            lbl = next((s["label"] for s in SETUP_STAGES if s["id"] == stage_id), stage_id)
            self._state["stage_label"] = lbl
            if stage_id in order:
                idx = order.index(stage_id)
                for i, sid in enumerate(order):
                    if i < idx:
                        self._state["stage_states"][sid] = "done"
                    elif i == idx:
                        self._state["stage_states"][sid] = "running"
                    else:
                        self._state["stage_states"][sid] = "pending"

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                **self._state,
                "stage_states": dict(self._state["stage_states"]),
                "logs": list(self._state["logs"][-80:]),
            }

    def start(self, conda_env: str = "mutmap", install_drive: Optional[str] = None) -> dict[str, Any]:
        with self._lock:
            if self._running:
                return self.get_status()
            self._running = True
            self._cancel_requested = False
            self._state.update({
                "state": "running",
                "stage": "check",
                "stage_label": "体检系统与选盘",
                "progress": 3,
                "message": "正在自动检测您的 Windows 系统功能与磁盘空间…",
                "error": None,
                "needs_reboot": False,
                "needs_bios_virt": False,
                "bios_virtualization": None,
                "stage_states": {s["id"]: ("running" if s["id"] == "check" else "pending") for s in SETUP_STAGES},
                "logs": ["[一键配置] 启动 iPhone 级全自动本机 FASTQ 分析环境部署…"],
                "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "finished_at": None,
            })

        t = threading.Thread(target=self._worker, args=(conda_env, install_drive), daemon=True)
        t.start()
        return self.get_status()

    def cancel(self) -> dict[str, Any]:
        with self._lock:
            self._cancel_requested = True
            proc = self._active_proc
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
            if self._running:
                self._state["state"] = "cancelled"
                self._state["message"] = "已安全中止自动配置（已下载缓存将保留，下次可断点续传）。"
                self._running = False
        return self.get_status()

    def _run_stream(self, cmd: list[str], input_bytes: Optional[bytes] = None) -> int:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        with self._lock:
            self._active_proc = proc

        if input_bytes is not None and proc.stdin is not None:
            try:
                proc.stdin.write(input_bytes)
                proc.stdin.close()
            except Exception:
                pass

        assert proc.stdout is not None
        for raw in proc.stdout:
            if self._cancel_requested:
                try:
                    proc.terminate()
                except Exception:
                    pass
                break
            if b"\x00" in raw:
                txt = raw.decode("utf-16-le", errors="replace").lstrip("\ufeff")
            else:
                txt = raw.decode("utf-8", errors="replace")
            for ln in txt.splitlines():
                clean = ln.strip()
                if clean:
                    self._log(clean)
        rc = proc.wait()
        with self._lock:
            self._active_proc = None
        return rc

    def _download_with_fallback(self, dest_path: str, urls: list[str], label: str, min_bytes: int) -> None:
        curl_exe = shutil.which("curl.exe") or shutil.which("curl")
        if not curl_exe:
            raise RuntimeError("系统缺少 curl.exe，无法自动下载环境包。")
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        last_rc = 1
        for idx, url in enumerate(urls):
            if self._cancel_requested:
                return
            src_tag = "国内高速镜像" if idx == 0 else "官方源回退"
            self._log(f"[下载] 正在通过{src_tag}获取 {label}（支持断点续传）…")
            rc = self._run_stream([curl_exe, "-fL", "-C", "-", "--retry", "3", "--connect-timeout", "20", "-sS", url, "-o", dest_path])
            last_rc = rc
            if rc == 0 and os.path.isfile(dest_path) and os.path.getsize(dest_path) >= min_bytes:
                self._log(f"[下载完成] {label} ({os.path.getsize(dest_path) / (1024*1024):.1f} MB)")
                return
        raise RuntimeError(f"下载 {label} 失败（退出码 {last_rc}），请检查网络连接后重试。")

    def _worker(self, conda_env: str, install_drive: Optional[str] = None) -> None:
        from app.ui_locale import read_language
        display_language = read_language(self.runs_dir) or "zh"
        try:
            if sys.platform != "win32":
                raise RuntimeError("自动 WSL2 配置仅适用于 Windows 10 / 11 桌面系统。")

            # Step 1: 体检现有环境与智能选盘
            self._set_stage("check", 8, "正在检测当前是否已有可用工具链与最充裕磁盘…")
            env_now = detect_upstream_env(conda_env=conda_env, force_refresh=True)
            if self._cancel_requested:
                return
            if env_now.get("can_run_wsl") and (env_now.get("tools") or {}).get("fastp"):
                self._finish_success(f"本机已就绪 WSL2 ({env_now.get('default_distro')}) 与完整生信工具链，无需重复安装！")
                return

            # 前置检测主板 BIOS/UEFI 硬件虚拟化是否已开启（避免装完系统组件后导入 Ubuntu 时才报错）
            self._set_stage("check", 10, "正在前置检测主板 BIOS/UEFI CPU 硬件虚拟化开关…")
            bios_info = probe_bios_virtualization()
            with self._lock:
                self._state["bios_virtualization"] = bios_info
            if self._cancel_requested:
                return
            if bios_info.get("enabled") is False and not env_now.get("can_run_wsl"):
                hint = bios_info.get("bios_option_hint") or "Intel Virtualization Technology (VT-x) 或 AMD SVM Mode"
                self._log(f"[前置检测拦截] 检测到主板 BIOS 硬件虚拟化尚未开启（建议开启项：{hint}）。")
                with self._lock:
                    self._running = False
                    self._state["state"] = "bios_required"
                    self._state["needs_bios_virt"] = True
                    self._state["progress"] = 10
                    self._state["stage_states"]["check"] = "failed"
                    self._state["message"] = (
                        f"检测到本机主板 BIOS/UEFI 尚未开启 CPU 硬件虚拟化（{hint}）。"
                        "Windows 软件无法直接修改主板固件开关：请点击下方「重启并直接进入 UEFI/BIOS 设置」按钮，"
                        f"找到并开启 {hint}（设为 Enabled）后按 F10 保存退出，回到桌面后再次点击「一键自动配置」即可完成安装。"
                    )
                    self._state["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                return
            elif bios_info.get("enabled") is True:
                self._log("[前置检测通过] CPU 硬件虚拟化已开启（BIOS/UEFI 正常）。")
            else:
                self._log("[前置检测] 暂无法直接读取固件虚拟化标志，继续常规配置流程。")

            best_drive, free_gb = None, 0.0
            manual = normalize_drive_letter(install_drive)
            if manual and os.path.isdir(manual + "\\"):
                try:
                    free_gb = round(shutil.disk_usage(manual + "\\").free / (1024 ** 3), 1)
                    best_drive = manual
                except OSError:
                    best_drive = None
            manual_picked = best_drive is not None
            if best_drive is None:
                best_drive, free_gb = choose_best_wsl_drive()
            wsl_root = os.path.join(best_drive + "\\", "WSL", "Ubuntu")
            cache_dir = os.path.join(best_drive + "\\", "WSL", "cache")
            offline_cache_dir = os.path.join(self.project_root, "wsl_offline_cache")
            with self._lock:
                self._state["target_dir"] = wsl_root
            if manual_picked:
                self._log(f"[选盘策略] 已按您手动指定选定 {wsl_root}（剩余空间 {free_gb:.1f} GB）")
                if free_gb < 15:
                    self._log(f"[空间提醒] {best_drive} 剩余不足 15 GB，Ubuntu 与生信工具链安装后可能空间紧张。")
            else:
                self._log(f"[选盘策略] 已自动选定 {wsl_root}（剩余空间 {free_gb:.1f} GB，保护 C 盘不被占满）")

            feat = probe_windows_wsl_features()
            if feat.get("needs_enable_and_reboot") and not env_now.get("wsl_ready"):
                # 首次在全新 Windows 上需要开启 WSL2 功能并重启一次
                self._set_stage("check", 18, "正在请求系统授权开启 Windows WSL2 功能（请在弹出的确认窗点「是」）…")
                setup_dir = os.path.join(self.project_root, "scripts", "wsl_setup")
                post_ps1 = os.path.join(setup_dir, "post_reboot_setup_wsl.ps1")
                studio_exe = os.path.join(self.project_root, "PhenoBSA.exe")
                if not os.path.isfile(studio_exe):
                    studio_exe = os.path.join(self.project_root, "MutMapStudio.exe")
                if not os.path.isfile(studio_exe):
                    studio_exe = None

                elev_ps1 = os.path.join(self.runs_dir, "_enable_wsl2_once.ps1")
                os.makedirs(self.runs_dir, exist_ok=True)
                with open(elev_ps1, "w", encoding="utf-8-sig") as fh:
                    fh.write(build_elevated_enable_wsl_script(post_ps1, studio_exe=studio_exe, language=display_language))

                self._log("[系统授权] 正在拉起 Windows UAC 授权以自动启用 WSL2 与虚拟机平台并注册重启续跑…")
                uac_cmd = (
                    f"$p = Start-Process powershell.exe -Verb RunAs -Wait -PassThru "
                    f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','{elev_ps1.replace(chr(39), chr(39)*2)}'; "
                    f"exit $p.ExitCode"
                )
                rc_uac = self._run_stream(["powershell", "-NoProfile", "-Command", uac_cmd])
                if rc_uac != 0:
                    raise RuntimeError("未能获得管理员授权开启 WSL2 功能。请再次点击一键配置并在系统弹窗中点击「是」。")

                # 顺手预缓存 Ubuntu 与 Miniforge3 安装包到非 C 盘，这样重启后秒速完成
                self._set_stage("ubuntu", 42, "系统 WSL2 功能已开启！正在提前预缓存安装包，重启后将全自动秒装完成…")
                os.makedirs(cache_dir, exist_ok=True)
                if not find_cached_file(UBUNTU_TAR_NAME, 250_000_000, [offline_cache_dir, cache_dir]):
                    try:
                        self._download_with_fallback(
                            os.path.join(cache_dir, UBUNTU_TAR_NAME),
                            [UBUNTU_MIRROR_URL, UBUNTU_OFFICIAL_URL],
                            "Ubuntu 24.04 LTS WSL 镜像",
                            250_000_000,
                        )
                    except Exception as dl_exc:
                        self._log(f"[提示] 预缓存 Ubuntu 可在重启后继续：{dl_exc}")

                with self._lock:
                    self._running = False
                    self._state["state"] = "reboot_required"
                if manual_picked:
                    self._log(f"[提示] 重启后的自动续装脚本将重新按剩余空间选盘；如需固定安装到 {best_drive}，请重启后在工作台再次点击一键配置并选择该盘。")
                with self._lock:
                    self._state["needs_reboot"] = True
                    self._state["progress"] = 50
                    self._state["stage_states"]["check"] = "done"
                    self._state["stage_states"]["ubuntu"] = "pending"
                    self._state["message"] = (
                        "Windows WSL2 功能已为您自动开启，并已登记开机自动续装！"
                        "只需重启一次电脑，重新登录后系统将自动完成剩余环境配置并自动打开 MutMap Studio，无需任何手动操作。"
                    )
                    self._state["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                return

            # Step 2: 部署 Ubuntu 24.04 LTS 到充裕非 C 盘并优化秒级启动
            wsl_exe = shutil.which("wsl") or "wsl"
            raw_distros = env_now.get("wsl_distros") or []
            usable_distros = filter_usable_wsl_distros(raw_distros)
            if raw_distros and len(usable_distros) < len(raw_distros):
                skipped = [d for d in raw_distros if d not in usable_distros]
                self._log(f"[提示] 已自动跳过非用户态容器 WSL 发行版：{', '.join(skipped)}")

            target_distro = ""
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            for cand in usable_distros:
                try:
                    chk = subprocess.run(
                        [wsl_exe, "-d", cand, "--", "sh", "-c", "command -v bash >/dev/null 2>&1"],
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        timeout=15,
                        creationflags=creationflags,
                    )
                    if chk.returncode == 0:
                        target_distro = cand
                        break
                    self._log(f"[提示] 跳过不含 bash 的精简发行版「{cand}」，将部署完整 Ubuntu 24.04 LTS…")
                except Exception:
                    target_distro = cand
                    break

            if not target_distro:
                self._set_stage("ubuntu", 22, f"正在准备 Ubuntu 24.04 LTS（安装路径：{wsl_root}）…")
                rc_ver = self._run_stream([wsl_exe, "--set-default-version", "2"])
                if rc_ver != 0:
                    self._log("[内核更新] 正在自动更新 WSL2 内核组件…")
                    self._run_stream([wsl_exe, "--update", "--web-download"])
                    self._run_stream([wsl_exe, "--set-default-version", "2"])

                tar_path = find_cached_file(UBUNTU_TAR_NAME, 250_000_000, [offline_cache_dir, cache_dir])
                if tar_path:
                    self._log(f"[极速复用] 检测到本地缓存镜像，跳过下载：{tar_path}")
                else:
                    tar_path = os.path.join(cache_dir, UBUNTU_TAR_NAME)
                    self._set_stage("ubuntu", 30, "正在通过国内高速镜像下载 Ubuntu 24.04 LTS（约 340 MB，支持断点续传）…")
                    self._download_with_fallback(tar_path, [UBUNTU_MIRROR_URL, UBUNTU_OFFICIAL_URL], "Ubuntu 24.04 LTS 镜像", 250_000_000)

                if self._cancel_requested:
                    return

                self._set_stage("ubuntu", 45, f"正在导入 Ubuntu 24.04 LTS 至 {wsl_root}（约 15–30 秒）…")
                os.makedirs(wsl_root, exist_ok=True)
                rc_imp = self._run_stream([wsl_exe, "--import", "Ubuntu", wsl_root, tar_path, "--version", "2"])
                if rc_imp != 0:
                    raise RuntimeError("导入 Ubuntu 到 WSL2 失败。请确认电脑 BIOS 虚拟化已开启或重启一次电脑后重试。")
                self._run_stream([wsl_exe, "--set-default", "Ubuntu"])
                target_distro = "Ubuntu"

                # 关闭非必要 systemd，彻底消除 Ubuntu 24.04 冷启动等待 60 秒问题
                self._log("[性能优化] 配置秒级冷启动（关闭非必要 systemd 等待）…")
                self._run_stream(
                    [wsl_exe, "-d", target_distro, "--", "bash", "-s"],
                    input_bytes=b"printf '[boot]\\nsystemd=false\\n' > /etc/wsl.conf\n",
                )
                self._run_stream([wsl_exe, "--shutdown"])
                time.sleep(2)
            else:
                self._set_stage("ubuntu", 48, f"检测到已有 WSL 发行版「{target_distro}」，直接复用！")
                self._log(f"[复用] 复用现有 WSL 发行版：{target_distro}")

            if self._cancel_requested:
                return

            # Step 3: 准备 Miniforge3 本地缓存（如有则离线秒装）并运行 setup_bioenv.sh
            self._set_stage("conda", 58, "正在安装轻量化 Miniforge3 与清华 Bioconda 高速源…")
            mf_cached = find_cached_file(MINIFORGE_SH_NAME, 60_000_000, [offline_cache_dir, cache_dir])
            if not mf_cached:
                try:
                    mf_dest = os.path.join(cache_dir, MINIFORGE_SH_NAME)
                    self._download_with_fallback(mf_dest, [MINIFORGE_MIRROR_URL, MINIFORGE_OFFICIAL_URL], "Miniforge3 安装包", 60_000_000)
                    mf_cached = mf_dest
                except Exception as exc:
                    self._log(f"[提示] 宿主机预下载 Miniforge3 未完成，将由 Linux 内自动下载：{exc}")

            if self._cancel_requested:
                return

            setup_dir = os.path.join(self.project_root, "scripts", "wsl_setup")
            setup_sh = os.path.join(setup_dir, "setup_bioenv.sh")
            env_yml = os.path.join(setup_dir, "environment_upstream.yml")
            if not os.path.isfile(setup_sh) or not os.path.isfile(env_yml):
                raise FileNotFoundError(f"缺少安装脚本：{setup_sh}")

            # 强制确保 LF 行尾，防 Windows CRLF / 孤立 CR 报错
            for fpath in (setup_sh, env_yml):
                with open(fpath, "rb") as fh:
                    contents = fh.read()
                normalized = contents.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
                if normalized != contents:
                    with open(fpath, "wb") as fh:
                        fh.write(normalized)

            self._set_stage("tools", 72, "正在自动安装 fastp / minibwa / bwa-mem2 / samtools / bcftools（约 1–3 分钟，请稍候）…")
            setup_sh_wsl = win_to_wsl_path(setup_sh)
            mf_wsl_env = f'export MINIFORGE_CACHE_SH={shlex.quote(win_to_wsl_path(mf_cached))}\n' if mf_cached else ""
            run_script = (
                'export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"\n'
                f"{mf_wsl_env}"
                f"export PHENOBSA_UI_LANG={display_language}\n"
                f'bash {shlex.quote(setup_sh_wsl)} {shlex.quote(conda_env)}\n'
            ).encode("utf-8")
            rc_env = self._run_stream([wsl_exe, "-d", target_distro, "--", "bash", "-s"], input_bytes=run_script)
            if self._cancel_requested:
                return
            if rc_env != 0:
                detail = ""
                with self._lock:
                    recent_logs = list(self._state.get("logs") or [])[-20:]
                for ln in reversed(recent_logs):
                    low_ln = ln.lower()
                    if "[error]" in low_ln or "command not found" in low_ln or "no such file" in low_ln:
                        detail = f"（详情：{ln.strip()[:160]}）"
                        break
                raise RuntimeError(f"生信工具链安装未完成（退出码 {rc_env}）{detail}，请展开下方日志查看详情或点击重试。")

            # Step 5: 最终验证工作台绿灯状态
            self._set_stage("verify", 94, "正在执行全工具链最终体检并解锁一键端到端运行…")
            final_env = detect_upstream_env(conda_env=conda_env, force_refresh=True)
            if not (final_env.get("tools") or {}).get("fastp"):
                raise RuntimeError("尚未检测到 fastp。请检查所选环境或重试安装。")
            if not final_env.get("can_run_wsl"):
                raise RuntimeError("工具链已安装但最终校验未通过，请点击「重新检测环境」刷新查看。")

            self._finish_success(f"WSL2 ({target_distro}) 已就绪，已检测到 fastp、比对器、samtools、bcftools 和 tabix。")
        except Exception as exc:
            with self._lock:
                self._running = False
                if not self._cancel_requested:
                    self._state["state"] = "error"
                    self._state["error"] = str(exc)
                    self._state["message"] = f"自动配置中断：{exc}"
                    cur = self._state.get("stage")
                    if cur in self._state["stage_states"]:
                        self._state["stage_states"][cur] = "failed"
                    self._state["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    def _finish_success(self, msg: str) -> None:
        with self._lock:
            self._running = False
            self._state["state"] = "done"
            self._state["stage"] = "verify"
            self._state["stage_label"] = "配置完成"
            self._state["progress"] = 100
            self._state["message"] = msg
            self._state["error"] = None
            self._state["needs_reboot"] = False
            for s in SETUP_STAGES:
                self._state["stage_states"][s["id"]] = "done"
            self._state["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self._log(f"[完成] {msg}")
