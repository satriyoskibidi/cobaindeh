#!/bin/bash
# Jalankan di instance dari folder project:  sudo bash deploy/setup.sh
set -e
APP=/opt/wardrobe
apt-get update && apt-get install -y python3-venv python3-pip
mkdir -p $APP && cp -r app.py swift_store.py requirements.txt templates static $APP/
[ -f .env ] && cp .env $APP/.env || { echo "File .env belum ada! cp .env.example .env dulu."; exit 1; }
python3 -m venv $APP/venv && $APP/venv/bin/pip install -r $APP/requirements.txt
chown -R ubuntu:ubuntu $APP
cp deploy/wardrobe.service /etc/systemd/system/wardrobe.service
systemctl daemon-reload && systemctl enable --now wardrobe
systemctl --no-pager status wardrobe | head -5
echo "Buka: http://<FLOATING_IP>:5000"
