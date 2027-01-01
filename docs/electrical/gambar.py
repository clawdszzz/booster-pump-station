"""Membuat diagram elektrikal Booster Pump Station: satu sumber, dua keluaran.

  python docs/electrical/gambar.py            -> Diagram_Elektrikal.tex dan satu DXF per lembar
  lualatex (dipanggil otomatis jika ada)      -> Diagram_Elektrikal.pdf

Daftar terminal, daftar kabel, dan perhitungan memakai data yang sama dengan gambar.
Sinyal I/O dibaca dari docs/02_IO_List.csv. Satuan gambar mm, kertas A3.
"""
import csv, math, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
IO = {r["db_io_tag"]: r for r in csv.DictReader(open(HERE.parent / "02_IO_List.csv", encoding="utf-8"))}
TANGGAL, REV = "28-12-2026", "0"

# ------------------------------------------------------------------ perhitungan
V = 380.0                 # tegangan sumber, FDS bagian 2
K1_FIELD, K1_PANEL = 0.87, 0.79   # PVC 40 dan 45 derajat C, [E4] tabel 4
K2 = 0.80                 # 2 rangkaian dikelompokkan, [E4] tabel 5 baris 1
KHA_B1 = {2.5: 21, 4: 28, 6: 36, 10: 50}   # PVC, 3 konduktor berbeban, [E4] tabel 8
KHA_C = {2.5: 24, 4: 32, 6: 41, 10: 57}
DU = {2.5: 14.24, 4: 8.93, 6: 5.96, 10: 3.60}  # V/(A km), kabel 3 inti, cos phi 0,9, [E4] hal. 59
I_VFD = 12.0 * 400 / V    # input VFD pada 380 V
I_MOT = 11.3 * 400 / V    # motor pada 380 V
I_PSU = 1.3               # catu daya 24 V, [A]
I_TOT = 2 * I_VFD + I_PSU
S_P, S_F, IN_P, IN_F, L_P, L_F = 4, 10, 16, 40, 30, 20
CALC = dict(
    iz_motor=KHA_C[S_P] * K1_FIELD * K2,
    iz_panel=KHA_B1[S_P] * K1_PANEL * K2,
    iz_feed=KHA_C[S_F] * K1_FIELD,
    du_motor=DU[S_P] * I_MOT * L_P / 1000,
    du_feed=DU[S_F] * I_TOT * L_F / 1000,
)
assert I_MOT <= 13.2 and I_VFD <= IN_P <= min(CALC["iz_motor"], CALC["iz_panel"])
assert I_TOT <= IN_F <= CALC["iz_feed"] and 1.25 * I_VFD <= CALC["iz_panel"]
assert (CALC["du_motor"] + CALC["du_feed"]) / V < 0.04
n1 = lambda x, d=1: f"{x:.{d}f}".replace(".", ",")

# ------------------------------------------------------------------ data panel
DI = [  # tag, terminal modul, kontak
    ("EStopOk", 1), ("LocalStop", 2), ("LocalStart", 3), ("BreakerOkA", 4), ("BreakerOkB", 5)]
DQ = [("LampRun", 1), ("LampFault", 2), ("Horn", 3)]
AI = [("PT101_Raw", 1, 2, "W-111"), ("LT101_Raw", 5, 6, "W-112"), ("FT101_Raw", 9, 10, "W-113")]

TERM = [  # blok, no, sisi dalam panel, sisi luar, fungsi
    ("X1", "1", "Q-100 / 1", "W-001 L1", "Sumber L1"), ("X1", "2", "Q-100 / 3", "W-001 L2", "Sumber L2"),
    ("X1", "3", "Q-100 / 5", "W-001 L3", "Sumber L3"), ("X1", "N", "Q-102 N", "W-001 N", "Netral"),
    ("X1", "PE", "Rel PE", "W-001 PE", "Pentanahan")]
_x2 = [("1", "K-101 IN1", "ES-101 / 12"), ("2", "K-101 IN1", "ES-101 / 11"), ("3", "K-101 IN2", "ES-101 / 22"),
       ("4", "K-101 IN2", "ES-101 / 21"), ("5", "F-112 (L+)", "ES-101 / 31"), ("6", "K-101 AUX", "ES-101 / 32"),
       ("7", "F-112 (L+)", "PB-101 / 11"), ("8", "A2 / 2", "PB-101 / 12"),
       ("9", "F-112 (L+)", "PB-102 / 13"), ("10", "A2 / 3", "PB-102 / 14"),
       ("11", "K-101 RESET", "PB-103 / 14"), ("12", "K-101 RESET", "PB-103 / 13"),
       ("13", "A3 / 1", "H-101 / X1"), ("14", "Rel M", "H-101 / X2"), ("15", "A3 / 2", "H-102 / X1"),
       ("16", "Rel M", "H-102 / X2"), ("17", "A3 / 3", "H-103 / +"), ("18", "Rel M", "H-103 / -")]
_f2 = ["E-stop kanal 1"] * 2 + ["E-stop kanal 2"] * 2 + ["E-stop sehat (EStopOk)"] * 2 + ["Stop panel (LocalStop)"] * 2 + \
      ["Start panel (LocalStart)"] * 2 + ["Reset safety relay"] * 2 + ["Lampu jalan (LampRun)"] * 2 + \
      ["Lampu fault (LampFault)"] * 2 + ["Sirine (Horn)"] * 2
TERM += [("X2", a, b, c, f) for (a, b, c), f in zip(_x2, _f2)]
for i, (tag, p, m, w) in enumerate(AI):
    d = IO[tag]["device"]
    TERM += [("X3", str(3*i+1), f"A4 / {p}", f"{w} putih, {d} +", f"{IO[tag]['description']} (+)"),
             ("X3", str(3*i+2), f"A4 / {m}", f"{w} cokelat, {d} -", f"{IO[tag]['description']} (-)"),
             ("X3", str(3*i+3), "Shield bracket A4", f"{w} shield", "Shield")]

CABLE = [  # no, dari, ke, jenis, panjang [A], keterangan
    ("W-001", "Sumber 380/220 V", "X1", f"NYY 5 x {S_F} mm²", f"{L_F} m", "Feeder panel"),
    ("W-101A", "VFD-101A U2 V2 W2 PE", "M-101A", f"4G{S_P} mm², berpelindung", f"{L_P} m", "Shield di kedua ujung"),
    ("W-101B", "VFD-101B U2 V2 W2 PE", "M-101B", f"4G{S_P} mm², berpelindung", f"{L_P} m", "Shield di kedua ujung"),
    ("W-111", "X3: 1-3", "PT-101", "2 x 0,75 mm², terpilin, shield", "30 m", "4-20 mA"),
    ("W-112", "X3: 4-6", "LT-101", "2 x 0,75 mm², terpilin, shield", "30 m", "4-20 mA"),
    ("W-113", "X3: 7-9", "FT-101", "2 x 0,75 mm², terpilin, shield", "30 m", "4-20 mA"),
    ("W-121", "A1 X1 P1", "A5 port 1", "PROFINET Cat 5e", "2 m", "PLC"),
    ("W-122", "A5 port 2", "HMI-101", "PROFINET Cat 5e", "3 m", "HMI KTP900 Basic"),
    ("W-123", "A5 port 3", "VFD-101A X150 P1", "PROFINET Cat 5e", "2 m", "Telegram 1"),
    ("W-124", "A5 port 4", "VFD-101B X150 P1", "PROFINET Cat 5e", "2 m", "Telegram 1")]

# ------------------------------------------------------------------ alat gambar
class Sheet:
    def __init__(s, no, judul):
        s.no, s.judul, s.e = no, judul, []
        s.rect(10, 10, 410, 287, lw=.5)
        x, y = 230, 10
        s.rect(x, y, 410, y + 27, lw=.35)
        for yy in (19, 28): s.line(x, yy, 410, yy)
        s.line(350, 10, 350, 28); s.line(380, 10, 380, 28)
        s.text(x + 3, 30.6, "BOOSTER PUMP STATION  ·  DUTY/STANDBY + VFD", 3, b=1)
        s.text(x + 3, 21.8, judul, 3.2, b=1)
        s.text(x + 3, 12.8, "Desain portofolio. Belum diperiksa. Bukan untuk konstruksi.", 2.2)
        s.text(352, 21.8, "Lembar", 2); s.text(382, 21.8, f"{no} / @N@", 3, b=1)
        s.text(352, 12.8, f"Rev {REV}", 2.2); s.text(382, 12.8, TANGGAL, 2.2)
    def line(s, x1, y1, x2, y2, lw=.25, d=0): s.e.append(("L", x1, y1, x2, y2, lw, d))
    def poly(s, *p, lw=.25, d=0):
        for a, b in zip(p, p[1:]): s.line(*a, *b, lw=lw, d=d)
    def rect(s, x1, y1, x2, y2, lw=.25, d=0): s.poly((x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1), lw=lw, d=d)
    def circ(s, x, y, r, lw=.25, d=0): s.e.append(("C", x, y, r, lw, d))
    def text(s, x, y, t, h=2.5, a="l", b=0): s.e.append(("T", x, y, str(t), h, a, b))
    def lines(s, x, y, ts, h=2.5, sp=1.75, a="l"):
        for i, t in enumerate(ts): s.text(x, y - i * h * sp, t, h, a)
    def dot(s, x, y): s.e.append(("D", x, y, .8))
    def term(s, x, y, name, side="r"):
        s.circ(x, y, 1.2); s.text(x + (2 if side == "r" else -2), y + 1.8, name, 2, "l" if side == "r" else "r")
    def pe(s, x, y):
        for i, w in enumerate((3, 2, 1)): s.line(x - w, y - i * 1.1, x + w, y - i * 1.1, lw=.35)
    def table(s, x, y, w, head, rows, h=2.3, rh=5.2):
        X = [x]
        for q in w: X.append(X[-1] + q)
        for i, r in enumerate([head] + rows):
            for xx, c in zip(X, r): s.text(xx + 1.2, y - (i + 1) * rh + 1.5, c, h, b=(i == 0))
        n = len(rows) + 1
        for i in range(n + 1): s.line(x, y - i * rh, X[-1], y - i * rh, lw=.35 if i < 2 else .13)
        for xx in X: s.line(xx, y, xx, y - n * rh, lw=.18)
        return y - n * rh
    # simbol
    def no_v(s, x, y): s.line(x, y + 9, x, y + 5); s.line(x, y - 5, x - 3.2, y + 5, lw=.35); s.line(x, y - 5, x, y - 9)
    def cb_v(s, x, y):
        s.no_v(x, y); s.line(x - 1.2, y + 3.8, x + 1.2, y + 6.2); s.line(x - 1.2, y + 6.2, x + 1.2, y + 3.8)
    def no_h(s, x, y): s.line(x - 9, y, x - 5, y); s.line(x - 5, y, x + 5, y + 3.2, lw=.35); s.line(x + 5, y, x + 9, y)
    def nc_h(s, x, y):
        s.line(x - 9, y, x - 5, y); s.line(x - 5, y, x + 6, y + 2.6, lw=.35); s.line(x + 5, y, x + 5, y + 3.4); s.line(x + 5, y, x + 9, y)
    def push(s, x, y, estop=0):
        s.line(x, y + 1.6, x, y + 8, d=1)
        s.line(x - 3, y + 8, x + 3, y + 8, lw=.35)
        if estop: s.poly((x - 3, y + 8), (x - 2, y + 10), (x + 2, y + 10), (x + 3, y + 8), lw=.35)
        else: s.line(x - 3, y + 8, x - 3, y + 6.8); s.line(x + 3, y + 8, x + 3, y + 6.8)
    def lamp(s, x, y):
        s.circ(x, y, 4, lw=.35); q = 2.83; s.line(x - q, y - q, x + q, y + q); s.line(x - q, y + q, x + q, y - q)
    def fuse_h(s, x, y): s.rect(x - 5, y - 1.6, x + 5, y + 1.6, lw=.35); s.line(x - 8, y, x + 8, y)

S = []
def sheet(judul): S.append(Sheet(len(S) + 1, judul)); return S[-1]

def lembar_muka():
    s = sheet("DAFTAR LEMBAR DAN DASAR DESAIN")
    s.text(20, 272, "Booster Pump Station: diagram elektrikal", 5, b=1)
    s.idx = (20, 262)
    s.text(150, 260, "Dasar desain", 3.2, b=1)
    s.lines(150, 252, [
        "Sumber: 3 fasa, N, PE, 380/220 V, 50 Hz [A]. Sistem pentanahan TN-S [A].",
        "Motor acuan: Siemens 1LE1001-1CB03-4AA4, 5,5 kW, 400 V delta, 11,3 A [E1].",
        "VFD: SINAMICS G120X 6SL3230-3YE22-1AF0, input 12,0 A, output 13,2 A (LO) [M2].",
        "Kontrol: CPU 1511-1 PN, DI 16x24VDC HF, DQ 16x24VDC/0.5A HF, AI 8xU/I/RTD/TC ST [A].",
        "Suhu: 40 °C di luar panel, 45 °C di dalam panel [A]. Isolasi kabel PVC."], 2.5)
    s.text(150, 222, "E-stop", 3.2, b=1)
    s.lines(150, 214, [
        "Di proyek simulasi, E-stop hanya sinyal ke PLC standar (EStopOk). Itu bukan fungsi keselamatan.",
        "Pada panel nyata, E-stop harus memutus daya atau STO lewat safety relay atau F-CPU.",
        "Lembar 7 menunjukkan caranya dengan safety relay K-101 [A]. Tingkat keselamatan (PL/SIL)",
        "harus ditentukan lewat penilaian risiko mesin. Itu belum dilakukan."], 2.5)
    s.text(150, 188, "Yang harus dipastikan sebelum panel dibuat", 3.2, b=1)
    s.lines(150, 180, [
        "1. Arus hubung singkat di titik sambung. MCCB pada G120X ukuran ini hanya sampai 5 kA [E2, hal. 10].",
        "    Jika lebih besar, pakai fuse 3NA3812 (32 A, 100 kA) [E2, hal. 4].",
        "2. Nomor artikel lengkap MCCB 16 A dan 40 A, serta selektivitas keduanya.",
        "3. Arus motor dari nameplate motor yang benar-benar dibeli.",
        "4. Luas konduktor PE untuk arus bocor VFD, menurut Operating Instructions G120X.",
        "5. Jenis dan nomor terminal safety relay, catu daya, dan switch.",
        "6. Pasal PUIL 2011 yang berlaku. Naskahnya tidak bisa dibuka, jadi tabel IEC 60364 dipakai lewat [E4]."], 2.5)
    s.text(20, 140, "Sumber", 3.2, b=1)
    s.table(20, 136, [14, 246, 120], ["Kode", "Dokumen", "Dipakai untuk"], [
        ["M2", "Data sheet SINAMICS G120X 6SL3230-3YE22-1AF0, Siemens", "Arus input dan output, luas kabel 1,5-6 mm² (hal. 1-2)"],
        ["M3", "AI 8xU/I/RTD/TC ST Equipment Manual, A5E03484864-AF", "Terminal transmitter 2 kawat (hal. 23)"],
        ["E1", "Data sheet motor 1LE1001-1CB03-4AA4, Siemens (salinan di datasheets.com)", "Arus, cos phi, kotak terminal maksimum 6 mm²"],
        ["E2", "Protective Devices for SINAMICS G120X, Product Information 07/2020, A5E46274639A AG", "Batas pengaman per VFD (hal. 2, 4, 7, 10)"],
        ["E3", "SINAMICS G120X Compact Installation Instructions 02/2022, A5E45631727A-AK", "Terminal, STO, torsi, panjang kabel motor (hal. 1-2)"],
        ["E4", "ABB Electrical Installation Handbook Vol. 2, edisi 4, 1SDC010001D0204 (tabel IEC 60364-5-52)", "KHA, faktor koreksi, drop tegangan (hal. 31, 34, 38-39, 56, 59)"],
        ["E5", "DI 16x24VDC HF Manual 04/2015, A5E03485952-AE", "Terminal modul DI (hal. 13)"],
        ["E6", "DQ 16x24VDC/0.5A HF Manual 11/2015, A5E35683409-AA", "Terminal modul DQ (hal. 14)"]])
    s.text(20, 82, "Penanda", 3.2, b=1)
    s.lines(20, 75, ["[A] = asumsi desain, belum dipastikan.   [M..] dan [E..] = fakta dari dokumen di tabel sumber.",
                     "Tag dan alamat I/O sama dengan docs/02_IO_List.csv.   Perhitungan lengkap: docs/electrical/README.md."], 2.5)

def single_line():
    s = sheet("SINGLE LINE")
    s.text(210, 276, "3/N/PE ~ 50 Hz 380/220 V [A]", 3, "c", 1)
    s.line(210, 273, 210, 249, lw=.5); s.text(214, 264, f"W-001   NYY 5 x {S_F} mm², {L_F} m [A]")
    s.cb_v(210, 240); s.text(216, 242, "Q-100  MCCB utama 3P", 2.7, b=1)
    s.text(216, 237, f"{IN_F} A [A]. Beban terhitung {n1(I_TOT)} A")
    s.line(210, 231, 210, 215, lw=.5); s.line(70, 215, 350, 215, lw=.9); s.text(72, 217.5, "Rel daya 380 V", 2.5)
    for x, p in ((100, "A"), (320, "B")):
        s.line(x, 215, x, 204, lw=.5); s.dot(x, 215); s.cb_v(x, 195)
        s.lines(x + 6, 198, [f"Q-101{p}  MCCB 3P {IN_P} A", "Kontak bantu ke PLC", f"BreakerOk{p} {IO['BreakerOk'+p]['hw_address']}"])
        s.line(x, 186, x, 165, lw=.5); s.text(x + 3, 174, f"{S_P} mm² di dalam panel")
        s.rect(x - 16, 137, x + 16, 165, lw=.35); s.line(x - 16, 137, x + 16, 165)
        s.text(x - 13, 158, "~", 5); s.text(x + 8, 141, "~", 5)
        s.lines(x + 19, 160, [f"VFD-101{p}", "SINAMICS G120X", "5,5 kW (LO)", "Input 12,0 A, output 13,2 A", "pada 400 V [M2]", "PROFINET telegram 1"])
        s.line(x, 137, x, 112, lw=.5); s.lines(x + 3, 127, [f"W-101{p}   4G{S_P} mm² berpelindung", f"{L_P} m [A]"])
        s.circ(x, 103, 9, lw=.5); s.text(x, 104, "M", 4, "c", 1); s.text(x, 98.5, "3~", 2.7, "c")
        s.lines(x + 13, 107, [f"M-101{p}  5,5 kW, 1465 rpm", "400 V delta, 11,3 A [E1]", f"P-101{p}  20 m³/h, 4,8 bar"])
        s.line(x, 94, x, 86, lw=.35, d=1); s.circ(x, 80, 6, lw=.35)
        s.poly((x - 5.2, 77), (x, 86), (x + 5.2, 77)); s.text(x + 13, 79, f"P-101{p}", 2.7, b=1)
    s.line(210, 215, 210, 204, lw=.35); s.dot(210, 215); s.cb_v(210, 195); s.lines(216, 198, ["Q-102  MCB 1P+N", "C6 A [A]"])
    s.line(210, 186, 210, 165, lw=.35); s.rect(195, 137, 225, 165, lw=.35); s.line(195, 137, 225, 165)
    s.text(199, 158, "~", 5); s.text(215, 141, "=", 5); s.lines(228, 160, ["G-101", "24 VDC, 5 A [A]", "Ke lembar 5"])
    s.lines(20, 62, ["Satu pompa memenuhi 100% kebutuhan. Kedua pompa bisa jalan bersamaan saat changeover atau di mode Manual, jadi feeder dihitung untuk dua VFD.",
        "Pengaman motor: model termal di VFD. Data motor harus diisi saat commissioning."], 2.5)

def daya(p):
    s = sheet(f"DIAGRAM DAYA P-101{p}")
    ys = [262, 256, 250]
    for y, n in zip(ys, ("L1", "L2", "L3")): s.line(30, y, 380, y, lw=.5); s.text(20, y - 1, n, 2.7, b=1)
    s.line(30, 243, 380, 243, lw=.5, d=1); s.text(20, 242, "PE", 2.7, b=1); s.text(330, 264, "Dari Q-100, lembar 2", 2.2)
    X = [110, 122, 134]; xp = 150
    for x, y, a, b in zip(X, ys, ("1", "3", "5"), ("2", "4", "6")):
        s.dot(x, y); s.line(x, y, x, 224, lw=.35); s.cb_v(x, 215); s.text(x + 1.5, 224, a, 2); s.text(x + 1.5, 206, b, 2)
        s.line(x, 206, x, 178, lw=.35)
    s.line(107, 216, 131.5, 216, d=1); s.dot(xp, 243); s.line(xp, 243, xp, 178, lw=.35)
    s.lines(50, 220, [f"Q-101{p}", "MCCB 3P", f"{IN_P} A, tipe 3VA11 [A]", "Maks. 32 A, 5 kA", "[E2, hal. 2 dan 10]"])
    s.line(131.5, 216, 186, 216, d=1); s.no_v(190, 215); s.line(190, 224, 190, 230); s.line(190, 206, 190, 200)
    s.text(192, 229, "L+ (F-112)", 2.2); s.text(192, 200, f"A2 / {4 if p=='A' else 5}   {IO['BreakerOk'+p]['hw_address']}  BreakerOk{p}, lembar 6", 2.2)
    s.text(196, 215, "Kontak bantu, NO", 2.2)
    s.text(50, 190, f"{S_P} mm², PVC", 2.5)
    s.rect(98, 118, 250, 178, lw=.5); s.text(176, 158, f"VFD-101{p}", 4, "l", 1)
    s.lines(176, 151, ["SINAMICS G120X", "6SL3230-3YE22-1AF0", "5,5 kW (LO), FSB, PROFINET"], 2.5)
    for x, t in zip(X + [xp], ("L1", "L2", "L3", "PE")): s.circ(x, 178, 1.2); s.text(x, 172, t, 2.5, "c", 1)
    for x, t in zip(X + [xp], ("U2", "V2", "W2", "PE")): s.circ(x, 118, 1.2); s.text(x, 122, t, 2.5, "c", 1)
    for i, (t, k) in enumerate((("X150 P1", f"W-12{3 if p=='A' else 4} ke switch A5, lembar 5"), ("STO_A 24 V", "K-101 OUT1, lembar 7"),
                                ("STO_A 0 V", "Rel M, lembar 7"), ("STO_B 24 V", "K-101 OUT2, lembar 7"), ("STO_B 0 V", "Rel M, lembar 7"))):
        y = 172 - i * 11; s.circ(250, y, 1.2); s.text(247, y - 1, t, 2.3, "r"); s.line(251.2, y, 272, y); s.text(274, y - 1, k, 2.3)
    for x in X + [xp]: s.line(x, 116.8, x, 76, lw=.35)
    s.poly((104, 104), (156, 104), (156, 88), (104, 88), (104, 104), d=1); s.text(158, 95, f"W-101{p}   4G{S_P} mm² berpelindung, {L_P} m [A]")
    s.line(104, 104, 88, 104); s.line(88, 104, 88, 100); s.pe(88, 100); s.line(104, 88, 88, 88); s.line(88, 88, 88, 84); s.pe(88, 84)
    s.text(84, 99, "Shield plate VFD", 2.2, "r"); s.text(84, 83, "Kotak terminal motor", 2.2, "r")
    for x, t in zip(X + [xp], ("U1", "V1", "W1", "PE")): s.circ(x, 75, 1.2); s.text(x + 2, 77, t, 2.3)
    s.circ(122, 56, 13, lw=.5); s.text(122, 56, "M", 5, "c", 1); s.text(122, 49, "3~", 3, "c")
    s.poly((110, 73.8), (110, 70), (115, 67), lw=.35); s.line(122, 73.8, 122, 69, lw=.35); s.poly((134, 73.8), (134, 70), (129, 67), lw=.35)
    s.poly((150, 73.8), (150, 56), (135, 56), lw=.35)
    s.lines(158, 68, [f"M-101{p}   Siemens 1LE1001-1CB03-4AA4 (acuan) [E1]", "5,5 kW, 400 V delta, 11,3 A, cos phi 0,80, 1465 rpm", "Hubungan delta"])
    s.lines(262, 110, ["Terminal daya VFD: 1,5-6 mm², torsi 1,3 Nm [E3, hal. 1].", "Kabel motor berpelindung: maks. 150 m [M2, hal. 2].",
        "Jarak bebas VFD: 80 mm atas, 100 mm bawah [E3, hal. 1].", "Macro pabrik: DI 4 (terminal 16) tidak disambung = kontrol",
        "lewat PROFIdrive telegram 1 [E3, hal. 2].", "Luas PE untuk arus bocor VFD: belum diverifikasi."], 2.3)

def catu():
    s = sheet("CATU DAYA 24 VDC DAN PROFINET")
    s.lines(20, 266, ["L1 (lembar 2)"], 2.5); s.text(20, 252, "N (X1:N)", 2.5); s.text(20, 238, "PE", 2.5)
    s.line(42, 267, 50, 267); s.text(50, 272, "Q-102  C6 A, 1P+N [A]", 2.3); s.no_h(59, 267); s.line(68, 267, 90, 267); s.line(42, 253, 50, 253); s.no_h(59, 253); s.line(68, 253, 90, 253); [s.poly((52.8, yy - 1.2), (55.2, yy + 1.2)) or s.poly((52.8, yy + 1.2), (55.2, yy - 1.2)) for yy in (267, 253)]; s.line(42, 239, 90, 239)
    s.rect(90, 232, 130, 274, lw=.5); s.text(110, 256, "G-101", 3.5, "c", 1); s.text(110, 250, "220 VAC / 24 VDC", 2.3, "c"); s.text(110, 245, "5 A [A]", 2.3, "c")
    for y, t in ((267, "L"), (253, "N"), (239, "PE")): s.text(92, y - 1, t, 2.3)
    s.text(128, 266, "L+", 2.3, "r"); s.text(128, 238, "M", 2.3, "r")
    s.line(130, 267, 150, 267, lw=.35); s.line(150, 267, 150, 172, lw=.6); s.text(152, 270, "Rel L+", 2.5, b=1)
    s.line(130, 239, 140, 239, lw=.35); s.line(140, 239, 140, 158, lw=.6); s.text(138, 160, "Rel M", 2.5, "r", 1); s.line(140, 158, 140, 154); s.pe(140, 154)
    F = [("F-111", "2 A", "A1  CPU 1511-1 PN (6ES7511-1AL03-0AB0), L+ dan M"), ("F-112", "2 A", "A2 DI: terminal 19 (L+), 20 (M).  A4 AI: 41 (L+), 44 (M).  L+ kontak lapangan"),
         ("F-113", "4 A", "A3 DQ: terminal 9 (1L+), 10 (1M).  Lampu dan sirine"), ("F-114", "2 A", "HMI-101  KTP900 Basic, L+ dan M"),
         ("F-115", "2 A", "K-101  safety relay, STO kedua VFD"), ("F-116", "2 A", "A5  switch PROFINET")]
    for i, (f, a, t) in enumerate(F):
        y = 257 - i * 16; s.dot(150, y); s.line(150, y, 167, y); s.fuse_h(175, y); s.line(183, y, 205, y); s.text(175, y + 3, f"{f}  {a} [A]", 2.3, "c"); s.text(207, y - 1, t, 2.5)
    s.text(20, 140, "PROFINET", 3.2, b=1)
    s.rect(180, 96, 240, 122, lw=.5); s.text(210, 110, "A5  switch 5 port [A]", 2.7, "c", 1); s.text(210, 104, "Semua kabel ke satu switch (bintang)", 2, "c")
    def node(x, y, a, b, w, port, tx):
        s.rect(x, y, x + 62, y + 20, lw=.35); s.text(x + 3, y + 13, a, 2.7, b=1); s.text(x + 3, y + 8, b, 2.2); s.text(x + 3, y + 3.5, port, 2.2)
        lx = x + 62 if x < 180 else x; ty = 116 if y > 100 else 101; sx = 180 if x < 180 else 240
        m = (lx + sx) / 2; s.poly((lx, y + 10), (m, y + 10), (m, ty), (sx, ty), lw=.35); s.text(tx, y + 12, w, 2.3)
    node(60, 116, "A1  CPU 1511-1 PN", "192.168.0.1", "W-121", "X1 P1", 124); node(60, 80, "HMI-101  KTP900 Basic", "192.168.0.2", "W-122", "Port PROFINET", 124)
    node(298, 116, "VFD-101A  G120X", "192.168.0.11 [A]", "W-123", "X150 P1", 283); node(298, 80, "VFD-101B  G120X", "192.168.0.12 [A]", "W-124", "X150 P1", 283)
    s.lines(20, 66, ["Alasan memakai switch: jika VFD disambung berantai, membuka Q-101A mematikan port VFD-101A.",
                     "Komunikasi ke VFD-101B ikut putus dan pompa standby tidak bisa mengambil alih.",
                     "Beban 24 V belum dijumlahkan dari lembar data. Ukuran G-101 dan fuse adalah asumsi."], 2.5)

def modul(s, x1, x2, y1, y2, a, b, c):
    s.rect(x1, y1, x2, y2, lw=.5); s.text(x1 + 24, y2 - 8, a, 3.2, b=1); s.text(x1 + 24, y2 - 14, b, 2.4); s.text(x1 + 24, y2 - 19, c, 2.4)

def di():
    s = sheet("INPUT DIGITAL")
    s.line(35, 262, 35, 82, lw=.6); s.text(30, 266, "L+ (F-112, lembar 5)", 2.5, b=1)
    modul(s, 270, 395, 74, 262, "A2  DI 16x24VDC HF", "6ES7521-1BH00-0AB0 [A]", "Terminal menurut [E5, hal. 13]")
    for i, (tag, t) in enumerate(DI):
        y = 226 - i * 30; r = IO[tag]; d = r["device"]; s.dot(35, y)
        s.circ(270, y, 1.2); s.text(273, y - 1, t, 2.7, b=1); s.text(294, y + 1, f"{r['hw_address']}   {tag}", 2.7, b=1); s.text(294, y - 4, f"{r['description']}. {r['note']}", 2.2)
        if tag == "EStopOk":
            s.line(35, y, 60, y); s.term(61.2, y, "X2:5"); s.line(62.4, y, 91, y); s.nc_h(100, y); s.push(100, y, 1); s.text(106, y + 7, "ES-101", 2.7, b=1); s.text(90, y + 2, "31", 2); s.text(107, y + 2, "32", 2)
            s.line(109, y, 140, y); s.term(141.2, y, "X2:6"); s.line(142.4, y, 191, y); s.no_h(200, y); s.text(200, y + 6, "K-101 AUX", 2.5, "c", 1); s.line(209, y, 268.8, y)
        elif tag.startswith("Local"):
            a, b = ("7", "8") if tag == "LocalStop" else ("9", "10")
            s.line(35, y, 60, y); s.term(61.2, y, f"X2:{a}"); s.line(62.4, y, 91, y); s.push(100, y)
            (s.nc_h if tag == "LocalStop" else s.no_h)(100, y); k = ("11", "12") if tag == "LocalStop" else ("13", "14")
            s.text(106, y + 7, d, 2.7, b=1); s.text(90, y + 2, k[0], 2); s.text(107, y + 2, k[1], 2)
            s.line(109, y, 140, y); s.term(141.2, y, f"X2:{b}"); s.line(142.4, y, 268.8, y)
        else:
            s.line(35, y, 91, y); s.no_h(100, y); s.text(100, y + 6, f"{d}, kontak bantu", 2.5, "c", 1); s.line(109, y, 268.8, y)
    s.circ(270, 88, 1.2); s.text(273, 87, "19", 2.7, b=1); s.text(294, 87, "L+", 2.7); s.line(35, 88, 268.8, 88); s.dot(35, 88)
    s.circ(270, 80, 1.2); s.text(273, 79, "20", 2.7, b=1); s.text(294, 79, "M", 2.7); s.line(200, 80, 268.8, 80); s.text(198, 79, "Rel M", 2.5, "r")
    s.lines(20, 62, ["Kontak NC dipakai untuk E-stop dan stop, supaya kabel putus terbaca sebagai berhenti.",
                     "Kontak AUX K-101 dipasang seri [A], supaya PLC tahu jika safety relay belum di-reset."], 2.5)

def safety():
    s = sheet("E-STOP, SAFETY RELAY, DAN STO")
    s.text(20, 274, "Untuk panel nyata. Rangkaian ini tidak ada di simulasi PLCSIM.", 3, b=1)
    s.rect(150, 110, 215, 255, lw=.5); s.text(182, 246, "K-101", 4, "c", 1); s.text(182, 240, "Safety relay 2 kanal [A]", 2.3, "c")
    for y, ch, a, b, k in ((222, "IN1", "X2:1", "X2:2", ("11", "12")), (192, "IN2", "X2:3", "X2:4", ("21", "22"))):
        s.circ(150, y, 1.2); s.circ(150, y - 10, 1.2); s.text(153, y - 6, ch, 2.7, b=1)
        s.line(148.8, y, 125, y); s.term(123.8, y, a, "l"); s.line(122.6, y, 84, y); s.nc_h(75, y); s.push(75, y, 1); s.text(81, y + 7, "ES-101", 2.7, b=1)
        s.text(64, y + 2, k[0], 2); s.text(82, y + 2, k[1], 2); s.poly((66, y), (50, y), (50, y - 10), (122.6, y - 10)); s.term(123.8, y - 10, b, "l"); s.line(125, y - 10, 148.8, y - 10)
    y = 160; s.circ(150, y, 1.2); s.circ(150, y - 10, 1.2); s.text(153, y - 6, "RESET", 2.7, b=1); s.line(148.8, y, 125, y); s.term(123.8, y, "X2:11", "l"); s.line(122.6, y, 84, y)
    s.no_h(75, y); s.push(75, y); s.text(81, y + 7, "PB-103 [A]", 2.7, b=1); s.text(64, y + 2, "13", 2); s.text(82, y + 2, "14", 2); s.poly((66, y), (50, y), (50, y - 10), (122.6, y - 10)); s.term(123.8, y - 10, "X2:12", "l"); s.line(125, y - 10, 148.8, y - 10)
    s.circ(150, 128, 1.2); s.text(153, 127, "L+", 2.5); s.line(148.8, 128, 125, 128); s.text(123, 127, "F-115, lembar 5", 2.3, "r")
    s.circ(150, 118, 1.2); s.text(153, 117, "M", 2.5); s.line(148.8, 118, 125, 118); s.text(123, 117, "Rel M", 2.3, "r")
    for y, t in ((222, "OUT1"), (192, "OUT2")): s.circ(215, y, 1.2); s.text(212, y - 1, t, 2.7, "r", 1)
    s.circ(215, 128, 1.2); s.text(212, 127, "AUX", 2.7, "r", 1); s.line(216.2, 128, 232, 128); s.text(234, 127, "Seri dengan EStopOk, lembar 6", 2.3)
    s.line(216.2, 222, 240, 222, lw=.35); s.line(216.2, 192, 250, 192, lw=.35)
    for p, y0 in (("A", 236), ("B", 176)):
        s.rect(300, y0 - 40, 385, y0 + 12, lw=.5); s.text(338, y0 + 4, f"VFD-101{p}", 3.2, b=1); s.text(338, y0 - 2, "G120X, terminal STO", 2.3); s.text(338, y0 - 7, "[E3, hal. 1-2]", 2.3)
        for i, t in enumerate(("STO_A 24 V", "STO_A 0 V", "STO_B 24 V", "STO_B 0 V")):
            y = y0 - i * 11; s.circ(300, y, 1.2); s.text(303, y - 1, t, 2.3)
            if i % 2: s.line(298.8, y, 285, y); s.text(283, y - 1, "Rel M", 2.3, "r")
            else: s.line(298.8, y, 240 if i == 0 else 250, y, lw=.35)
    s.line(240, 236, 240, 176, lw=.35); s.line(250, 214, 250, 154, lw=.35); s.dot(240, 222); s.dot(250, 192)
    s.lines(20, 100, ["Cara kerja: E-stop ditekan, kedua kanal terbuka, K-101 mematikan OUT1 dan OUT2, lalu STO di kedua VFD menghilangkan torsi motor.",
        "Setelah E-stop dilepas, K-101 harus di-reset dengan PB-103. Pompa tidak jalan sendiri: PLC tetap di FAULT sampai alarm di-reset.",
        "STO tidak memutus tegangan. Untuk pekerjaan listrik, buka dan kunci Q-101A atau Q-101B.",
        "Nomor terminal K-101 belum ditulis, karena jenisnya belum dipilih.",
        "Pada G120X, STO diaktifkan lewat DIP switch [E3, hal. 2]. Posisi switch dan parameternya belum diverifikasi."], 2.5)

def dq():
    s = sheet("OUTPUT DIGITAL")
    modul(s, 30, 160, 110, 262, "A3  DQ 16x24VDC/0.5A HF", "6ES7522-1BH01-0AB0 [A]", "Terminal menurut [E6, hal. 14]")
    s.line(340, 236, 340, 110, lw=.6); s.text(337, 240, "Rel M (lembar 5)", 2.5, b=1)
    for i, (tag, t) in enumerate(DQ):
        y = 224 - i * 30; r = IO[tag]; a, b = 13 + 2 * i, 14 + 2 * i
        s.circ(160, y, 1.2); s.text(157, y - 1, t, 2.7, "r", 1); s.text(40, y + 1, f"{r['hw_address']}   {tag}", 2.7, b=1); s.text(40, y - 4, r["note"], 2.1)
        s.line(161.2, y, 200, y); s.term(201.2, y, f"X2:{a}"); s.line(202.4, y, 246, y)
        if tag == "Horn": s.rect(246, y - 3, 250, y + 3, lw=.35); s.poly((250, y - 3), (254, y - 6), (254, y + 6), (250, y + 3), lw=.35); s.line(254, y, 300, y)
        else: s.lamp(250, y); s.line(254, y, 300, y)
        s.text(250, y + 8, f"{r['device']}  {r['description']}", 2.7, "c", 1); s.term(301.2, y, f"X2:{b}"); s.line(302.4, y, 340, y); s.dot(340, y)
    s.circ(160, 132, 1.2); s.text(157, 131, "9", 2.7, "r", 1); s.text(40, 131, "1L+", 2.7); s.line(161.2, 132, 200, 132); s.text(202, 131, "F-113, lembar 5", 2.5)
    s.circ(160, 120, 1.2); s.text(157, 119, "10", 2.7, "r", 1); s.text(40, 119, "1M", 2.7); s.line(161.2, 120, 340, 120); s.dot(340, 120)
    s.lines(20, 90, ["Setiap output maksimum 0,5 A [E6]. Arus lampu dan sirine harus di bawah batas ini.", "Lampu LED 24 VDC [A]. Sirine 24 VDC [A]."], 2.5)

def analog():
    s = sheet("INPUT ANALOG 4-20 mA")
    modul(s, 265, 395, 84, 262, "A4  AI 8xU/I/RTD/TC ST", "6ES7531-7KF00-0AB0 [A]", "Terminal transmitter 2 kawat [M3, hal. 23]")
    for i, (tag, p, m, w) in enumerate(AI):
        y = 222 - i * 40; r = IO[tag]; d = r["device"]; k = 3 * i
        s.rect(30, y - 16, 66, y + 6, lw=.5); s.text(48, y - 3, d, 3, "c", 1); s.text(48, y - 9, r["note"].split(" = ")[1], 2.2, "c"); s.text(30, y + 8.5, f"{r['description']}, transmitter 2 kawat [A]", 2.3)
        s.line(66, y, 170, y); s.line(66, y - 10, 170, y - 10); s.text(68, y + 1.5, "+", 2.7); s.text(68, y - 8.5, "-", 2.7)
        s.rect(80, y - 13, 156, y + 3, d=1); s.text(118, y - 6, f"{w}   2 x 0,75 mm², terpilin, shield", 2.3, "c")
        s.term(171.2, y, f"X3:{k+1}"); s.term(171.2, y - 10, f"X3:{k+2}"); s.line(172.4, y, 263.8, y); s.line(172.4, y - 10, 263.8, y - 10)
        s.poly((156, y - 13), (156, y - 20), (170, y - 20)); s.term(171.2, y - 20, f"X3:{k+3}"); s.line(172.4, y - 20, 230, y - 20, d=1); s.pe(230, y - 20); s.text(235, y - 22, "Shield bracket", 2.1)
        s.circ(265, y, 1.2); s.circ(265, y - 10, 1.2); s.text(268, y - 1, p, 2.7, b=1); s.text(268, y - 11, m, 2.7, b=1); s.text(276, y - 1, f"UV{i}  (supply)", 2.3); s.text(276, y - 11, f"I{i}+", 2.3)
        s.text(312, y - 1, f"{r['hw_address']}   {tag}", 2.7, b=1); s.text(312, y - 6, f"Kanal {i}.  {r['note']}", 2.1)
    for y, t, n in ((98, "41", "L+  (F-112)"), (90, "44", "M")): s.circ(265, y, 1.2); s.text(268, y - 1, t, 2.7, b=1); s.text(276, y - 1, n, 2.3); s.line(263.8, y, 240, y)
    s.text(238, 97, "L+", 2.3, "r"); s.text(238, 89, "Rel M", 2.3, "r")
    s.lines(20, 72, ["Modul memberi catu ke transmitter lewat terminal UV. Tidak perlu catu daya terpisah.",
        "Shield ditanahkan di shield bracket modul. Ujung di sisi transmitter diisolasi [A], untuk menghindari arus pentanahan melingkar.",
        "Kabel analog dipisah dari kabel motor. Diagnosa Wire break diaktifkan (FDS). Kanal 3-7 tidak dipakai: nonaktifkan di TIA."], 2.5)

def daftar_terminal():
    s = sheet("DAFTAR TERMINAL")
    H = ["Blok", "No", "Sisi panel", "Sisi lapangan / pintu", "Fungsi"]; W = [12, 10, 42, 52, 64]
    s.table(20, 275, W, H, [list(t) for t in TERM if t[0] != "X3"][:23]); s.table(215, 275, W, H, [list(t) for t in TERM if t[0] == "X3"])
    s.lines(215, 210, ["X1 = daya masuk. X2 = kontrol 24 VDC. X3 = analog.", "Kabel motor langsung ke terminal VFD, tidak lewat blok terminal,", "supaya shield tidak terputus.",
                       "Nomor kontak tombol (11-12, 13-14, ...) mengikuti penomoran umum."], 2.5)

def daftar_kabel():
    s = sheet("DAFTAR KABEL DAN PERHITUNGAN")
    y = s.table(20, 275, [20, 62, 50, 78, 24, 70], ["Kabel", "Dari", "Ke", "Jenis", "Panjang [A]", "Keterangan"], [list(c) for c in CABLE])
    s.text(20, y - 12, "Perhitungan (rincian dan sumber di docs/electrical/README.md)", 3.2, b=1)
    c = CALC
    y = s.table(20, y - 16, [92, 150, 70, 60], ["Pemeriksaan", "Hitungan", "Hasil", "Status"], [
        ["Arus VFD pada 380 V", "12,0 x 400 / 380", f"{n1(I_VFD)} A", "-"],
        ["Arus motor pada 380 V, dibanding output VFD", "11,3 x 400 / 380", f"{n1(I_MOT)} A < 13,2 A", "Cukup"],
        [f"MCCB Q-101A/B {IN_P} A dan kabel panel {S_P} mm²", f"Iz = 28 x 0,79 x 0,80 (metode B1, 45 °C, 2 rangkaian)", f"{n1(I_VFD)} < {IN_P} < {n1(c['iz_panel'])} A", "Cukup"],
        [f"MCCB Q-101A/B {IN_P} A dan kabel motor {S_P} mm²", f"Iz = 32 x 0,87 x 0,80 (metode C, 40 °C, 2 kabel)", f"{n1(I_MOT)} < {IN_P} < {n1(c['iz_motor'])} A", "Cukup"],
        [f"MCCB Q-100 {IN_F} A dan feeder {S_F} mm²", f"Beban 2 x {n1(I_VFD)} + {n1(I_PSU)}.  Iz = 57 x 0,87 (metode C, 40 °C)", f"{n1(I_TOT)} < {IN_F} < {n1(c['iz_feed'])} A", "Cukup"],
        ["Drop tegangan feeder + kabel motor", f"3,60 x {n1(I_TOT)} x 0,020 + 8,93 x {n1(I_MOT)} x 0,030", f"{n1(c['du_feed']+c['du_motor'])} V = {n1((c['du_feed']+c['du_motor'])/V*100)}%", "Di bawah 4%"],
        ["Batas MCCB menurut Siemens", "3VA1132, maks. 32 A. Arus lebih kecil diizinkan", f"{IN_P} A <= 32 A", "Cukup"],
        ["Arus hubung singkat sumber", "Batas 5 kA dengan MCCB", "Belum diketahui", "Harus dipastikan"]])
    s.lines(20, y - 8, ["Iz = kemampuan hantar arus setelah koreksi. Tabel KHA, suhu, dan grup dari [E4]. Batas MCCB dari [E2, hal. 2 dan 10]."], 2.3)

for f in (lembar_muka, single_line, lambda: daya("A"), lambda: daya("B"), catu, di, safety, dq, analog, daftar_terminal, daftar_kabel): f()
S[0].table(*S[0].idx, [20, 100], ["Lembar", "Isi"], [[str(s.no), s.judul] for s in S])

# ------------------------------------------------------------------ keluaran
def tex(s):
    o = ["\\begin{tikzpicture}[x=1mm,y=1mm]", "\\useasboundingbox (0,0) rectangle (420,297);"]
    for e in s.e:
        if e[0] == "L": o.append(f"\\draw[line width={e[5]}mm{',dash pattern=on 1.6mm off 1mm' if e[6] else ''}] ({e[1]},{e[2]})--({e[3]},{e[4]});")
        elif e[0] == "C": o.append(f"\\draw[line width={e[4]}mm,fill=white] ({e[1]},{e[2]}) circle ({e[3]});")
        elif e[0] == "D": o.append(f"\\fill ({e[1]},{e[2]}) circle ({e[3]});")
        else:
            _, x, y, t, h, a, b = e; t = t.replace("@N@", str(len(S)))
            for k, v in (("\\", "\\textbackslash "), ("&", "\\&"), ("%", "\\%"), ("_", "\\_"), ("#", "\\#"), ("~", "\\textasciitilde "), ("<=", "≤"), ("  ", "~~")): t = t.replace(k, v)
            pt = h / .716 * 2.845; an = {"l": "base west", "r": "base east", "c": "base"}[a]
            o.append(f"\\node[anchor={an},inner sep=0] at ({x},{y}) {{\\fontsize{{{pt:.2f}}}{{{pt:.2f}}}\\selectfont {'\\bfseries ' if b else ''}{t}}};")
    return "\n".join(o + ["\\end{tikzpicture}"])

def dxf(s):
    g = lambda *p: "".join(f"{c}\n{v}\n" for c, v in p)
    lay = [("GARIS", 7, "CONTINUOUS"), ("TEBAL", 5, "CONTINUOUS"), ("PUTUS", 8, "DASHED"), ("TEKS", 3, "CONTINUOUS")]
    o = g((0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1009"), (9, "$EXTMIN"), (10, 0), (20, 0), (9, "$EXTMAX"), (10, 420), (20, 297), (9, "$LTSCALE"), (40, 1), (0, "ENDSEC"),
          (0, "SECTION"), (2, "TABLES"), (0, "TABLE"), (2, "LTYPE"), (70, 2), (0, "LTYPE"), (2, "CONTINUOUS"), (70, 0), (3, "Solid"), (72, 65), (73, 0), (40, 0),
          (0, "LTYPE"), (2, "DASHED"), (70, 0), (3, "Dashed"), (72, 65), (73, 2), (40, 2.6), (49, 1.6), (49, -1.0), (0, "ENDTAB"), (0, "TABLE"), (2, "LAYER"), (70, len(lay)))
    for n, c, l in lay: o += g((0, "LAYER"), (2, n), (70, 0), (62, c), (6, l))
    o += g((0, "ENDTAB"), (0, "TABLE"), (2, "STYLE"), (70, 1), (0, "STYLE"), (2, "ARIAL"), (70, 0), (40, 0), (41, 1), (50, 0), (71, 0), (42, 2.5), (3, "arial.ttf"), (4, ""), (0, "ENDTAB"), (0, "ENDSEC"), (0, "SECTION"), (2, "ENTITIES"))
    for e in s.e:
        if e[0] == "L": o += g((0, "LINE"), (8, "PUTUS" if e[6] else "TEBAL" if e[5] > .4 else "GARIS"), (10, e[1]), (20, e[2]), (11, e[3]), (21, e[4]))
        elif e[0] in "CD": o += g((0, "CIRCLE"), (8, "GARIS"), (10, e[1]), (20, e[2]), (40, e[3]))
        else:
            _, x, y, t, h, a, b = e; t = t.replace("@N@", str(len(S)))
            t = "".join(c if ord(c) < 128 else f"\\U+{ord(c):04X}" for c in t)
            o += g((0, "TEXT"), (8, "TEKS"), (10, x), (20, y), (40, h), (1, t), (7, "ARIAL"))
            if a != "l": o += g((72, 1 if a == "c" else 2), (11, x), (21, y))
    return o + g((0, "ENDSEC"), (0, "EOF"))

if __name__ == "__main__":
    semua = "\n".join(e[3] for s in S for e in s.e if e[0] == "T")
    hilang = [r["hw_address"] for r in IO.values() if r["type"] in ("DI", "DO", "AI") and r["hw_address"] not in semua]
    assert not hilang, hilang
    d = HERE / "dxf"; d.mkdir(exist_ok=True)
    for s in S: (d / f"{s.no:02d}_{s.judul.title().replace(',', '').replace(' ', '_')}.dxf").write_text(dxf(s), encoding="ascii", newline="\r\n")
    doc = ("\\documentclass{article}\\usepackage[paperwidth=420mm,paperheight=297mm,margin=0mm]{geometry}\\usepackage{fontspec,tikz}\\setmainfont{Arial}"
           "\\pagestyle{empty}\\parindent0pt\\topskip0pt\\begin{document}" + "\\newpage\n".join(tex(s) for s in S) + "\\end{document}")
    if not shutil.which("lualatex"): sys.exit("lualatex tidak ada. DXF sudah dibuat, PDF tidak.")
    with tempfile.TemporaryDirectory() as t:
        (pathlib.Path(t) / "g.tex").write_text(doc, encoding="utf-8")
        r = subprocess.run(["lualatex", "-interaction=nonstopmode", "g.tex"], cwd=t, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode: sys.exit(r.stdout[-1500:])
        shutil.copy(pathlib.Path(t) / "g.pdf", HERE / "Diagram_Elektrikal.pdf")
    print(len(S), "lembar.", {k: round(v, 1) for k, v in CALC.items()}, "I_VFD", round(I_VFD, 1), "I_MOT", round(I_MOT, 1), "I_TOT", round(I_TOT, 1))
