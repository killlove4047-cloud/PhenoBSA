r"""构建 MutMap Studio 零安装全离线 Windows 绿色便携版（内置独立 Python 3.12 运行时 + 原生 MutMapStudio.exe）。

运行方式：
    .\.venv\Scripts\python.exe scripts\build_portable.py

产出物：
    1. scripts/launcher/MutMapStudio.ico & MutMapStudio.exe（同时同步到项目根目录）
    2. ../MutMap-Studio-Windows-Portable/（完整可独立拷贝的绿色便携目录）
    3. ../MutMap-Studio-Windows-Portable.zip（任意 Windows 10/11 电脑解压双击即用，无需装 Python、无需联网）
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRATCH_ROOT = PROJECT_ROOT.parent
PORTABLE_DIR = SCRATCH_ROOT / "MutMap-Studio-Windows-Portable"
PORTABLE_ZIP = SCRATCH_ROOT / "MutMap-Studio-Windows-Portable.zip"
LAUNCHER_DIR = PROJECT_ROOT / "scripts" / "launcher"
CSC_EXE = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")


def generate_app_icon(ico_path: Path) -> None:
    """用 Pillow 绘制深青黛 + 暖金双螺旋圆角图标，生成多分辨率 .ico。"""
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    base = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)

    # 深青黛渐变圆角底板（与网页左上角 Brand Logo 完全统一）
    for y in range(256):
        t = y / 255.0
        r = int(20 * (1 - t) + 14 * t)
        g = int(134 * (1 - t) + 94 * t)
        b = int(148 * (1 - t) + 111 * t)
        draw.line([(16, y), (240, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (256, 256), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([14, 14, 242, 242], radius=58, fill=255)
    bg = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    bg.paste(base, (0, 0), mask)
    d = ImageDraw.Draw(bg)

    # 双螺旋波形路径（白色链 + 稻穗暖金链 + 中心突变亮点）
    import math

    pts_w, pts_g = [], []
    for i in range(60):
        u = i / 59.0
        y = 54 + u * 148
        dx = math.cos(u * math.pi * 2.0) * 44
        pts_w.append((128 - dx, y))
        pts_g.append((128 + dx, y))

    for idx in range(0, 60, 10):
        x1, y1 = pts_w[idx]
        x2, y2 = pts_g[idx]
        d.line([(x1, y1), (x2, y2)], fill=(255, 255, 255, 110), width=6)

    d.line(pts_w, fill=(255, 255, 255, 245), width=16, joint="curve")
    d.line(pts_g, fill=(252, 211, 77, 255), width=16, joint="curve")
    d.ellipse([108, 108, 148, 148], fill=(245, 158, 11, 255), outline=(255, 255, 255, 255), width=7)

    bg.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def compile_launcher_exe(ico_path: Path, exe_out: Path) -> None:
    """使用 Windows 系统自带 .NET Framework 4 csc.exe 编译零依赖原生托盘启动器。"""
    if not CSC_EXE.is_file():
        raise FileNotFoundError(f"未找到 .NET 编译器：{CSC_EXE}")
    cs_src = LAUNCHER_DIR / "MutMapStudio.cs"
    cmd = [
        str(CSC_EXE),
        "/nologo",
        "/target:winexe",
        "/platform:x64",
        "/optimize+",
        f"/win32icon:{ico_path}",
        f"/out:{exe_out}",
        "/reference:System.dll",
        "/reference:System.Drawing.dll",
        "/reference:System.Windows.Forms.dll",
        str(cs_src),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"编译 MutMapStudio.exe 失败：\n{res.stdout}\n{res.stderr}")


def find_base_python_home() -> Path:
    cfg = PROJECT_ROOT / ".venv" / "pyvenv.cfg"
    if cfg.is_file():
        for line in cfg.read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("home"):
                val = line.split("=", 1)[1].strip()
                p = Path(val)
                if p.is_dir():
                    return p
    return Path(sys.base_prefix)


def copy_clean_tree(src: Path, dst: Path, ignore_dirs: set[str], ignore_exts: set[str] = set()) -> None:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ignore_dirs and not d.endswith(".egg-info")]
        rel = Path(root).relative_to(src)
        target_dir = dst / rel
        target_dir.mkdir(parents=True, exist_ok=True)
        for fn in files:
            low = fn.lower()
            if any(low.endswith(ext) for ext in ignore_exts):
                continue
            if fn.startswith("__editable__") or fn == "direct_url.json":
                continue
            shutil.copy2(Path(root) / fn, target_dir / fn)


def build_portable_runtime(dst_runtime: Path) -> None:
    py_home = find_base_python_home()
    sp_src = PROJECT_ROOT / ".venv" / "Lib" / "site-packages"
    print(f"[1/4] 打包独立 Python 3.12 运行时：{py_home}")

    # 1. 复制基础 Python 3.12（剔除 include / libs / BUILD / test / idlelib 等无关开发大文件）
    top_skip_dirs = {"BUILD", "include", "libs", "Scripts", "tcl"}
    dst_runtime.mkdir(parents=True, exist_ok=True)
    for item in py_home.iterdir():
        if item.name in top_skip_dirs:
            continue
        dst_item = dst_runtime / item.name
        if item.is_file():
            shutil.copy2(item, dst_item)
        elif item.is_dir():
            if item.name == "Lib":
                copy_clean_tree(
                    item,
                    dst_item,
                    ignore_dirs={"__pycache__", "test", "tests", "idlelib", "turtledemo", "tkinter", "ensurepip", "venv", "lib2to3", "site-packages"},
                    ignore_exts={".pyc", ".pyo"},
                )
            else:
                copy_clean_tree(item, dst_item, ignore_dirs={"__pycache__"}, ignore_exts={".pyc", ".pyo", ".pdb"})

    # 2. 补充 VC++ 14 运行库 DLL（保证裸机 Windows 10 也能直接加载 NumPy/Matplotlib）
    sys32 = Path(r"C:\Windows\System32")
    for dll_name in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll"):
        src_dll = sys32 / dll_name
        dst_dll = dst_runtime / dll_name
        if src_dll.is_file() and not dst_dll.is_file():
            shutil.copy2(src_dll, dst_dll)

    # 3. 复制纯净 site-packages（彻底移除 __editable__ 绝对路径、测试目录与缓存）
    sp_dst = dst_runtime / "Lib" / "site-packages"
    sp_dst.mkdir(parents=True, exist_ok=True)
    print(f"[2/4] 复制预装依赖包（剔除绝对路径与测试文件）：{sp_src}")
    skip_pkg_dirs = {"pip", "setuptools", "wheel", "_pytest", "pytest", "pluggy", "iniconfig"}
    for item in sp_src.iterdir():
        name = item.name
        if name.startswith("__editable__") or name in skip_pkg_dirs or name.startswith(("pip-", "setuptools-", "wheel-")):
            continue
        dst_item = sp_dst / name
        if item.is_file():
            if not name.endswith((".pyc", ".pyo")):
                shutil.copy2(item, dst_item)
        elif item.is_dir():
            copy_clean_tree(
                item,
                dst_item,
                ignore_dirs={"__pycache__", "tests", "test", "testing", "sample_data", "benchmarks"},
                ignore_exts={".pyc", ".pyo", ".c", ".h", ".pyx", ".pxd"},
            )

    # 4. 写入相对路径自定位 sitecustomize.py（任何路径/中文目录/任意盘符 100% 零硬编码可运行）
    sitecust = '''"""MutMap Studio 绿色便携版自动路径定位钩子（无任何硬编码绝对路径）。"""
import os
import sys

_APP_ROOT = os.path.abspath(os.path.join(sys.prefix, ".."))
for _cand in (_APP_ROOT, os.path.join(_APP_ROOT, "vendor", "MutMap-master")):
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.insert(0, _cand)
'''
    (sp_dst / "sitecustomize.py").write_text(sitecust, encoding="utf-8", newline="\n")


def write_portable_helpers(dst_root: Path) -> None:
    debug_bat = """@echo off
chcp 65001 >nul
title MutMap Studio - 绿色便携版（日志调试模式）
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PYTHONNOUSERSITE=1
set MPLBACKEND=Agg
set PYTHONHOME=
set PYTHONPATH=%~dp0;%~dp0vendor\\MutMap-master
"%~dp0runtime\\python.exe" -s -m app.main %*
pause
"""
    (dst_root / "启动MutMap工作台（日志调试模式）.bat").write_text(debug_bat, encoding="utf-8", newline="\r\n")

    readme_txt = """=====================================================================
  MutMap Studio · Windows 全离线免安装绿色便携版（点开即用）
=====================================================================

【零配置快速启动（像 iPhone 一样开箱即用）】
  1. 将本压缩包完整解压到任意目录（支持桌面、D盘及中文/空格路径）。
  2. 直接双击【MutMapStudio.exe】即可启动（无需安装 Python、无需管理员权限、VCF 分析全离线秒开）。
  3. 首页像发邮件一样拖入 .vcf/.vcf.gz（可选 .gff3 + .fa），点击「发送并开始分析」即可直出
     SNP-index 定位图、预测定位区间、候选突变基因与五物种克隆基因表型。

【从 Clean Data / Raw Data (FASTQ) 直接一键出 VCF 与定位图】
  首次在电脑上跑双端 FASTQ 时，只需进入「分析工作台 → Clean Data / Raw Data」，点击页面顶部的
  【✨ 一键自动配置本机环境（免敲命令）】：
  • 全程自动识别最充裕的非 C 盘（如 D:\\WSL\\Ubuntu），绝不占满 C 盘；
  • 自动开启 WSL2、下载并导入 Ubuntu 24.04、配置秒启动与 fastp/minibwa/samtools/bcftools；
  • 若全新电脑需重启一次系统，重登录后自动续装完毕并自动打开工作台，全程无需敲一行命令！
  • 如需纯离线部署，可将缓存镜像放入同级目录 wsl_offline_cache\\ 自动秒级复用。

【故障排查】
  如双击 MutMapStudio.exe 未能打开浏览器，可双击【启动MutMap工作台（日志调试模式）.bat】
  查看终端输出或打开 runs\\studio_launcher.log。
"""
    (dst_root / "README_使用说明.txt").write_text(readme_txt, encoding="utf-8-sig", newline="\r\n")


def _rmtree_robust(path: Path) -> None:
    """Windows 安全删除目录：自动去除只读属性并带短暂重试，防止文件句柄占用导致半删。"""
    import stat
    import time

    if not path.exists():
        return

    def _on_rm_error(func, p, exc_info):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except Exception:
            pass

    for attempt in range(5):
        if not path.exists():
            return
        shutil.rmtree(path, onerror=_on_rm_error)
        if not path.exists():
            return
        time.sleep(0.6 * (attempt + 1))

    if path.exists():
        raise RuntimeError(f"无法清理目录（可能正被程序占用，请先退出运行中的 MutMapStudio.exe）：{path}")


def verify_portable_runtime(stage_dir: Path) -> None:
    """强自检：在清空宿主机 Python 环境变量下验证打包出的运行时可完整加载核心模块。"""
    py_exe = stage_dir / "runtime" / "python.exe"
    enc_init = stage_dir / "runtime" / "Lib" / "encodings" / "__init__.py"
    app_main = stage_dir / "app" / "main.py"
    if not py_exe.is_file() or not enc_init.is_file() or not app_main.is_file():
        raise RuntimeError("便携包自检失败：缺少核心运行时或应用文件！")

    clean_env = {
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows"),
        "COMSPEC": os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe"),
        "TEMP": os.environ.get("TEMP", str(stage_dir)),
        "TMP": os.environ.get("TMP", str(stage_dir)),
        "PATH": r"C:\Windows\System32;C:\Windows",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONNOUSERSITE": "1",
        "MPLBACKEND": "Agg",
        "MPLCONFIGDIR": str(stage_dir / "runs" / ".mplcache"),
    }
    res = subprocess.run(
        [
            str(py_exe),
            "-s",
            "-c",
            "import encodings, fastapi, uvicorn, numpy, pandas, matplotlib, mutmap, app.main, app.chrom_stats; print('SELF_CHECK_OK', mutmap.__version__)",
        ],
        cwd=str(stage_dir),
        env=clean_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0 or "SELF_CHECK_OK" not in res.stdout:
        raise RuntimeError(f"便携包独立运行时自检失败：\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    print(f"      自检通过：{res.stdout.strip()}")


def main() -> None:
    ico_path = LAUNCHER_DIR / "MutMapStudio.ico"
    exe_path = PROJECT_ROOT / "MutMapStudio.exe"

    print("[0/5] 生成应用图标并编译原生 Windows 启动器 MutMapStudio.exe...")
    generate_app_icon(ico_path)
    compile_launcher_exe(ico_path, exe_path)
    print(f"      已生成：{exe_path} ({exe_path.stat().st_size / 1024:.1f} KB)")

    # 先在临时暂存目录构建并完成自检，防止目标目录出现半删/损坏状态
    stage_dir = SCRATCH_ROOT / "MutMap-Studio-Windows-Portable._staging"
    _rmtree_robust(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    # 1. 构建独立运行时
    build_portable_runtime(stage_dir / "runtime")

    # 2. 复制项目核心文件（包含完整官方 VCF 与 FASTQ 示例，离线开箱体验全部三模式）
    print("[3/5] 复制工作台程序、MutMap v3.0.0 引擎与内置示例数据...")
    shutil.copy2(exe_path, stage_dir / "MutMapStudio.exe")
    for fname in ("pyproject.toml", "README.md", "LICENSE", "THIRD_PARTY_LICENSES.md", "CITATION.cff"):
        src = PROJECT_ROOT / fname
        if src.is_file():
            shutil.copy2(src, stage_dir / fname)

    copy_clean_tree(PROJECT_ROOT / "app", stage_dir / "app", ignore_dirs={"__pycache__"}, ignore_exts={".pyc"})
    copy_clean_tree(
        PROJECT_ROOT / "vendor" / "MutMap-master",
        stage_dir / "vendor" / "MutMap-master",
        ignore_dirs={"__pycache__", ".git", ".github", "tests"},
        ignore_exts={".pyc"},
    )
    if (PROJECT_ROOT / "sample_data").is_dir():
        copy_clean_tree(PROJECT_ROOT / "sample_data", stage_dir / "sample_data", ignore_dirs={"__pycache__"})
    if (PROJECT_ROOT / "scripts" / "wsl_setup").is_dir():
        copy_clean_tree(PROJECT_ROOT / "scripts" / "wsl_setup", stage_dir / "scripts" / "wsl_setup", ignore_dirs={"__pycache__"})
    (stage_dir / "runs").mkdir(exist_ok=True)
    write_portable_helpers(stage_dir)

    # 3. 强自检：确认在零宿主机 Python 环境下可完整启动
    print("[4/5] 对便携版独立运行时执行零依赖启动自检...")
    verify_portable_runtime(stage_dir)

    # 清理自检产生的临时字体缓存，保持分发目录干净
    _rmtree_robust(stage_dir / "runs" / ".mplcache")

    # 原子替换目标目录
    _rmtree_robust(PORTABLE_DIR)
    os.replace(stage_dir, PORTABLE_DIR)

    # 4. 压缩生成全离线便携 ZIP（先写临时文件再原子替换）
    print(f"[5/5] 压缩生成全离线便携包：{PORTABLE_ZIP}")
    tmp_zip = SCRATCH_ROOT / "MutMap-Studio-Windows-Portable.zip.tmp"
    if tmp_zip.exists():
        tmp_zip.unlink()
    file_count = 0
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        root_name = PORTABLE_DIR.name
        for root, _, files in os.walk(PORTABLE_DIR):
            for fn in sorted(files):
                fp = Path(root) / fn
                arc = Path(root_name) / fp.relative_to(PORTABLE_DIR)
                zf.write(fp, arc.as_posix())
                file_count += 1
    os.replace(tmp_zip, PORTABLE_ZIP)

    size_mb = PORTABLE_ZIP.stat().st_size / (1024 * 1024)
    print(f"PORTABLE_DIR={PORTABLE_DIR}")
    print(f"PORTABLE_ZIP={PORTABLE_ZIP}")
    print(f"FILE_COUNT={file_count}")
    print(f"SIZE_MB={size_mb:.2f} MB")


if __name__ == "__main__":
    main()
