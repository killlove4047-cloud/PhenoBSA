#!/usr/bin/env bash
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
    if [ -n "${MINIFORGE_CACHE_SH:-}" ] && [ -s "$MINIFORGE_CACHE_SH" ]; then
        echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        bash "$MINIFORGE_CACHE_SH" -b -p "$HOME/miniforge3"
    elif [ -s "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" ]; then
        echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        bash "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" -b -p "$HOME/miniforge3"
    else
        curl -fsSL "https://mirrors.tuna.tsinghua.edu.cn/github-release/conda-forge/miniforge/LatestRelease/Miniforge3-Linux-x86_64.sh" -o /tmp/miniforge.sh             || curl -fsSL "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh" -o /tmp/miniforge.sh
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
