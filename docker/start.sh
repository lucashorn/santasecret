#!/usr/bin/env bash
set -e

rm -f /tmp/.X99-lock
Xvfb :99 -screen 0 1366x768x24 -nolisten tcp &
sleep 1

# VNC protegido por senha (acesso ao WhatsApp Web / QR Code via noVNC)
mkdir -p /root/.vnc
x11vnc -storepasswd "${VNC_PASSWORD:-change-me}" /root/.vnc/passwd >/dev/null
# Somente visualização por padrão: impede mexer no navegador que o Playwright controla.
VIEWONLY=""
[ "${VNC_VIEW_ONLY:-1}" = "1" ] && VIEWONLY="-viewonly"
x11vnc -display :99 -rfbauth /root/.vnc/passwd -forever -shared -rfbport 5900 -quiet $VIEWONLY &
websockify --web /usr/share/novnc 6080 localhost:5900 &

exec python app.py
