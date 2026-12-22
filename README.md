# Tugas DABD DuckDB — Benchmark Format Penyimpanan dengan DuckDB

Benchmark **format penyimpanan data** (CSV, Parquet, ORC, Avro) menggunakan **DuckDB** pada
dataset kualitas udara Kota Surakarta bulan Mei 2026. Pengujian mencakup ukuran file, validasi
jumlah baris, dan waktu eksekusi 6 query.

## Dataset

`surakarta_2026_05.csv` — data kualitas udara per jam, **744 baris × 7 kolom**:

`waktu`, `pm10_ug_m3`, `pm2_5_ug_m3`, `no2_ug_m3`, `so2_ug_m3`, `o3_ug_m3`, `co_ug_m3`

## Isi repositori

| File | Keterangan |
| --- | --- |
| `tugas_dabd_duckdb.py` | Script utama benchmark DuckDB |
| `surakarta_2026_05.csv` | Dataset yang diuji |
| `hasil_duckdb/ukuran.csv` | Ukuran file, metode pembacaan DuckDB, penghematan vs CSV |
| `hasil_duckdb/waktu_query.csv` | Waktu 6 query pada tiap format |
| `hasil_duckdb/perbandingan.csv` | Rasio waktu CSV / format lain (speedup) |
| `hasil_duckdb/duckdb.png` | Grafik ukuran file dan waktu query |
| `hasil_duckdb/data.csv`, `data.parquet`, `data.orc`, `data.avro` | File hasil konversi dari dataset |
| `hasil_duckdb/run_log.txt` | Log keluaran saat script dijalankan |

## Cara menjalankan

```bash
pip install duckdb pandas pyarrow fastavro matplotlib
python tugas_dabd_duckdb.py
```

Script membaca `surakarta_2026_05.csv` dari folder kerja saat ini, lalu menulis ulang seluruh
keluaran ke folder `hasil_duckdb/`. Setiap query diulang `N = 3` kali dan diambil rata-ratanya.

Cara DuckDB membaca tiap format:

- **CSV & Parquet**: native (`read_csv_auto`, `read_parquet`).
- **ORC**: ekstensi komunitas `orc` (`INSTALL orc FROM community; LOAD orc;`).
- **Avro**: dicoba lewat ekstensi komunitas `avro`; jika gagal, fallback ke PyArrow
  (`fastavro` untuk membaca file Avro).

> Perlu koneksi internet saat pertama kali untuk menginstal ekstensi komunitas DuckDB.

## Ringkasan hasil

### Ukuran file & validasi

| Format | Ukuran (MB) | Metode | Penghematan vs CSV (%) | Jumlah Baris |
| --- | ---: | --- | ---: | ---: |
| CSV | 0,04 | DuckDB native | 0,0 | 744 |
| Parquet | 0,02 | DuckDB native | 50,0 | 744 |
| ORC | 0,05 | DuckDB extension | -25,0 | 744 |
| Avro | 0,05 | PyArrow fallback | -25,0 | 744 |

- Parquet menghemat ukuran sekitar **50%** dibanding CSV.
- Semua format tervalidasi berisi 744 baris.

### Waktu query (detik)

| Query | CSV | Parquet | ORC | Avro |
| --- | ---: | ---: | ---: | ---: |
| COUNT DATA | 0,084689 | 0,001669 | 0,001087 | 0,006755 |
| BACA BEBERAPA KOLOM | 0,087148 | 0,002169 | 0,001226 | 0,005916 |
| FILTER PM2.5 | 0,078085 | 0,002852 | 0,001592 | 0,006270 |
| FILTER + TANGGAL | 0,160900 | 0,003751 | 0,002894 | 0,006623 |
| AGREGASI PM2.5 | 0,077767 | 0,001804 | 0,001372 | 0,005572 |
| GROUP BY TANGGAL | 0,083235 | 0,001983 | 0,002518 | 0,006566 |

### Perbandingan waktu (CSV / format, kali lebih cepat)

| Query | CSV | Parquet | ORC | Avro |
| --- | ---: | ---: | ---: | ---: |
| COUNT DATA | 1,0 | 50,76 | 77,91 | 12,54 |
| BACA BEBERAPA KOLOM | 1,0 | 40,18 | 71,10 | 14,73 |
| FILTER PM2.5 | 1,0 | 27,38 | 49,06 | 12,45 |
| FILTER + TANGGAL | 1,0 | 42,89 | 55,59 | 24,30 |
| AGREGASI PM2.5 | 1,0 | 43,12 | 56,70 | 13,96 |
| GROUP BY TANGGAL | 1,0 | 41,97 | 33,05 | 12,68 |

Parquet, ORC, dan Avro dibaca jauh lebih cepat daripada CSV (kisaran **12×–78×**), karena
DuckDB tidak perlu mem-parsing teks CSV di setiap query. Format kolumnar (Parquet/ORC) paling
cepat untuk query agregasi dan pembacaan sebagian kolom.

> Catatan: waktu eksekusi bersifat relatif terhadap mesin dan kondisi saat pengujian.
> Angka di atas adalah salinan dari `hasil_duckdb/run_log.txt`.
