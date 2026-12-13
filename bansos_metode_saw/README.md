# Sistem Penerimaan Bansos (Metode SAW)

## Menjalankan
```
python -m venv venv
venv\Scripts\activate        # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
python app.py
```
Buka http://127.0.0.1:5000 , login: **admin / admin123**

Database SQLite (`database.db`) dan 8 data contoh dibuat otomatis saat pertama dijalankan.
Alur: Data calon penerima -> Kriteria dan bobot -> Proses SAW -> Hasil perankingan.
