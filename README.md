# Digital Wardrobe & Outfit Recommender (UAP Cloud Computing)

Flask + SQLite. Metadata baju dan outfit disimpan di volume **Cinder** (`/mnt/data/wardrobe.db`),
foto baju disimpan di **Swift** dan ditampilkan lewat `/img/<key>` (diambil dari Swift setiap tampil).

## Clone repository

Pastikan Git sudah terpasang, lalu jalankan perintah berikut di terminal:

```bash
git clone https://github.com/satriyoskibidi/cobaindeh.git
cd cobaindeh
```

Untuk menjalankan aplikasi secara lokal dengan Docker Compose:

```bash
docker compose up --build
```

Buka `http://localhost:5000`. Untuk menjalankan tanpa Docker, gunakan Python 3 dan pip:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
DATA_DIR=./data python app.py
```

Pada Windows PowerShell, set `DATA_DIR` sebelum menjalankan aplikasi:

```powershell
$env:DATA_DIR = "./data"
python app.py
```

Untuk deploy ke OpenStack, clone repo langsung di instance menggunakan perintah `git clone` di atas.
Pastikan akses keluar ke GitHub tersedia, lalu lanjutkan langkah deploy di bawah.

## Langkah deploy (urut)

1. **Neutron**: Security Group instance buka port 22 dan **5000** (TCP). Pastikan Floating IP terpasang.
2. **Cinder** (CLI atau Horizon > Volumes):
   ```
   openstack volume create --size 5 wardrobe-data
   openstack server add volume <NAMA_INSTANCE> wardrobe-data
   ```
3. **Swift**: container dibuat otomatis oleh aplikasi saat upload pertama. Cek manual: `openstack container list`.
4. SSH ke instance lalu clone repository dan siapkan volume:
   ```
   git clone https://github.com/satriyoskibidi/cobaindeh.git
   cd cobaindeh
   lsblk                              # pastikan ada vdb (volume Cinder)
   sudo bash deploy/mount_cinder.sh /dev/vdb
   cp .env.example .env && nano .env  # isi kredensial OpenStack (lihat file openrc)
   sudo bash deploy/setup.sh
   ```
5. Buka `http://<FLOATING_IP>:5000` untuk menggunakan lemari digital.

## Uji lokal (opsional, tanpa OpenStack)

Swift tetap perlu kredensial. Untuk coba UI saja: `DATA_DIR=./data python app.py` (upload akan gagal sampai `.env` diisi).

## Bukti untuk demo

- `openstack volume list` (status in-use) dan `df -h /mnt/data` di instance
- `openstack container list` / `openstack object list wardrobe-images`
- Foto yang tampil di katalog = file di Swift (hapus object di Swift, gambar hilang dari aplikasi)

## Nilai tambah (opsional)

- Backup: `openstack volume snapshot create --volume wardrobe-data backup-1`
- Restore: buat volume baru dari snapshot, attach, mount
