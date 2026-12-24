param(
    [string]$ApiBase = "http://localhost:8010/api/v1",
    [string]$Username = "admin",
    [string]$Password = "admin123",
    [int]$Iterations = 3,
    [string]$OutputJson = "experiments/results.json"
)

$ErrorActionPreference = "Stop"

function Get-HostPid {
    param([string]$HostName)
    $pidVal = (docker compose exec -T switch bash -c "pgrep -f 'mininet:$HostName' | head -n 1").Trim()
    if (-not $pidVal) { throw "No se encontró PID para $HostName" }
    return $pidVal
}

function Invoke-HostPing {
    param([string]$HostPid, [string]$TargetIp, [int]$Count = 3)
    $out = docker compose exec -T switch bash -c "nsenter -t $HostPid -n ping -c $Count -W 1 $TargetIp 2>&1"
    $text = $out -join "`n"
    $loss = $null
    $avgRtt = $null
    if ($text -match "(\d+)% packet loss") { $loss = [int]$Matches[1] }
    if ($text -match "rtt min/avg/max/mdev = [\d\.]+/([\d\.]+)/") { $avgRtt = [double]$Matches[1] }
    return @{ loss_pct = $loss; avg_rtt_ms = $avgRtt; raw = $text }
}

Write-Host "=== Autenticando en NETCONTROL API ==="
$login = Invoke-RestMethod -Method Post -Uri "$ApiBase/auth/login" -ContentType "application/json" -Body (@{username=$Username; password=$Password} | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($login.access_token)" }

# Asegurar estado limpio
Invoke-RestMethod -Method Post -Uri "$ApiBase/policies/reset" -Headers $headers | Out-Null

$h1Pid = Get-HostPid -HostName "h1"
$h2Pid = Get-HostPid -HostName "h2"

$expA = @()
Write-Host "=== Experimento A: Tradicional (CLI OVS) vs SDN (API REST), $Iterations repeticiones ==="
for ($i = 1; $i -le $Iterations; $i++) {
    # 1. Tradicional: ovs-ofctl add-flow + verificación manual
    $swTrad = [System.Diagnostics.Stopwatch]::StartNew()
    docker compose exec -T switch ovs-ofctl -O OpenFlow13 add-flow s1 "priority=200,ip,nw_src=10.0.0.1,nw_dst=10.0.0.2,nw_proto=1,actions=drop" | Out-Null
    $flowCheck = docker compose exec -T switch ovs-ofctl -O OpenFlow13 dump-flows s1 | Select-String "nw_src=10.0.0.1"
    $swTrad.Stop()

    $pingDuringTrad = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 2
    docker compose exec -T switch ovs-ofctl -O OpenFlow13 del-flows s1 "ip,nw_src=10.0.0.1,nw_dst=10.0.0.2,nw_proto=1" | Out-Null
    $pingAfterTrad = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 2

    # 2. SDN: POST /api/v1/policies (incluye verificación en plano de datos y auditoría)
    $swSdn = [System.Diagnostics.Stopwatch]::StartNew()
    $pol = Invoke-RestMethod -Method Post -Uri "$ApiBase/policies" -Headers $headers -ContentType "application/json" -Body (@{
        name = "expA-run-$i"
        dpid = 1
        src_ip = "10.0.0.1"
        dst_ip = "10.0.0.2"
        action = "deny"
        priority = 200
        protocol = "icmp"
    } | ConvertTo-Json)
    $swSdn.Stop()

    $pingDuringSdn = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 2
    Invoke-RestMethod -Method Delete -Uri "$ApiBase/policies/$($pol.id)" -Headers $headers | Out-Null
    $pingAfterSdn = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 2

    $expA += [pscustomobject]@{
        iteration = $i
        traditional_apply_ms = [math]::Round($swTrad.Elapsed.TotalMilliseconds, 2)
        traditional_blocked_loss_pct = $pingDuringTrad.loss_pct
        traditional_restored_loss_pct = $pingAfterTrad.loss_pct
        traditional_manual_ops = 2
        sdn_apply_ms = [math]::Round($swSdn.Elapsed.TotalMilliseconds, 2)
        sdn_verified = $pol.verified
        sdn_blocked_loss_pct = $pingDuringSdn.loss_pct
        sdn_restored_loss_pct = $pingAfterSdn.loss_pct
        sdn_manual_ops = 1
    }
}

$expB = @()
Write-Host "=== Experimento B: Bloqueo y recuperación SDN, $Iterations repeticiones ==="
for ($i = 1; $i -le $Iterations; $i++) {
    $baseline = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 3

    $pol = Invoke-RestMethod -Method Post -Uri "$ApiBase/policies" -Headers $headers -ContentType "application/json" -Body (@{
        name = "expB-run-$i"
        dpid = 1
        src_ip = "10.0.0.1"
        dst_ip = "10.0.0.2"
        action = "deny"
        priority = 200
        protocol = "icmp"
    } | ConvertTo-Json)

    $blocked = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 2

    $swRec = [System.Diagnostics.Stopwatch]::StartNew()
    Invoke-RestMethod -Method Delete -Uri "$ApiBase/policies/$($pol.id)" -Headers $headers | Out-Null
    $recovered = Invoke-HostPing -HostPid $h1Pid -TargetIp "10.0.0.2" -Count 1
    $swRec.Stop()

    $expB += [pscustomobject]@{
        iteration = $i
        baseline_loss_pct = $baseline.loss_pct
        baseline_avg_rtt_ms = $baseline.avg_rtt_ms
        blocked_loss_pct = $blocked.loss_pct
        recovery_total_ms = [math]::Round($swRec.Elapsed.TotalMilliseconds, 2)
        recovered_loss_pct = $recovered.loss_pct
        recovered_rtt_ms = $recovered.avg_rtt_ms
    }
}

Write-Host "=== Experimento C: Monitorización de tráfico controlado (iperf3 5s) ==="
$metricsBefore = Invoke-RestMethod -Uri "$ApiBase/metrics/summary" -Headers $headers
docker compose exec -d switch bash -c "nsenter -t $h2Pid -n iperf3 -s -1 >/dev/null 2>&1"
Start-Sleep -Seconds 1
$iperfRaw = docker compose exec -T switch bash -c "nsenter -t $h1Pid -n iperf3 -c 10.0.0.2 -t 5 -J"
$iperfJson = ($iperfRaw -join "`n") | ConvertFrom-Json
Start-Sleep -Seconds 1
$metricsAfter = Invoke-RestMethod -Uri "$ApiBase/metrics/summary" -Headers $headers

$p1Before = $metricsBefore.ports | Where-Object { $_.port -eq "1" } | Select-Object -First 1
$p1After = $metricsAfter.ports | Where-Object { $_.port -eq "1" } | Select-Object -First 1

$expC = [pscustomobject]@{
    iperf_bytes_sent = $iperfJson.end.sum_sent.bytes
    iperf_mbps_sent = [math]::Round($iperfJson.end.sum_sent.bits_per_second / 1000000, 2)
    iperf_bytes_received = $iperfJson.end.sum_received.bytes
    iperf_mbps_received = [math]::Round($iperfJson.end.sum_received.bits_per_second / 1000000, 2)
    ovs_port1_rx_bytes_delta = ($p1After.rx_bytes - $p1Before.rx_bytes)
    ovs_port1_rx_packets_delta = ($p1After.rx_packets - $p1Before.rx_packets)
    ovs_port1_tx_bytes_delta = ($p1After.tx_bytes - $p1Before.tx_bytes)
    ovs_port1_tx_packets_delta = ($p1After.tx_packets - $p1Before.tx_packets)
}

$results = [pscustomobject]@{
    timestamp = (Get-Date).ToUniversalTime().ToString("o")
    environment = @{
        topology = "1 OVS switch (s1, OpenFlow13), 2 hosts (h1 10.0.0.1, h2 10.0.0.2), Ryu 4.34"
        iterations = $Iterations
    }
    experiment_a = $expA
    experiment_b = $expB
    experiment_c = $expC
}

$results | ConvertTo-Json -Depth 6 | Set-Content -Path $OutputJson -Encoding UTF8
Write-Host "Resultados guardados en $OutputJson"
$results | ConvertTo-Json -Depth 6
