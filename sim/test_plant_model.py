"""
test_plant_model.py - uji perilaku FB_PlantModel.scl: VFD, sensor, sinyal panel.

Jalankan dari folder proyek:
    python sim/test_plant_model.py

Yang diuji adalah model simulasinya, BUKAN program kontrol PLC.
"""
import sys

from plant import STW_ACK, STW_RUN, STW_STOP, PlantScl

results = []


def check(name, ok):
    results.append(ok)
    print(f"[{'OK' if ok else 'GAGAL'}] {name}")


def bit(plant, n, p="A"):
    return bool(plant.io["ZSW1_" + p] >> n & 1)


def running(speed=88.0, p="A"):
    """Plant dengan satu pompa yang sudah jalan stabil."""
    m = PlantScl()
    m.io["NSOLL_" + p] = round(speed * 163.84)
    m.io["STW1_" + p] = STW_RUN
    m.call(100)
    return m


# --- Kondisi awal
m = PlantScl()
io = m.io
check("Awal: tidak jalan, tidak fault, sinyal panel sehat",
      not bit(m, 2) and not bit(m, 3) and all(io[k] for k in
      ("EStopOk", "LocalStop", "BreakerOkA", "BreakerOkB", "VfdCommOkA", "VfdCommOkB")) and not io["LocalStart"])
check("Awal: PT-101 = 0, LT-101 = 2,0 m (18432)", io["PT101_Raw"] == 0 and io["LT101_Raw"] == 18432)
m.sim["ForceLevel"] = 0.25; m.call()
check("Level 0,25 m = 2304", io["LT101_Raw"] == 2304)

# --- Start, ramp, dan stop, untuk kedua pompa
for p in "AB":
    m = PlantScl()
    other = "B" if p == "A" else "A"
    m.io["NSOLL_" + p] = 16384
    m.io["STW1_" + p] = STW_RUN
    m.call()
    check(f"P-101{p}: ZSW1 bit 2 = 1 pada siklus pertama", bit(m, 2, p) and not bit(m, 2, other))
    m.call(24)
    check(f"P-101{p}: 50% setelah 2,5 s (ramp 5 s)", abs(m.io["NIST_" + p] - 8192) <= 20)
    m.call(26)
    check(f"P-101{p}: 100% = 16384 setelah 5,1 s", m.io["NIST_" + p] == 16384)
    check(f"P-101{p}: pompa lain tetap diam", m.io["NIST_" + other] == 0)
    m.io["STW1_" + p] = STW_STOP; m.call(20)
    check(f"P-101{p}: melambat dengan OFF1, bit 2 masih 1", bit(m, 2, p) and 0 < m.io["NIST_" + p] < 16384)
    m.call(32)
    check(f"P-101{p}: berhenti, bit 2 = 0", not bit(m, 2, p) and m.io["NIST_" + p] == 0)

# --- Fault injection VFD
for p in "AB":
    m = running(p=p)
    m.sim["FaultVfd" + p] = True; m.call()
    check(f"Fault {p}: bit 3 = 1 dan bit 2 = 0 pada siklus yang sama", bit(m, 3, p) and not bit(m, 2, p))
    m.sim["FaultVfd" + p] = False; m.call(10)
    check(f"Fault {p}: tetap tersimpan setelah penyebab hilang", bit(m, 3, p))
    m.io["STW1_" + p] = STW_STOP; m.call()
    m.io["STW1_" + p] = STW_ACK; m.call(5)
    m.io["STW1_" + p] = STW_STOP; m.call()
    check(f"Fault {p}: hilang setelah pulsa acknowledge", not bit(m, 3, p))
    m.io["STW1_" + p] = STW_RUN; m.call(60)
    check(f"Fault {p}: bisa start lagi", bit(m, 2, p) and m.io["NIST_" + p] > 14000)

m = running()
m.sim["FaultVfdA"] = True; m.call()
m.io["STW1_A"] = STW_ACK; m.call(5)
check("Acknowledge ditolak selama penyebab masih ada", bit(m, 3))

m = running()
m.sim["FaultVfdA"] = True; m.call(); m.sim["FaultVfdA"] = False
m.io["STW1_A"] = STW_ACK | 1; m.call(5)
check("Setelah acknowledge, bit 0 yang tetap 1 tidak men-start VFD", not bit(m, 3) and not bit(m, 2))

m = PlantScl()
m.sim["NoStartA"] = True; m.io["NSOLL_A"] = 14418; m.io["STW1_A"] = STW_RUN; m.call(40)
check("Gagal start: bit 2 dan 3 = 0, kecepatan 0", not bit(m, 2) and not bit(m, 3) and m.io["NIST_A"] == 0)

m = running(85.0)
old = m.io["NIST_A"]
m.sim["StuckSpeedA"] = True; m.io["NSOLL_A"] = 16384; m.call(80)
check("Kecepatan tertahan: NIST_A tidak berubah, bit 2 tetap 1", m.io["NIST_A"] == old and bit(m, 2))
m.io["STW1_A"] = STW_STOP; m.call(60)
check("Kecepatan tertahan: tetap bisa dihentikan", m.io["NIST_A"] == 0)

m = running()
m.sim["BreakerOkA"] = False; m.call()
check("Breaker trip: BreakerOkA = 0, komunikasi = 0, ZSW1 = 0",
      not m.io["BreakerOkA"] and not m.io["VfdCommOkA"] and m.io["ZSW1_A"] == 0 and m.io["VfdCommOkB"])
m.sim["BreakerOkA"] = True; m.call(5)
check("Breaker ditutup lagi: tidak start sendiri selama bit 0 tetap 1", not bit(m, 2))

m = running()
m.sim["VfdCommOkA"] = False; m.call()
check("Komunikasi putus: ZSW1 dan NIST_A = 0, breaker tetap sehat",
      m.io["ZSW1_A"] == 0 and m.io["NIST_A"] == 0 and m.io["BreakerOkA"] and not m.io["VfdCommOkA"])

# --- Sensor
m = running()
for tag in ("PT101", "LT101", "FT101"):
    m.sim["Break" + tag] = True; m.call()
    broken = m.io[tag + "_Raw"] == -32768
    m.sim["Break" + tag] = False; m.call()
    check(f"{tag} putus: raw = -32768, lalu pulih", broken and m.io[tag + "_Raw"] >= 0)

m = running(100.0)
m.sim["Demand"] = 0.0; m.call(900)
peak = m.io["PT101_Raw"]
m.sim["Demand"] = 60.0; m.call()
check(f"Tekanan {peak / 2764.8:.2f} bar dan Demand 60: FT-101 dibatasi ke 32767", m.io["FT101_Raw"] == 32767)

m = running()
m.io["STW1_A"] = STW_STOP; m.sim["Demand"] = 0.0; m.call(100)
hold = m.io["PT101_Raw"]; m.call(300)
check("Pemakaian nol: tekanan tidak turun setelah pompa berhenti", hold > 0 and abs(m.io["PT101_Raw"] - hold) <= 1)
m.sim["Demand"] = 60.0; m.call(3000)
check("Tekanan turun ke nol tanpa nilai negatif", 0 <= m.io["PT101_Raw"] < 30 and m.sim["ActPress"] >= 0)

# --- Nilai di luar rentang
m = running()
m.io["NSOLL_A"] = -5000; m.sim["Demand"] = -10.0; m.sim["ForceLevel"] = 99.0; m.call(100)
check("Setpoint, pemakaian, dan level di luar rentang dibatasi",
      m.io["NIST_A"] == 0 and m.io["FT101_Raw"] == 0 and m.io["LT101_Raw"] == 27648)

# --- Sinyal panel
m = PlantScl()
m.sim["EStopOk"] = False; m.sim["LocalStop"] = False; m.sim["LocalStart"] = True; m.call()
check("Sinyal panel diteruskan ke DB_IO", not m.io["EStopOk"] and not m.io["LocalStop"] and m.io["LocalStart"])

print(f"\n{sum(results)} dari {len(results)} cocok")
sys.exit(0 if all(results) else 1)
