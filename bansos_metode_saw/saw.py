"""Perhitungan metode SAW (Simple Additive Weighting)."""

# ---- Konversi data mentah ke skor 1-5 -------------------------------------
PEKERJAAN = {"Pekerja tetap / PNS": 1, "Buruh harian / serabutan": 3, "Tidak bekerja": 5}
STATUS_KAWIN = {"Belum kawin": 1, "Kawin": 1, "Cerai hidup": 3, "Cerai mati (janda/duda)": 5}
KONDISI_RUMAH = {"Permanen, kondisi baik": 1, "Semi permanen": 3, "Tidak layak huni": 5}
PENDIDIKAN = {"Tidak sekolah": 1, "SD": 2, "SMP": 3, "SMA/SMK": 4, "Perguruan tinggi": 5}
DISABILITAS = {"Tidak ada": 1, "Ringan": 3, "Berat": 5}
ASET = {"Tidak punya aset": 1, "Aset sedang": 3, "Aset banyak": 5}


def skor_umur(umur):
    if umur >= 60:
        return 5
    if umur >= 41:
        return 3
    return 1


def nilai_kriteria(p):
    """Ubah satu baris data penerima menjadi nilai C1..C10."""
    return {
        "C1": skor_umur(p["umur"]),
        "C2": PEKERJAAN.get(p["pekerjaan"], 1),
        "C3": STATUS_KAWIN.get(p["status_kawin"], 1),
        "C4": p["desil"],
        "C5": KONDISI_RUMAH.get(p["kondisi_rumah"], 1),
        "C6": p["tanggungan"],
        "C7": p["pendapatan"],
        "C8": PENDIDIKAN.get(p["pendidikan"], 1),
        "C9": DISABILITAS.get(p["disabilitas"], 1),
        "C10": ASET.get(p["aset"], 1),
    }


# ---- Inti SAW --------------------------------------------------------------
def hitung_saw(penerima, kriteria):
    """
    penerima : list of sqlite Row / dict data penerima
    kriteria : list of dict {kode, nama, bobot, jenis}
    return   : dict(matriks, normalisasi, hasil)
    """
    matriks = [{"id": p["id"], "nama": p["nama"], **nilai_kriteria(p)} for p in penerima]
    if not matriks:
        return {"matriks": [], "normalisasi": [], "hasil": []}

    batas = {}
    for k in kriteria:
        kolom = [m[k["kode"]] for m in matriks]
        positif = [x for x in kolom if x > 0]
        batas[k["kode"]] = {"max": max(kolom) or 1, "min": min(positif) if positif else 1}

    normalisasi, hasil = [], []
    for m in matriks:
        baris = {"id": m["id"], "nama": m["nama"]}
        total = 0.0
        for k in kriteria:
            x = m[k["kode"]]
            if k["jenis"] == "benefit":
                r = x / batas[k["kode"]]["max"]
            else:  # cost
                r = batas[k["kode"]]["min"] / x if x > 0 else 1.0
            baris[k["kode"]] = round(r, 4)
            total += k["bobot"] * r
        normalisasi.append(baris)
        hasil.append({"id": m["id"], "nama": m["nama"], "nilai": round(total, 4)})

    hasil.sort(key=lambda h: h["nilai"], reverse=True)
    for i, h in enumerate(hasil, 1):
        h["ranking"] = i
    return {"matriks": matriks, "normalisasi": normalisasi, "hasil": hasil}
