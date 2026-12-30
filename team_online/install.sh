#!/bin/bash
# Версия «Связи» для браузера — отдельной службой рядом с рабочими, не вместо них.
# Запускать на сервере от root после того, как код разложен в /opt/ambar-online/app:
#
#     bash /opt/ambar-online/app/team_online/install.sh <имя сервера в сертификате> [порт сайта]
#
# Что делает: своё окружение Python (копия библиотек рабочего, из интернета ничего не качает),
# ключ для ссылки (один раз), служба ambar-online под своим пользователем — без доступа к рабочей
# папке и без выхода в интернет, сайт nginx на своём порту с тем же сертификатом. Рабочие файлы
# nginx и рабочие службы не меняет. Убрать всё: uninstall в конце файла.
set -euo pipefail
HOST="${1:?имя сервера в сертификате}"
PORT="${2:-8443}"
HOME_DIR=/opt/ambar-online
APP=$HOME_DIR/app
[ -f "$APP/team_online/server.py" ] || { echo "нет кода в $APP"; exit 1; }
[ -f "/etc/letsencrypt/live/$HOST/fullchain.pem" ] || { echo "нет сертификата для $HOST"; exit 1; }

# ── окружение ────────────────────────────────────────────────────────────────
if [ ! -x $HOME_DIR/venv/bin/python ]; then
    python3 -m venv --without-pip $HOME_DIR/venv
    SITE=$($HOME_DIR/venv/bin/python -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')
    cp -a /opt/ambar/venv/lib/python3.*/site-packages/. "$SITE"/
    cp -a $HOME_DIR/extra/. "$SITE"/              # база в памяти: три чистых пакета с машины разработчика
fi
$HOME_DIR/venv/bin/python -c 'import aiohttp, motor, mongomock_motor' || { echo "окружение не собралось"; exit 1; }

# ── ключ ссылки ──────────────────────────────────────────────────────────────
if [ ! -f /etc/ambar-online.env ]; then
    (umask 077; echo "TEAM_ONLINE_KEY=$(python3 -c 'import secrets;print(secrets.token_hex(16))')" > /etc/ambar-online.env)
fi

# ── служба ───────────────────────────────────────────────────────────────────
cat > /etc/systemd/system/ambar-online.service <<UNIT
[Unit]
Description=AMBAR · «Связь» для браузера: проба с выдуманными людьми, отдельно от рабочих служб
After=network.target

[Service]
Type=simple
WorkingDirectory=$APP
ExecStart=$HOME_DIR/venv/bin/python -B team_online/server.py 8791
EnvironmentFile=/etc/ambar-online.env
Environment=TEAM_ONLINE_ICE=http://127.0.0.1:8080/api/call/ice
Restart=always
RestartSec=5

# Свой пользователь на время работы, своя папка для вложений.
DynamicUser=yes
StateDirectory=ambar-online

# Рабочего не видит: ни папки магазина с настройками, ни турнира, ни базы.
InaccessiblePaths=-/opt/ambar -/opt/ambar-dr -/etc/ambar-dr.env -/etc/turnserver.conf -/var/lib/mongodb -/root -/var/backups
ProtectHome=yes
ProtectSystem=strict
PrivateTmp=yes
PrivateDevices=yes

# В интернет выйти не может: только этот же сервер (nginx → служба, служба → список ретрансляторов).
IPAddressDeny=any
IPAddressAllow=localhost
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX

NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictNamespaces=yes
RestrictSUIDSGID=yes
LockPersonality=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
SystemCallArchitectures=native

# Рабочим службам — процессор и память в первую очередь.
CPUWeight=20
Nice=5
MemoryMax=3G
TasksMax=256

[Install]
WantedBy=multi-user.target
UNIT

# ── сайт ─────────────────────────────────────────────────────────────────────
# Свой порт — свой адрес для браузера: память страницы отдельная от рабочих приложений.
# Имя сервера выдуманное нарочно: обновление сертификата этот файл не трогает.
cat > /etc/nginx/sites-available/ambar-online <<NGINX
server {
    listen $PORT ssl;
    listen [::]:$PORT ssl;
    server_name ambar-online.invalid;
    client_max_body_size 10m;
    error_page 497 =301 https://\$host:$PORT\$request_uri;

    ssl_certificate /etc/letsencrypt/live/$HOST/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$HOST/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    location /api/call/ws {
        proxy_pass http://127.0.0.1:8791;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
    location / {
        proxy_pass http://127.0.0.1:8791;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
NGINX
ln -sfn /etc/nginx/sites-available/ambar-online /etc/nginx/sites-enabled/ambar-online
if ! nginx -t 2>/dev/null; then
    rm -f /etc/nginx/sites-enabled/ambar-online        # рабочие сайты важнее: негодный файл не остаётся включённым
    nginx -t; echo "nginx: файл сайта не принят, сайт не включён"; exit 1
fi

systemctl daemon-reload
systemctl enable -q ambar-online
systemctl restart ambar-online
systemctl reload nginx          # reload, не restart: идущие звонки рабочих приложений не рвутся
sleep 3
systemctl is-active ambar-online
echo "готово: https://$HOST:$PORT/"

# uninstall:
#   systemctl disable --now ambar-online; rm /etc/systemd/system/ambar-online.service /etc/ambar-online.env
#   rm /etc/nginx/sites-enabled/ambar-online /etc/nginx/sites-available/ambar-online; nginx -t && systemctl reload nginx
#   rm -rf /opt/ambar-online; systemctl daemon-reload
