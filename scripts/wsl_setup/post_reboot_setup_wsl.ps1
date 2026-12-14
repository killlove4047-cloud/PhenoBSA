#Requires -Version 5.1
param(
    [string]$AutoLaunchExe = ""
)
<#
  MutMap Studio · 重启后自动续装 WSL2 (Ubuntu 24.04) 与上游生信工具链
  特点：
  1. 自动适配 Windows 10 / 11（含 LTSC，无需 Microsoft Store）
  2. 智能挑选剩余空间最充裕的非 C 盘（D/E/F...）安装 Ubuntu 虚拟磁盘，绝不占满 C 盘
  3. 自动优化秒级冷启动（systemd=false），并自动安装 Miniforge3 + fastp / minibwa / bwa-mem2 / samtools / bcftools
  4. 完成后自动启动 MutMapStudio.exe 网页工作台，无需用户手动操作
#>

$ErrorActionPreference = "Stop"
$PhenoEnglish = $false
try {
    $PhenoPreference = Join-Path $PSScriptRoot "..\..\runs\.ui-language"
    if (Test-Path -LiteralPath $PhenoPreference) {
        $PhenoEnglish = ([IO.File]::ReadAllText($PhenoPreference).Trim() -eq "en")
    }
} catch { $PhenoEnglish = $false }

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SetupShWin = Join-Path $ScriptDir "setup_bioenv.sh"

function Convert-WinToWslPath([string]$WinPath) {
    $full = [System.IO.Path]::GetFullPath($WinPath)
    if ($full -match '^([A-Za-z]):\\(.*)$') {
        $drive = $Matches[1].ToLower()
        $rest = $Matches[2] -replace '\\', '/'
        return "/mnt/$drive/$rest"
    }
    return ($full -replace '\\', '/')
}

function Get-WslDistros {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "wsl.exe"
    $psi.Arguments = "-l -q"
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    $ms = New-Object System.IO.MemoryStream
    $p.StandardOutput.BaseStream.CopyTo($ms)
    $p.WaitForExit()
    $bytes = $ms.ToArray()
    if ($bytes.Length -eq 0) { return @() }
    $txt = if ($bytes -contains 0) {
        [System.Text.Encoding]::Unicode.GetString($bytes).TrimStart([char]0xFEFF)
    } else {
        [System.Text.Encoding]::UTF8.GetString($bytes)
    }
    if ($p.ExitCode -ne 0 -or $txt -match 'wsl\.exe') { return @() }
    $list = @()
    foreach ($line in ($txt -split "`r?`n")) {
        $n = $line.Trim().Replace("`0", "")
        if ($n -and -not $n.StartsWith("Windows") -and -not $n.StartsWith("适用于") -and ($n -notmatch '^(?i)(docker-desktop|rancher-desktop|podman-machine|k3d-|minikube)')) {
            $list += $n
        }
    }
    return $list
}

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host $(if ($PhenoEnglish) { "  PhenoBSA · WSL2 Ubuntu and analysis tools" } else { "  MutMap Studio · WSL2 Ubuntu + 上游生信工具链一键部署" }) -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

Write-Host $(if ($PhenoEnglish) { "`n[1/4] Checking the WSL2 kernel and default version..." } else { "`n[1/4] 校验 WSL2 内核与默认版本..." }) -ForegroundColor Yellow
wsl --set-default-version 2 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) {
    Write-Host $(if ($PhenoEnglish) { "Updating the WSL2 kernel (--web-download)..." } else { "正在更新 WSL2 内核组件（--web-download）..." }) -ForegroundColor Yellow
    wsl --update --web-download
    wsl --set-default-version 2
}

$distros = Get-WslDistros
$targetDistro = "Ubuntu"

if ($distros -contains "Ubuntu") {
    Write-Host $(if ($PhenoEnglish) { "[2/4] Using the existing Ubuntu distribution." } else { "[2/4] 检测到已存在 WSL 发行版：Ubuntu，直接复用。" }) -ForegroundColor Green
} elseif ($distros.Count -gt 0) {
    $targetDistro = $distros[0]
    Write-Host $(if ($PhenoEnglish) { "[2/4] Using the existing WSL distribution ${targetDistro}." } else { "[2/4] 检测到已存在 WSL 发行版：$targetDistro，直接复用。" }) -ForegroundColor Green
} else {
    Write-Host $(if ($PhenoEnglish) { "[2/4] Preparing to install Ubuntu on an available drive..." } else { "[2/4] 尚未安装 Ubuntu，准备部署到充裕磁盘空间..." }) -ForegroundColor Yellow
    $baseDrive = "C:"
    $bestFree = 0
    foreach ($drv in (Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null -and $_.Name.Length -eq 1 })) {
        $freeGb = $drv.Free / 1GB
        if ($drv.Name -eq "D" -and $freeGb -ge 20) { $baseDrive = "D:"; break }
        if ($drv.Name -ne "C" -and $freeGb -ge 15 -and $freeGb -gt $bestFree) {
            $bestFree = $freeGb
            $baseDrive = "$($drv.Name):"
        }
    }
    $wslRoot = Join-Path $baseDrive "WSL\Ubuntu"
    $cacheDir = Join-Path $baseDrive "WSL\cache"
    New-Item -ItemType Directory -Force -Path $wslRoot, $cacheDir | Out-Null

    $rootfsTar = Join-Path $cacheDir "ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz"
    $offlineTar = Join-Path (Split-Path -Parent (Split-Path -Parent $ScriptDir)) "wsl_offline_cache\ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz"
    if ((Test-Path $offlineTar) -and ((Get-Item $offlineTar).Length -gt 250000000)) {
        $rootfsTar = $offlineTar
    }
    $mirrorUrl = "https://mirrors.nju.edu.cn/ubuntu-cloud-images/wsl/releases/24.04/current/ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz"
    $officialUrl = "https://cloud-images.ubuntu.com/wsl/releases/24.04/current/ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz"

    Write-Host $(if ($PhenoEnglish) { "  - Installation directory · ${wslRoot}" } else { "  - 目标安装目录：$wslRoot（保护 C 盘空间）" }) -ForegroundColor Gray
    if ((Test-Path $rootfsTar) -and ((Get-Item $rootfsTar).Length -gt 350000000)) {
        Write-Host $(if ($PhenoEnglish) { "  - Using the cached Ubuntu 24.04 LTS image." } else { "  - 检测到已预下载的 Ubuntu 24.04 LTS 镜像，跳过下载直接导入！" }) -ForegroundColor Green
    } else {
        Write-Host $(if ($PhenoEnglish) { "  - Downloading the Ubuntu 24.04 LTS WSL image with resume support..." } else { "  - 正在下载官方 Ubuntu 24.04 LTS WSL 镜像（优先南京大学国内镜像，支持断点续传）..." }) -ForegroundColor Gray
        & curl.exe -fL -C - --retry 3 --progress-bar "$mirrorUrl" -o "$rootfsTar"
        if ($LASTEXITCODE -ne 0) {
            Write-Host $(if ($PhenoEnglish) { "  - Retrying with the official Ubuntu source..." } else { "  - 镜像源回退至 Ubuntu 官方源..." }) -ForegroundColor Yellow
            & curl.exe -fL -C - --retry 3 --progress-bar "$officialUrl" -o "$rootfsTar"
        }
        if ($LASTEXITCODE -ne 0) {
            throw $(if ($PhenoEnglish) { "Unable to download the Ubuntu 24.04 WSL image. Check the network and try again." } else { "下载 Ubuntu 24.04 WSL 镜像失败，请检查网络连接后重试。" })
        }
    }

    Write-Host $(if ($PhenoEnglish) { "  - Importing Ubuntu into WSL2 (about 10–30 seconds)..." } else { "  - 正在导入 Ubuntu 到 WSL2（约 10-30 秒）..." }) -ForegroundColor Gray
    & wsl --import Ubuntu "$wslRoot" "$rootfsTar" --version 2
    if ($LASTEXITCODE -ne 0) {
        throw $(if ($PhenoEnglish) { "wsl --import failed. Verify that Windows has restarted and CPU virtualization is enabled." } else { "wsl --import 导入失败。请确认已完成系统重启且 BIOS 虚拟化已开启。" })
    }
    & wsl --set-default Ubuntu
    # 关闭非必要 systemd，避免 Ubuntu 24.04 WSL 冷启动等待 60 秒
    & wsl -d Ubuntu -- bash -lc "printf '[boot]\nsystemd=false\n' > /etc/wsl.conf"
    & wsl --shutdown
    Start-Sleep -Seconds 2
    Write-Host $(if ($PhenoEnglish) { "  - Ubuntu 24.04 LTS installed in ${wslRoot}." } else { "  - Ubuntu 24.04 LTS 已成功部署至 $wslRoot！" }) -ForegroundColor Green
}

Write-Host $(if ($PhenoEnglish) { "`n[3/4] Installing Miniforge3 and the mutmap environment in ${targetDistro}..." } else { "`n[3/4] 在 $targetDistro 中安装 Miniforge3 与 BSA 上游工具链 (mutmap 环境)..." }) -ForegroundColor Yellow
foreach ($lfFile in @($SetupShWin, (Join-Path $ScriptDir "environment_upstream.yml"))) {
    if (Test-Path -LiteralPath $lfFile) {
        $rawBytes = [IO.File]::ReadAllBytes($lfFile)
        $rawText = [System.Text.Encoding]::UTF8.GetString($rawBytes)
        if ($rawText.Contains("`r")) {
            $cleanBytes = [System.Text.Encoding]::UTF8.GetBytes($rawText.Replace("`r`n", "`n").Replace("`r", "`n"))
            [IO.File]::WriteAllBytes($lfFile, $cleanBytes)
        }
    }
}
$setupShWsl = Convert-WinToWslPath $SetupShWin
$PhenoLocale = if ($PhenoEnglish) { "en" } else { "zh" }
& wsl -d $targetDistro env "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" "PHENOBSA_UI_LANG=$PhenoLocale" bash "$setupShWsl" mutmap
if ($LASTEXITCODE -ne 0) {
    throw $(if ($PhenoEnglish) { "Tool installation failed. Check the log above for details." } else { "生信环境安装脚本执行失败，请查看上方报错日志。" })
}

Write-Host $(if ($PhenoEnglish) { "`n[4/4] Verifying the analysis tools..." } else { "`n[4/4] 最终验证全部上游命令..." }) -ForegroundColor Yellow
$verifyCmd = 'export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$HOME/miniforge3/envs/mutmap/bin"; source "$HOME/miniforge3/etc/profile.d/conda.sh" 2>/dev/null || true; conda activate mutmap 2>/dev/null || true; for t in fastp minibwa bwa-mem2 bwa samtools bcftools tabix; do command -v "$t" >/dev/null 2>&1 && echo "  [OK] $t" || echo "  [MISSING] $t"; done'
& wsl -d $targetDistro bash -lc $verifyCmd

Write-Host "`n==================================================================" -ForegroundColor Green
Write-Host $(if ($PhenoEnglish) { "  Setup complete. You can now process FASTQ files in PhenoBSA." } else { "  全部就绪！现在可在 MutMap Studio 中一键从 FASTQ 跑到定位图！" }) -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
if ($AutoLaunchExe -and (Test-Path $AutoLaunchExe)) {
    Write-Host $(if ($PhenoEnglish) { "Reopening the PhenoBSA workspace..." } else { "正在自动为您打开 MutMap Studio 工作台..." }) -ForegroundColor Cyan
    Start-Process -FilePath $AutoLaunchExe -WorkingDirectory (Split-Path -Parent $AutoLaunchExe)
}
