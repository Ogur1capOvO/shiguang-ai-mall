# 一键启动拾光市集（后端 + 前端），进程脱离 PowerShell 会话，关掉终端也不会停
#
# 用法：在 mall-vue 目录执行
#   pwsh -File scripts/start-all.ps1          # 启动（已在跑的会跳过）
#   pwsh -File scripts/start-all.ps1 -Stop    # 停止
#   pwsh -File scripts/start-all.ps1 -Status  # 看状态
param(
  [switch]$Stop,
  [switch]$Status,
  [int]$BackendPort = 8080,
  [int]$FrontendPort = 5273
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot          # mall-vue
$shots = Join-Path $root '.shots'
$serverDir = Join-Path $root 'server-python'
New-Item -ItemType Directory -Force -Path $shots | Out-Null

function Get-ListenPid([int]$port) {
  (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
    Select-Object -First 1).OwningProcess
}

function Show-Status {
  $b = Get-ListenPid $BackendPort
  $f = Get-ListenPid $FrontendPort
  "{0} 后端  http://127.0.0.1:{1}  {2}" -f ($(if ($b) { '[运行中]' } else { '[未启动]' })), $BackendPort, $(if ($b) { "PID $b" } else { '' })
  "{0} 前端  http://localhost:{1}  {2}" -f ($(if ($f) { '[运行中]' } else { '[未启动]' })), $FrontendPort, $(if ($f) { "PID $f" } else { '' })
  if ($b) {
    try { "       健康检查 " + (Invoke-RestMethod "http://127.0.0.1:$BackendPort/api/health" -TimeoutSec 5).data.service }
    catch { "       健康检查失败：$($_.Exception.Message)" }
  }
}

if ($Stop) {
  foreach ($port in @($BackendPort, $FrontendPort)) {
    $p = Get-ListenPid $port
    if ($p) { Stop-Process -Id $p -Force; "已停止端口 $port（PID $p）" } else { "端口 $port 本来就没在跑" }
  }
  exit 0
}

if ($Status) { Show-Status; exit 0 }

# 后端
$backendPid = Get-ListenPid $BackendPort
if ($backendPid) {
  "后端已在运行（PID $backendPid），跳过"
} else {
  if (-not (Test-Path (Join-Path $serverDir '.venv'))) { throw '缺少 Python 虚拟环境，请先在 server-python 目录执行 uv sync' }
  $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
  if (-not $uv) { throw '找不到 uv，请先安装 uv（https://docs.astral.sh/uv/）' }
  $p = Start-Process -FilePath $uv -ArgumentList 'run', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', "$BackendPort" `
    -WorkingDirectory $serverDir `
    -RedirectStandardOutput (Join-Path $shots 'backend.out.log') `
    -RedirectStandardError (Join-Path $shots 'backend.err.log') `
    -WindowStyle Hidden -PassThru
  "后端启动中（PID $($p.Id)）…"
  $ok = $false
  for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 800
    try { Invoke-RestMethod "http://127.0.0.1:$BackendPort/api/health" -TimeoutSec 2 | Out-Null; $ok = $true; break } catch {}
  }
  if ($ok) { "后端就绪 → http://127.0.0.1:$BackendPort" } else { "后端 30 秒内没起来，看日志：$shots\backend.out.log" }
}

# 前端
$frontendPid = Get-ListenPid $FrontendPort
if ($frontendPid) {
  "前端已在运行（PID $frontendPid），跳过"
} else {
  $env:SG_POLLING = '1'   # Windows 上文件监听容易 EBUSY，用轮询更稳
  $node = (Get-Command node -ErrorAction SilentlyContinue).Source
  if (-not $node) { throw '找不到 node，请先安装 Node 18+' }
  if (-not (Test-Path (Join-Path $root 'node_modules'))) { throw '缺少 node_modules，请先执行 pnpm install' }
  $p = Start-Process -FilePath $node -ArgumentList 'node_modules\vite\bin\vite.js', '--port', "$FrontendPort", '--strictPort' `
    -WorkingDirectory $root `
    -RedirectStandardOutput (Join-Path $shots 'vite.out.log') `
    -RedirectStandardError (Join-Path $shots 'vite.err.log') `
    -WindowStyle Hidden -PassThru
  "前端启动中（PID $($p.Id)）…"
  $ok = $false
  for ($i = 0; $i -lt 25; $i++) {
    Start-Sleep -Milliseconds 800
    try { Invoke-WebRequest "http://localhost:$FrontendPort/" -TimeoutSec 2 -UseBasicParsing | Out-Null; $ok = $true; break } catch {}
  }
  if ($ok) { "前端就绪 → http://localhost:$FrontendPort" } else { "前端 20 秒内没起来，看日志：$shots\vite.err.log" }
}

''
Show-Status
''
'用户端  http://localhost:{0}/' -f $FrontendPort
'后台    http://localhost:{0}/admin/login' -f $FrontendPort
