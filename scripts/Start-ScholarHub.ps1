[CmdletBinding()]
param(
    [switch]$SkipWsl,
    [switch]$NoBrowser,
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string]$MySqlServiceName = 'MySQL80',
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string]$WslDistribution = 'Ubuntu-24.04'
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'Use-Utf8.ps1')

$backendDirectory = Join-Path $projectRoot 'backend'
$frontendDirectory = Join-Path $projectRoot 'frontend'
$backendPython = Join-Path $backendDirectory '.venv\Scripts\python.exe'
$viteEntry = Join-Path $frontendDirectory 'node_modules\vite\bin\vite.js'
$frontendUrl = 'http://127.0.0.1:5173/login'
$runtimeDirectory = Join-Path $env:LOCALAPPDATA 'ScholarHub\startup'
$statePath = Join-Path $runtimeDirectory 'services.json'
$runDirectory = Join-Path $runtimeDirectory (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$state = [pscustomobject]@{ project_root = $projectRoot; backend = $null; frontend = $null; wsl = $null }
$startupMutex = $null
$hasMutex = $false

function Write-Step {
    param([string]$Message)
    Write-Host "[ScholarHub] $Message" -ForegroundColor Cyan
}

function Join-ProcessArguments {
    param([string[]]$Values)
    # Start-Process 在 Windows PowerShell 5 中会重新拼接参数，须保留空格和内嵌引号。
    $encoded = foreach ($value in $Values) {
        if ($value.Length -gt 0 -and $value -notmatch '[\s"]') { $value; continue }
        $quoted = [regex]::Replace($value, '(\\*)"', '$1$1\"')
        $quoted = [regex]::Replace($quoted, '(\\+)$', '$1$1')
        '"' + $quoted + '"'
    }
    return ($encoded -join ' ')
}

function Invoke-CapturedProcess {
    param([string]$FilePath, [string[]]$Arguments, [string]$WorkingDirectory = $projectRoot,
          [int]$TimeoutSeconds = 30)
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $FilePath
    $info.Arguments = Join-ProcessArguments $Arguments
    $info.WorkingDirectory = $WorkingDirectory
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = [Text.Encoding]::UTF8
    $info.StandardErrorEncoding = [Text.Encoding]::UTF8
    $process = New-Object Diagnostics.Process
    $process.StartInfo = $info
    try {
        if (-not $process.Start()) { throw '无法创建环境检查进程。' }
        $stdoutTask = $process.StandardOutput.ReadToEndAsync()
        $stderrTask = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
            $process.Kill()
            $process.WaitForExit()
            throw "环境检查超过 $TimeoutSeconds 秒，请检查对应运行环境。"
        }
        return [pscustomobject]@{
            ExitCode = $process.ExitCode
            Stdout = $stdoutTask.GetAwaiter().GetResult()
            Stderr = $stderrTask.GetAwaiter().GetResult()
        }
    } finally { $process.Dispose() }
}

function Get-ProcessInfo {
    param([int]$ProcessId)
    return Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
}

function Test-CommandMarker {
    param($ProcessInfo, [string]$Marker)
    return ($null -ne $ProcessInfo -and $null -ne $ProcessInfo.CommandLine -and
        $ProcessInfo.CommandLine.IndexOf($Marker, [StringComparison]::OrdinalIgnoreCase) -ge 0)
}

function Get-ListenerOwner {
    param([int]$Port, [string]$Kind)
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) { return $null }
    $owners = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
    if ($owners.Count -ne 1) { throw "端口 $Port 存在多个监听进程，请先核对。" }
    $processInfo = Get-ProcessInfo ([int]$owners[0])
    if ($Kind -eq 'frontend' -and (Test-CommandMarker $processInfo $viteEntry)) { return $processInfo }
    if ($Kind -eq 'backend') {
        $candidate = $processInfo
        # venv 的 Windows Python 启动器可能再创建一个实际解释器进程。
        for ($depth = 0; $depth -lt 4 -and $null -ne $candidate; $depth++) {
            if ((Test-CommandMarker $candidate $backendPython) -and
                (Test-CommandMarker $candidate 'uvicorn')) { return $candidate }
            $candidate = Get-ProcessInfo ([int]$candidate.ParentProcessId)
        }
    }
    throw "端口 $Port 已被其他或无法确认归属的进程占用（PID $($owners[0])）。请核对后再启动；脚本不会结束该进程。"
}

function New-ProcessRecord {
    param($ProcessInfo, [string]$OutputLog = '', [string]$ErrorLog = '')
    return [pscustomobject]@{
        pid = [int]$ProcessInfo.ProcessId
        created_utc = $ProcessInfo.CreationDate.ToUniversalTime().ToString('o')
        output_log = $OutputLog
        error_log = $ErrorLog
    }
}

function Save-State {
    $temporaryState = Join-Path $runtimeDirectory ("services-$PID.tmp")
    $json = $state | ConvertTo-Json -Depth 5
    [IO.File]::WriteAllText($temporaryState, $json, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temporaryState -Destination $statePath -Force
}

function Start-HiddenProcess {
    param([string]$FilePath, [string[]]$Arguments, [string]$WorkingDirectory, [string]$Name)
    $outputLog = Join-Path $runDirectory "$Name.log"
    $errorLog = Join-Path $runDirectory "$Name.err.log"
    $process = Start-Process -FilePath $FilePath -ArgumentList (Join-ProcessArguments $Arguments) `
        -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $outputLog -RedirectStandardError $errorLog
    $processInfo = Get-ProcessInfo $process.Id
    if ($null -eq $processInfo) { throw "$Name 启动后立即退出，请查看 $errorLog" }
    return New-ProcessRecord $processInfo $outputLog $errorLog
}

function Ensure-MySql {
    $service = Get-Service -Name $MySqlServiceName -ErrorAction SilentlyContinue
    if ($null -eq $service) {
        throw "找不到 MySQL 服务 $MySqlServiceName。请先安装并配置 MySQL，或用 -MySqlServiceName 指定已有服务。"
    }
    if ($service.Status -eq 'Running') { Write-Step "MySQL：$MySqlServiceName 已运行"; return }
    Write-Step "正在启动 MySQL 服务 $MySqlServiceName"
    try { Start-Service -Name $MySqlServiceName -ErrorAction Stop }
    catch {
        $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
        if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw "MySQL 服务未能启动，请在 Windows 服务或事件查看器中检查 $MySqlServiceName。"
        }
        Write-Step '启动 MySQL 需要管理员权限，请接受 Windows UAC 提示。'
        # 只提升启动服务这一条操作，前后端仍使用当前用户运行。
        $helper = "`$ErrorActionPreference='Stop'; Start-Service -Name '$MySqlServiceName'; (Get-Service -Name '$MySqlServiceName').WaitForStatus('Running',[TimeSpan]::FromSeconds(30))"
        $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($helper))
        try {
            $serviceShell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
            $elevated = Start-Process -FilePath $serviceShell `
                -ArgumentList @('-NoLogo', '-NoProfile', '-NonInteractive', '-EncodedCommand', $encoded) `
                -Verb RunAs -WindowStyle Hidden -Wait -PassThru
            if ($elevated.ExitCode -ne 0) { throw '服务启动进程未成功。' }
        } catch { throw '管理员启动未完成。请在 Windows 服务中启动 MySQL 后，再次运行本脚本。' }
    }
    $service = Get-Service -Name $MySqlServiceName
    $service.WaitForStatus('Running', [TimeSpan]::FromSeconds(30))
    Write-Step 'MySQL 服务已就绪'
}

function Ensure-Wsl {
    $wslCommand = Get-Command wsl.exe -ErrorAction SilentlyContinue
    if ($null -eq $wslCommand) { throw '找不到 WSL。仅启动网页可使用 -SkipWsl；完整模式需先准备现有 WSL 环境。' }
    Write-Step "正在检查 WSL：$WslDistribution（首次唤醒可能稍慢）"
    $probe = @'
set -eu
if [ -x "$HOME/scholarhub-analytics/.venv/bin/python" ]; then
    py="$HOME/scholarhub-analytics/.venv/bin/python"
else
    py=$(command -v python3)
fi
exec "$py" - <<'SCHOLARHUB_RUNTIME'
import json, os, shutil, subprocess, sys
import pyspark
java = shutil.which('java')
if not java:
    raise RuntimeError('Java is missing')
version = subprocess.run([java, '-version'], capture_output=True, text=True, check=True, timeout=10)
print(json.dumps({'python': sys.executable, 'pyspark': pyspark.__version__,
                  'java': (version.stderr or version.stdout).splitlines()[0],
                  'zoneinfo': os.path.isfile('/usr/share/zoneinfo/Asia/Shanghai')}))
SCHOLARHUB_RUNTIME
'@
    $probe = $probe.Replace("`r`n", "`n")
    $result = Invoke-CapturedProcess $wslCommand.Source @('--distribution', $WslDistribution, '--exec', 'sh', '-lc', $probe) -TimeoutSeconds 45
    if ($result.ExitCode -ne 0) {
        $result.Stderr | Out-File (Join-Path $runDirectory 'wsl-check.err.log')
        throw "WSL/PySpark/Java 检查失败。用 wsl -l -v 核对发行版；仅启动网页可加 -SkipWsl。日志：$runDirectory"
    }
    $runtime = $result.Stdout.Trim() | ConvertFrom-Json
    Write-Step "WSL 已就绪：PySpark $($runtime.pyspark)；$($runtime.java)"
    $keepAlive = $null
    if ($null -ne $state.wsl) {
        $candidate = Get-ProcessInfo ([int]$state.wsl.pid)
        if ((Test-CommandMarker $candidate 'sleep infinity') -and
            (Test-CommandMarker $candidate $WslDistribution) -and
            $candidate.CreationDate.ToUniversalTime().ToString('o') -eq $state.wsl.created_utc) {
            $keepAlive = $candidate
        }
    }
    if ($null -eq $keepAlive) {
        $state.wsl = Start-HiddenProcess $wslCommand.Source `
            @('--distribution', $WslDistribution, '--exec', 'sleep', 'infinity') $projectRoot 'wsl'
        Save-State
    }
    if ($runtime.zoneinfo) {
        $zonePath = "\\wsl.localhost\$WslDistribution\usr\share\zoneinfo"
        if (Test-Path -LiteralPath (Join-Path $zonePath 'Asia\Shanghai')) { $env:PYTHONTZPATH = $zonePath }
    }
}

function Test-BackendEnvironment {
    $probe = @'
import json, sys
phase = 'dependencies'
try:
    import uvicorn
    from sqlalchemy import inspect
    from app.core.config import get_settings, get_security_settings, get_ai_settings
    from app.core.database import check_database_connection, get_engine
    from app.models.base import Base
    import app.models
    phase = 'configuration'
    settings, security, ai = get_settings(), get_security_settings(), get_ai_settings()
    if not settings.database_url:
        raise ValueError('DATABASE_URL is missing')
    phase = 'database'
    database = check_database_connection()
    missing = sorted(set(Base.metadata.tables) - set(inspect(get_engine()).get_table_names()))
    if missing:
        print(json.dumps({'ok': False, 'phase': 'schema', 'missing_tables': missing}))
        sys.exit(1)
    print(json.dumps({'ok': True, 'database': database, 'tables': len(Base.metadata.tables),
                      'app_name': settings.app_name, 'api_prefix': settings.api_v1_prefix,
                      'ai_key_present': bool(ai.deepseek_api_key)}))
except Exception as error:
    print(json.dumps({'ok': False, 'phase': phase, 'error_type': type(error).__name__}))
    sys.exit(1)
'@
    $result = Invoke-CapturedProcess $backendPython @('-B', '-X', 'utf8', '-c', $probe) $backendDirectory
    try { $check = $result.Stdout.Trim() | ConvertFrom-Json }
    catch { throw "后端环境检查未完成，请核对 backend/.venv 和依赖。日志目录：$runDirectory" }
    if ($result.ExitCode -ne 0 -or -not $check.ok) {
        $check | ConvertTo-Json -Depth 3 | Out-File (Join-Path $runDirectory 'backend-check.json')
        switch ($check.phase) {
            'dependencies' { throw '后端依赖不完整，请按 README 准备 backend/.venv。' }
            'configuration' { throw '后端配置未通过校验，请检查 backend/.env 中数据库、JWT 和模型配置。不会输出密钥值。' }
            'schema' { throw "数据库缺少所需表：$($check.missing_tables -join ', ')。请先核对迁移；脚本不会自动建表。" }
            default { throw '数据库连接失败，请核对 MySQL 服务、目标库及 backend/.env 的连接配置。' }
        }
    }
    Write-Step "数据库连接正常：$($check.database)，所需 $($check.tables) 张表齐备"
    if (-not $check.ai_key_present) { Write-Host '[提示] 模型密钥未填写，网页可用，AI 功能需补齐 backend/.env。' -ForegroundColor Yellow }
    return $check
}

function Wait-HttpReady {
    param([string]$Url, [string]$Kind, [string]$ExpectedName = '', [int]$TimeoutSeconds = 30)
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) {
                if ($Kind -eq 'backend') {
                    $body = $response.Content | ConvertFrom-Json
                    if ($body.status -eq 'ok' -and $body.service -eq $ExpectedName) { return }
                } elseif ($response.Content -match '/@vite/client') { return }
            }
        } catch { }
        Start-Sleep -Milliseconds 400
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "$Kind 未在 $TimeoutSeconds 秒内就绪，请查看服务错误日志：$runDirectory"
}

try {
    $startupMutex = New-Object Threading.Mutex($false, 'Local\ScholarHub.Startup.8000.5173')
    try { $hasMutex = $startupMutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $hasMutex = $true }
    if (-not $hasMutex) { throw '另一份 ScholarHub 启动脚本正在运行，请等待它完成。' }
    foreach ($path in @($backendPython, $viteEntry, (Join-Path $backendDirectory '.env'))) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "缺少 $path，请先按 README 准备已有运行环境。" }
    }
    $nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
    if ($null -eq $nodeCommand) { throw '找不到 Node.js，请先按 README 配置 Node.js。' }
    $backendOwner = Get-ListenerOwner 8000 'backend'
    $frontendOwner = Get-ListenerOwner 5173 'frontend'
    New-Item -ItemType Directory -Path $runDirectory -Force | Out-Null
    if (Test-Path -LiteralPath $statePath) {
        try {
            $saved = Get-Content -LiteralPath $statePath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($saved.project_root -eq $projectRoot) { $state = $saved }
        } catch { Write-Step '旧启动记录不可用，本次重新核对进程归属。' }
    }
    Write-Step "项目目录：$projectRoot"
    Ensure-MySql
    if (-not $SkipWsl) { Ensure-Wsl } else { Write-Step '本次仅启动网页，跳过 WSL 环境准备。' }
    $backendCheck = Test-BackendEnvironment
    $healthUrl = 'http://127.0.0.1:8000' + $backendCheck.api_prefix + '/health'

    if ($null -eq $backendOwner) {
        Write-Step '正在后台启动 FastAPI（8000）'
        $state.backend = Start-HiddenProcess $backendPython `
            @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000') $backendDirectory 'backend'
        Save-State
    } else { Write-Step "复用本项目后端（PID $($backendOwner.ProcessId)）" }
    Wait-HttpReady $healthUrl 'backend' $backendCheck.app_name

    if ($null -eq $frontendOwner) {
        Write-Step '正在后台启动 Vite（5173）'
        $state.frontend = Start-HiddenProcess $nodeCommand.Source `
            @($viteEntry, '--host', '127.0.0.1', '--port', '5173', '--strictPort') $frontendDirectory 'frontend'
        Save-State
    } else { Write-Step "复用本项目前端（PID $($frontendOwner.ProcessId)）" }
    Wait-HttpReady $frontendUrl 'frontend'
    Write-Host ''
    Write-Host 'ScholarHub 启动完成，可以开始注册和复现。' -ForegroundColor Green
    Write-Host "登录页面：$frontendUrl"
    Write-Host '接口文档：http://127.0.0.1:8000/docs'
    Write-Host "日志与进程记录：$runtimeDirectory"
    Write-Host '关闭启动器窗口后，后台服务会继续运行。'
    if (-not $NoBrowser) { Start-Process -FilePath $frontendUrl }
} catch {
    Write-Host ''
    Write-Host "启动未完成：$($_.Exception.Message)" -ForegroundColor Red
    Write-Host "可用日志：$runtimeDirectory"
    Write-Host '已启动的服务会保留，处理提示后可再次运行。'
    exit 1
} finally {
    if ($hasMutex) { $startupMutex.ReleaseMutex() }
    if ($null -ne $startupMutex) { $startupMutex.Dispose() }
}
