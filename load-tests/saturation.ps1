# saturation.ps1 - piloto de saturacao (somente ASCII).
# Roda N usuarios por S segundos em cada banco e mede CPU (API, banco, Locust, maquina) e
# leitura de disco do banco. Faz o pre-aquecimento do cache antes de cada banco.
# Uso: .\load-tests\saturation.ps1                    (500 usuarios, 60 s, com warm-up)
#      .\load-tests\saturation.ps1 -Users 100 -Seconds 45
#      .\load-tests\saturation.ps1 -NoWarmup           (sem pre-aquecimento, para comparar)
param([int]$Users = 500, [int]$Seconds = 60, [switch]$NoWarmup)

$root = Split-Path $PSScriptRoot -Parent
$locust = Join-Path $root ".venv\Scripts\locust.exe"
$py = Join-Path $root ".venv\Scripts\python.exe"
$rate = [math]::Max(1, [int]($Users / 10))
New-Item -ItemType Directory -Force -Path "$root\results\logs" | Out-Null
$targets = @(
    @{ Name = "mysql"; Port = 8001; Api = "bench-api-mysql"; Db = "bench-mysql" },
    @{ Name = "mongo"; Port = 8002; Api = "bench-api-mongo"; Db = "bench-mongo" }
)

function ConvertTo-MB([string]$text) {
    if ($text -notmatch '^([\d\.]+)\s*([A-Za-z]+)$') { return 0 }
    $n = [double]$Matches[1]
    switch -Regex ($Matches[2]) {
        '^[kK]' { return $n / 1024 }
        '^M'    { return $n }
        '^G'    { return $n * 1024 }
        default { return $n / 1048576 }
    }
}

$logical = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
$vm = docker info --format "{{.NCPU}} CPUs, {{.MemTotal}} bytes de RAM"
Write-Host "Maquina: $logical processadores logicos | VM do Docker: $vm"

foreach ($t in $targets) {
    if (-not $NoWarmup) {
        Write-Host ""
        & $py "$root\load-tests\warmup.py" --backend $t.Name
    }
    Invoke-RestMethod -Method Post "http://127.0.0.1:$($t.Port)/_metrics/reset" | Out-Null
    $log = "$root\results\logs\saturation_$($t.Name)"
    Write-Host "`n=== $($t.Name): $Users usuarios por $Seconds s ==="

    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $locust -WindowStyle Hidden -PassThru `
        -ArgumentList "-f", "$root\load-tests\locustfile.py", "--headless", "-u", ([string]$Users), `
            "-r", ([string]$rate), "-t", "$($Seconds)s", "--host", "http://127.0.0.1:$($t.Port)", `
            "--reset-stats", "--only-summary" `
        -RedirectStandardOutput "$log.out.txt" -RedirectStandardError "$log.err.txt"

    $apiCpu = @(); $dbCpu = @(); $hostCpu = @(); $dbRead = @(); $locustCpu = @()
    while (-not $p.HasExited) {
        $lines = docker stats --no-stream --format "{{.Name}};{{.CPUPerc}};{{.BlockIO}}" $t.Api $t.Db
        foreach ($l in $lines) {
            $f = $l -split ";"
            $v = [double]($f[1] -replace "%", "")
            if ($f[0] -eq $t.Api) { $apiCpu += $v }
            else { $dbCpu += $v; $dbRead += (ConvertTo-MB (($f[2] -split " / ")[0])) }
        }
        $hostCpu += (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime
        # o locust.exe e so um lancador: usa-se o processo python/locust mais ocupado
        $busiest = Get-CimInstance Win32_PerfFormattedData_PerfProc_Process |
            Where-Object { $_.Name -like 'python*' -or $_.Name -like 'locust*' } |
            Measure-Object -Property PercentProcessorTime -Maximum
        $locustCpu += $busiest.Maximum
    }
    $clock.Stop()

    $a = $apiCpu | Select-Object -Skip 5 | Measure-Object -Average -Maximum
    $d = $dbCpu | Select-Object -Skip 5 | Measure-Object -Average -Maximum
    $h = $hostCpu | Select-Object -Skip 5 | Measure-Object -Average -Maximum
    $readMB = 0
    if ($dbRead.Count -gt 1) { $readMB = $dbRead[-1] - $dbRead[0] }
    Write-Host ("CPU da API    (% de 1 nucleo): media {0:N0}  pico {1:N0}   [{2} amostras]" -f $a.Average, $a.Maximum, $a.Count)
    Write-Host ("CPU do banco  (% de 1 nucleo): media {0:N0}  pico {1:N0}" -f $d.Average, $d.Maximum)
    $lc = $locustCpu | Select-Object -Skip 5 | Measure-Object -Average -Maximum
    Write-Host ("CPU do Locust (% de 1 nucleo): media {0:N0}  pico {1:N0}" -f $lc.Average, $lc.Maximum)
    Write-Host ("CPU da maquina inteira (%):    media {0:N0}  pico {1:N0}" -f $h.Average, $h.Maximum)
    Write-Host ("Leitura de disco do banco durante o teste (MB): {0:N0}" -f $readMB)
    Select-String -Path "$log.out.txt", "$log.err.txt" -Pattern "Aggregated" | ForEach-Object { $_.Line }

    Write-Host "--- get_order visto pela API (ms) ---"
    Start-Sleep -Seconds 2
    $m = Invoke-RestMethod "http://127.0.0.1:$($t.Port)/_metrics"
    $m.get_order | Format-List
    Write-Host "--- requisicoes por worker da API (pid: quantidade) ---"
    $m._by_worker | Format-List
}

Write-Host "`n=== Limpeza e conferencia da base ==="
& $py "$root\load-tests\cleanup.py"
