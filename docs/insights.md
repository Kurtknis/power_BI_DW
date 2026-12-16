# Insight Operasional MSC

Angka berikut berasal dari `logs/sql_analysis.log`, `logs/dashboard_check.txt`, dan validasi ETL run terakhir. `total_nilai` selalu nominal sumber; mata uang tidak tersedia.

1. **China menjadi tujuan dengan nilai nominal agregat terbesar.** Ada 39 shipment dengan total 1.838.330.643 satuan nominal, atau 15,49% dari nilai seluruh fakta.

2. **Kategori Arang memimpin volume.** Q8 mencatat 47.440,547 ton, volume terbesar di antara 11 kategori.

3. **April memiliki volume bulanan tertinggi.** Bulan itu mencatat 52 shipment, 64.437,886 ton, dan 2.241.109.282 satuan nominal. Perbandingan masih dalam satu semester, bukan pola musiman tahunan.

4. **Nominal Juni turun dibanding Mei.** SQL LAG menunjukkan 1.373.302.451 pada Juni, turun 35,09% dari 2.115.587.883 pada Mei. Data Juni hanya sampai 28 Juni, sehingga penurunan belum tentu menggambarkan satu bulan penuh.

5. **Status sumber dan ketepatan waktu hitung tidak sepenuhnya sama.** Status `Delayed` tercatat pada 81 shipment dengan rata-rata delay 8,57 hari. On-time rate berdasarkan tanggal docking yang tersedia adalah 29,41% dari 255 shipment terukur. Status teks merupakan snapshot sumber, sedangkan on-time dihitung dari tanggal.

6. **Keterlambatan kapal perlu ditinjau sebelum dipakai sebagai KPI operasional.** `MSC Khatulistiwa` mencatat rata-rata delay 23,83 hari dari 13 shipment di Q6. Pada saat yang sama ada 5 baris dengan ETA sebelum ETD dan 34 docking sebelum ETA dalam interpretasi terpilih, serta 32 urutan milestone tanpa interpretasi valid; tanggal sumber harus diverifikasi sebelum membuat keputusan kinerja kapal/rute.

## Batas Interpretasi

Harga tidak disertai mata uang atau keterangan apakah harga untuk kg, ton, atau unit lain. Total nilai hanya hasil kuantitas asli dikali harga tertulis. Tanggal campuran memiliki 37 kombinasi milestone yang tetap ambigu; laporan mempertahankan hasil kandidat DMY sebagai fallback dan mencatatnya. Jumlah shipment kecil untuk beberapa rute/kapal, dan status sumber tidak dapat dianggap pengganti validasi tanggal.
