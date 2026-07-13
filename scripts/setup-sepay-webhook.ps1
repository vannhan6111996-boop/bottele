# Chay tu thu muc goc project:  .\scripts\setup-sepay-webhook.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "`n=== BotTele - Setup SePay Webhook ===" -ForegroundColor Cyan

# 1. Docker
Write-Host "`n[1/4] Kiem tra Docker..." -ForegroundColor Yellow
try {
    docker info 2>&1 | Out-Null
} catch {
    Write-Host "Docker chua chay. Mo Docker Desktop, doi Engine running, chay lai script." -ForegroundColor Red
    exit 1
}

Write-Host "Khoi dong services (api, bot, postgres, redis)..." -ForegroundColor Gray
docker compose up -d
Start-Sleep -Seconds 8

$health = Invoke-RestMethod -Uri "http://localhost:3113/health" -TimeoutSec 10
Write-Host "API health: $($health.status)" -ForegroundColor Green

$ping = Invoke-RestMethod -Uri "http://localhost:3113/sepay/webhook" -TimeoutSec 10
Write-Host "Webhook local OK: $($ping.message)" -ForegroundColor Green

# 2. Doc API key tu .env (khong in ra man hinh)
$envFile = Join-Path $Root ".env"
$apiKeySet = $false
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile) {
        if ($line -match '^\s*SEPAY_API_KEY=(.+)$' -and $Matches[1].Trim() -ne "") {
            $apiKeySet = $true
            break
        }
    }
}
if (-not $apiKeySet) {
    Write-Host "CANH BAO: SEPAY_API_KEY trong .env dang trong. Dat API Key tren SePay (buoc 4)." -ForegroundColor Red
} else {
    Write-Host "SEPAY_API_KEY: da cau hinh trong .env" -ForegroundColor Green
}

# 3. Cloudflare tunnel
Write-Host "`n[2/4] Cloudflare tunnel (can cloudflared trong PATH)..." -ForegroundColor Yellow
$cf = Get-Command cloudflared -ErrorAction SilentlyContinue
if (-not $cf) {
    Write-Host "Chua co cloudflared. Cai:" -ForegroundColor Yellow
    Write-Host "  winget install Cloudflare.cloudflared" -ForegroundColor Gray
    Write-Host "Hoac tai: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/" -ForegroundColor Gray
    Write-Host "`nSau khi cai, chay lai script hoac lenh:" -ForegroundColor Yellow
    Write-Host "  cloudflared tunnel --url http://localhost:3113" -ForegroundColor White
    exit 0
}

Write-Host "Dang mo tunnel (cua so moi). URL hien o dong https://....trycloudflare.com" -ForegroundColor Gray
Write-Host "WEBHOOK URL cho SePay = https://<url-tunnel>/sepay/webhook`n" -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cloudflared tunnel --url http://localhost:3113"

# 4. Huong dan SePay
Write-Host "[3/4] Cau hinh tren SePay (https://my.sepay.vn hoac dashboard SePay):" -ForegroundColor Yellow
Write-Host @"

  Webhooks -> Tao webhook moi:
  - Ten: BotTele giao hang
  - Su kien: Co tien vao (va/hoac Ca hai)
  - URL: https://<URL-tunnel-in-ra>/sepay/webhook
  - Tai khoan ngan hang: chon TK da lien ket (MBBank ...)

  Buoc Bao mat:
  - Chon: API Key
  - Nhap CUNG chuoi voi SEPAY_API_KEY trong file .env

  Bo loc ma thanh toan (neu co):
  - Tien to ma: DH  (khop ORDER_CODE_PREFIX trong .env)

  Luu webhook -> Test (neu SePay co nut test)

"@ -ForegroundColor White

Write-Host "[4/4] Kiem tra sau khi setup:" -ForegroundColor Yellow
Write-Host "  1. Mo URL tunnel/sepay/webhook tren trinh duyet -> JSON ok: true" -ForegroundColor Gray
Write-Host "  2. Bot tao don -> CK dung so tien + noi dung DHxxxxxx" -ForegroundColor Gray
Write-Host "  3. Admin http://localhost:2112 -> menu SePay xem giao dich" -ForegroundColor Gray
Write-Host "  4. Log: docker compose logs api -f --tail 30`n" -ForegroundColor Gray
