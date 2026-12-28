# Catatan pengumpulan data untuk skripsi

## Rencana sampel

Satu unit observasi adalah satu ulasan berteks. Tentukan produk sunscreen, periode, kriteria inklusi, dan aturan urutan sebelum mengambil data utama. Contoh aturan pendahuluan adalah 100 ulasan berteks pertama per merek berdasarkan urutan terbaru jika tersedia. Kuota per merek dengan urutan waktu tidak menghasilkan sampel acak. Produk yang dipilih lebih awal bisa mendominasi satu merek.

Buat log lokal, misalnya di `data/log.md`. Isi satu baris tiap sesi dan produk.

| Sesi | Waktu WIB | Merek dan produk | URL | Toko | Urutan | Filter | Target | Diperoleh | Catatan |
| --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| | | | | | | | | | |

Jangan mencampur hasil demo, uji, dan pengambilan utama. Mode otomatis mengikuti tampilan awal situs sehingga urutan dan filter perlu diverifikasi. Hanya teks yang terlihat di halaman yang bisa diambil. Tanggal relatif disimpan sebagaimana ditampilkan, beserta waktu pengambilan. Kolom kosong menandakan metadata tidak terdeteksi.

## Kualitas data

- Kunci pencocokan memakai URL dan ID ulasan jika tersedia. Jika tidak ada ID, kunci memakai URL, teks, rating, tanggal tampil, dan nomor kemunculan dalam urutan pemindaian. Tanggal relatif atau urutan yang berubah dapat menyebabkan entri terhitung ulang. Teks identik bisa berasal dari ulasan berbeda.
- Periksa kolom `catatan`, ulasan terlalu pendek, teks terpotong, pengulangan, serta kemungkinan balasan penjual. Script tidak mengambil kolom identitas pembeli. Samarkan data pribadi yang mungkin muncul di dalam teks sebelum membagikan cuplikan.
- CSV menggunakan UTF-8 BOM dan pemisah koma. Nilai yang berpotensi dibaca sebagai rumus diberi awalan apostrof. Gunakan JSONL untuk pemodelan. Tutup CSV di Excel sebelum ekspor ulang.
- Panjang kata dihitung berdasarkan pemisahan spasi putih. Ambang lima dan sepuluh kata hanya digunakan untuk eksplorasi. Kolom `teks_berulang` menghitung jumlah baris di luar kemunculan pertama teks yang persis sama dalam kelompok.

## Pelabelan

Salin lembar anotasi kosong per anotator. Gunakan ID sebagai kunci untuk menggabungkan hasil dalam batch yang sama. ID lokal bisa berulang di folder lain. Labeli opini terhadap sunscreen berdasarkan teks tanpa melihat rating. Catat secara terpisah ulasan ambigu, campuran, serta ulasan yang hanya membahas pengiriman. Dokumentasikan jumlah dan alasan eksklusi sebelum membuat dataset biner. Jangan membuang teks hanya karena singkat.
