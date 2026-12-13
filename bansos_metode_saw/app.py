import csv
import io
import os
import sqlite3
from functools import wraps

from flask import (Flask, Response, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import saw

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ganti-dengan-kunci-rahasia")
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

KRITERIA_AWAL = [
    ("C1", "Umur", 0.04, "benefit"),
    ("C2", "Pekerjaan", 0.08, "benefit"),
    ("C3", "Status perkawinan", 0.03, "benefit"),
    ("C4", "Desil", 0.20, "cost"),
    ("C5", "Kondisi rumah", 0.12, "benefit"),
    ("C6", "Jumlah tanggungan", 0.12, "benefit"),
    ("C7", "Pendapatan", 0.20, "cost"),
    ("C8", "Pendidikan", 0.03, "cost"),
    ("C9", "Disabilitas", 0.08, "benefit"),
    ("C10", "Aset", 0.10, "cost"),
]

# nik, nama, alamat, umur, pekerjaan, status, desil, rumah, tanggungan, pendapatan, pendidikan, disabilitas, aset
CONTOH = [
    ("3201010101010001", "Siti Aminah", "Kp. Cibodas RT 02/05", 62, "Tidak bekerja", "Cerai mati (janda/duda)", 1, "Tidak layak huni", 4, 0, "Tidak sekolah", "Ringan", "Tidak punya aset"),
    ("3201010101010002", "Budi Santoso", "Jl. Melati No. 12", 45, "Buruh harian / serabutan", "Kawin", 2, "Semi permanen", 5, 900000, "SD", "Tidak ada", "Tidak punya aset"),
    ("3201010101010003", "Rahmat Hidayat", "Kp. Sukamaju RT 01/02", 38, "Pekerja tetap / PNS", "Kawin", 7, "Permanen, kondisi baik", 2, 5500000, "SMA/SMK", "Tidak ada", "Aset banyak"),
    ("3201010101010004", "Dewi Lestari", "Jl. Kenanga No. 5", 52, "Buruh harian / serabutan", "Cerai hidup", 3, "Semi permanen", 3, 1200000, "SMP", "Tidak ada", "Aset sedang"),
    ("3201010101010005", "Agus Salim", "Kp. Pasir Jati RT 04/01", 67, "Tidak bekerja", "Kawin", 1, "Tidak layak huni", 3, 300000, "SD", "Berat", "Tidak punya aset"),
    ("3201010101010006", "Nurhayati", "Jl. Mawar No. 21", 33, "Buruh harian / serabutan", "Kawin", 4, "Semi permanen", 4, 1800000, "SMP", "Tidak ada", "Aset sedang"),
    ("3201010101010007", "Hendra Wijaya", "Jl. Anggrek No. 8", 29, "Pekerja tetap / PNS", "Belum kawin", 8, "Permanen, kondisi baik", 1, 4800000, "Perguruan tinggi", "Tidak ada", "Aset banyak"),
    ("3201010101010008", "Yuliana", "Kp. Babakan RT 03/03", 47, "Tidak bekerja", "Cerai mati (janda/duda)", 2, "Tidak layak huni", 6, 0, "SD", "Tidak ada", "Tidak punya aset"),
]


# ---- Database --------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL, role TEXT DEFAULT 'admin');
    CREATE TABLE IF NOT EXISTS kriteria(
        id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT UNIQUE NOT NULL,
        nama TEXT NOT NULL, bobot REAL NOT NULL, jenis TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS penerima(
        id INTEGER PRIMARY KEY AUTOINCREMENT, nik TEXT UNIQUE NOT NULL, nama TEXT NOT NULL,
        alamat TEXT, umur INTEGER, pekerjaan TEXT, status_kawin TEXT, desil INTEGER,
        kondisi_rumah TEXT, tanggungan INTEGER, pendapatan INTEGER, pendidikan TEXT,
        disabilitas TEXT, aset TEXT);
    CREATE TABLE IF NOT EXISTS hasil(
        id INTEGER PRIMARY KEY AUTOINCREMENT, penerima_id INTEGER UNIQUE NOT NULL,
        nilai_preferensi REAL, ranking INTEGER, status TEXT,
        FOREIGN KEY(penerima_id) REFERENCES penerima(id) ON DELETE CASCADE);
    CREATE TABLE IF NOT EXISTS pengaturan(kunci TEXT PRIMARY KEY, nilai TEXT);
    """)
    if not db.execute("SELECT 1 FROM users").fetchone():
        db.execute("INSERT INTO users(username,password) VALUES(?,?)",
                   ("admin", generate_password_hash("admin123")))
    if not db.execute("SELECT 1 FROM kriteria").fetchone():
        db.executemany("INSERT INTO kriteria(kode,nama,bobot,jenis) VALUES(?,?,?,?)", KRITERIA_AWAL)
    if not db.execute("SELECT 1 FROM penerima").fetchone():
        db.executemany("""INSERT INTO penerima(nik,nama,alamat,umur,pekerjaan,status_kawin,desil,
            kondisi_rumah,tanggungan,pendapatan,pendidikan,disabilitas,aset)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", CONTOH)
    db.execute("INSERT OR IGNORE INTO pengaturan VALUES('kuota','4')")
    db.commit()
    db.close()


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user" not in session:
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


def ambil_kriteria():
    return [dict(r) for r in get_db().execute("SELECT * FROM kriteria ORDER BY id")]


def ambil_kuota():
    return int(get_db().execute("SELECT nilai FROM pengaturan WHERE kunci='kuota'").fetchone()[0])


@app.context_processor
def pilihan_form():
    return dict(OPSI=dict(pekerjaan=list(saw.PEKERJAAN), status=list(saw.STATUS_KAWIN),
                          rumah=list(saw.KONDISI_RUMAH), pendidikan=list(saw.PENDIDIKAN),
                          disabilitas=list(saw.DISABILITAS), aset=list(saw.ASET)))


@app.template_filter("rupiah")
def rupiah(v):
    return "Rp " + f"{int(v or 0):,}".replace(",", ".")


# ---- Autentikasi -----------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = get_db().execute("SELECT * FROM users WHERE username=?",
                             (request.form["username"].strip(),)).fetchone()
        if u and check_password_hash(u["password"], request.form["password"]):
            session["user"] = u["username"]
            return redirect(url_for("dashboard"))
        flash("Username atau password salah.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---- Dashboard -------------------------------------------------------------
@app.route("/")
@login_required
def dashboard():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM penerima").fetchone()[0]
    layak = db.execute("SELECT COUNT(*) FROM hasil WHERE status='Layak'").fetchone()[0]
    dihitung = db.execute("SELECT COUNT(*) FROM hasil").fetchone()[0]
    top = db.execute("""SELECT p.nama, h.nilai_preferensi, h.ranking, h.status FROM hasil h
        JOIN penerima p ON p.id=h.penerima_id ORDER BY h.ranking LIMIT 10""").fetchall()
    terbaru = db.execute("SELECT nik, nama, alamat FROM penerima ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("dashboard.html", total=total, layak=layak,
                           tidak_layak=dihitung - layak, belum=total - dihitung,
                           top=top, terbaru=terbaru)


# ---- Data penerima (CRUD) --------------------------------------------------
@app.route("/penerima")
@login_required
def penerima():
    q = request.args.get("q", "").strip()
    sql, args = "SELECT * FROM penerima", ()
    if q:
        sql += " WHERE nama LIKE ? OR nik LIKE ? OR alamat LIKE ?"
        args = (f"%{q}%",) * 3
    rows = get_db().execute(sql + " ORDER BY id DESC", args).fetchall()
    return render_template("penerima.html", rows=rows, q=q)


def baca_form():
    f = request.form
    return (f["nik"].strip(), f["nama"].strip(), f["alamat"].strip(), int(f["umur"]),
            f["pekerjaan"], f["status_kawin"], int(f["desil"]), f["kondisi_rumah"],
            int(f["tanggungan"]), int(f["pendapatan"]), f["pendidikan"],
            f["disabilitas"], f["aset"])


@app.route("/penerima/tambah", methods=["GET", "POST"])
@login_required
def tambah():
    if request.method == "POST":
        try:
            get_db().execute("""INSERT INTO penerima(nik,nama,alamat,umur,pekerjaan,status_kawin,
                desil,kondisi_rumah,tanggungan,pendapatan,pendidikan,disabilitas,aset)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", baca_form())
            get_db().commit()
            flash("Data calon penerima disimpan. Jalankan proses SAW untuk memperbarui ranking.", "ok")
            return redirect(url_for("penerima"))
        except sqlite3.IntegrityError:
            flash("NIK sudah terdaftar.", "error")
        except ValueError:
            flash("Periksa kembali isian angka.", "error")
    return render_template("form_penerima.html", p=request.form or None, judul="Tambah calon penerima")


@app.route("/penerima/<int:pid>/ubah", methods=["GET", "POST"])
@login_required
def ubah(pid):
    db = get_db()
    p = db.execute("SELECT * FROM penerima WHERE id=?", (pid,)).fetchone()
    if not p:
        return redirect(url_for("penerima"))
    if request.method == "POST":
        try:
            db.execute("""UPDATE penerima SET nik=?,nama=?,alamat=?,umur=?,pekerjaan=?,status_kawin=?,
                desil=?,kondisi_rumah=?,tanggungan=?,pendapatan=?,pendidikan=?,disabilitas=?,aset=?
                WHERE id=?""", (*baca_form(), pid))
            db.commit()
            flash("Perubahan disimpan.", "ok")
            return redirect(url_for("penerima"))
        except sqlite3.IntegrityError:
            flash("NIK sudah dipakai data lain.", "error")
        except ValueError:
            flash("Periksa kembali isian angka.", "error")
    return render_template("form_penerima.html", p=p, judul="Ubah data penerima")


@app.route("/penerima/<int:pid>/hapus", methods=["POST"])
@login_required
def hapus(pid):
    db = get_db()
    db.execute("DELETE FROM hasil WHERE penerima_id=?", (pid,))
    db.execute("DELETE FROM penerima WHERE id=?", (pid,))
    db.commit()
    flash("Data dihapus.", "ok")
    return redirect(url_for("penerima"))


# ---- Kriteria --------------------------------------------------------------
@app.route("/kriteria", methods=["GET", "POST"])
@login_required
def kriteria():
    db = get_db()
    if request.method == "POST":
        try:
            baru = {k: float(request.form[f"bobot_{k}"].replace(",", ".")) for k in
                    [r["kode"] for r in ambil_kriteria()]}
        except ValueError:
            flash("Bobot harus berupa angka.", "error")
            return redirect(url_for("kriteria"))
        if abs(sum(baru.values()) - 1) > 0.001:
            flash(f"Total bobot harus 1,00 (sekarang {sum(baru.values()):.2f}).", "error")
        else:
            for kode, b in baru.items():
                db.execute("UPDATE kriteria SET bobot=?, jenis=? WHERE kode=?",
                           (b, request.form[f"jenis_{kode}"], kode))
            db.commit()
            flash("Bobot kriteria disimpan.", "ok")
        return redirect(url_for("kriteria"))
    return render_template("kriteria.html", rows=ambil_kriteria())


# ---- Proses SAW ------------------------------------------------------------
@app.route("/proses", methods=["GET", "POST"])
@login_required
def proses():
    db = get_db()
    data = db.execute("SELECT * FROM penerima").fetchall()
    krit = ambil_kriteria()
    if request.method == "POST":
        try:
            kuota = max(1, int(request.form["kuota"]))
        except ValueError:
            kuota = ambil_kuota()
        db.execute("INSERT OR REPLACE INTO pengaturan VALUES('kuota',?)", (str(kuota),))
        db.execute("DELETE FROM hasil")
        for h in saw.hitung_saw(data, krit)["hasil"]:
            db.execute("INSERT INTO hasil(penerima_id,nilai_preferensi,ranking,status) VALUES(?,?,?,?)",
                       (h["id"], h["nilai"], h["ranking"], "Layak" if h["ranking"] <= kuota else "Tidak Layak"))
        db.commit()
        flash("Perhitungan SAW selesai dan hasil disimpan.", "ok")
        return redirect(url_for("hasil"))
    return render_template("proses.html", r=saw.hitung_saw(data, krit), krit=krit, kuota=ambil_kuota())


@app.route("/hasil")
@login_required
def hasil():
    rows = get_db().execute("""SELECT p.*, h.nilai_preferensi, h.ranking, h.status FROM hasil h
        JOIN penerima p ON p.id=h.penerima_id ORDER BY h.ranking""").fetchall()
    return render_template("hasil.html", rows=rows, kuota=ambil_kuota())


@app.route("/hasil/csv")
@login_required
def hasil_csv():
    rows = get_db().execute("""SELECT h.ranking, p.nik, p.nama, p.alamat, h.nilai_preferensi, h.status
        FROM hasil h JOIN penerima p ON p.id=h.penerima_id ORDER BY h.ranking""").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Ranking", "NIK", "Nama", "Alamat", "Nilai Preferensi", "Status"])
    w.writerows([tuple(r) for r in rows])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=hasil_bansos.csv"})


init_db()

if __name__ == "__main__":
    app.run(debug=True)
