import hashlib
import hmac
import os
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qiymetler.db")
HAMISI = "Hamısı"


def parol_hash(parol, duz=None):
    duz = duz or os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", parol.encode(), bytes.fromhex(duz), 100_000)
    return f"{duz}${h.hex()}"


def parol_yoxla(parol, saxlanan):
    duz = saxlanan.split("$", 1)[0]
    return hmac.compare_digest(parol_hash(parol, duz), saxlanan)


def baglan():
    if not os.path.exists(DB):
        return None
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def cedvel(ana, sutunlar, enler, hundurluk=12):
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


class GirisPencere(ttk.Frame):
    def __init__(self, ana, con, ugurlu):
        super().__init__(ana, padding=30)
        self.con = con
        self.ugurlu = ugurlu

        ttk.Label(self, text="Şagird girişi", font=("Segoe UI", 16, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(0, 15)
        )
        ttk.Label(self, text="Login:").grid(row=1, column=0, sticky="w", pady=4)
        self.login = ttk.Entry(self, width=26)
        self.login.grid(row=1, column=1, pady=4)
        ttk.Label(self, text="Parol:").grid(row=2, column=0, sticky="w", pady=4)
        self.parol = ttk.Entry(self, width=26, show="*")
        self.parol.grid(row=2, column=1, pady=4)
        ttk.Button(self, text="Daxil ol", command=self.tesdiq).grid(
            row=3, column=0, columnspan=2, pady=(15, 0), sticky="ew"
        )
        ttk.Label(
            self, text="Login və parolu müəlliminizdən alın.", foreground="gray"
        ).grid(row=4, column=0, columnspan=2, pady=(10, 0))

        self.login.focus()
        ana.bind("<Return>", lambda _e: self.tesdiq())

    def tesdiq(self):
        sira = self.con.execute(
            "SELECT id, parol FROM sagirdler WHERE login = ?", (self.login.get().strip(),)
        ).fetchone()
        if not sira or not parol_yoxla(self.parol.get(), sira[1]):
            return messagebox.showerror("Xəta", "Login və ya parol yanlışdır.")
        self.ugurlu(sira[0])


class ParolDeyis(tk.Toplevel):
    def __init__(self, ana, con, sagird_id):
        super().__init__(ana)
        self.con = con
        self.sagird_id = sagird_id
        self.title("Parolu dəyiş")
        self.resizable(False, False)
        self.transient(ana)
        self.grab_set()

        cerceve = ttk.Frame(self, padding=20)
        cerceve.pack()
        self.sahe = {}
        for i, ad in enumerate(("Köhnə parol", "Yeni parol", "Yeni parol (təkrar)")):
            ttk.Label(cerceve, text=ad + ":").grid(row=i, column=0, sticky="w", pady=4)
            e = ttk.Entry(cerceve, width=24, show="*")
            e.grid(row=i, column=1, pady=4, padx=(8, 0))
            self.sahe[ad] = e
        ttk.Button(cerceve, text="Yadda saxla", command=self.saxla).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )
        self.sahe["Köhnə parol"].focus()

    def saxla(self):
        kohne = self.sahe["Köhnə parol"].get()
        yeni = self.sahe["Yeni parol"].get()
        tekrar = self.sahe["Yeni parol (təkrar)"].get()
        saxlanan = self.con.execute(
            "SELECT parol FROM sagirdler WHERE id = ?", (self.sagird_id,)
        ).fetchone()[0]
        if not parol_yoxla(kohne, saxlanan):
            return messagebox.showerror("Xəta", "Köhnə parol yanlışdır.", parent=self)
        if len(yeni) < 4:
            return messagebox.showwarning("Diqqət", "Yeni parol ən azı 4 simvol olmalıdır.", parent=self)
        if yeni != tekrar:
            return messagebox.showwarning("Diqqət", "Yeni parollar eyni deyil.", parent=self)
        with self.con:
            self.con.execute(
                "UPDATE sagirdler SET parol = ? WHERE id = ?", (parol_hash(yeni), self.sagird_id)
            )
        messagebox.showinfo("Məlumat", "Parol dəyişdirildi.", parent=self)
        self.destroy()


class SagirdPaneli(ttk.Frame):
    def __init__(self, ana, con, sagird_id):
        super().__init__(ana, padding=10)
        self.con = con
        self.sagird_id = sagird_id
        self.fenn_map = {}

        ad, soyad, sinif = con.execute(
            "SELECT ad, soyad, sinif FROM sagirdler WHERE id = ?", (sagird_id,)
        ).fetchone()

        ust = ttk.Frame(self)
        ust.pack(fill="x", pady=(0, 8))
        ttk.Label(ust, text=f"{ad} {soyad}", font=("Segoe UI", 14, "bold")).pack(side="left")
        ttk.Label(ust, text=f"   Sinif: {sinif}", font=("Segoe UI", 11)).pack(side="left")
        ttk.Button(ust, text="Çıxış", command=ana.destroy).pack(side="right")
        ttk.Button(ust, text="Parolu dəyiş",
                   command=lambda: ParolDeyis(ana, con, sagird_id)).pack(side="right", padx=5)
        ttk.Button(ust, text="Yenilə", command=self.yenile).pack(side="right")

        xulase = ttk.LabelFrame(self, text="Fənlər üzrə orta bal", padding=8)
        xulase.pack(fill="x")
        cerceve, self.tv_xulase = cedvel(
            xulase, ("Fənn", "Qiymət sayı", "Orta bal", "Son qiymət"), (220, 100, 100, 100), 6
        )
        cerceve.pack(fill="x")
        self.umumi = ttk.Label(xulase, text="", font=("Segoe UI", 10, "bold"))
        self.umumi.pack(anchor="w", pady=(6, 0))

        qiymetler = ttk.LabelFrame(self, text="Bütün qiymətlər", padding=8)
        qiymetler.pack(fill="both", expand=True, pady=(10, 0))
        filtr = ttk.Frame(qiymetler)
        filtr.pack(fill="x", pady=(0, 6))
        ttk.Label(filtr, text="Fənn:").pack(side="left")
        self.fenn = ttk.Combobox(filtr, state="readonly", width=22)
        self.fenn.pack(side="left", padx=5)
        self.fenn.bind("<<ComboboxSelected>>", lambda _e: self.qiymetleri_doldur())
        cerceve, self.tv = cedvel(
            qiymetler, ("Tarix", "Fənn", "Qiymət", "Növ", "Müəllim", "Qeyd"),
            (90, 150, 60, 100, 150, 220),
        )
        cerceve.pack(fill="both", expand=True)

        self.yenile()

    def yenile(self):
        self.fenn_map = {
            ad: i for i, ad in self.con.execute(
                "SELECT DISTINCT f.id, f.ad FROM fennler f JOIN qiymetler q ON q.fenn_id = f.id "
                "WHERE q.sagird_id = ? ORDER BY f.ad", (self.sagird_id,)
            )
        }
        self.fenn["values"] = [HAMISI] + list(self.fenn_map)
        if self.fenn.get() not in self.fenn["values"]:
            self.fenn.set(HAMISI)
        self.xulaseni_doldur()
        self.qiymetleri_doldur()

    def xulaseni_doldur(self):
        self.tv_xulase.delete(*self.tv_xulase.get_children())
        ortalar = []
        for fenn, say, orta, son in self.con.execute(
            "SELECT f.ad, COUNT(*), AVG(q.qiymet), "
            "(SELECT q2.qiymet FROM qiymetler q2 WHERE q2.sagird_id = q.sagird_id "
            " AND q2.fenn_id = q.fenn_id ORDER BY q2.tarix DESC, q2.id DESC LIMIT 1) "
            "FROM qiymetler q JOIN fennler f ON f.id = q.fenn_id "
            "WHERE q.sagird_id = ? GROUP BY q.fenn_id ORDER BY f.ad",
            (self.sagird_id,),
        ):
            self.tv_xulase.insert("", "end", values=(fenn, say, f"{orta:.2f}", son))
            ortalar.append(orta)
        if ortalar:
            self.umumi.config(text=f"Ümumi orta bal: {sum(ortalar) / len(ortalar):.2f}")
        else:
            self.umumi.config(text="Hələ qiymətiniz yoxdur.")

    def qiymetleri_doldur(self):
        self.tv.delete(*self.tv.get_children())
        sorgu = (
            "SELECT q.tarix, f.ad, q.qiymet, q.nov, COALESCE(m.ad, ''), q.qeyd "
            "FROM qiymetler q JOIN fennler f ON f.id = q.fenn_id "
            "LEFT JOIN muellimler m ON m.id = q.muellim_id WHERE q.sagird_id = ?"
        )
        param = [self.sagird_id]
        if self.fenn.get() in self.fenn_map:
            sorgu += " AND q.fenn_id = ?"
            param.append(self.fenn_map[self.fenn.get()])
        sorgu += " ORDER BY q.tarix DESC, q.id DESC"
        for sira in self.con.execute(sorgu, param):
            self.tv.insert("", "end", values=sira)


def main():
    con = baglan()
    root = tk.Tk()
    root.title("Qiymət jurnalı — Şagird")
    root.geometry("820x600")
    root.minsize(700, 480)
    ttk.Style().theme_use("clam")

    if con is None:
        root.withdraw()
        messagebox.showerror(
            "Xəta", "Məlumat bazası tapılmadı. Əvvəlcə müəllim proqramını (muellim.py) açın."
        )
        root.destroy()
        return

    def daxil_oldu(sagird_id):
        root.unbind("<Return>")
        giris.destroy()
        SagirdPaneli(root, con, sagird_id).pack(fill="both", expand=True)

    giris = GirisPencere(root, con, daxil_oldu)
    giris.place(relx=0.5, rely=0.45, anchor="center")
    root.mainloop()
    con.close()


if __name__ == "__main__":
    main()
