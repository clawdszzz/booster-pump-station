"""
test_tahap3.py - uji rancangan FB_AnalogIn dan FB_PumpVFD sebelum digambar.

Jalankan dari folder proyek:
    python sim/test_tahap3.py

Kelas AnalogIn dan PumpVfd (ladder_model.py) meniru network di docs/07_Ladder_Guide.md satu per
satu, dengan urutan yang sama. Plant-nya adalah FB_PlantModel.scl yang asli, dan
parameternya dibaca dari plc/scl/03_Data_Pompa_Analog.scl.

Hasilnya [S]: membuktikan rancangan, BUKAN ladder di TIA dan BUKAN hasil uji PLC.
"""
import sys

import scl_interpreter as scl
from ladder_model import SCAN, AnalogIn, PumpVfd, hmi_cmd
from plant import SCL_DIR, PlantScl

results = []


class Rig:
    """OB1 (10 ms) dan OB30 (100 ms) seperti pada uji Tahap 3."""

    def __init__(self):
        self.m = PlantScl()
        scl.load(SCL_DIR / "03_Data_Pompa_Analog.scl")
        scl.load(SCL_DIR / "05_Data_Perintah.scl")
        g = scl.GLOBALS
        self.io, self.sim = self.m.io, self.m.sim
        self.par, self.pumps, self.sta, self.hmi, self.cmds = (
            g[k] for k in ("DB_Param", "DB_Pumps", "DB_Station", "DB_Hmi", "DB_Cmd"))
        self.sta["AutoSpeed"] = 88.0        # kecepatan tetap, seperti saat uji Tahap 3
        self.ai = {k: AnalogIn() for k in ("PT101", "LT101", "FT101")}
        self.vfd = {k: PumpVfd() for k in "AB"}
        self.n, self.log = 0, []

    def ob1(self):
        P, S, H, C, io = self.par, self.sta, self.hmi, self.cmds, self.io
        hmi_cmd(H, C)
        self.ai["PT101"](S["PT101"], P, io["PT101_Raw"], P["PressRange"], P["PressHH"], P["PressH"],
                         P["PressL"], P["PressLL"], P["PressLLReset"], P["PressHyst"])
        self.ai["LT101"](S["LT101"], P, io["LT101_Raw"], P["LevelRange"], L=P["LevelL"], LL=P["LevelLL"],
                         LLReset=P["LevelReset"], Hyst=P["LevelHyst"])
        self.ai["FT101"](S["FT101"], P, io["FT101_Raw"], P["FlowRange"])
        for k in "AB":
            x = dict(Mode=H["Mode" + k], AutoRun=S["AutoRun" + k], AutoSpeed=S["AutoSpeed"],
                     ManSpeed=H["ManSpeed" + k], Interlock=S["Interlock"], LocalStop=io["LocalStop"],
                     Reset=C["CmdReset"], BreakerOk=io["BreakerOk" + k], VfdCommOk=io["VfdCommOk" + k],
                     ZSW1=io["ZSW1_" + k], NIST=io["NIST_" + k], ManStart=C["ManStart" + k],
                     ManStop=C["ManStop" + k], ServiceReset=C["ServiceReset" + k])
            io["STW1_" + k], io["NSOLL_" + k] = self.vfd[k](self.pumps[k], P, x)
            for c in ("ManStart", "ManStop", "ServiceReset"):
                C[c + k] = False

    def run(self, seconds):
        for _ in range(round(seconds / SCAN)):
            self.ob1()
            self.n += 1
            if self.n % 10 == 0:
                self.m.call()
            self.log.append((self.n * SCAN, self.io["STW1_A"], dict(self.pumps["A"])))

    def until(self, cond, limit_s=60.0):
        """Waktu sampai cond() benar, atau None."""
        t0 = self.n
        while (self.n - t0) * SCAN < limit_s:
            if cond():
                return (self.n - t0) * SCAN
            self.run(SCAN)
        return None


def check(name, ok, info=""):
    results.append(bool(ok))
    print(f"[{'OK' if ok else 'GAGAL'}] {name}{'  -> ' + info if info else ''}")


def near(a, b, tol):
    return a is not None and abs(a - b) <= tol


# ============================ FB_AnalogIn ============================
r = Rig(); S, P, sim = r.sta, r.par, r.sim
r.run(1)
check("A1 awal: LT 2,0 m, PT 0 dengan L dan LL aktif, tidak ada Bad",
      near(S["LT101"]["Value"], 2.0, .001) and not S["LT101"]["L"] and S["PT101"]["L"] and S["PT101"]["LL"]
      and not any(S[k]["Bad"] for k in ("PT101", "LT101", "FT101")))
seq = []
for lvl in (0.82, 0.79, 0.83, 0.86, 0.29, 0.5, 0.59, 0.61, 2.0):
    sim["ForceLevel"] = lvl; r.run(.3); seq.append((lvl, S["LT101"]["L"], S["LT101"]["LL"]))
check("A2-A3 level: L di 0,8/0,85 dan LL di 0,3/0,6", seq == [
    (.82, 0, 0), (.79, 1, 0), (.83, 1, 0), (.86, 0, 0), (.29, 1, 1), (.5, 1, 1), (.59, 1, 1), (.61, 1, 0), (2.0, 0, 0)])
sim["BreakLT101"] = True
t = r.until(lambda: S["LT101"]["Bad"])
check("A4 LT-101 putus: Bad setelah 1 s, nilai ditahan, L dan LL tetap 0",
      near(t, 1.05, .1) and near(S["LT101"]["Value"], 2.0, .001) and not S["LT101"]["LL"] and not S["LT101"]["L"], f"{t:.2f} s")
sim["BreakLT101"] = False; r.run(.3)
check("A4 pulih: Bad = 0", not S["LT101"]["Bad"])
sim["BreakLT101"] = True; r.run(.5); sim["BreakLT101"] = False; r.run(1.5)
check("Gangguan 0,5 s tidak memunculkan Bad", not S["LT101"]["Bad"])
P["RawMax"] = 10000; r.run(1.3)
check("A5 RawMax 10000: hanya LT-101 Bad", S["LT101"]["Bad"] and not S["PT101"]["Bad"])
P["RawMax"] = 32511; r.run(.3)
S["AutoRunA"] = True; r.run(150)
v = S["PT101"]["Value"]
check("A6 88%: PT 4,32 bar, FT 10,39 m3/h, L dan LL = 0",
      near(v, 4.32, .02) and near(S["FT101"]["Value"], 10.39, .05) and not S["PT101"]["L"] and not S["PT101"]["LL"],
      f"{v:.3f} bar, {S['FT101']['Value']:.2f} m3/h")
seq = []
for tag, key in (("H", "PressH"), ("HH", "PressHH")):
    old = P[key]
    for x in (4.3, 4.4, 4.5):
        P[key] = x; r.run(.1); seq.append(bool(S["PT101"][tag]))
    P[key] = old
check("A7 hysteresis H dan HH lewat parameter 4,3 / 4,4 / 4,5", seq == [True, True, False] * 2)

# ============================ FB_PumpVFD ============================
r = Rig(); io, sim, hmi, S = r.io, r.sim, r.hmi, r.sta
A, B = r.pumps["A"], r.pumps["B"]
r.run(1)
check("P1 awal", io["STW1_A"] == 0x047E and io["NSOLL_A"] == 0 and A["Available"] and not A["Fault"] and not A["RunCmd"])
S["AutoRunA"] = True
t = r.until(lambda: A["Running"]); t88 = r.until(lambda: near(A["SpeedAct"], 88, .1))
r.run(10)
check("P2 Auto 88%", io["STW1_A"] == 0x047F and io["NSOLL_A"] == 14418 and not A["Fault"], f"ramp {t + t88:.1f} s")
check("P2 pompa B diam", io["STW1_B"] == 0x047E and not B["RunCmd"] and not B["Fault"])

# P2b interlock di Auto
S["Interlock"] = True; r.run(.1)
check("P2b interlock di Auto: berhenti, tidak tersedia, bukan fault",
      not A["RunCmd"] and io["STW1_A"] == 0x047E and not A["Available"] and not A["Fault"])
S["Interlock"] = False; r.run(8)
check("P2b interlock hilang: ikut AutoRun lagi", A["RunCmd"] and A["Available"] and near(A["SpeedAct"], 88, .1))

# P3 fault VFD
sim["FaultVfdA"] = True; r.run(.3)
check("P3 FaultVfdA: FltVfd, STW1 047E, NSOLL 0, tidak tersedia",
      A["FltVfd"] and io["STW1_A"] == 0x047E and io["NSOLL_A"] == 0 and not A["Available"])
hmi["CmdReset"] = True; r.run(2)
check("P3 Reset saat penyebab masih ada: fault tetap", A["FltVfd"] and io["ZSW1_A"] & 8)
S["AutoRunA"] = False; sim["FaultVfdA"] = False; r.run(1)
check("P3 penyebab hilang tanpa Reset: fault tetap", A["FltVfd"])
r.log.clear(); hmi["CmdReset"] = True; r.run(2)
pulse = sum(1 for x in r.log if x[1] == 0x04FE) * SCAN
check("P3 Reset: 04FE sekitar 0,5 s, fault hilang, tersedia lagi",
      near(pulse, .5, .03) and not A["Fault"] and A["Available"] and io["STW1_A"] == 0x047E, f"{pulse:.2f} s")
r.log.clear(); r.run(8); hmi["CmdReset"] = True; r.run(1)
check("Reset tanpa fault VFD tidak mengirim 04FE", all(x[1] != 0x04FE for x in r.log))
S["AutoRunB"] = True; r.run(8); hmi["CmdReset"] = True; r.run(1)
check("Reset tidak mengganggu pompa yang sedang jalan", B["Running"] and io["STW1_B"] == 0x047F and not B["Fault"])
S["AutoRunB"] = False; r.run(8)

# P4 gagal start
sim["NoStartA"] = True; S["AutoRunA"] = True
t = r.until(lambda: A["Fault"])
check("P4 gagal start setelah 3 s, hanya FltStart", near(t, 3.0, .1) and A["FltStart"] and not A["FltDev"], f"{t:.2f} s")
S["AutoRunA"] = False; sim["NoStartA"] = False; hmi["CmdReset"] = True; r.run(.5)
check("P4 Reset berhasil", not A["Fault"])

# P5 deviasi
S["AutoRunA"] = True; r.run(10); sim["StuckSpeedA"] = True; r.run(1)
S["AutoSpeed"] = 80.0; r.run(12)
check("P5 selisih 8%: tidak fault", not A["Fault"])
S["AutoSpeed"] = 75.0; t = r.until(lambda: A["Fault"])
check("P5 selisih 13%: FltDev setelah 8 s", near(t, 8.0, .1) and A["FltDev"], f"{t:.2f} s")
S["AutoRunA"] = False; S["AutoSpeed"] = 88.0; sim["StuckSpeedA"] = False; hmi["CmdReset"] = True; r.run(8)

# P6 breaker
S["AutoRunA"] = True; r.run(8); sim["BreakerOkA"] = False; r.run(3)
check("P6 breaker: FltBreaker saja", A["FltBreaker"] and not A["FltComm"] and not A["FltStart"] and io["STW1_A"] == 0x047E)
hmi["CmdReset"] = True; r.run(.2)
check("P6 Reset saat breaker terbuka ditolak", A["FltBreaker"])
S["AutoRunA"] = False; sim["BreakerOkA"] = True; r.run(.3); hmi["CmdReset"] = True; r.run(8)
check("P6 pulih", A["Available"])

# P7 komunikasi
S["AutoRunA"] = True; r.run(8); sim["VfdCommOkA"] = False
t = r.until(lambda: A["Fault"]); r.run(4)
check("P7 komunikasi putus: FltComm setelah 1 s, bukan FltStart", near(t, 1.05, .1) and A["FltComm"] and not A["FltStart"], f"{t:.2f} s")
S["AutoRunA"] = False; sim["VfdCommOkA"] = True; r.run(.3); hmi["CmdReset"] = True; r.run(8)
check("P7 pulih", A["Available"])

# P8 manual
S["AutoRunA"] = True; r.run(8); hmi["ModeA"] = 2; r.run(.1)
check("P8 Auto ke Manual saat jalan: berhenti, tidak tersedia", not A["RunCmd"] and not A["Available"] and not A["Fault"])
S["AutoRunA"] = False; r.run(8); hmi["ManSpeedA"] = 30.0; hmi["ManStartA"] = True; r.run(8)
check("P8 start manual, 30% dibatasi ke 50%", A["RunCmd"] and io["NSOLL_A"] == 8192 and near(A["SpeedAct"], 50, .1) and not hmi["ManStartA"])
S["Interlock"] = True; r.run(.1); a = A["RunCmd"]; hmi["ManStartA"] = True; r.run(1); b = A["RunCmd"]
S["Interlock"] = False; r.run(2)
check("P8 interlock: berhenti, start ditolak, tidak jalan sendiri", not a and not b and not A["RunCmd"])
hmi["ManSpeedA"] = 88.0; hmi["ManStartA"] = True; r.run(6); a = A["RunCmd"]; sim["LocalStop"] = False; r.run(.3); b = A["RunCmd"]
sim["LocalStop"] = True; r.run(1)
check("P8 LocalStop menghentikan pompa manual", a and not b and not A["RunCmd"])
hmi["ManStartA"] = True; r.run(6); a = A["RunCmd"]; hmi["ManStopA"] = True; r.run(.1)
check("P8 stop manual", a and not A["RunCmd"])
hmi["ManStartA"] = True; r.run(6); sim["FaultVfdA"] = True; r.run(.3); sim["FaultVfdA"] = False
hmi["CmdReset"] = True; r.run(2)
check("P8 setelah fault dan Reset, manual tidak jalan sendiri", not A["Fault"] and not A["RunCmd"])

# P9 Out of Service
hmi["ModeA"] = 3; sim["BreakerOkA"] = False; S["AutoRunA"] = True; hmi["ManStartA"] = True; r.run(3)
check("P9 Out of Service: tidak jalan, tidak ada fault", not A["RunCmd"] and not A["Fault"] and not A["Available"])
S["AutoRunA"] = False; hmi["ModeA"] = 1; r.run(.1)
check("P9 kembali ke Auto dengan breaker terbuka: FltBreaker", A["FltBreaker"])
sim["BreakerOkA"] = True; r.run(.3); hmi["CmdReset"] = True; r.run(1)

# P10 jam operasi
v = r.vfd["A"]; n0 = v.sec_total
S["AutoRunA"] = True; r.run(60); n1 = v.sec_total
hmi["ServiceResetA"] = True; r.run(.05)
check("P10 60 s jalan = 58-60 hitungan. Reset servis tidak mengubah total",
      58 <= n1 - n0 <= 60 and v.sec_service == 0 and v.sec_total >= n1, f"{n1 - n0} s")
v.sec_total = 7199; r.run(1.5)
check("P10 7200 s = 2 jam", A["HoursTotal"] == 2)
S["AutoRunA"] = False; r.run(8)

# P11 pompa B
S["AutoRunB"] = True; r.run(8); a = B["Running"]; sim["FaultVfdB"] = True; r.run(.3)
check("P11 pompa B: jalan lalu fault, A tidak terpengaruh", a and B["FltVfd"] and not A["Fault"])

print(f"\n{sum(results)}/{len(results)} cocok. Hasil rancangan [S], bukan hasil uji PLC.")
sys.exit(0 if all(results) else 1)
