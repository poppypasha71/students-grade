import hashlib
import hmac
import os
import sqlite3
import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox, ttk

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qiymetler.db")

NOVLER = ("Gündəlik", "KSQ", "BSQ", "Ev tapşırığı")
QIYMETLER = ("5", "4", "3", "2", "1")
HAMISI = "Hamısı"

SXEM = """
CREATE TABLE IF NOT EXISTS muellimler (
    id INTEGER PRIMARY KEY,
    ad TEXT NOT NULL,
    login TEXT UNIQUE NOT NULL,
    parol TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sagirdler (
    id INTEGER PRIMARY KEY,
    ad TEXT NOT NULL,
    soyad TEXT NOT NULL,
    sinif TEXT NOT NULL,
    login TEXT UNIQUE NOT NULL,
    parol TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fennler (
    id INTEGER PRIMARY KEY,
    ad TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS qiymetler (
    id INTEGER PRIMARY KEY,
    sagird_id INTEGER NOT NULL REFERENCES sagirdler(id) ON DELETE CASCADE,
    fenn_id INTEGER NOT NULL REFERENCES fennler(id) ON DELETE CASCADE,
    qiymet INTEGER NOT NULL CHECK (qiymet BETWEEN 1 AND 5),
    nov TEXT NOT NULL,
    tarix TEXT NOT NULL,
    qeyd TEXT NOT NULL DEFAULT '',
    muellim_id INTEGER REFERENCES muellimler(id) ON DELETE SET NULL
);
"""


def baglan():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SXEM)
    return con


def parol_hash(parol, duz=None):
    duz = duz or os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", parol.encode(), bytes.fromhex(duz), 100_000)
    return f"{duz}${h.hex()}"


def parol_yoxla(parol, saxlanan):
    duz = saxlanan.split("$", 1)[0]
    return hmac.compare_digest(parol_hash(parol, duz), saxlanan)


def cedvel(ana, sutunlar, enler, hundurluk=15):
    """Sürüşdürmə zolağı olan Treeview qaytarır."""
    cerceve = ttk.Frame(ana)
    tv = ttk.Treeview(cerceve, columns=sutunlar, show="headings", height=hundurluk)
    for s, en in zip(sutunlar, enler):
        tv.heading(s, text=s)
        tv.column(s, width=en, anchor="w")
    zolaq = ttk.Scrollbar(cerceve, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=zolaq.set)
    tv.pack(side="left", fill="both", expand=True)
    zolaq.pack(side="right", fill="y")
    return cerceve, tv


def temizle(tv):
    tv.delete(*tv.get_children())


# ---------------------------------------------------------------- giriş

class GirisPencere(ttk.Frame):
    def __init__(self, ana, con, ugurlu):
        super().__init__(ana, padding=30)
        self.con = con
        self.ugurlu = ugurlu
        self.qeydiyyat = con.execute("SELECT COUNT(*) FROM muellimler").fetchone()[0] == 0

        basliq = "Müəllim qeydiyyatı" if self.qeydiyyat else "Müəllim girişi"
        ttk.Label(self, text=basliq, font=("Segoe UI", 16, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(0, 15)
        )

        self.sahe = {}
        adlar = ["Ad, soyad", "Login", "Parol", "Parol (təkrar)"] if self.qeydiyyat else ["Login", "Parol"]
        for i, ad in enumerate(adlar, start=1):
            ttk.Label(self, text=ad + ":").grid(row=i, column=0, sticky="w", pady=4)
            e = ttk.Entry(self, width=28, show="*" if "Parol" in ad else "")
            e.grid(row=i, column=1, pady=4)
            self.sahe[ad] = e

        duyme = "Qeydiyyatdan keç" if self.qeydiyyat else "Daxil ol"
        ttk.Button(self, text=duyme, command=self.tesdiq).grid(
            row=len(adlar) + 1, column=0, columnspan=2, pady=(15, 0), sticky="ew"
        )
        if self.qeydiyyat:
            ttk.Label(
                self, text="İlk açılışdır — müəllim hesabı yaradın.", foreground="gray"
            ).grid(row=len(adlar) + 2, column=0, columnspan=2, pady=(10, 0))

        self.sahe[adlar[0]].focus()
        ana.bind("<Return>", lambda _e: self.tesdiq())

    def tesdiq(self):
        if self.qeydiyyat:
            ad = self.sahe["Ad, soyad"].get().strip()
            login = self.sahe["Login"].get().strip()
            p1 = self.sahe["Parol"].get()
            p2 = self.sahe["Parol (təkrar)"].get()
            if not ad or not login or not p1:
                return messagebox.showwarning("Diqqət", "Bütün sahələri doldurun.")
            if len(p1) < 4:
                return messagebox.showwarning("Diqqət", "Parol ən azı 4 simvol olmalıdır.")
            if p1 != p2:
                return messagebox.showwarning("Diqqət", "Parollar eyni deyil.")
            with self.con:
                cur = self.con.execute(
                    "INSERT INTO muellimler (ad, login, parol) VALUES (?, ?, ?)",
                    (ad, login, parol_hash(p1)),
                )
            self.ugurlu(cur.lastrowid, ad)
        else:
            login = self.sahe["Login"].get().strip()
            parol = self.sahe["Parol"].get()
            sira = self.con.execute(
                "SELECT id, ad, parol FROM muellimler WHERE login = ?", (login,)
            ).fetchone()
            if not sira or not parol_yoxla(parol, sira[2]):
                return messagebox.showerror("Xəta", "Login və ya parol yanlışdır.")
            self.ugurlu(sira[0], sira[1])


# ---------------------------------------------------------------- şagirdlər

class SagirdlerTab(ttk.Frame):
    def __init__(self, ana, con):
        super().__init__(ana, padding=10)
        self.con = con
        self.secilen = None

        forma = ttk.LabelFrame(self, text="Şagird məlumatları", padding=10)
        forma.pack(side="left", fill="y", padx=(0, 10))

        self.sahe = {}
        for i, ad in enumerate(("Ad", "Soyad", "Sinif", "Login", "Parol")):
            ttk.Label(forma, text=ad + ":").grid(row=i, column=0, sticky="w", pady=3)
            e = ttk.Entry(forma, width=24)
            e.grid(row=i, column=1, pady=3)
            self.sahe[ad] = e
        ttk.Label(
            forma, text="Redaktədə parolu boş saxlasanız,\nköhnə parol dəyişmir.",
            foreground="gray", justify="left",
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 8))

        for i, (yazi, emr) in enumerate((
            ("Əlavə et", self.elave_et),
            ("Yadda saxla", self.yadda_saxla),
            ("Sil", self.sil),
            ("Təmizlə", self.formu_temizle),
        )):
            ttk.Button(forma, text=yazi, command=emr).grid(
                row=6 + i, column=0, columnspan=2, sticky="ew", pady=2
            )

        sag = ttk.Frame(self)
        sag.pack(side="left", fill="both", expand=True)
        axtar = ttk.Frame(sag)
        axtar.pack(fill="x", pady=(0, 6))
        ttk.Label(axtar, text="Axtar:").pack(side="left")
        self.axtaris = tk.StringVar()
        self.axtaris.trace_add("write", lambda *_: self.doldur())
        ttk.Entry(axtar, textvariable=self.axtaris, width=30).pack(side="left", padx=5)

        cerceve, self.tv = cedvel(
            sag, ("ID", "Ad", "Soyad", "Sinif", "Login"), (50, 130, 150, 70, 120)
        )
        cerceve.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", self.secildi)
        self.doldur()

    def doldur(self):
        temizle(self.tv)
        soz = f"%{self.axtaris.get().strip()}%"
        for sira in self.con.execute(
            "SELECT id, ad, soyad, sinif, login FROM sagirdler "
            "WHERE ad LIKE ? OR soyad LIKE ? OR sinif LIKE ? OR login LIKE ? "
            "ORDER BY sinif, soyad, ad",
            (soz, soz, soz, soz),
        ):
            self.tv.insert("", "end", iid=sira[0], values=sira)

    def secildi(self, _e=None):
        sec = self.tv.selection()
        if not sec:
            return
        self.secilen = int(sec[0])
        deyerler = self.tv.item(sec[0], "values")
        for ad, deyer in zip(("Ad", "Soyad", "Sinif", "Login"), deyerler[1:]):
            self.sahe[ad].delete(0, "end")
            self.sahe[ad].insert(0, deyer)
        self.sahe["Parol"].delete(0, "end")

    def formu_temizle(self):
        self.secilen = None
        self.tv.selection_remove(self.tv.selection())
        for e in self.sahe.values():
            e.delete(0, "end")

    def _oxu(self):
        d = {k: v.get().strip() for k, v in self.sahe.items()}
        if not all(d[k] for k in ("Ad", "Soyad", "Sinif", "Login")):
            messagebox.showwarning("Diqqət", "Ad, soyad, sinif və login mütləqdir.")
            return None
        return d

    def elave_et(self):
        d = self._oxu()
        if not d:
            return
        if len(d["Parol"]) < 4:
            return messagebox.showwarning("Diqqət", "Yeni şagird üçün ən azı 4 simvolluq parol yazın.")
        try:
            with self.con:
                self.con.execute(
                    "INSERT INTO sagirdler (ad, soyad, sinif, login, parol) VALUES (?, ?, ?, ?, ?)",
                    (d["Ad"], d["Soyad"], d["Sinif"], d["Login"], parol_hash(d["Parol"])),
                )
        except sqlite3.IntegrityError:
            return messagebox.showerror("Xəta", "Bu login artıq istifadə olunur.")
        self.formu_temizle()
        self.doldur()

    def yadda_saxla(self):
        if self.secilen is None:
            return messagebox.showinfo("Məlumat", "Əvvəlcə cədvəldən şagird seçin.")
        d = self._oxu()
        if not d:
            return
        try:
            with self.con:
                self.con.execute(
                    "UPDATE sagirdler SET ad = ?, soyad = ?, sinif = ?, login = ? WHERE id = ?",
                    (d["Ad"], d["Soyad"], d["Sinif"], d["Login"], self.secilen),
                )
                if d["Parol"]:
                    if len(d["Parol"]) < 4:
                        raise ValueError
                    self.con.execute(
                        "UPDATE sagirdler SET parol = ? WHERE id = ?",
                        (parol_hash(d["Parol"]), self.secilen),
                    )
        except sqlite3.IntegrityError:
            return messagebox.showerror("Xəta", "Bu login artıq istifadə olunur.")
        except ValueError:
            return messagebox.showwarning("Diqqət", "Parol ən azı 4 simvol olmalıdır.")
        self.doldur()
        messagebox.showinfo("Məlumat", "Dəyişikliklər yadda saxlanıldı.")

    def sil(self):
        if self.secilen is None:
            return messagebox.showinfo("Məlumat", "Əvvəlcə cədvəldən şagird seçin.")
        if not messagebox.askyesno("Təsdiq", "Şagird və onun bütün qiymətləri silinsin?"):
            return
        with self.con:
            self.con.execute("DELETE FROM sagirdler WHERE id = ?", (self.secilen,))
        self.formu_temizle()
        self.doldur()


# ---------------------------------------------------------------- fənlər

class FennlerTab(ttk.Frame):
    def __init__(self, ana, con):
        super().__init__(ana, padding=10)
        self.con = con

        ust = ttk.Frame(self)
        ust.pack(fill="x", pady=(0, 8))
        ttk.Label(ust, text="Fənnin adı:").pack(side="left")
        self.ad = ttk.Entry(ust, width=30)
        self.ad.pack(side="left", padx=5)
        ttk.Button(ust, text="Əlavə et", command=self.elave_et).pack(side="left")
        ttk.Button(ust, text="Seçiləni sil", command=self.sil).pack(side="left", padx=5)

        cerceve, self.tv = cedvel(self, ("ID", "Fənn"), (60, 300))
        cerceve.pack(fill="both", expand=True)
        self.doldur()

    def doldur(self):
        temizle(self.tv)
        for sira in self.con.execute("SELECT id, ad FROM fennler ORDER BY ad"):
            self.tv.insert("", "end", iid=sira[0], values=sira)

    def elave_et(self):
        ad = self.ad.get().strip()
        if not ad:
            return
        try:
            with self.con:
                self.con.execute("INSERT INTO fennler (ad) VALUES (?)", (ad,))
        except sqlite3.IntegrityError:
            return messagebox.showerror("Xəta", "Bu fənn artıq var.")
        self.ad.delete(0, "end")
        self.doldur()

    def sil(self):
        sec = self.tv.selection()
        if not sec:
            return
        if not messagebox.askyesno("Təsdiq", "Fənn və bu fəndən yazılmış bütün qiymətlər silinsin?"):
            return
        with self.con:
            self.con.execute("DELETE FROM fennler WHERE id = ?", (int(sec[0]),))
        self.doldur()


# ---------------------------------------------------------------- qiymətlər

class QiymetlerTab(ttk.Frame):
    def __init__(self, ana, con, muellim_id):
        super().__init__(ana, padding=10)
        self.con = con
        self.muellim_id = muellim_id
        self.sagird_map = {}
        self.fenn_map = {}

        forma = ttk.LabelFrame(self, text="Qiymət yaz", padding=10)
        forma.pack(fill="x")

        ttk.Label(forma, text="Sinif:").grid(row=0, column=0, sticky="w")
        self.sinif = ttk.Combobox(forma, state="readonly", width=10)
        self.sinif.grid(row=0, column=1, padx=5, pady=3)
        self.sinif.bind("<<ComboboxSelected>>", lambda _e: (self.sagirdleri_doldur(), self.doldur()))

        ttk.Label(forma, text="Şagird:").grid(row=0, column=2, sticky="w")
        self.sagird = ttk.Combobox(forma, state="readonly", width=28)
        self.sagird.grid(row=0, column=3, padx=5, pady=3)

        ttk.Label(forma, text="Fənn:").grid(row=0, column=4, sticky="w")
        self.fenn = ttk.Combobox(forma, state="readonly", width=20)
        self.fenn.grid(row=0, column=5, padx=5, pady=3)
        self.fenn.bind("<<ComboboxSelected>>", lambda _e: self.doldur())

        ttk.Label(forma, text="Qiymət:").grid(row=1, column=0, sticky="w")
        self.qiymet = ttk.Combobox(forma, state="readonly", values=QIYMETLER, width=10)
        self.qiymet.grid(row=1, column=1, padx=5, pady=3)

        ttk.Label(forma, text="Növ:").grid(row=1, column=2, sticky="w")
        self.nov = ttk.Combobox(forma, state="readonly", values=NOVLER, width=28)
        self.nov.current(0)
        self.nov.grid(row=1, column=3, padx=5, pady=3)

        ttk.Label(forma, text="Tarix:").grid(row=1, column=4, sticky="w")
        self.tarix = ttk.Entry(forma, width=22)
        self.tarix.insert(0, date.today().isoformat())
        self.tarix.grid(row=1, column=5, padx=5, pady=3)

        ttk.Label(forma, text="Qeyd:").grid(row=2, column=0, sticky="w")
        self.qeyd = ttk.Entry(forma, width=60)
        self.qeyd.grid(row=2, column=1, columnspan=4, sticky="ew", padx=5, pady=3)

        duymeler = ttk.Frame(forma)
        duymeler.grid(row=2, column=5, sticky="e")
        ttk.Button(duymeler, text="Qiyməti yaz", command=self.yaz).pack(side="left")
        ttk.Button(duymeler, text="Seçiləni sil", command=self.sil).pack(side="left", padx=(5, 0))

        cerceve, self.tv = cedvel(
            self,
            ("Tarix", "Şagird", "Sinif", "Fənn", "Qiymət", "Növ", "Qeyd"),
            (90, 180, 60, 130, 60, 100, 200),
        )
        cerceve.pack(fill="both", expand=True, pady=(10, 0))
        self.yenile()

    def yenile(self):
        sinifler = [r[0] for r in self.con.execute("SELECT DISTINCT sinif FROM sagirdler ORDER BY sinif")]
        self.sinif["values"] = [HAMISI] + sinifler
        if self.sinif.get() not in self.sinif["values"]:
            self.sinif.set(HAMISI)

        self.fenn_map = {ad: i for i, ad in self.con.execute("SELECT id, ad FROM fennler ORDER BY ad")}
        self.fenn["values"] = list(self.fenn_map)
        if self.fenn.get() not in self.fenn_map:
            self.fenn.set(next(iter(self.fenn_map), ""))

        self.sagirdleri_doldur()
        self.doldur()

    def sagirdleri_doldur(self):
        sorgu = "SELECT id, soyad || ' ' || ad || ' (' || sinif || ')' FROM sagirdler"
        param = ()
        if self.sinif.get() not in ("", HAMISI):
            sorgu += " WHERE sinif = ?"
            param = (self.sinif.get(),)
        sorgu += " ORDER BY soyad, ad"
        self.sagird_map = {ad: i for i, ad in self.con.execute(sorgu, param)}
        self.sagird["values"] = list(self.sagird_map)
        if self.sagird.get() not in self.sagird_map:
            self.sagird.set("")

    def doldur(self):
        temizle(self.tv)
        sorgu = (
            "SELECT q.id, q.tarix, s.soyad || ' ' || s.ad, s.sinif, f.ad, q.qiymet, q.nov, q.qeyd "
            "FROM qiymetler q JOIN sagirdler s ON s.id = q.sagird_id "
            "JOIN fennler f ON f.id = q.fenn_id WHERE 1 = 1"
        )
        param = []
        if self.sinif.get() not in ("", HAMISI):
            sorgu += " AND s.sinif = ?"
            param.append(self.sinif.get())
        if self.fenn.get() in self.fenn_map:
            sorgu += " AND q.fenn_id = ?"
            param.append(self.fenn_map[self.fenn.get()])
        sorgu += " ORDER BY q.tarix DESC, s.soyad"
        for sira in self.con.execute(sorgu, param):
            self.tv.insert("", "end", iid=sira[0], values=sira[1:])

    def yaz(self):
        if self.sagird.get() not in self.sagird_map:
            return messagebox.showwarning("Diqqət", "Şagird seçin.")
        if self.fenn.get() not in self.fenn_map:
            return messagebox.showwarning("Diqqət", "Fənn seçin (əvvəlcə «Fənlər» bölməsində əlavə edin).")
        if not self.qiymet.get():
            return messagebox.showwarning("Diqqət", "Qiyməti seçin.")
        tarix = self.tarix.get().strip()
        try:
            datetime.strptime(tarix, "%Y-%m-%d")
        except ValueError:
            return messagebox.showwarning("Diqqət", "Tarixi İİİİ-AA-GG formatında yazın, məs. 2025-09-15.")
        with self.con:
            self.con.execute(
                "INSERT INTO qiymetler (sagird_id, fenn_id, qiymet, nov, tarix, qeyd, muellim_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    self.sagird_map[self.sagird.get()],
                    self.fenn_map[self.fenn.get()],
                    int(self.qiymet.get()),
                    self.nov.get(),
                    tarix,
                    self.qeyd.get().strip(),
                    self.muellim_id,
                ),
            )
        self.qiymet.set("")
        self.qeyd.delete(0, "end")
        self.doldur()

    def sil(self):
        sec = self.tv.selection()
        if not sec:
            return
        if not messagebox.askyesno("Təsdiq", f"Seçilmiş {len(sec)} qiymət silinsin?"):
            return
        with self.con:
            self.con.executemany("DELETE FROM qiymetler WHERE id = ?", [(int(i),) for i in sec])
        self.doldur()


# ---------------------------------------------------------------- hesabat

class HesabatTab(ttk.Frame):
    def __init__(self, ana, con):
        super().__init__(ana, padding=10)
        self.con = con
        self.fenn_map = {}

        ust = ttk.Frame(self)
        ust.pack(fill="x", pady=(0, 8))
        ttk.Label(ust, text="Sinif:").pack(side="left")
        self.sinif = ttk.Combobox(ust, state="readonly", width=10)
        self.sinif.pack(side="left", padx=5)
        ttk.Label(ust, text="Fənn:").pack(side="left", padx=(10, 0))
        self.fenn = ttk.Combobox(ust, state="readonly", width=20)
        self.fenn.pack(side="left", padx=5)
        for cb in (self.sinif, self.fenn):
            cb.bind("<<ComboboxSelected>>", lambda _e: self.doldur())

        cerceve, self.tv = cedvel(
            self,
            ("Şagird", "Sinif", "Qiymət sayı", "Orta bal", "Ən aşağı", "Ən yüksək"),
            (200, 70, 90, 80, 80, 80),
        )
        cerceve.pack(fill="both", expand=True)
        self.umumi = ttk.Label(self, text="", font=("Segoe UI", 10, "bold"))
        self.umumi.pack(anchor="w", pady=(8, 0))
        self.yenile()

    def yenile(self):
        sinifler = [r[0] for r in self.con.execute("SELECT DISTINCT sinif FROM sagirdler ORDER BY sinif")]
        self.sinif["values"] = [HAMISI] + sinifler
        if self.sinif.get() not in self.sinif["values"]:
            self.sinif.set(HAMISI)
        self.fenn_map = {ad: i for i, ad in self.con.execute("SELECT id, ad FROM fennler ORDER BY ad")}
        self.fenn["values"] = [HAMISI] + list(self.fenn_map)
        if self.fenn.get() not in self.fenn["values"]:
            self.fenn.set(HAMISI)
        self.doldur()

    def doldur(self):
        temizle(self.tv)
        sert_s, sert_q, param_s, param_q = "", "", [], []
        if self.sinif.get() not in ("", HAMISI):
            sert_s = " WHERE s.sinif = ?"
            param_s.append(self.sinif.get())
        if self.fenn.get() in self.fenn_map:
            sert_q = " AND q.fenn_id = ?"
            param_q.append(self.fenn_map[self.fenn.get()])
        sorgu = (
            "SELECT s.soyad || ' ' || s.ad, s.sinif, COUNT(q.id), AVG(q.qiymet), "
            "MIN(q.qiymet), MAX(q.qiymet) "
            "FROM sagirdler s LEFT JOIN qiymetler q ON q.sagird_id = s.id" + sert_q + sert_s +
            " GROUP BY s.id ORDER BY s.sinif, s.soyad"
        )
        cem, say = 0, 0
        for ad, sinif, n, orta, mn, mx in self.con.execute(sorgu, param_q + param_s):
            self.tv.insert("", "end", values=(
                ad, sinif, n,
                f"{orta:.2f}" if orta is not None else "—",
                mn if mn is not None else "—",
                mx if mx is not None else "—",
            ))
            if orta is not None:
                cem += orta
                say += 1
        self.umumi.config(text=f"Orta bal (seçilmiş şagirdlər üzrə): {cem / say:.2f}" if say else "Hələ qiymət yoxdur.")


# ---------------------------------------------------------------- əsas pəncərə

class MuellimProqrami:
    def __init__(self):
        self.con = baglan()
        self.root = tk.Tk()
        self.root.title("Qiymət jurnalı — Müəllim")
        self.root.geometry("980x600")
        self.root.minsize(860, 500)
        ttk.Style().theme_use("clam")
        self.giris = GirisPencere(self.root, self.con, self.daxil_oldu)
        self.giris.place(relx=0.5, rely=0.45, anchor="center")

    def daxil_oldu(self, muellim_id, ad):
        self.root.unbind("<Return>")
        self.giris.destroy()

        ust = ttk.Frame(self.root, padding=(10, 8))
        ust.pack(fill="x")
        ttk.Label(ust, text=f"Müəllim: {ad}", font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Button(ust, text="Çıxış", command=self.root.destroy).pack(side="right")

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.tablar = [
            (SagirdlerTab(nb, self.con), "Şagirdlər"),
            (FennlerTab(nb, self.con), "Fənlər"),
            (QiymetlerTab(nb, self.con, muellim_id), "Qiymətlər"),
            (HesabatTab(nb, self.con), "Hesabat"),
        ]
        for tab, ad in self.tablar:
            nb.add(tab, text=ad)
        nb.bind("<<NotebookTabChanged>>", self.tab_deyisdi)

    def tab_deyisdi(self, e):
        tab = e.widget.nametowidget(e.widget.select())
        if hasattr(tab, "yenile"):
            tab.yenile()

    def isle(self):
        self.root.mainloop()
        self.con.close()


if __name__ == "__main__":
    MuellimProqrami().isle()
