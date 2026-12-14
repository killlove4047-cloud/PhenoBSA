#!/usr/bin/env bash
set -euo pipefail
set -E

# Sanitize PATH so Windows /mnt/c/... Conda/curl/tar shims never hijack Linux commands in WSL2
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL="${LC_ALL:-C.UTF-8}"

ENV_NAME="${1:-mutmap}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONDA_ROOT=""
SOLVER_BIN=""

trap 'rc=$?; echo "[ERROR] setup_bioenv.sh line ${BASH_LINENO[0]:-?} failed (rc=$rc): ${BASH_COMMAND} | CONDA_ROOT=${CONDA_ROOT:-none} | PATH=$PATH" >&2; exit "$rc"' ERR

if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
    echo "[1/3] Checking prerequisites and Conda / Mamba..."
else
    echo "[1/3] 检查基础工具与 Conda / Mamba..."
fi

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
            printf '%s\n' "$cand"
            return 0
        fi
    done
    return 1
}

CONDA_ROOT="$(find_linux_conda || true)"

if [ -z "$CONDA_ROOT" ]; then
    if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
        echo "Conda missing. Installing Miniforge3 in $HOME/miniforge3 ..."
    else
        echo "未检测到 Conda，正在自动安装轻量 Miniforge3 到 $HOME/miniforge3 ..."
    fi
    if [ -n "${MINIFORGE_CACHE_SH:-}" ] && [ -s "$MINIFORGE_CACHE_SH" ]; then
        if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
            echo "Installing Miniforge3 from the local cache..."
        else
            echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        fi
        bash "$MINIFORGE_CACHE_SH" -b -u -p "$HOME/miniforge3"
    elif [ -s "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" ]; then
        if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
            echo "Installing Miniforge3 from the local cache..."
        else
            echo "检测到本地预下载缓存，直接离线安装 Miniforge3..."
        fi
        bash "/mnt/d/WSL/cache/Miniforge3-Linux-x86_64.sh" -b -u -p "$HOME/miniforge3"
    else
        download_file "https://mirrors.tuna.tsinghua.edu.cn/github-release/conda-forge/miniforge/LatestRelease/Miniforge3-Linux-x86_64.sh" /tmp/miniforge.sh \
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
    if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
        echo "Configuring the Tsinghua Bioconda mirror in ~/.condarc..."
    else
        echo "检测到清华 Bioconda 镜像高速可用，写入 ~/.condarc 加速装包..."
    fi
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

if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
    echo "[2/3] Creating or updating environment: $ENV_NAME ..."
else
    echo "[2/3] 创建/更新生信环境: $ENV_NAME ..."
fi
"$SOLVER_BIN" env create -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME" \
    || "$SOLVER_BIN" env update -y -f "$SCRIPT_DIR/environment_upstream.yml" -n "$ENV_NAME"

if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
    echo "[3/3] Checking tool versions..."
else
    echo "[3/3] 验证核心上游工具版本..."
fi
export PATH="$CONDA_ROOT/envs/$ENV_NAME/bin:$PATH"
conda activate "$ENV_NAME" >/dev/null 2>&1 || true
fastp --version
samtools --version | head -n 1
bcftools --version | head -n 1
command -v tabix
command -v minibwa || command -v bwa-mem2 || command -v bwa

echo ""
if [ "${PHENOBSA_UI_LANG:-zh}" = en ]; then
    echo "[Complete] Environment $ENV_NAME ready. Select Check environment to enable local runs."
else
    echo "[完成] 上游环境 $ENV_NAME 已就绪！现在可在 MutMap Studio 点击「重新检测环境」并一键端到端运行。"
fi
