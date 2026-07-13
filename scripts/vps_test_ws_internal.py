import json
import os
import urllib.request

import paramiko

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "")
DOMAIN = os.environ.get("SITE_DOMAIN", "your-domain.example")

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    os.environ["VPS_HOST"],
    username="root",
    password=os.environ["VPS_PASSWORD"],
    timeout=60,
    banner_timeout=120,
    allow_agent=False,
    look_for_keys=False,
)
creds = json.dumps({"username": ADMIN_USER, "password": ADMIN_PASS})
script = r"""
TOKEN=$(curl -fsS -X POST http://api:3113/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '__CREDS__' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
docker run --rm --network bottele_default curlimages/curl:8.5.0 -sS -o /dev/null -w "%{http_code}" \
  -H "Connection: Upgrade" -H "Upgrade: websocket" -H "Sec-WebSocket-Version: 13" -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  "http://api:3113/api/ws?token=$TOKEN"
echo
curl -fsS -o /dev/null -w "caddy:%{http_code}\n" -H "Connection: Upgrade" -H "Upgrade: websocket" -H "Sec-WebSocket-Version: 13" -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  "https://__DOMAIN__/api/ws?token=$TOKEN" || true
""".replace("__CREDS__", creds).replace("__DOMAIN__", DOMAIN)
_, o, e = c.exec_command(f"cd /opt/bottele && {script}", timeout=60)
print(o.read().decode())
print(e.read().decode())
c.close()
