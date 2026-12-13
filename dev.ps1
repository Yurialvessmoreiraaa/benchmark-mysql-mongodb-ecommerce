# dev.ps1 - controla o ambiente a partir de UM unico terminal (somente ASCII).
# Uso: .\dev.ps1 start | stop | status | pilot
param([Parameter(Mandatory = $true)][ValidateSet("start", "stop", "status", "pilot")][string]$Action)

$root = $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$locust = Join-Path $root ".venv\Scripts\locust.exe"
$compose = Join-Path $root "docker-compose.yml"
$apis = @(@{ Name = "mysql"; Port = 8001 }, @{ Name = "mongo"; Port = 8002 })

function Test-Api($api) {
    try {
        $h = Invoke-RestMethod "http://127.0.0.1:$($api.Port)/health" -TimeoutSec 3
        return $h.backend -eq $api.Name
    } catch { return $false }
}

function Stop-HostApis {
    # encerra uvicorn que tenha sobrado rodando FORA do Docker (libera as portas 8001/8002)
    Get-CimInstance Win32_Process |
        Where-Object { $_.CommandLine -like "*uvicorn*app.main:app*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

function Show-Status {
    foreach ($api in $apis) {
        if (Test-Api $api) { Write-Host "[OK]  API $($api.Name) na porta $($api.Port)" }
        else { Write-Host "[OFF] API $($api.Name) na porta $($api.Port) nao responde" }
    }
    docker compose -f $compose ps
}

function Start-All {
    Stop-HostApis
    Write-Host "Construindo a imagem e subindo bancos e APIs (Docker)..."
    docker compose -f $compose up -d --build --wait
    Show-Status
    foreach ($api in $apis) {
        if (-not (Test-Api $api)) {
            Write-Host "`n--- ultimas linhas do log da API $($api.Name) ---"
            docker compose -f $compose logs --tail 20 "api-$($api.Name)"
        }
    }
}

function Run-Pilot {
    foreach ($api in $apis) {
        Invoke-RestMethod -Method Post "http://127.0.0.1:$($api.Port)/_metrics/reset" | Out-Null
        Write-Host "`n=== Piloto $($api.Name): 10 usuarios, 30 s ==="
        & $locust -f "$root\load-tests\locustfile.py" --headless -u 10 -r 5 -t 30s `
            --host "http://127.0.0.1:$($api.Port)" --csv "$root\results\piloto_$($api.Name)" `
            --reset-stats --only-summary
        Write-Host "`n--- _metrics ($($api.Name)) ---"
        Invoke-RestMethod "http://127.0.0.1:$($api.Port)/_metrics" | ConvertTo-Json -Depth 4
    }
    Write-Host "`n=== Limpeza e conferencia da base ==="
    & $py "$root\load-tests\cleanup.py"
}

switch ($Action) {
    "start"  { Start-All }
    "stop"   { Stop-HostApis; docker compose -f $compose stop; Write-Host "Tudo parado (dados preservados nos volumes)." }
    "status" { Show-Status }
    "pilot"  { Run-Pilot }
}
