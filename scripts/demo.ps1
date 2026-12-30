#requires -Version 7.2
[CmdletBinding()]
param(
    [ValidateSet('up','check','status','stop','logs')]
    [string] $Action = 'up',
    [ValidateRange(1024,65535)][int] $Port = 18080,
    [ValidateRange(1024,65535)][int] $KafkaPort = 19092
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$composeArgs = @('compose','--project-name','shiguang-demo','--env-file','.env.demo','-f','docker-compose.yml')
function Invoke-DemoCompose {
    docker @composeArgs @args
    if ($LASTEXITCODE -ne 0) { throw "Compose 操作失败，请检查上方错误和 Docker Desktop 状态。" }
}
function Test-DemoPort([int]$Number) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$Number)
    try { $listener.Start() }
    catch { throw "本机端口 $Number 已占用，请指定其他 -Port 或 -KafkaPort。" }
    finally { $listener.Stop() }
}
$overrides = @{
    MALL_ENV_FILE='./.env.demo'; WEB_PORT="$Port"; WEB_HOST='127.0.0.1'
    KAFKA_HOST_PORT="$KafkaPort"; MYSQL_PASSWORD=$null; MYSQL_DB=$null
    APP_ENV=$null; SEED_ENABLED=$null
}
$saved = @{}
Push-Location $root
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw '请先安装 Docker 和 Compose。' }
    docker compose version
    if ($LASTEXITCODE) { throw '缺少 Docker Compose 插件。' }
    $os = docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -or $os -ne 'linux') { throw '请先启动 Docker 的 Linux 容器引擎。' }
    if ($Port -eq $KafkaPort) { throw 'Web 和 Kafka 端口必须不同。' }
    if (-not (Test-Path -LiteralPath '.env.demo')) {
        if ($Action -notin 'up','check') { throw '未找到 .env.demo，请先执行 check。' }
        $password = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
        $key = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
        $file = [IO.File]::Open((Join-Path $root '.env.demo'),[IO.FileMode]::CreateNew)
        try {
            $content = @('APP_ENV=dev','SEED_ENABLED=true','MYSQL_DB=mall_demo','MYSQL_USER=root',
                "MYSQL_PASSWORD=$password","JWT_SECRET=$key",'DEEPSEEK_API_KEY=',
                'GUIDE_VECTOR_PATH=/app/vectors/guide.db') -join "`n"
            $bytes = [Text.Encoding]::UTF8.GetBytes($content + "`n")
            $file.Write($bytes,0,$bytes.Length)
        } finally { $file.Dispose() }
        Write-Host '已创建独立配置 .env.demo，请保留该文件并勿提交。'
    }
    foreach ($name in $overrides.Keys) {
        $saved[$name] = [Environment]::GetEnvironmentVariable($name)
        if ($null -eq $overrides[$name]) { Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue }
        else { [Environment]::SetEnvironmentVariable($name,$overrides[$name]) }
    }
    Invoke-DemoCompose config --quiet
    switch ($Action) {
        'stop' { Invoke-DemoCompose down; return }
        'status' { Invoke-DemoCompose ps; return }
        'logs' { Invoke-DemoCompose logs --tail 60 api nginx; return }
    }
    $running = @(Invoke-DemoCompose ps --services --status running)
    if ('nginx' -notin $running) { Test-DemoPort $Port }
    if ('kafka' -notin $running) { Test-DemoPort $KafkaPort }
    foreach ($folder in 'bge-zh','reranker','clip') {
        if (-not (Test-Path "server-python/models/$folder")) {
            Write-Warning "未发现可选模型目录 $folder，详见 docs/AI.md"
        }
    }
    Write-Host "Compose 配置和端口检查通过。Web $Port，Kafka $KafkaPort。"
    if ($Action -eq 'check') { return }
    Invoke-DemoCompose up -d --build --wait --wait-timeout 300
    $url = "http://127.0.0.1:$Port"
    foreach ($path in '/api/health/ready','/admin/login') {
        $res = Invoke-WebRequest "$url$path" -TimeoutSec 10 -MaximumRetryCount 3 -RetryIntervalSec 2
        if ($res.StatusCode -ne 200) { throw "访问 $path 失败" }
        if ($path -eq '/admin/login' -and $res.Content -notmatch 'id="app"') { throw '未找到前端入口' }
    }
    Write-Host "买家端 $url/    后台 $url/admin/login"
} finally {
    foreach ($name in $saved.Keys) {
        if ($null -eq $saved[$name]) { Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue }
        else { [Environment]::SetEnvironmentVariable($name,$saved[$name]) }
    }
    Pop-Location
}
