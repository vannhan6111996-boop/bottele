# Cài lại VPS từ đầu

## 1. VPS mới

- **Ubuntu 22.04/24.04**, tối thiểu **2GB RAM** (1GB + swap vẫn chạy được nhưng dễ chậm).
- Ghi lại **IP VPS** của bạn.

## 2. DNS

Trỏ bản ghi **A** `your-domain.example` → **IP VPS mới** (TTL 300–600, đợi 5–15 phút).

## 3. Upload project + .env (từ máy Windows)

```powershell
cd path\to\bottele

# Sửa IP VPS trong lệnh scp/ssh nếu đổi IP
scp -r backend dashboard deploy docker-compose.yml docker-compose.prod.yml docs scripts .env.example README.md root@IP_VPS:/opt/bottele/

# File .env thật (BOT_TOKEN, SePay, bank…)
scp .env root@IP_VPS:/opt/bottele/.env
```

Hoặc một lệnh (cần `pip install paramiko`):

```powershell
$env:VPS_PASSWORD='mat-khau-ssh-root'
$env:VPS_HOST='IP_VPS_MOI'
python scripts/deploy_vps.py --host $env:VPS_HOST
```

## 4. Chạy trên VPS (SSH hoặc Console)

```bash
ssh root@IP_VPS
cd /opt/bottele
chmod +x deploy/*.sh
bash deploy/first-boot.sh
```

Script tự: cài Docker, swap 2GB, firewall, build stack, tạo admin.

## 5. Đăng nhập

- **https://your-domain.example**
- User: giá trị `ADMIN_USER` trong `.env`
- Pass: giá trị `ADMIN_PASS` trong `.env` (đổi trong **Cài đặt → Bảo mật** sau khi đăng nhập)

## 6. SePay

Webhook URL:

```text
https://your-domain.example/sepay/webhook
```

`SEPAY_API_KEY` trong `.env` = API Key bạn chọn trên SePay (không phải URL).

## 7. Cập nhật code sau này

```powershell
$env:VPS_PASSWORD='...'
$env:VPS_HOST='IP_VPS'
python scripts/deploy_vps.py --host $env:VPS_HOST
ssh root@$env:VPS_HOST 'cd /opt/bottele && bash deploy/install-on-vps.sh'
```

## Checklist trước khi xóa VPS cũ

- [ ] Export backup: **Cài đặt → Bảo mật → Export JSON** (nếu còn vào được web cũ)
- [ ] Copy `.env` trên máy local
- [ ] Cập nhật DNS sang IP mới
- [ ] Cập nhật webhook URL trên SePay (nếu domain giữ nguyên thì URL không đổi)
