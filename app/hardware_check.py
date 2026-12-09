"""本机硬件配置与生信分析可行性智能评估引擎（零外部依赖，支持安装前与运行时体检）。

评估维度：
1. CPU 逻辑核心数与推荐比对线程数；
2. 物理内存总量 / 实时可用内存，以及 Windows 下 WSL2 实际可分配内存（自动解析 .wslconfig）；
3. 所有本地固定硬盘分区（C/D/E/F...）总容量、剩余容量、自动识别最佳大空间非 C 数据盘；
4. 面向三档典型基因克隆任务给出绿/黄/红分级结论与可落地的优化建议：
   - 档位 1：VCF 全可视化定位克隆 / 材料对比 / 5 物种克隆表型 / 引物设计（几乎所有 Windows 电脑畅跑）
   - 档位 2：水稻 / 拟南芥 / 番茄 / 大豆 Clean & Raw Data（本机 WSL2 一键端到端 FASTQ → VCF → 出图）
   - 档位 3：玉米 / 小麦等大基因组 FASTQ 本机比对 vs Linux 服务器脚本包建议
"""

from __future__ import annotations

import ctypes
import os
import platform
import re
import shutil
import sys
from typing import Any, Optional


def _get_memory_info_bytes() -> tuple[int, int]:
    """返回 (total_ram_bytes, avail_ram_bytes)。"""
    if sys.platform == "win32":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        st = MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        try:
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return int(st.ullTotalPhys), int(st.ullAvailPhys)
        except Exception:
            pass
        return 0, 0

    # Linux / macOS 兜底
    try:
        total_kb = avail_kb = 0
        with open("/proc/meminfo", "r", encoding="ascii", errors="ignore") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
        return total_kb * 1024, (avail_kb or total_kb) * 1024
    except Exception:
        return 0, 0


def _parse_wslconfig_memory_gb(total_ram_gb: float) -> tuple[float, bool]:
    """解析 %USERPROFILE%\\.wslconfig 的 memory 配置；若未配置则按 Windows WSL2 默认规则（50% 物理内存）估算。"""
    if sys.platform != "win32":
        return round(total_ram_gb, 1), False
    default_est = round(max(1.0, total_ram_gb * 0.5), 1)
    cfg_path = os.path.join(os.path.expanduser("~"), ".wslconfig")
    if not os.path.isfile(cfg_path):
        return default_est, False
    try:
        with open(cfg_path, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                s = line.strip()
                if not s or s.startswith("#") or s.startswith(";"):
                    continue
                m = re.match(r"^memory\s*=\s*([0-9.]+)\s*(gb|g|mb|m)\s*$", s, re.I)
                if m:
                    val = float(m.group(1))
                    unit = m.group(2).lower()
                    gb = val if unit.startswith("g") else val / 1024.0
                    return round(min(total_ram_gb, max(1.0, gb)), 1), True
    except Exception:
        pass
    return default_est, False


def _list_fixed_drives(app_dir: Optional[str] = None) -> list[dict[str, Any]]:
    """枚举本地固定硬盘分区容量与剩余空间。"""
    drives: list[dict[str, Any]] = []
    app_drv = ""
    if app_dir:
        app_drv = os.path.splitdrive(os.path.abspath(app_dir))[0].upper()

    if sys.platform == "win32":
        try:
            bitmask = ctypes.windll.kernel32.GetLogicalDrives()
            for idx in range(26):
                if not (bitmask & (1 << idx)):
                    continue
                letter = chr(ord("A") + idx)
                root = f"{letter}:\\"
                # 仅列出本地固定磁盘 (DRIVE_FIXED = 3)，避免光驱或空读卡器弹窗
                if ctypes.windll.kernel32.GetDriveTypeW(root) != 3:
                    continue
                try:
                    u = shutil.disk_usage(root)
                    total_gb = round(u.total / (1024 ** 3), 1)
                    free_gb = round(u.free / (1024 ** 3), 1)
                    used_gb = round(u.used / (1024 ** 3), 1)
                    used_pct = round((u.used / u.total * 100.0), 1) if u.total > 0 else 0.0
                    drv_code = f"{letter}:"
                    drives.append({
                        "drive": drv_code,
                        "root": root,
                        "total_gb": total_gb,
                        "used_gb": used_gb,
                        "free_gb": free_gb,
                        "used_pct": used_pct,
                        "is_system_c": (drv_code == "C:"),
                        "is_app_drive": (drv_code == app_drv),
                        "is_best_work_drive": False,
                    })
                except OSError:
                    continue
        except Exception:
            pass
    else:
        try:
            u = shutil.disk_usage(app_dir or "/")
            total_gb = round(u.total / (1024 ** 3), 1)
            free_gb = round(u.free / (1024 ** 3), 1)
            used_gb = round(u.used / (1024 ** 3), 1)
            used_pct = round((u.used / u.total * 100.0), 1) if u.total > 0 else 0.0
            drives.append({
                "drive": "/",
                "root": "/",
                "total_gb": total_gb,
                "used_gb": used_gb,
                "free_gb": free_gb,
                "used_pct": used_pct,
                "is_system_c": False,
                "is_app_drive": True,
                "is_best_work_drive": True,
            })
        except OSError:
            pass

    return drives


def evaluate_hardware_profile(
    cpu_cores: int,
    total_ram_gb: float,
    avail_ram_gb: float,
    wsl_ram_gb: float,
    wsl_ram_custom: bool,
    drives: list[dict[str, Any]],
    app_dir: Optional[str] = None,
) -> dict[str, Any]:
    """纯函数核心评估逻辑（便于单元测试模拟 8G/16G/32G 及不同硬盘场景）。"""
    drives_copy = [dict(d) for d in drives]
    non_c = [d for d in drives_copy if not d.get("is_system_c")]
    c_drive = next((d for d in drives_copy if d.get("is_system_c")), None)

    best_work_drive: Optional[dict[str, Any]] = None
    if non_c:
        best_work_drive = max(non_c, key=lambda d: d["free_gb"])
    elif drives_copy:
        best_work_drive = max(drives_copy, key=lambda d: d["free_gb"])

    if best_work_drive:
        for d in drives_copy:
            if d["drive"] == best_work_drive["drive"]:
                d["is_best_work_drive"] = True

    max_free_gb = best_work_drive["free_gb"] if best_work_drive else 0.0
    total_free_gb = round(sum(d["free_gb"] for d in drives_copy), 1)
    c_free_gb = c_drive["free_gb"] if c_drive else max_free_gb

    # 推荐线程与排序内存参数（保留 1 核保障桌面响应，其余全部投入比对/并发）
    rec_threads = max(2, min(32, (cpu_cores - 1) if cpu_cores >= 4 else cpu_cores))
    if wsl_ram_gb >= 24:
        rec_sort_mem = "1G"
    elif wsl_ram_gb >= 12:
        rec_sort_mem = "512M"
    else:
        rec_sort_mem = "256M"

    # ── 1. VCF 全可视化分析评估 ──
    if total_ram_gb >= 7.5 and max_free_gb >= 5.0:
        cap_vcf = {
            "id": "vcf",
            "title": "VCF 定位克隆 · 材料对比 · 5 物种表型 · 引物设计",
            "title_en": "VCF Gene Mapping · Comparative Genomics · 5-Species Phenotype · Primer Design",
            "status": "optimal",
            "badge": "流畅畅跑",
            "badge_en": "Optimal",
            "requirement": "≥ 8 GB 内存 · ≥ 5 GB 硬盘",
            "requirement_en": "≥ 8 GB RAM · ≥ 5 GB Free Disk",
            "summary": "当前电脑硬件完全满足，导入测序公司提供的 VCF 可在数秒内完成定位出图与候选基因挖掘。",
            "summary_en": "Hardware fully exceeds requirements. Drop a multi-sample or single VCF to generate publication-grade plots, candidate genes, and primers in seconds.",
        }
    elif total_ram_gb >= 3.5 and max_free_gb >= 2.0:
        cap_vcf = {
            "id": "vcf",
            "title": "VCF 定位克隆 · 材料对比 · 5 物种表型 · 引物设计",
            "title_en": "VCF Gene Mapping · Comparative Genomics · 5-Species Phenotype · Primer Design",
            "status": "capable",
            "badge": "可以运行",
            "badge_en": "Capable",
            "requirement": "≥ 4 GB 内存 · ≥ 2 GB 硬盘",
            "requirement_en": "≥ 4 GB RAM · ≥ 2 GB Free Disk",
            "summary": "可正常运行 VCF 定位与表型分析；处理超大 VCF（>500 万位点）时建议关闭其他占用内存的大型软件。",
            "summary_en": "Capable of VCF mapping and phenotype linking; close memory-heavy apps when loading ultra-large VCFs (>5M sites).",
        }
    else:
        cap_vcf = {
            "id": "vcf",
            "title": "VCF 定位克隆 · 材料对比 · 5 物种表型 · 引物设计",
            "title_en": "VCF Gene Mapping · Comparative Genomics · 5-Species Phenotype · Primer Design",
            "status": "limited",
            "badge": "资源偏紧",
            "badge_en": "Tight Resources",
            "requirement": "建议 ≥ 4 GB 内存 · ≥ 2 GB 硬盘",
            "requirement_en": "Recommended ≥ 4 GB RAM · ≥ 2 GB Free Disk",
            "summary": "内存或硬盘空间非常紧张，请先释放至少 5 GB 磁盘空间后再导入数据。",
            "summary_en": "Memory or free disk space is critically low. Please free at least 5 GB before importing datasets.",
        }

    # ── 2. 中小基因组 Clean / Raw Data 本机 WSL2 一键端到端（水稻/拟南芥/番茄/大豆） ──
    best_drv_lbl = best_work_drive["drive"] if best_work_drive else ""
    if total_ram_gb >= 24.0 and max_free_gb >= 120.0 and cpu_cores >= 6:
        cap_fq_small = {
            "id": "fastq_small",
            "title": "水稻 / 拟南芥 / 番茄 / 大豆 Clean & Raw Data（本机一键出图）",
            "title_en": "Rice / Arabidopsis / Tomato / Soybean Clean & Raw Data (1-Click Local E2E)",
            "status": "optimal",
            "badge": "推荐畅跑",
            "badge_en": "Recommended",
            "requirement": "推荐 ≥ 24–32 GB 内存 · 非 C 盘 ≥ 120 GB 空间",
            "requirement_en": "Recommended ≥ 24–32 GB RAM · ≥ 120 GB Non-C: Free Disk",
            "summary": (
                f"硬件非常充裕（{total_ram_gb:.0f} GB 内存 / WSL2 可用约 {wsl_ram_gb:.0f} GB，"
                f"{best_drv_lbl} 剩余 {max_free_gb:.0f} GB），"
                f"可直接在首页双卡槽一键跑完 20–50 GB 双端 FASTQ 到最终定位图（建议线程 {rec_threads}，排序内存 {rec_sort_mem}）。"
            ),
            "summary_en": (
                f"Ample resources ({total_ram_gb:.0f} GB RAM / ~{wsl_ram_gb:.0f} GB WSL2 cap, "
                f"{best_drv_lbl} {max_free_gb:.0f} GB free). Ready to run 20–50 GB paired-end FASTQ directly from the homepage "
                f"to final mapping plots (auto-tuned: {rec_threads} threads, sort {rec_sort_mem})."
            ),
        }
    elif total_ram_gb >= 15.0 and max_free_gb >= 60.0:
        cap_fq_small = {
            "id": "fastq_small",
            "title": "水稻 / 拟南芥 / 番茄 / 大豆 Clean & Raw Data（本机一键出图）",
            "title_en": "Rice / Arabidopsis / Tomato / Soybean Clean & Raw Data (1-Click Local E2E)",
            "status": "capable",
            "badge": "可运行（注意内存）",
            "badge_en": "Capable (Watch RAM)",
            "requirement": "最低 16 GB 内存 · 非 C 盘 ≥ 60 GB 空间",
            "requirement_en": "Minimum 16 GB RAM · ≥ 60 GB Non-C: Free Disk",
            "summary": (
                f"支持在本机运行水稻/拟南芥等中小基因组 FASTQ 比对（WSL2 默认约 {wsl_ram_gb:.0f} GB 内存，"
                f"最佳数据盘剩余 {max_free_gb:.0f} GB）；工作台会自动启用低内存防爆排序（{rec_sort_mem}），"
                "建议分析期间关闭 Chrome 多标签页与大型软件，并优先使用 minibwa 比对器。"
            ),
            "summary_en": (
                f"Supports local FASTQ alignment for rice/Arabidopsis-scale genomes (~{wsl_ram_gb:.0f} GB WSL2 cap, "
                f"{max_free_gb:.0f} GB best drive free). OOM-safe sorting ({rec_sort_mem}) is auto-enabled; "
                "close heavy browser tabs and prefer minibwa during alignment."
            ),
        }
    elif total_ram_gb >= 11.5 and max_free_gb >= 40.0:
        cap_fq_small = {
            "id": "fastq_small",
            "title": "水稻 / 拟南芥 / 番茄 / 大豆 Clean & Raw Data（本机一键出图）",
            "title_en": "Rice / Arabidopsis / Tomato / Soybean Clean & Raw Data (1-Click Local E2E)",
            "status": "limited",
            "badge": "勉强运行 / 建议精简",
            "badge_en": "Marginal",
            "requirement": "推荐 ≥ 16 GB 内存 · 非 C 盘 ≥ 80 GB 空间",
            "requirement_en": "Recommended ≥ 16 GB RAM · ≥ 80 GB Non-C: Free Disk",
            "summary": (
                f"当前内存（{total_ram_gb:.0f} GB）或可用空间（{max_free_gb:.0f} GB）处于临界边缘，"
                "适合拟南芥或 ≤15 GB 的轻量化数据；若水稻双样本 Clean Data 超过 30 GB，建议用工作台生成 Linux 服务器脚本包跑出 VCF 后再导回本机出图。"
            ),
            "summary_en": (
                f"RAM ({total_ram_gb:.0f} GB) or free disk ({max_free_gb:.0f} GB) is near the lower threshold. "
                "Suitable for Arabidopsis or ≤15 GB FASTQ; for >30 GB rice datasets, export the Linux HPC script bundle to call VCF first."
            ),
        }
    else:
        reasons = []
        reasons_en = []
        if total_ram_gb < 11.5:
            reasons.append(f"物理内存仅 {total_ram_gb:.1f} GB（建议 ≥16 GB）")
            reasons_en.append(f"physical RAM is only {total_ram_gb:.1f} GB (≥16 GB recommended)")
        if max_free_gb < 40.0:
            reasons.append(f"最大分区剩余空间仅 {max_free_gb:.1f} GB（建议 ≥80 GB）")
            reasons_en.append(f"largest free partition is only {max_free_gb:.1f} GB (≥80 GB recommended)")
        cap_fq_small = {
            "id": "fastq_small",
            "title": "水稻 / 拟南芥 / 番茄 / 大豆 Clean & Raw Data（本机一键出图）",
            "title_en": "Rice / Arabidopsis / Tomato / Soybean Clean & Raw Data (1-Click Local E2E)",
            "status": "unsupported",
            "badge": "不建议本机跑 FASTQ",
            "badge_en": "HPC Recommended",
            "requirement": "最低 16 GB 内存 · ≥ 60–80 GB 空余硬盘",
            "requirement_en": "Minimum 16 GB RAM · ≥ 60–80 GB Free Disk",
            "summary": (
                f"因{'且'.join(reasons)}，不建议直接在本机运行全基因组 FASTQ 比对。"
                "最佳方案：直接向测序公司索取 VCF 文件导入本机 10 秒出图，或使用本工作台一键生成「Linux 服务器上游脚本包」在实验室服务器跑出 VCF 后导回。"
            ),
            "summary_en": (
                f"Because {' and '.join(reasons_en)}, local whole-genome FASTQ alignment is not advised. "
                "Best path: import a VCF directly for 10-second local mapping, or export the portable Linux server script bundle."
            ),
        }

    # ── 3. 大基因组 FASTQ 比对（玉米 ~2.3 Gb / 小麦 ~14.5 Gb） ──
    if total_ram_gb >= 48.0 and wsl_ram_gb >= 24.0 and max_free_gb >= 250.0:
        cap_fq_large = {
            "id": "fastq_large",
            "title": "玉米 (~2.3 Gb) / 小麦 (~14.5 Gb) 等大基因组 FASTQ 本机比对",
            "title_en": "Large-Genome FASTQ Alignment: Maize (~2.3 Gb) / Wheat (~14.5 Gb)",
            "status": "optimal",
            "badge": "支持玉米本机跑",
            "badge_en": "Maize-Ready",
            "requirement": "玉米 ≥ 32–48 GB 内存 · ≥ 250 GB 硬盘；小麦推荐服务器",
            "requirement_en": "Maize ≥ 32–48 GB RAM · ≥ 250 GB Disk; Wheat → HPC",
            "summary": (
                f"本机大内存（{total_ram_gb:.0f} GB）与大硬盘（{max_free_gb:.0f} GB）可胜任玉米全基因组 FASTQ 本机比对；"
                "六倍体小麦（~14.5 Gb）数据量动辄数百 GB，仍推荐导出服务器脚本包在集群运行后将 VCF 导回本机可视化。"
            ),
            "summary_en": (
                f"High RAM ({total_ram_gb:.0f} GB) and disk ({max_free_gb:.0f} GB) support local maize FASTQ alignment; "
                "for hexaploid wheat (~14.5 Gb), export the HPC script bundle and import the resulting VCF back into PhenoBSA."
            ),
        }
    elif total_ram_gb >= 30.0 and max_free_gb >= 200.0:
        cap_fq_large = {
            "id": "fastq_large",
            "title": "玉米 (~2.3 Gb) / 小麦 (~14.5 Gb) 等大基因组 FASTQ 本机比对",
            "title_en": "Large-Genome FASTQ Alignment: Maize (~2.3 Gb) / Wheat (~14.5 Gb)",
            "status": "capable",
            "badge": "玉米可调优运行",
            "badge_en": "Maize Tunable",
            "requirement": "玉米需 WSL2 内存 ≥ 20 GB + 硬盘 ≥ 200 GB",
            "requirement_en": "Maize requires WSL2 RAM ≥ 20 GB + ≥ 200 GB Free Disk",
            "summary": (
                f"物理内存 {total_ram_gb:.0f} GB 与硬盘 {max_free_gb:.0f} GB 具备运行玉米的基础条件，"
                f"但当前 WSL2 限额约 {wsl_ram_gb:.0f} GB；如需在本机跑玉米 FASTQ，建议在 %USERPROFILE%\\.wslconfig 中设置 memory=22GB 后重启 WSL2；小麦仍推荐走服务器脚本。"
            ),
            "summary_en": (
                f"Physical RAM ({total_ram_gb:.0f} GB) and disk ({max_free_gb:.0f} GB) can support maize once WSL2 cap (~{wsl_ram_gb:.0f} GB) "
                "is raised via memory=22GB in %USERPROFILE%\\.wslconfig; wheat remains recommended for Linux HPC script export."
            ),
        }
    else:
        cap_fq_large = {
            "id": "fastq_large",
            "title": "玉米 (~2.3 Gb) / 小麦 (~14.5 Gb) 等大基因组 FASTQ 本机比对",
            "title_en": "Large-Genome FASTQ Alignment: Maize (~2.3 Gb) / Wheat (~14.5 Gb)",
            "status": "unsupported",
            "badge": "建议服务器出 VCF",
            "badge_en": "Use HPC for VCF",
            "requirement": "需 ≥ 32–64 GB 内存 · ≥ 250 GB 空余硬盘",
            "requirement_en": "Requires ≥ 32–64 GB RAM · ≥ 250 GB Free Disk",
            "summary": "玉米/小麦全基因组比对对内存与临时盘要求极高，建议点击「Raw/Clean Data」生成标准化 Linux 服务器脚本包，由服务器产出 VCF 后拖入本工作台秒出图。",
            "summary_en": "Whole-genome maize/wheat alignment requires heavy RAM and scratch storage. Generate the standardized Linux server script bundle in Setup, then drop the resulting VCF into PhenoBSA.",
        }

    # ── 综合评级与个性化可落地建议清单 ──
    recommendations: list[dict[str, str]] = []

    if cap_fq_small["status"] == "optimal":
        overall_grade = "excellent"
        headline = "本机配置充裕！既可秒跑全作物 VCF 定位克隆，也可流畅运行水稻/拟南芥等 Clean & Raw Data 一键端到端分析。"
        headline_en = "Hardware Ready! Run instant VCF cloning for all crops and 1-click local end-to-end FASTQ mapping for rice/Arabidopsis/tomato/soybean."
    elif cap_fq_small["status"] == "capable":
        overall_grade = "good"
        headline = "本机可流畅运行所有 VCF 分析，并支持在低内存防爆模式下运行水稻/拟南芥等 Clean & Raw Data 分析。"
        headline_en = "Smooth for all VCF analyses, and capable of local rice/Arabidopsis FASTQ mapping with OOM-safe memory capping."
    elif cap_vcf["status"] in ("optimal", "capable"):
        overall_grade = "vcf_recommended"
        headline = "本机适合高效运行「VCF 定位克隆 + 克隆表型 + 引物设计」；若需处理几十 GB 原始 FASTQ，建议使用内置服务器脚本包模式。"
        headline_en = "Ideal for instant local VCF mapping, phenotype linking, and primer design; use the built-in Linux HPC script bundle for multi-10 GB FASTQ."
    else:
        overall_grade = "warning"
        headline = "检测到当前系统可用磁盘空间或内存严重偏低，建议先清理磁盘后再开始分析。"
        headline_en = "Critically low disk space or RAM detected. Please free disk space before starting an analysis."

    # 建议 1：C 盘空间保护提醒
    if c_drive is not None:
        if c_free_gb < 20.0:
            if best_work_drive and not best_work_drive["is_system_c"]:
                recommendations.append({
                    "level": "warn",
                    "title": f"C 盘仅剩 {c_free_gb:.1f} GB（系统盘偏紧），已启用自动避让保护",
                    "title_en": f"System Drive C: Has Only {c_free_gb:.1f} GB Free — Auto-Protection Active",
                    "detail": (
                        f"请勿将软件解压到桌面/C 盘或把原始 FASTQ 拷贝至 C 盘；工作台安装 WSL2 与运行大体积比对排序时，"
                        f"将自动把缓存重定向至剩余空间最大的 {best_work_drive['drive']} 盘（剩余 {best_work_drive['free_gb']:.1f} GB），确保 C 盘安全。"
                    ),
                    "detail_en": (
                        f"Avoid placing raw FASTQ files on C:. PhenoBSA automatically routes WSL2 installs and large alignment scratch files "
                        f"to {best_work_drive['drive']} ({best_work_drive['free_gb']:.1f} GB free) to keep your system drive safe."
                    ),
                })
            else:
                recommendations.append({
                    "level": "danger",
                    "title": f"C 盘仅剩 {c_free_gb:.1f} GB 且无其他大容量分区",
                    "title_en": f"System Drive C: Has Only {c_free_gb:.1f} GB Free and No Secondary Volume",
                    "detail": "强烈建议先清理至少 20–30 GB 磁盘空间，或外接 ≥200 GB 移动固态硬盘（SSD）存放测序数据与参考基因组。",
                    "detail_en": "Please free at least 20–30 GB on C: or attach an external ≥200 GB USB 3.0 SSD for sequencing data and reference genomes.",
                })
        elif c_free_gb < 45.0:
            recommendations.append({
                "level": "info",
                "title": f"C 盘剩余 {c_free_gb:.1f} GB，建议将测序数据与基因组放在非 C 盘",
                "title_en": f"C: Has {c_free_gb:.1f} GB Free — Store FASTQ & Genomes on a Secondary Drive",
                "detail": (
                    f"推荐把参考基因组库与 FASTQ 原始数据统一存放在 {best_work_drive['drive']} 盘"
                    f"（当前剩余 {best_work_drive['free_gb']:.1f} GB），避免系统盘变慢。"
                    if best_work_drive and not best_work_drive["is_system_c"]
                    else "仅跑 VCF 模式完全足够；如需本机跑全基因组 FASTQ，建议清理出 ≥80 GB 空间。"
                ),
                "detail_en": (
                    f"Keep reference genomes and FASTQ reads on {best_work_drive['drive']} ({best_work_drive['free_gb']:.1f} GB free) to avoid slowing down Windows."
                    if best_work_drive and not best_work_drive["is_system_c"]
                    else "Plentiful for VCF mode; free ≥80 GB if planning local whole-genome FASTQ alignment."
                ),
            })

    # 建议 2：最佳数据盘肯定或扩容提醒
    if best_work_drive and not best_work_drive["is_system_c"] and best_work_drive["free_gb"] >= 120.0:
        recommendations.append({
            "level": "ok",
            "title": f"已检测到充裕的数据工作盘：{best_work_drive['drive']}（剩余 {best_work_drive['free_gb']:.1f} GB）",
            "title_en": f"High-Capacity Scratch Volume Detected: {best_work_drive['drive']} ({best_work_drive['free_gb']:.1f} GB Free)",
            "detail": (
                f"跑一组 40–50 GB 水稻双端 Clean Data 约需 80–110 GB 峰值排序与 BAM 空间，"
                f"{best_work_drive['drive']} 盘完全胜任；大文件请务必点击首页「📂 选择文件（秒加载）」实现 0.1 秒零拷贝直挂。"
            ),
            "detail_en": (
                f"A 40–50 GB rice paired-end Clean Data run requires ~80–110 GB peak BAM/sort space, which {best_work_drive['drive']} easily accommodates. "
                "Use the native zero-copy file picker on the homepage for instant 0.1-second mounting."
            ),
        })
    elif max_free_gb < 60.0:
        recommendations.append({
            "level": "warn",
            "title": f"当前所有硬盘分区最大剩余仅 {max_free_gb:.1f} GB（不足以容纳全基因组 FASTQ 临时排序文件）",
            "title_en": f"Largest Free Disk Partition Is Only {max_free_gb:.1f} GB (Tight for FASTQ Sorting)",
            "detail": "跑 VCF 定位克隆绰绰有余（通常只需 <1 GB）；如需本机跑 20–50 GB 的 Clean/Raw Data，请至少腾出 80–120 GB 空间或外接 USB3.0 移动 SSD。",
            "detail_en": "More than enough for VCF mapping (<1 GB needed). For 20–50 GB Clean/Raw FASTQ locally, free 80–120 GB or use an external SSD.",
        })

    # 建议 3：内存与 WSL2 分配建议
    if total_ram_gb < 15.0:
        recommendations.append({
            "level": "warn",
            "title": f"物理内存 {total_ram_gb:.1f} GB：推荐主打「VCF 定位模式」",
            "title_en": f"Physical RAM {total_ram_gb:.1f} GB: VCF Mapping Mode Recommended",
            "detail": "本机跑 VCF 定位、多算法交叉验证（ED⁴/G'）、5 物种克隆表型和 KASP 引物设计完全流畅；但 16 GB 以下内存不适合本机运行全基因组 BWA/minibwa 比对，建议直接让测序公司附送 VCF 或用实验室服务器跑完上游脚本后导入 VCF。",
            "detail_en": "Instant local VCF mapping, multi-algorithm cross-validation (G'/ED⁴), 5-species phenotype linking, and KASP primer design run effortlessly; <16 GB RAM is not suited for local whole-genome alignment.",
        })
    elif total_ram_gb < 24.0:
        recommendations.append({
            "level": "info",
            "title": f"物理内存 {total_ram_gb:.1f} GB（WSL2 默认可用约 {wsl_ram_gb:.1f} GB）：建议开启低内存护航",
            "title_en": f"Physical RAM {total_ram_gb:.1f} GB (~{wsl_ram_gb:.1f} GB WSL2 Cap): OOM-Safe Guard Active",
            "detail": "本工作台会自动把 samtools sort 约束为 2–4 线程 × 256–512M，防止 16 GB 电脑内存溢出；运行水稻 Clean Data 时请优先选择 minibwa（勿选高内存 bwa-mem2），并适当关闭浏览器多余标签页。",
            "detail_en": "PhenoBSA automatically caps samtools sort to 2–4 threads × 256–512M to prevent OOM on 16 GB systems. Prefer minibwa over bwa-mem2 and close heavy browser tabs.",
        })
    else:
        wsl_note = "已自定义 .wslconfig" if wsl_ram_custom else "Windows WSL2 默认分配 50% 物理内存"
        wsl_note_en = "custom .wslconfig" if wsl_ram_custom else "default 50% Windows WSL2 allocation"
        recommendations.append({
            "level": "ok",
            "title": f"内存充裕：{total_ram_gb:.1f} GB 物理内存（WSL2 约 {wsl_ram_gb:.1f} GB，{wsl_note}）",
            "title_en": f"Ample Memory: {total_ram_gb:.1f} GB RAM (~{wsl_ram_gb:.1f} GB WSL2 Cap, {wsl_note_en})",
            "detail": (
                f"搭配 {cpu_cores} 核 CPU 与自动内存防爆策略（推荐 {rec_threads} 线程 / sort {rec_sort_mem}），"
                "可稳定流畅运行水稻/拟南芥/番茄/大豆全基因组 Clean/Raw Data 端到端一键定位。"
            ),
            "detail_en": (
                f"Paired with {cpu_cores} logical CPU cores and runtime OOM-safe capping (auto-tuned: {rec_threads} threads / sort {rec_sort_mem}), "
                "this workstation smoothly executes end-to-end Clean/Raw FASTQ mapping for rice, Arabidopsis, tomato, and soybean."
            ),
        })

    # 建议 4：软件安装目录在 C 盘时的贴心提醒
    app_drv = os.path.splitdrive(os.path.abspath(app_dir))[0].upper() if app_dir else ""
    if app_drv == "C:" and best_work_drive and not best_work_drive["is_system_c"] and c_free_gb < 25.0:
        recommendations.append({
            "level": "info",
            "title": f"小贴士：当前工作台位于 C 盘，长期使用可整体移至 {best_work_drive['drive']} 盘",
            "title_en": f"Tip: Portable App Is Currently on C: — Move Anytime to {best_work_drive['drive']}",
            "detail": f"便携版支持绿色免安装任意移动，将整个文件夹剪切到 {best_work_drive['drive']}\\PhenoBSA 后直接双击 PhenoBSA.exe 即可继续使用（历史任务与设置不丢失）。",
            "detail_en": f"PhenoBSA is 100% portable: move the entire folder to {best_work_drive['drive']}\\PhenoBSA and double-click PhenoBSA.exe to keep all history and settings intact.",
        })

    return {
        "os": platform.platform(),
        "cpu_cores": cpu_cores,
        "ram": {
            "total_gb": round(total_ram_gb, 1),
            "avail_gb": round(avail_ram_gb, 1),
            "wsl_effective_gb": round(wsl_ram_gb, 1),
            "wsl_custom_configured": wsl_ram_custom,
        },
        "drives": drives_copy,
        "best_work_drive": best_work_drive,
        "c_drive_free_gb": round(c_free_gb, 1),
        "max_drive_free_gb": round(max_free_gb, 1),
        "total_free_gb": total_free_gb,
        "recommended_params": {
            "threads": rec_threads,
            "sort_mem": rec_sort_mem,
            "aligner": "minibwa",
        },
        "overall_grade": overall_grade,
        "headline": headline,
        "headline_en": headline_en,
        "capabilities": [cap_vcf, cap_fq_small, cap_fq_large],
        "recommendations": recommendations,
    }


def inspect_system_hardware(app_dir: Optional[str] = None) -> dict[str, Any]:
    """实时探测当前电脑 CPU、内存、WSL2 限额与各硬盘分区，返回完整体检报告。"""
    cpu_cores = int(os.cpu_count() or 4)
    total_b, avail_b = _get_memory_info_bytes()
    total_gb = total_b / (1024 ** 3) if total_b > 0 else 8.0
    avail_gb = avail_b / (1024 ** 3) if avail_b > 0 else max(2.0, total_gb * 0.5)
    wsl_gb, wsl_custom = _parse_wslconfig_memory_gb(total_gb)
    drives = _list_fixed_drives(app_dir=app_dir)
    return evaluate_hardware_profile(
        cpu_cores=cpu_cores,
        total_ram_gb=total_gb,
        avail_ram_gb=avail_gb,
        wsl_ram_gb=wsl_gb,
        wsl_ram_custom=wsl_custom,
        drives=drives,
        app_dir=app_dir,
    )


def format_terminal_report(report: dict[str, Any]) -> str:
    """将硬件体检报告格式化为安装器控制台可读文本（供安装脚本/命令行展示）。"""
    ram = report["ram"]
    lines = [
        "------------------------------------------------------------",
        "  [硬件预检] 本机内存与硬盘容量评估报告",
        "------------------------------------------------------------",
        f"  CPU 核心   : {report['cpu_cores']} 逻辑核（推荐比对线程: {report['recommended_params']['threads']}）",
        f"  物理内存   : {ram['total_gb']:.1f} GB（当前可用 {ram['avail_gb']:.1f} GB；WSL2 预计可用约 {ram['wsl_effective_gb']:.1f} GB）",
        "  本地硬盘   :",
    ]
    for d in report["drives"]:
        tags = []
        if d["is_system_c"]:
            tags.append("系统盘")
        if d["is_best_work_drive"]:
            tags.append("推荐数据/缓存盘")
        if d["is_app_drive"]:
            tags.append("当前安装盘")
        tag_str = f" [{' / '.join(tags)}]" if tags else ""
        lines.append(
            f"    - {d['drive']}  剩余 {d['free_gb']:>6.1f} GB / 总计 {d['total_gb']:>6.1f} GB（已用 {d['used_pct']:.0f}%）{tag_str}"
        )
    lines.append("")
    lines.append(f"  综合评估   : {report['headline']}")
    lines.append("  分场景能力 :")
    for cap in report["capabilities"]:
        icon = {"optimal": "[OK]", "capable": "[可跑]", "limited": "[受限]", "unsupported": "[建议服务器]"}.get(cap["status"], "[--]")
        lines.append(f"    {icon} {cap['title']} -> {cap['badge']}")
    if report["recommendations"]:
        lines.append("  装前建议   :")
        for rec in report["recommendations"]:
            prefix = {"ok": "  +", "info": "  *", "warn": "  !", "danger": "  !!"}.get(rec["level"], "  -")
            lines.append(f"  {prefix} {rec['title']}")
            lines.append(f"      {rec['detail']}")
    lines.append("------------------------------------------------------------")
    return "\n".join(lines)


if __name__ == "__main__":
    app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print(format_terminal_report(inspect_system_hardware(app_dir=app_root)))
