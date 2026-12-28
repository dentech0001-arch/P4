# P4 · Ruang Ulasan

Aplikasi lokal untuk mengumpulkan teks ulasan produk Tokopedia, memeriksa data, dan menyiapkan anotasi sentimen. Masukkan URL produk, pilih target, lalu ekspor hasil ke Excel, CSV, atau JSONL. Disiapkan untuk penelitian ulasan sunscreen berbahasa Indonesia.

## Mulai di Windows 11

Pasang [Python 3.10 atau lebih baru](https://www.python.org/downloads/windows/) dan Git. Buka terminal PowerShell di VS Code. Jika repo belum ada di laptop, jalankan perintah berikut.

```powershell
git clone https://github.com/dentech0001-arch/P4.git
cd P4
.\P4.bat
```

Jika repo sudah di-clone, jalankan dari folder P4.

```powershell
git pull --ff-only origin main
.\P4.bat
```

Bisa juga klik dua kali **P4.bat**. Pada pemakaian pertama, launcher menyiapkan lingkungan Python lokal dan mengunduh Chromium. Dashboard terbuka di browser melalui alamat `127.0.0.1` dengan port lokal. Jika tab tidak terbuka, salin alamat yang tercetak di terminal. Biarkan terminal tetap hidup hingga selesai. Tekan Ctrl+C untuk menutup server.

## Alur pengambilan data

1. Pilih **Coba demo** untuk memeriksa tabel dan ekspor dengan empat ulasan fiktif. Klik **Kembali ke data asli** sebelum memulai penelitian.
2. Tempel alamat lengkap dari halaman produk di desktop. Buka link pendek di browser dulu. Parameter pelacakan dibuang. Kolom merek boleh dikosongkan. Isi untuk analisis per merek.
3. Uji lima baris dahulu. Centang **Periksa di browser dulu** lalu klik **Mulai scraping**. Di jendela Tokopedia, buka semua ulasan, pilih urutan yang konsisten, kembali ke dashboard lalu klik **Baca ulang**. Bandingkan contoh dengan teks sumber dan klik **Simpan dan lanjut**.
4. Untuk pengambilan otomatis, lepaskan centang pemeriksaan. Naikkan target atau pilih **Semua yang tersedia**. Target dihitung per URL, termasuk data yang sudah ada. Jika ingin menambah dari 5 menjadi 100, isi 100.
5. Cek jumlah, rating rata-rata, ulasan dengan maksimal 10 kata, dan teks berulang. Gunakan filter produk, rating atau kata kunci. **Ekspor** mengunduh semua hasil yang cocok, termasuk halaman tabel lainnya.

### Jika tampilan situs berubah

- Bila tidak ada ulasan yang terbaca, buka daftar ulasan lengkap di jendela Tokopedia lalu pilih **Baca ulang**. Bisa juga klik **Pilih teks** dan klik satu teks ulasan pembeli dalam 45 detik. Periksa hasilnya sebelum menyimpan.
- Jika tombol berikutnya tidak dikenali, gunakan mode pemeriksaan dan pindah halaman secara manual. Klik **Hentikan** saat selesai. Progres tersimpan per halaman. Tombol berhenti menunggu operasi browser aktif selesai.
- Jika pemuatan otomatis gagal, ulangi dengan mode pemeriksaan. Gunakan URL akhir halaman produk. Jangan membagikan informasi akun. Jika akses dibatasi, hentikan pengambilan.
- Pengambilan dibatasi ulasan berteks yang dapat dibuka dari halaman publik. Jumlahnya bisa berbeda dari total rating toko. Tidak ada jaminan semua ulasan terbaca. Tes otomatis menggunakan HTML fiktif dan tidak membuktikan kompatibilitas dengan halaman Tokopedia terbaru.

## Data penelitian

| Lokasi atau format | Isi |
| --- | --- |
| `data/gui/` | SQLite dan ekspor otomatis semua produk dari dashboard |
| `data/demo/` | Simulasi terpisah |
| `data/live/` dan `data/sample/` | Data CLI dan sampel CLI, terpisah dari GUI |
| Excel | Tiga sheet untuk ulasan lengkap, lembar anotasi tanpa rating, dan ringkasan |
| CSV anotasi | ID, teks, label kosong dan alasan untuk tiap anotator |
| JSONL | Arsip untuk pemrosesan teks yang mempertahankan ejaan, emoji dan baris baru |

Simpan hasil anotasi di salinan berbeda. File otomatis seperti `anotasi_kosong.csv` dibuat ulang saat ekspor. Jangan menyunting database saat pengambilan berjalan. Saat dilanjutkan, aplikasi memindai ulang URL dan melewati entri yang dikenali. Perubahan tanggal relatif atau urutan bisa mengakibatkan duplikat. Periksa sebelum melatih model.

Dashboard hanya mendengarkan koneksi lokal. Pengambilan menggunakan satu sesi Playwright tanpa profil akun tersimpan. Nama pengguna pembeli tidak diambil sebagai kolom. Periksa teks bebas untuk informasi pribadi. Patuhi ketentuan situs dan izin penggunaan data. Folder data diabaikan Git.

## Pengembangan

Gunakan `python -m pip install -e .` lalu `python -m playwright install chromium` di virtual environment. Jalankan `tokoreview gui` atau `python -m tokoreview gui`. Tanpa Node.js, VPS, atau API key.

| Modul di `src/tokoreview/` | Fungsi |
| --- | --- |
| `server.py`, `web/` | Server lokal dan antarmuka HTML, CSS, JavaScript |
| `jobs.py` | Pengaturan satu tugas aktif, pratinjau, dan penghentian |
| `browser.py`, `assets/`, `parser.py` | Navigasi browser dan ekstraksi teks, rating, serta tanggal |
| `storage.py`, `export.py`, `downloads.py` | SQLite, pemeriksaan data dan ekspor |
| `config.py`, `cli.py` | Validasi URL dan pengambilan batch melalui terminal |

```powershell
python -m unittest discover -s tests -v
# Aktifkan pengujian browser setelah memasang Chromium
$env:TEST_BROWSER="1"
python -m unittest discover -s tests -v
```

[Pengaturan CLI dan pengambilan batch](docs/cli.md) · [Metode pengumpulan dan anotasi](docs/metode.md)
