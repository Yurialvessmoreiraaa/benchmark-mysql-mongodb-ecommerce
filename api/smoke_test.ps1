# smoke_test.ps1 - exercita os 5 endpoints. Uso: .\api\smoke_test.ps1 -Port 8001
param([int]$Port = 8001)
$base = "http://127.0.0.1:$Port"
$root = Split-Path $PSScriptRoot -Parent
$senha = ((Get-Content "$root\.env" | Where-Object { $_ -match '^MYSQL_ROOT_PASSWORD=' }) -split '=', 2)[1]
$addr = [int](docker exec bench-mysql mysql -uroot "-p$senha" ecommerce -N -e "SELECT id FROM addresses WHERE user_id = 82052 LIMIT 1;" 2>$null)

$h = Invoke-RestMethod "$base/health"
Write-Host "[OK] health: backend=$($h.backend)"

$o = Invoke-RestMethod "$base/orders/4"
Write-Host "[OK] GET /orders/4: status=$($o.status) itens=$($o.items.Count) historico=$($o.status_history.Count) total=$($o.total_amount)"

$l = Invoke-RestMethod "$base/customers/82052/orders?limit=5"
Write-Host "[OK] GET /customers/82052/orders: $(@($l).Count) pedido(s)"

$body = @{ customer_id = 82052; shipping_address_id = $addr; payment_method = "pix";
           items = @(@{ product_id = 509; quantity = 2 }, @{ product_id = 82; quantity = 1 }) } | ConvertTo-Json -Depth 5
$c = Invoke-RestMethod -Method Post -Uri "$base/orders" -ContentType "application/json" -Body $body
Write-Host "[OK] POST /orders: order_id=$($c.order_id) total=$($c.total_amount)"

$n = Invoke-RestMethod "$base/orders/$($c.order_id)"
Write-Host "[OK] pedido novo lido: status=$($n.status) itens=$($n.items.Count) total=$($n.total_amount)"

$p = Invoke-RestMethod -Method Patch -Uri "$base/orders/$($c.order_id)/status" -ContentType "application/json" -Body '{"status":"processing"}'
$n = Invoke-RestMethod "$base/orders/$($c.order_id)"
Write-Host "[OK] PATCH status: agora=$($n.status) historico=$($n.status_history.Count)"

Invoke-RestMethod -Method Delete -Uri "$base/orders/$($c.order_id)" | Out-Null
try { Invoke-RestMethod "$base/orders/$($c.order_id)" | Out-Null; Write-Host "[ERRO] pedido ainda existe" }
catch { Write-Host "[OK] DELETE: pedido removido (404 ao reler)" }

Start-Sleep -Seconds 2   # os workers descarregam as metricas a cada 0,5 s
Invoke-RestMethod "$base/_metrics" | ConvertTo-Json -Depth 4
