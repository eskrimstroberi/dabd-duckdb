"""
TUGAS DABD DUCKDB
Membandingkan format CSV, Parquet, ORC, Avro dengan query di DuckDB
(ukuran file, validasi jumlah baris, waktu 6 query, perbandingan terhadap CSV).

Dataset: surakarta_2026_05.csv (taruh di folder yang sama)
Install:  pip install duckdb pandas pyarrow fastavro matplotlib
Jalankan: python tugas_dabd_duckdb.py
"""
import os, time
import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.orc as orc
import fastavro
import matplotlib.pyplot as plt

CSV = "surakarta_2026_05.csv"
OUT = "hasil_duckdb"
N = 3
os.makedirs(OUT, exist_ok=True)
con = duckdb.connect()

# ---------- 1. Konversi CSV ke format lain (dataset yang sama) ----------
paths = {f: f"{OUT}/data.{f.lower()}" for f in ["CSV", "Parquet", "ORC", "Avro"]}
con.execute(f"COPY (SELECT * FROM read_csv_auto('{CSV}')) TO '{paths['CSV']}' (HEADER)")
con.execute(f"COPY (SELECT * FROM read_csv_auto('{CSV}')) TO '{paths['Parquet']}' (FORMAT PARQUET)")

df = con.execute(f"SELECT * FROM read_csv_auto('{CSV}')").df()
for c in df.columns:
    if not pd.api.types.is_numeric_dtype(df[c]):
        df[c] = df[c].astype(str)
orc.write_table(pa.Table.from_pandas(df, preserve_index=False), paths["ORC"])

fields = []
for c in df.columns:
    t = ("long" if pd.api.types.is_integer_dtype(df[c]) else
         "double" if pd.api.types.is_float_dtype(df[c]) else "string")
    fields.append({"name": c, "type": ["null", t]})
schema = fastavro.parse_schema({"type": "record", "name": "AQ", "fields": fields})
with open(paths["Avro"], "wb") as f:
    fastavro.writer(f, schema, df.astype(object).where(df.notna(), None).to_dict("records"))

# ---------- 2. Cara DuckDB membaca tiap format ----------
# CSV & Parquet: native. Avro/ORC: coba extension DuckDB, kalau gagal fallback
# ke PyArrow (waktu baca file ikut dihitung, dan ini dicatat di kolom 'Metode').
metode = {"CSV": "DuckDB native", "Parquet": "DuckDB native"}
src = {"CSV": f"read_csv_auto('{paths['CSV']}')",
       "Parquet": f"read_parquet('{paths['Parquet']}')"}
prep = {}

try:
    con.execute("INSTALL avro FROM community; LOAD avro;")
    con.execute(f"SELECT 1 FROM read_avro('{paths['Avro']}') LIMIT 1")
    src["Avro"] = f"read_avro('{paths['Avro']}')"; metode["Avro"] = "DuckDB extension"
except Exception:
    def prep_avro():
        with open(paths["Avro"], "rb") as f:
            t = pa.Table.from_pylist(list(fastavro.reader(f)))
        con.register("t_avro", t)
    prep["Avro"] = prep_avro; src["Avro"] = "t_avro"; metode["Avro"] = "PyArrow fallback"

try:
    con.execute("INSTALL orc FROM community; LOAD orc;")
    con.execute(f"SELECT 1 FROM read_orc('{paths['ORC']}') LIMIT 1")
    src["ORC"] = f"read_orc('{paths['ORC']}')"; metode["ORC"] = "DuckDB extension"
except Exception:
    def prep_orc():
        con.register("t_orc", orc.read_table(paths["ORC"]))
    prep["ORC"] = prep_orc; src["ORC"] = "t_orc"; metode["ORC"] = "PyArrow fallback"

# ---------- 3. Query ----------
queries = {
    "COUNT DATA": "SELECT COUNT(*) FROM {s}",
    "BACA BEBERAPA KOLOM": "SELECT AVG(pm2_5_ug_m3), AVG(pm10_ug_m3) FROM {s}",
    "FILTER PM2.5": "SELECT * FROM {s} WHERE pm2_5_ug_m3 > 25",
    "FILTER + TANGGAL": "SELECT * FROM {s} WHERE CAST(CAST(waktu AS TIMESTAMP) AS DATE) = "
                        "(SELECT MIN(CAST(CAST(waktu AS TIMESTAMP) AS DATE)) FROM {s}) "
                        "AND pm2_5_ug_m3 > 25",
    "AGREGASI PM2.5": "SELECT AVG(pm2_5_ug_m3), MAX(pm2_5_ug_m3), MIN(pm2_5_ug_m3) FROM {s}",
    "GROUP BY TANGGAL": "SELECT CAST(CAST(waktu AS TIMESTAMP) AS DATE) AS tanggal, "
                        "AVG(pm2_5_ug_m3), MAX(pm2_5_ug_m3) FROM {s} GROUP BY tanggal ORDER BY tanggal",
}

def run(fmt, sql):
    if fmt in prep:
        prep[fmt]()
    return con.execute(sql.format(s=src[fmt])).fetchall()

times, counts = {}, []
for fmt in paths:
    for name, sql in queries.items():
        ts = []
        for _ in range(N):
            t = time.perf_counter(); run(fmt, sql); ts.append(time.perf_counter() - t)
        times.setdefault(name, {})[fmt] = sum(ts) / N
    counts.append([fmt, run(fmt, "SELECT COUNT(*) FROM {s}")[0][0]])

T = pd.DataFrame(times).T[list(paths)]
ratio = T.rdiv(1).mul(T["CSV"], axis=0).round(2)  # waktu CSV / waktu format
sizes = pd.DataFrame({"Format": list(paths),
                      "Ukuran (MB)": [round(os.path.getsize(p) / 1024**2, 2) for p in paths.values()],
                      "Metode": [metode[f] for f in paths]})
sizes["Penghematan vs CSV (%)"] = ((1 - sizes["Ukuran (MB)"] / sizes["Ukuran (MB)"][0]) * 100).round(2)

print("UKURAN FILE\n", sizes.to_string(index=False))
print("\nVALIDASI JUMLAH BARIS\n", pd.DataFrame(counts, columns=["Format", "Baris"]).to_string(index=False))
print("\nWAKTU EKSEKUSI (detik)\n", T.round(6))
print("\nPERBANDINGAN WAKTU CSV / FORMAT (x)\n", ratio)

sizes.to_csv(f"{OUT}/ukuran.csv", index=False)
T.to_csv(f"{OUT}/waktu_query.csv"); ratio.to_csv(f"{OUT}/perbandingan.csv")
fig, ax = plt.subplots(1, 2, figsize=(14, 4))
ax[0].bar(sizes.Format, sizes["Ukuran (MB)"]); ax[0].set_title("Ukuran File (MB)")
T.plot.bar(ax=ax[1], title="Waktu Query (detik)", logy=True)
plt.tight_layout(); plt.savefig(f"{OUT}/duckdb.png", dpi=150)
print(f"\nSelesai. Hasil ada di folder '{OUT}/'")
