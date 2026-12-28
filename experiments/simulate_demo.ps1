param(
    [string]$ApiBase = "http://localhost:8010/api/v1",
    [string]$Username = "admin",
    [string]$Password = "admin123"
)

$ErrorActionPreference = "Stop"

Write-Host "=== 1. Autenticando en NETCONTROL ==="
$login = Invoke-RestMethod -Method Post -Uri "$ApiBase/auth/login" -ContentType "application/json" -Body (@{username=$Username; password=$Password} | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($login.access_token)" }

Write-Host "=== 2. Limpiando políticas previas ==="
Invoke-RestMethod -Method Post -Uri "$ApiBase/policies/reset" -Headers $headers | Out-Null

Write-Host "=== 3. Instalando políticas distribuidas en la topología de 3 capas ==="
$policiesToCreate = @(
    @{ name = "permitir-tcp-h1-h4"; apply_all_switches = $true; src_ip = "10.0.0.1"; dst_ip = "10.0.0.4"; action = "allow"; priority = 150; protocol = "tcp" },
    @{ name = "bloquear-icmp-h5-h2"; apply_all_switches = $true; src_ip = "10.0.0.5"; dst_ip = "10.0.0.2"; action = "deny"; priority = 200; protocol = "icmp" },
    @{ name = "bloquear-udp-h3-h6"; apply_all_switches = $true; src_ip = "10.0.0.3"; dst_ip = "10.0.0.6"; action = "deny"; priority = 200; protocol = "udp" }
)

foreach ($p in $policiesToCreate) {
    $created = Invoke-RestMethod -Method Post -Uri "$ApiBase/policies" -Headers $headers -ContentType "application/json" -Body ($p | ConvertTo-Json)
    Write-Host "  + $($created.name): dpids=$($created.dpids -join ',') verified=$($created.verified)"
}

Write-Host "=== 4. Simulando tráfico normal (línea base) ==="
docker compose exec -T switch /app/sim_traffic.sh normal
Invoke-RestMethod -Method Post -Uri "$ApiBase/anomalies/scan" -Headers $headers | Out-Null

Write-Host "=== 5. Simulando ráfaga de tráfico anómalo ==="
docker compose exec -T switch /app/sim_traffic.sh anomaly
$scan = Invoke-RestMethod -Method Post -Uri "$ApiBase/anomalies/scan" -Headers $headers

Write-Host "=== 6. Resumen final ==="
$polList = Invoke-RestMethod -Uri "$ApiBase/policies" -Headers $headers
Write-Host "Políticas activas: $($polList.total)"
Write-Host "Anomalías detectadas: $($scan.total)"
$scan.anomalies | Select-Object -First 3 | ForEach-Object {
    Write-Host "  ! [$($_.severity)] $($_.reason) -> sugerencia: $($_.suggested_policy.action) $($_.suggested_policy.src_ip)->$($_.suggested_policy.dst_ip)"
}
