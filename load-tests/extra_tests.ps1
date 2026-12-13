# extra_tests.ps1 - Teste A (travas InnoDB) e Teste B (10 ensaios de 500 usuarios na MESMA sessao, ordem alternada).
# Mesmo protocolo do experimento: contêineres novos a cada ensaio, cleanup, warmup, Locust 500 usuarios, 190 s.
$root = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$out = Join-Path $root "results\extra"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$dbpw = ((Get-Content "$root\.env" | Where-Object { $_ -match '^MYSQL_ROOT_PASSWORD=' }) -split '=', 2)[1]
$order = "mysql","mongo","mongo","mysql","mysql","mongo","mongo","mysql","mysql","mongo"
$cfg = @{ mysql = @{ port = 8001; svc = @("mysql","api-mysql") }; mongo = @{ port = 8002; svc = @("mongodb","api-mongo") } }

function Get-Locks {
    $h = @{}
    docker exec -e MYSQL_PWD=$dbpw bench-mysql mysql -uroot -N -e "SHOW GLOBAL STATUS LIKE 'Innodb_row_lock%'" 2>$null |
        ForEach-Object { $p = $_ -split "\s+"; if ($p.Count -ge 2) { $h[$p[0]] = [double]$p[1] } }
    return $h
}

$rows = @()
for ($i = 0; $i -lt $order.Count; $i++) {
    $b = $order[$i]; $c = $cfg[$b]
    $tag = "{0:D2}_{1}" -f ($i + 1), $b
    Write-Host "`n=== Ensaio $($i+1)/$($order.Count): $b (500 usuarios) $(Get-Date -Format HH:mm:ss) ==="
    docker compose down | Out-Null
    docker compose up -d --wait $c.svc | Out-Null
    & $py load-tests\cleanup.py --backend $b --no-verify | Out-Null
    & $py load-tests\warmup.py --backend $b | Out-Null
    $before = $null
    if ($b -eq "mysql") { $before = Get-Locks }
    & $py -m locust -f load-tests\locustfile.py --headless -u 500 -r 50 -t 190s `
        --host "http://127.0.0.1:$($c.port)" --reset-stats --csv "$out\$tag" --only-summary *> "$out\$tag.log"
    $waits = $null; $ltime = $null
    if ($b -eq "mysql") {
        $after = Get-Locks
        $waits = $after["Innodb_row_lock_waits"] - $before["Innodb_row_lock_waits"]
        $ltime = $after["Innodb_row_lock_time"] - $before["Innodb_row_lock_time"]
    }
    & $py load-tests\cleanup.py --backend $b --no-verify | Out-Null
    $agg = Import-Csv "$out\${tag}_stats.csv" | Where-Object { $_.Name -eq "Aggregated" }
    $rows += [pscustomobject]@{
        ordem = $i + 1; backend = $b; rps = [math]::Round([double]$agg."Requests/s", 1)
        p95_ms = [double]$agg."95%"; falhas = [int]$agg."Failure Count"
        lock_waits = $waits; lock_time_ms = $ltime
    }
    Write-Host ("rps={0}  p95={1} ms  falhas={2}  lock_waits={3}  lock_time_ms={4}" -f $rows[-1].rps, $rows[-1].p95_ms, $rows[-1].falhas, $waits, $ltime)
    $rows | Export-Csv "$out\resumo.csv" -NoTypeInformation -Encoding utf8
}
docker compose down | Out-Null
Write-Host "`n=== RESUMO ==="
$rows | Format-Table -AutoSize
$rows | Group-Object backend | ForEach-Object {
    $r = $_.Group.rps | Sort-Object
    Write-Host ("{0}: mediana rps = {1} | min {2} | max {3}" -f $_.Name, $r[[int][math]::Floor($r.Count / 2)], $r[0], $r[-1])
}