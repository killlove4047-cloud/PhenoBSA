param(
    [switch]$Reset,
    [switch]$SetupOnly,
    [switch]$NoBrowser,
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"
$PhenoEnglish = $false
try {
    $PhenoPreference = Join-Path $PSScriptRoot "..\runs\.ui-language"
    if (Test-Path -LiteralPath $PhenoPreference) {
        $PhenoEnglish = ([IO.File]::ReadAllText($PhenoPreference).Trim() -eq "en")
    }
} catch { $PhenoEnglish = $false }

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$VenvDir = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

function Write-Banner {
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "   PhenoBSA · End-to-End BSA-seq & Phenotype Cloning Workbench" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
}

function Show-HardwarePrecheck {
    Write-Host "------------------------------------------------------------" -ForegroundColor DarkCyan
    Write-Host $(if ($PhenoEnglish) { "  [System check] CPU, memory, disk space and supported analyses" } else { "  [装前体检] 本机 CPU / 内存 / 硬盘容量与分析可行性评估" }) -ForegroundColor Cyan
    Write-Host "------------------------------------------------------------" -ForegroundColor DarkCyan
    try {
        $cs = Get-CimInstance Win32_ComputerSystem -ErrorAction Stop
        $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
        $cpuCores = [int]$cs.NumberOfLogicalProcessors
        $totalRamGB = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
        $availRamGB = [math]::Round(($os.FreePhysicalMemory * 1KB) / 1GB, 1)
        $wslRamGB = [math]::Round([math]::Max(1.0, $totalRamGB * 0.5), 1)

        # 读取用户自定义 .wslconfig 内存上限（若存在）
        $wslCfg = Join-Path $env:USERPROFILE ".wslconfig"
        if (Test-Path $wslCfg) {
            foreach ($ln in (Get-Content $wslCfg -ErrorAction SilentlyContinue)) {
                if ($ln -match "^\s*memory\s*=\s*([0-9.]+)\s*(gb|g|mb|m)\s*$") {
                    $val = [double]$Matches[1]
                    $unit = $Matches[2].ToLower()
                    $wslRamGB = if ($unit.StartsWith("g")) { [math]::Round($val, 1) } else { [math]::Round($val / 1024.0, 1) }
                }
            }
        }

        $appDrive = (Split-Path -Qualifier $ProjectRoot).ToUpper()
        $disks = Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" -ErrorAction Stop | Sort-Object DeviceID
        $cFreeGB = 0.0
        $bestNonC = $null
        $maxFreeGB = 0.0

        Write-Host ($(if ($PhenoEnglish) { "  CPU · {0} logical cores" } else { "  CPU 核心   : {0} 逻辑核" }) -f $cpuCores)
        Write-Host ($(if ($PhenoEnglish) { "  Memory · {0:N1} GB ({1:N1} GB free, about {2:N1} GB for WSL2)" } else { "  物理内存   : {0:N1} GB（当前可用 {1:N1} GB；WSL2 预计可用约 {2:N1} GB）" }) -f $totalRamGB, $availRamGB, $wslRamGB)
        Write-Host $(if ($PhenoEnglish) { "  Local drives" } else { "  本地硬盘   :" })
        foreach ($d in $disks) {
            $tot = [math]::Round($d.Size / 1GB, 1)
            $free = [math]::Round($d.FreeSpace / 1GB, 1)
            $pct = if ($d.Size -gt 0) { [math]::Round((($d.Size - $d.FreeSpace) / $d.Size) * 100, 0) } else { 0 }
            $id = $d.DeviceID.ToUpper()
            if ($id -eq "C:") { $cFreeGB = $free }
            else {
                if ($null -eq $bestNonC -or $free -gt $bestNonC.FreeGB) {
                    $bestNonC = [PSCustomObject]@{ Drive = $id; FreeGB = $free }
                }
            }
            if ($free -gt $maxFreeGB) { $maxFreeGB = $free }

            $tags = @()
            if ($id -eq "C:") { $tags += $(if ($PhenoEnglish) { "System" } else { "系统盘" }) }
            if ($id -eq $appDrive) { $tags += $(if ($PhenoEnglish) { "Application" } else { "当前安装盘" }) }
            $tagStr = if ($tags.Count -gt 0) { " [" + ($tags -join " / ") + "]" } else { "" }
            $color = if ($id -eq "C:" -and $free -lt 20) { "Yellow" } elseif ($free -ge 100) { "Green" } else { "Gray" }
            Write-Host ($(if ($PhenoEnglish) { "    - {0}  {1,6:N1} GB free of {2,6:N1} GB ({3}% used){4}" } else { "    - {0}  剩余 {1,6:N1} GB / 总计 {2,6:N1} GB（已用 {3}%）{4}" }) -f $id, $free, $tot, $pct, $tagStr) -ForegroundColor $color
        }

        $workDrive = if ($null -ne $bestNonC) { $bestNonC.Drive } else { "C:" }
        $workFreeGB = if ($null -ne $bestNonC) { $bestNonC.FreeGB } else { $cFreeGB }

        Write-Host ""
        Write-Host $(if ($PhenoEnglish) { "  System recommendations" } else { "  分析能力预判与建议：" }) -ForegroundColor Cyan
        if ($totalRamGB -ge 4 -and $maxFreeGB -ge 2) {
            Write-Host $(if ($PhenoEnglish) { "    [OK] VCF mapping, sample comparison, trait lookup and primer design are supported." } else { "    [OK]     VCF 定位克隆 / 材料对比 / 5 物种表型 / 引物设计 -> 流畅畅跑（几秒出图）" }) -ForegroundColor Green
        } else {
            Write-Host $(if ($PhenoEnglish) { "    [Warning] Memory or disk space is low. Free at least 5 GB before installation." } else { "    [警告]   磁盘空间或内存严重不足，请先释放至少 5 GB 磁盘空间后再安装运行！" }) -ForegroundColor Red
        }

        if ($totalRamGB -ge 24 -and $workFreeGB -ge 120 -and $cpuCores -ge 6) {
            Write-Host ($(if ($PhenoEnglish) { "    [OK] Local FASTQ processing is supported for rice, Arabidopsis, tomato and soybean. Cache drive · {0}" } else { "    [OK]     水稻/拟南芥/番茄/大豆 Clean & Raw Data 本机一键端到端 -> 推荐畅跑（自动使用 {0} 盘缓存）" }) -f $workDrive) -ForegroundColor Green
        } elseif ($totalRamGB -ge 15 -and $workFreeGB -ge 60) {
            Write-Host $(if ($PhenoEnglish) { "    [Supported] Low-memory sorting is enabled for rice and Arabidopsis. Close unused programs." } else { "    [可跑]   水稻/拟南芥 Clean & Raw Data 本机端到端 -> 可运行（已自动启用低内存防爆排序，建议关闭多余软件）" }) -ForegroundColor Yellow
        } else {
            Write-Host ($(if ($PhenoEnglish) { "    [Note] Resources are limited ({0:N0} GB RAM, {1:N0} GB free). Use VCF mode or export a server script for large FASTQ datasets." } else { "    [建议]   本机内存 ({0:N0}G) 或数据盘剩余 ({1:N0}G) 偏紧 -> 主推 VCF 秒出图；几十 GB FASTQ 建议导出『服务器脚本包』" }) -f $totalRamGB, $workFreeGB) -ForegroundColor Yellow
        }

        if ($totalRamGB -ge 30 -and $workFreeGB -ge 200) {
            Write-Host $(if ($PhenoEnglish) { "    [Note] For maize (~2.3 Gb), consider memory=22GB in .wslconfig. For wheat (~14.5 Gb), use a server." } else { "    [提示]   玉米 (~2.3Gb) 可在 .wslconfig 设 memory=22GB 后运行；小麦 (~14.5Gb) 推荐服务器出 VCF" }) -ForegroundColor Gray
        } else {
            Write-Host $(if ($PhenoEnglish) { "    [Note] For large genomes such as maize or wheat, use Linux server scripts and import the VCF locally." } else { "    [提示]   玉米/小麦等大基因组 FASTQ 推荐导出实验室 Linux 服务器脚本包，出 VCF 后回本机出图" }) -ForegroundColor Gray
        }

        if ($cFreeGB -gt 0 -and $cFreeGB -lt 20) {
            if ($null -ne $bestNonC) {
                Write-Host ($(if ($PhenoEnglish) { "  [Storage] Only {0:N1} GB free on C. Store FASTQ files elsewhere. WSL2 and caches will use {1} ({2:N1} GB free)." } else { "  [空间保护] C 盘仅剩 {0:N1} GB！请勿把原始 FASTQ 放在 C 盘/桌面；工作台将自动把 WSL2 与大文件缓存放到 {1} 盘（剩余 {2:N1} GB）。" }) -f $cFreeGB, $bestNonC.Drive, $bestNonC.FreeGB) -ForegroundColor Yellow
            } else {
                Write-Host ($(if ($PhenoEnglish) { "  [Storage warning] Only {0:N1} GB free on C. Free disk space or connect an external SSD." } else { "  [空间警告] C 盘仅剩 {0:N1} GB 且无其他分区，强烈建议先清理磁盘或外接移动 SSD！" }) -f $cFreeGB) -ForegroundColor Red
            }
        }
    } catch {
        Write-Host $(if ($PhenoEnglish) { "  [Note] System check skipped. Open System in the workspace for details." } else { "  [提示] 装前硬件预检已跳过（进入网页后可随时点击右上角「硬件体检」查看详细建议）。" }) -ForegroundColor Gray
    }
    Write-Host "------------------------------------------------------------" -ForegroundColor DarkCyan
    Write-Host ""
}

function Find-Uv {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:USERPROFILE ".local\bin\uv.exe"),
        (Join-Path $env:USERPROFILE ".cargo\bin\uv.exe"),
        (Join-Path $env:LOCALAPPDATA "uv\uv.exe")
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    return $null
}

function Test-VenvHealthy {
    if (-not (Test-Path $VenvPython)) { return $false }
    try {
        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $out = & $VenvPython -c "import app, mutmap, fastapi, uvicorn, matplotlib, pandas, numpy; print('READY')" 2>$null
        $code = $LASTEXITCODE
        $ErrorActionPreference = $prevPref
        return ($code -eq 0 -and ($out -match "READY"))
    } catch {
        return $false
    }
}

Write-Banner
Show-HardwarePrecheck

if ($Reset) {
    Write-Host $(if ($PhenoEnglish) { "[Reset] Removing the previous local environment (.venv)..." } else { "[重置] 正在清理旧的本地虚拟环境 (.venv)..." }) -ForegroundColor Yellow
    if (Test-Path $VenvDir) {
        Remove-Item -Recurse -Force $VenvDir
    }
}

$needSetup = -not (Test-VenvHealthy)

if ($needSetup) {
    Write-Host $(if ($PhenoEnglish) { "[Setup] Preparing an isolated Python environment for this copy of PhenoBSA." } else { "[首次配置] 检测到本地运行环境尚未就绪（或文件夹位置已移动），将自动为您配置独立 Python 环境。" }) -ForegroundColor Yellow
    Write-Host $(if ($PhenoEnglish) { "Setup preserves existing Python installations. This may take a few minutes." } else { "提示：全程不会修改或影响您电脑原有的 Python 或系统环境变量，首次安装大约需要 1-2 分钟。" }) -ForegroundColor Gray
    Write-Host ""

    $uvExe = Find-Uv
    if (-not $uvExe) {
        Write-Host $(if ($PhenoEnglish) { "[1/3] Downloading the uv environment manager..." } else { "[1/3] 正在自动下载轻量环境管理器 uv..." }) -ForegroundColor Cyan
        try {
            Invoke-RestMethod "https://astral.sh/uv/install.ps1" | Invoke-Expression
        } catch {
            Write-Host $(if ($PhenoEnglish) { "[Error] Cannot download uv. Check your network or proxy and try again." } else { "[错误] 下载 uv 失败，请检查网络连接（若在代理环境下请先开启代理后重试）。" }) -ForegroundColor Red
            Write-Host $_.Exception.Message -ForegroundColor Red
            exit 1
        }
        $uvExe = Find-Uv
        if (-not $uvExe) {
            Write-Host $(if ($PhenoEnglish) { "[Error] uv.exe not found after installation. Close the window and try again." } else { "[错误] 未能定位安装后的 uv.exe，请重启命令行或重新双击尝试。" }) -ForegroundColor Red
            exit 1
        }
    } else {
        Write-Host $(if ($PhenoEnglish) { "[1/3] Using the existing uv at $uvExe" } else { "[1/3] 已检测到本地 uv：$uvExe" }) -ForegroundColor Green
    }

    if (Test-Path $VenvDir) {
        Write-Host $(if ($PhenoEnglish) { "      Cleaning up the previous invalid virtual environment..." } else { "      正在清理失效的旧虚拟环境..." }) -ForegroundColor Gray
        Remove-Item -Recurse -Force $VenvDir
    }

    Write-Host $(if ($PhenoEnglish) { "[2/3] Creating an isolated Python 3.12 environment..." } else { "[2/3] 正在创建独立 Python 3.12 虚拟环境..." }) -ForegroundColor Cyan
    & $uvExe venv --python 3.12 $VenvDir
    if ($LASTEXITCODE -ne 0) {
        Write-Host $(if ($PhenoEnglish) { "[Error] Could not create the Python 3.12 environment. Check the network connection." } else { "[错误] 创建 Python 3.12 虚拟环境失败，请检查网络连通性。" }) -ForegroundColor Red
        exit 1
    }

    Write-Host $(if ($PhenoEnglish) { "[3/3] Installing MutMap v3.0 and the workspace dependencies..." } else { "[3/3] 正在安装 MutMap v3.0 引擎与可视化工作台依赖..." }) -ForegroundColor Cyan
    $vendorMutmap = Join-Path $ProjectRoot "vendor\MutMap-master"
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $uvExe pip install --python $VenvPython -e $ProjectRoot -e $vendorMutmap
    $installCode = $LASTEXITCODE
    if ($installCode -ne 0) {
        Write-Host $(if ($PhenoEnglish) { "      The default package source failed. Retrying with the Tsinghua mirror..." } else { "      默认源安装超时或失败，正在自动切换国内清华大学镜像源重试..." }) -ForegroundColor Yellow
        & $uvExe pip install --python $VenvPython --default-index "https://pypi.tuna.tsinghua.edu.cn/simple" -e $ProjectRoot -e $vendorMutmap
        $installCode = $LASTEXITCODE
    }
    $ErrorActionPreference = $prevPref

    if ($installCode -ne 0 -or -not (Test-VenvHealthy)) {
        Write-Host $(if ($PhenoEnglish) { "[Error] Dependency installation incomplete. Check your network and relaunch." } else { "[错误] 依赖安装未完成，请检查网络连接后再次双击本脚本重试。" }) -ForegroundColor Red
        exit 1
    }

    Write-Host ""
    Write-Host $(if ($PhenoEnglish) { "[Complete] Local environment ready." } else { "[完成] 本地独立环境已配置成功！今后双击启动将直接秒开。" }) -ForegroundColor Green
    Write-Host ""
}

if ($SetupOnly) {
    Write-Host $(if ($PhenoEnglish) { "Environment verification passed. Exiting setup-only mode." } else { "环境初始化检验通过（SetupOnly 模式退出）。" }) -ForegroundColor Green
    exit 0
}

Write-Host $(if ($PhenoEnglish) { "Opening the local workspace. Keep this window open while using PhenoBSA." } else { "正在启动本地可视化工作台（浏览器将自动打开，使用期间请勿关闭此窗口）..." }) -ForegroundColor Cyan
$pyArgs = @("-m", "app.main")
if ($NoBrowser) { $pyArgs += "--no-browser" }
if ($Port -gt 0) { $pyArgs += @("--port", "$Port") }

& $VenvPython @pyArgs
exit $LASTEXITCODE
