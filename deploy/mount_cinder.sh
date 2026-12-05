#!/bin/bash
# Jalankan di instance SETELAH volume Cinder di-attach:  sudo bash mount_cinder.sh [/dev/vdb]
set -e
DEV=${1:-/dev/vdb}; MP=/mnt/data
lsblk "$DEV" >/dev/null || { echo "Device $DEV tidak ada. Cek lsblk & pastikan volume sudah attach."; exit 1; }
blkid "$DEV" >/dev/null 2>&1 || mkfs.ext4 -F "$DEV"     # format hanya kalau belum ada filesystem
mkdir -p $MP
mountpoint -q $MP || mount "$DEV" $MP
UUID=$(blkid -s UUID -o value "$DEV")
grep -q "$UUID" /etc/fstab || echo "UUID=$UUID $MP ext4 defaults,nofail 0 2" >> /etc/fstab
chown -R ubuntu:ubuntu $MP
df -h $MP
