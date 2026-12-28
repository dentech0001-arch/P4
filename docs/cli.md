# Panduan terminal

## Instalasi manual dan CLI

Gunakan Python 3.10+ dan terminal di root repo. Pengambilan ulasan memerlukan desktop dengan tampilan browser.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
tokoreview demo
```

Jika aktivasi PowerShell dibatasi, gunakan `.\.venv\Scripts\python.exe -m pip install -e .` lalu `.\.venv\Scripts\tokoreview.exe demo` tanpa mengubah kebijakan sistem.

**Linux atau macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
tokoreview demo
```

Jalankan `tokoreview gui` untuk membuka dashboard. Target keluaran demo adalah empat baris dengan median empat kata di `data/demo/`. Semua perintah CLI juga dapat dipanggil dengan `python -m tokoreview`.

## Uji satu produk

```bash
python -m playwright install chromium
tokoreview scrape --sample --brand "Azarine" --url "https://www.tokopedia.com/slug-toko/slug-produk"
```

Ganti URL ilustrasi dengan **alamat lengkap halaman produk** dari bilah alamat browser desktop. Link pendek dari aplikasi dan URL pencarian ditolak. Parameter pelacakan serta fragmen dibuang.

1. Di browser yang dibuka Playwright, buka bagian **Ulasan** dan tampilkan semua ulasan. Pilih urutan dan filter secara konsisten.
2. Kembali ke terminal. Tekan Enter, cek nama produk dan toko, lalu periksa cuplikan teks, rating, dan tanggal.
3. Tekan Enter untuk menyimpan. Jika teks salah atau kosong, tekan `k`, lalu klik satu teks ulasan asli dalam 45 detik. Periksa ulang cuplikan. Tekan `l` untuk melewati produk.
4. Cocokkan hingga lima baris di `data/sample/ulasan.csv` dengan sumber. Periksa juga apakah teks panjang terpotong atau berisi balasan penjual.

Gunakan hanya data yang dapat diakses dan diizinkan. Hormati ketentuan serta batas akses platform. Tidak ada fitur untuk melewati pembatasan. Tampilan, selector, dan tombol navigasi situs dapat berubah.

## Kumpulkan beberapa produk

```bash
tokoreview init
# Isi kolom url di config/products.csv terlebih dahulu
tokoreview validate
tokoreview scrape
```

Template memuat Azarine, Skin Aqua, Wardah, Skintific, dan Emina. Target awal **100 ulasan berteks per merek**. Kolomnya sebagai berikut.

| Kolom | Aturan |
| --- | --- |
| `merek` | Gunakan ejaan yang konsisten selama studi. |
| `url` | Satu halaman produk per baris. Baris kosong dilewati. |
| `target` | Kuota kumulatif per merek dalam folder hasil, bilangan bulat positif. |
| `nama_produk`, `toko` | Opsional. Isian mengutamakan metadata manual. |

Jika satu merek memiliki beberapa URL, gunakan target yang sama pada semua baris merek tersebut. URL diproses berurutan hingga kuota merek terpenuhi. Untuk kuota terpisah per produk, gunakan folder `--out` berbeda. Perintah `validate` memeriksa struktur CSV, URL, dan target secara lokal. Ketersediaan halaman perlu diperiksa saat pengambilan.

| Perintah | Perilaku |
| --- | --- |
| `tokoreview scrape --sample` | Produk pertama di konfigurasi, maksimum lima ulasan per merek di `data/sample/`. |
| `tokoreview scrape --auto --max-pages 20` | Tanpa pertanyaan. Membuka browser dan membatasi 20 laman per produk. Jalankan setelah menguji hasil. |
| `tokoreview scrape --config config/batch.csv --out data/batch-02` | Konfigurasi dan folder hasil terpisah. |
| `tokoreview export` | Ekspor ulang dari `data/live/progres.sqlite` tanpa mengakses situs. |
| `tokoreview export --out data/sample` | Ekspor ulang sampel. |
| `tokoreview scrape --help` | Opsi lengkap termasuk target untuk satu URL. |

Script menyimpan transaksi setiap laman dan memberi jeda sebelum berpindah halaman. Jika navigasi otomatis gagal, mode interaktif menyediakan opsi pindah manual. Tekan Ctrl+C untuk berhenti. Jalankan perintah yang sama untuk melanjutkan dengan memindai ulang dari awal sambil melewati entri yang dikenali. Gunakan urutan dan filter yang sama. Kode keluar 0 berarti target tercapai, 1 menunjukkan target belum terpenuhi atau ada kesalahan, 2 untuk kesalahan argumen, dan 130 untuk interupsi.

## Hasil

Default di `data/live/`. Folder lokal diabaikan Git.

| File | Kegunaan |
| --- | --- |
| `mentah.jsonl` | Arsip teks hasil ekstraksi untuk NLP. Ejaan, emoji, dan baris baru dipertahankan. |
| `ulasan.csv` | Data lengkap dengan ID lokal, merek, produk, toko, URL, tanggal tampil, rating, teks, waktu koleksi WIB, posisi dan catatan. |
| `anotasi_kosong.csv` | ID, teks, label dan alasan. **Salin ke nama baru sebelum menulis label.** File ini dibuat ulang saat ekspor. |
| `ringkasan.csv` | Panjang teks, jumlah teks berulang, kelengkapan metadata dan distribusi rating per merek serta total. |
| `progres.sqlite` | Data dan kunci pencocokan. Simpan cadangan sebelum mengubah konfigurasi. |

Baca [catatan pengumpulan dan anotasi](metode.md) untuk batasan sampel, risiko duplikasi, dan cara membuat log penelitian. Sebelum melakukan push, periksa `git status` agar ulasan, label dan konfigurasi lokal tidak ikut dibagikan.

## Pengembangan

Kode berada di `src/tokoreview/`. CLI memanggil `config.py` untuk rencana sampel, `browser.py` dan `assets/*.js` untuk navigasi, `parser.py` untuk ekstraksi HTML, `storage.py` untuk transaksi SQLite, serta `export.py` untuk CSV dan JSONL.

```bash
python -m unittest discover -s tests -v
```

Untuk menyertakan pengujian DOM lokal, instal Chromium melalui Playwright dan set variabel lingkungan `TEST_BROWSER=1` sebelum menjalankan ulang tes. Di PowerShell gunakan `$env:TEST_BROWSER="1"`, di Bash gunakan `export TEST_BROWSER=1`. GitHub Actions menjalankan tes pada Python 3.10, 3.12, dan 3.13. Tes Chromium menggunakan HTML fiktif pada job Python 3.12. CI tidak mengambil ulasan dari Tokopedia.
