"""
test_tahap4.py - uji rancangan FB_Alarms, FB_DutyStandby, dan FB_Station.

Jalankan dari folder proyek:
    python sim/test_tahap4.py

Urutan langkahnya mengikuti uji FAT Tahap 4 di docs/06_FAT_Test_Plan.md, ditambah
kasus tepi. Kecepatan tetap 88%. Uji dengan PID ada di test_tahap5.py.
Plant-nya FB_PlantModel.scl yang asli. Data dibaca dari plc/scl.

Hasilnya [S]: membuktikan rancangan, BUKAN ladder di TIA dan BUKAN hasil FAT.
"""
import contextlib
import io
import multiprocessing
import os
import sys
import traceback

import scl_interpreter as scl
from ladder_model import CMDS, SCAN, Alarms, AnalogIn, Station, hmi_cmd
from plant import SCL_DIR, PlantScl

results = []
STATES = {0, 10, 20, 30, 90}


class Rig:
    """OB1: analog, FB_Alarms, FB_Station. OB30: FB_PlantModel."""

    def __init__(self):
        self.m = PlantScl()
        scl.load(SCL_DIR / "03_Data_Pompa_Analog.scl")
        scl.load(SCL_DIR / "04_Data_Alarm.scl")
        scl.load(SCL_DIR / "05_Data_Perintah.scl")
        g = scl.GLOBALS
        self.io, self.sim = self.m.io, self.m.sim
        self.par, self.pumps, self.sta, self.hmi, self.al, self.cmds = (
            g[k] for k in ("DB_Param", "DB_Pumps", "DB_Station", "DB_Hmi", "DB_Alarms", "DB_Cmd"))
        self.inject = {}           # titik dalam siklus -> perintah yang ditulis HMI di titik itu
        self.n, self.seen, self.states, self.both_off = 0, set(), [0], True
        self.fresh()
        self.run(0.2)              # Available baru benar setelah siklus pertama

    def fresh(self):
        self.ai = {k: AnalogIn() for k in ("PT101", "LT101", "FT101")}
        self.alarms, self.station = Alarms(), Station()
        self.sta["AutoSpeed"] = 88.0        # pengganti PID pada Tahap 4

    def restart(self):
        """CPU STOP lalu RUN: data non-retain kembali ke nilai awal."""
        keep = {("DB_Hmi", "ModeA"), ("DB_Hmi", "ModeB"), ("DB_Station", "DutyB"), ("DB_Hmi", "PressSp")}
        old = {k: scl.GLOBALS[k[0]][k[1]] for k in keep}
        sec = {k: (v.sec_total, v.sec_service) for k, v in self.station.vfd.items()}
        g = scl.GLOBALS
        dbs = {n: g[n] for n in ("DB_Param", "DB_Pumps", "DB_Station", "DB_Hmi", "DB_Alarms", "DB_IO", "DB_Cmd")}
        for f in ("01_DB_IO_Sim.scl", "03_Data_Pompa_Analog.scl", "04_Data_Alarm.scl", "05_Data_Perintah.scl"):
            scl.load(SCL_DIR / f)
        for n, d in dbs.items():
            new = dict(g[n]); d.clear(); d.update(new); g[n] = d
        g["DB_Sim"] = self.sim
        for (d, t), v in old.items():
            g[d][t] = v
        self.fresh()
        for k, v in self.station.vfd.items():
            v.sec_total, v.sec_service = sec[k]

    def ob1(self):
        P, S, io = self.par, self.sta, self.io
        hmi_cmd(self.hmi, self.cmds)
        self.press("setelah salin")
        self.ai["PT101"](S["PT101"], P, io["PT101_Raw"], P["PressRange"], P["PressHH"], P["PressH"],
                         P["PressL"], P["PressLL"], P["PressLLReset"], P["PressHyst"])
        self.ai["LT101"](S["LT101"], P, io["LT101_Raw"], P["LevelRange"], L=P["LevelL"], LL=P["LevelLL"],
                         LLReset=P["LevelReset"], Hyst=P["LevelHyst"])
        self.ai["FT101"](S["FT101"], P, io["FT101_Raw"], P["FlowRange"])
        self.alarms(self.al, S, self.pumps, P, self.cmds, io)
        self.press("setelah alarm")
        self.station(S, self.al, self.pumps, P, self.hmi, self.cmds, io)
        self.press("akhir siklus")

    def press(self, point):
        """HMI menulis bit di tengah siklus, satu kali."""
        c = self.inject.pop(point, None)
        if c:
            self.hmi[c] = True

    def ob30(self):
        self.m.call()

    def run(self, seconds=SCAN):
        for _ in range(max(1, round(seconds / SCAN))):
            self.ob1()
            self.n += 1
            if self.n % 10 == 0:
                self.ob30()
            self.seen |= self.active()
            if self.states[-1] != self.sta["State"]:
                self.states.append(self.sta["State"])
            assert self.sta["State"] in STATES
            # Aturan yang harus selalu benar
            if self.sta["State"] in (0, 90):
                assert not self.sta["AutoRunA"] and not self.sta["AutoRunB"]
            if self.sta["Interlock"]:
                assert self.io["STW1_A"] != 0x047F and self.io["STW1_B"] != 0x047F

    def until(self, cond, limit_s=120.0):
        t0 = self.n
        while (self.n - t0) * SCAN < limit_s:
            if cond():
                return (self.n - t0) * SCAN
            self.run()
        return None

    def active(self):
        return {k for w in ("W1", "W2") for k, v in self.al[w].items() if v}

    def cmd(self, name, wait=0.3):
        self.hmi[name] = True
        self.run(wait)

    def clear(self):
        self.seen, self.states = set(), [self.sta["State"]]

    def start(self, duty=None, settle=60.0):
        """Kondisi awal standar, lalu RUNNING. duty memaksa giliran."""
        if duty:
            self.sta["DutyB"] = duty == "A"
        self.cmd("CmdStart")
        self.until(lambda: self.sta["State"] == 20, 10)
        self.run(settle)
        self.clear()

    @property
    def duty(self):
        return "B" if self.sta["DutyB"] else "A"

    @property
    def st(self):
        return self.sta["State"]


def check(name, ok, info=""):
    results.append(bool(ok))
    print(f"[{'OK' if ok else 'GAGAL'}] {name}{'  -> ' + str(info) if info != '' else ''}")


def sec(t):
    return "tidak pernah" if t is None else f"{t:.2f}"


def near(a, b, tol):
    return a is not None and abs(a - b) <= tol


def off(r):
    return r.io["STW1_A"] == 0x047E and r.io["STW1_B"] == 0x047E


def group_1():
    """T01"""
    r = Rig(); r.run(10)
    check("T01 STOPPED, output mati, tidak ada alarm", r.st == 0 and off(r) and not r.seen
          and not any(r.io[k] for k in ("Horn", "LampRun", "LampFault")), r.seen or "")
    check("T01 semua permissive terpenuhi", r.sta["StartOk"])


def group_2():
    """T09 rotasi"""
    r = Rig(); duties = []
    for _ in range(3):
        r.cmd("CmdStart"); r.run(8); duties.append(r.duty + str(r.st)); r.cmd("CmdStop"); r.run(8)
    check("T09 rotasi A, B, A", duties == ["A20", "B20", "A20"], duties)
    check("T09 tidak ada alarm", not r.seen, r.seen or "")


def group_3():
    """T02 bagian stop, T05"""
    r = Rig(); r.sim["Demand"] = 15.0; r.start("A")
    check("Start: duty A, tekanan stabil", r.duty == "A" and r.st == 20 and r.io["LampRun"], f"{r.sta['PT101']['Value']:.2f} bar")
    r.sim["FaultVfdA"] = True; pmin = 9
    for _ in range(1500):
        r.run(); pmin = min(pmin, r.sta["PT101"]["Value"])
    check("T05 A02, B mengambil alih, 20-30-20", "A02" in r.active() and r.duty == "B" and r.states == [20, 30, 20]
          and r.pumps["B"]["Running"] and r.io["STW1_A"] == 0x047E, f"{r.states}, min {pmin:.2f} bar pada 88% tetap")
    check("T05 A08 tidak muncul, A18 muncul, sirine diam", "A08" not in r.seen and "A18" in r.active() and not r.io["Horn"] and r.io["LampFault"])
    r.sim["FaultVfdA"] = False; r.cmd("CmdReset"); r.run(5)
    check("Reset A: A tersedia lagi, tidak ikut jalan, B tetap duty", r.pumps["A"]["Available"] and not r.pumps["A"]["RunCmd"]
          and r.duty == "B" and r.st == 20 and not r.active(), r.active() or "")


def group_4():
    """T08"""
    r = Rig(); r.start("B"); r.sim["FaultVfdB"] = True; r.run(8); a1 = r.duty; r.sim["FaultVfdA"] = True; r.run(1)
    check("T08 kedua pompa gagal: FAULT, A02 A03 A08", a1 == "A" and r.st == 90 and {"A02", "A03", "A08"} <= r.active() and off(r) and r.io["Horn"], r.states)
    r.sim["FaultVfdA"] = r.sim["FaultVfdB"] = False; r.run(.3); r.cmd("CmdReset"); r.run(3)
    check("T08 satu Reset cukup: STOPPED, tidak jalan sendiri", r.st == 0 and not r.active() and off(r), r.active() or "")


def group_5():
    """T06"""
    r = Rig(); r.sim["NoStartA"] = True; r.sta["DutyB"] = True; r.cmd("CmdStart", SCAN)
    t = r.until(lambda: "A04" in r.active()); r.run(3)
    check("T06a A04 setelah 3 s, B jalan, state 20", near(t, 3, .1) and r.duty == "B" and r.st == 20 and r.states == [0, 10, 30, 20], f"{sec(t)} s {r.states}")
    r = Rig(); r.sim["NoStartB"] = True; r.sta["DutyB"] = False; r.cmd("CmdStart", SCAN)
    t = r.until(lambda: "A05" in r.active()); r.run(3)
    check("T06b A05, A jalan, state 20", near(t, 3, .1) and r.duty == "A" and r.st == 20, f"{sec(t)} s")


def group_6():
    """T10"""
    for d, o in ("AB", "BA"):
        r = Rig(); r.start(d); r.cmd("CmdChangeover", SCAN); both = r.sta["AutoRunA"] and r.sta["AutoRunB"]
        t = r.until(lambda: r.st == 20); dev = abs(r.pumps[o]["SpeedRef"] - r.pumps[o]["SpeedAct"]); r.run(8)
        check(f"T10 changeover {d} ke {o}", both and r.duty == o and r.states == [20, 30, 20] and dev <= 5.1
              and r.io["STW1_" + d] == 0x047E and r.pumps[o]["Running"] and not r.seen, f"{sec(t)} s, selisih {dev:.1f}%, alarm {r.seen or '-'}")
    r.cmd("CmdChangeover", SCAN); r.until(lambda: r.st == 20); r.run(2); r.cmd("CmdChangeover", SCAN)
    t = r.until(lambda: r.st == 20)
    check("T10 changeover balik saat pompa lama masih melambat: menunggu kecepatan", near(t, 1.9, .4) and not r.seen, f"{sec(t)} s")


def group_7():
    """T11"""
    r = Rig(); r.start("A"); r.sim["ForceLevel"] = .25
    t = r.until(lambda: r.st == 0)
    check("T11 level 0,25: STOPPED, A16 setelah 1 s", near(t, 1.05, .15) and "A16" in r.active() and off(r) and "A08" not in r.seen, f"{sec(t)} s")
    r.sim["ForceLevel"] = .5; r.run(1); r.cmd("CmdStart"); a = r.st == 0 and r.sta["StartRejected"]
    r.sim["ForceLevel"] = .7; r.run(2); b = r.st == 0; r.cmd("CmdStart"); r.run(2)
    check("T11 start ditolak pada 0,5 m, tidak start sendiri, diterima pada 0,7 m", a and b and r.st == 20)
    r = Rig(); r.sim["ForceLevel"] = .5; r.run(1); r.cmd("CmdStart")
    check("Level 0,5 m tanpa A16: start tetap ditolak", r.st == 0 and "A16" not in r.seen)


def group_8():
    """T13"""
    r = Rig(); r.start("A"); r.sim["Demand"] = 60.0
    t2 = r.until(lambda: r.sta["PT101"]["LL"]); t15 = r.until(lambda: "A15" in r.active()); r.run(.1)
    check("T13 pipa bocor: A14, lalu A15 10 s setelah 2 bar, FAULT", "A14" in r.seen and near(t15, 10, .1) and r.st == 90 and off(r),
          f"2,0 bar setelah {sec(t2)} s, A15 {sec(t15)} s kemudian, terlihat {sorted(r.seen)}")
    r.sim["Demand"] = 10.0; r.run(2); r.cmd("CmdReset")
    check("T13 Reset saat tekanan masih rendah berhasil, karena stasiun sudah berhenti", r.st == 0 and "A15" not in r.active(), r.active() or "")


def group_9():
    """T14, T30, T19"""
    r = Rig(); r.start("A"); r.sim["BreakPT101"] = True; t = r.until(lambda: r.st == 90); r.run(15)
    check("T14 PT-101 putus: A09 setelah 1 s, FAULT, tanpa A12/A15/A08", near(t, 1.05, .15) and r.seen == {"A09"} and off(r), f"{sec(t)} s {r.seen}")
    r = Rig(); r.start("A"); r.sim["BreakLT101"] = True; t = r.until(lambda: r.st == 90); r.run(15)
    check("T30 LT-101 putus: A10 saja, FAULT", near(t, 1.05, .15) and r.seen == {"A10"}, f"{sec(t)} s {r.seen}")
    r = Rig(); r.start("A"); r.sim["BreakFT101"] = True; r.run(3); a = r.active(); r.sim["BreakFT101"] = False; r.run(1)
    check("T19 FT-101 putus: A11, tetap RUNNING, hilang sendiri", a == {"A11"} and r.st == 20 and not r.active())


def group_10():
    """T15, T17, T32"""
    r = Rig(); r.start("A"); r.sim["EStopOk"] = False; r.run(.3)
    check("T15 E-stop: A01 saja, FAULT, output mati", r.seen == {"A01"} and r.st == 90 and off(r), r.seen)
    r.cmd("CmdReset")
    check("T17 Reset saat E-stop ditekan: A01 tetap", "A01" in r.active() and r.st == 90)
    r.sim["EStopOk"] = True; r.run(5); a = r.st == 90 and off(r); r.cmd("CmdStart"); b = r.st == 90
    r.cmd("CmdReset"); r.run(5)
    check("T15/T17 E-stop lepas: tetap FAULT, Start ditolak, Reset ke STOPPED", a and b and r.st == 0 and not r.active() and off(r))
    r = Rig(); r.run(1); r.sim["EStopOk"] = False; r.run(.3); a = r.io["Horn"]; r.cmd("CmdAck"); b = r.io["Horn"]
    c = "A01" in r.active(); r.sim["BreakPT101"] = True; r.run(1.5)
    check("T32 sirine: nyala, mati setelah Ack, nyala lagi untuk A09", a and not b and c and r.io["Horn"] and {"A01", "A09"} <= r.active())


def group_11():
    """T16, T34"""
    r = Rig(); r.hmi["ModeA"] = 2; r.run(.1); r.cmd("ManStartA"); r.run(5); a = r.pumps["A"]["RunCmd"] and r.st == 0
    r.sim["ForceLevel"] = .25; r.run(2); b = r.pumps["A"]["RunCmd"]; r.cmd("ManStartA"); c = r.pumps["A"]["RunCmd"]
    r.sim["ForceLevel"] = 2.0; r.run(3)
    check("T16 interlock level di Manual", a and not b and not c and not r.pumps["A"]["RunCmd"] and not r.active())
    r = Rig(); r.hmi["ModeB"] = 2; r.run(.1); r.sim["LocalStart"] = True; r.run(1); r.cmd("ManStartB"); r.run(5)
    a = r.st == 20 and r.duty == "A" and r.pumps["B"]["RunCmd"]; r.sim["LocalStop"] = False; r.run(.3)
    check("T34 LocalStart menjalankan, LocalStop menghentikan semuanya", a and r.st == 0 and off(r))
    r.sim["LocalStop"] = True; r.run(3)
    check("T34 LocalStart yang masih ditekan tidak menjalankan lagi", r.st == 0)


def group_12():
    """T18"""
    r = Rig(); r.start("A"); h = r.station.vfd["A"].sec_total; r.restart(); r.run(5)
    check("T18 CPU restart: STOPPED, tidak start sendiri, jam operasi tetap", r.st == 0 and off(r) and not r.active() and r.station.vfd["A"].sec_total >= h, r.active() or "")
    r.cmd("CmdStart"); r.run(3)
    check("T18 start berikutnya memakai B (duty retain)", r.duty == "B" and r.st == 20)


def group_13():
    """T21 - T29"""
    r = Rig(); r.start("A"); r.sim["ForceLevel"] = .7; t = r.until(lambda: "A17" in r.active()); a = r.st; r.sim["ForceLevel"] = 2.0; r.run(.5)
    check("T21 A17 setelah 5 s, tetap RUNNING, hilang sendiri", near(t, 5.05, .15) and a == 20 and not r.active(), f"{sec(t)} s")
    r.sim["FaultVfdB"] = True; r.run(3)
    check("T22 standby fault: A03 dan A18, state tetap 20", r.active() == {"A03", "A18"} and r.states == [20] and r.pumps["A"]["Running"])
    r.cmd("CmdChangeover")
    check("T28 changeover ditolak", r.st == 20 and r.duty == "A" and r.sta["ChgRejected"] and r.states == [20])
    r.run(6); check("T28 pesan hilang setelah 5 s", not r.sta["ChgRejected"])
    r = Rig(); r.par["ServiceHours"] = 0; r.run(.1); a = "A19" in r.active(); r.par["ServiceHours"] = 2000; r.run(.1)
    check("T23 A19 muncul lalu hilang", a and not r.active())
    for d, o, brk, com in (("A", "B", "A20", "A22"), ("B", "A", "A21", "A23")):
        r = Rig(); r.start(d); r.sim["BreakerOk" + d] = False; r.run(5)
        check(f"T24 breaker {d}: {brk}, takeover, tanpa {com}", brk in r.seen and com not in r.seen and r.duty == o and r.st == 20, sorted(r.seen))
        r = Rig(); r.start(d); r.sim["VfdCommOk" + d] = False; t = r.until(lambda: com in r.active()); r.run(5)
        check(f"T25 komunikasi {d}: {com} setelah 1 s, takeover", near(t, 1.05, .15) and r.duty == o and r.st == 20 and not {"A04", "A05"} & r.seen, sorted(r.seen))
    r = Rig(); r.hmi["ModeB"] = 3; r.sim["BreakerOkB"] = False; r.sta["DutyB"] = False; r.run(.3); r.cmd("CmdStart"); r.run(4); r.cmd("CmdChangeover")
    check("T26 B Out of Service: A duty walaupun giliran B, A18, tanpa A21, changeover ditolak",
          r.duty == "A" and r.st == 20 and r.active() == {"A18"} and "A21" not in r.seen and r.sta["ChgRejected"])
    r = Rig(); r.start("A"); r.hmi["ModeA"] = 2; r.run(4)
    check("T27 duty ke Manual: B mengambil alih, A18", r.duty == "B" and r.st == 20 and not r.pumps["A"]["RunCmd"] and r.active() == {"A18"})
    r = Rig(); r.start("A"); r.sim["NoStartB"] = True; r.cmd("CmdChangeover", SCAN); t = r.until(lambda: "A05" in r.active()); r.run(3)
    check("T29 pompa baru gagal: A tetap duty dan jalan, 20-30-20", near(t, 3, .1) and r.duty == "A" and r.states == [20, 30, 20]
          and r.pumps["A"]["Running"] and "A08" not in r.seen, f"{sec(t)} s {sorted(r.seen)}")


def group_14():
    """Kasus tepi di luar FAT"""
    r = Rig(); r.start("A"); r.cmd("CmdChangeover", 1.0); r.sim["FaultVfdA"] = True; r.run(5)
    check("Pompa lama gagal saat changeover: menjadi takeover ke B", r.duty == "B" and r.st == 20 and not r.sta["ChgActive"] and r.io["STW1_A"] == 0x047E)
    r = Rig(); r.start("A"); r.cmd("CmdChangeover", 1.0); r.cmd("CmdStop", 1.0)
    check("Stop saat changeover: kedua pompa berhenti", r.st == 0 and off(r) and not r.sta["ChgActive"])
    r = Rig(); r.start("A"); r.cmd("CmdChangeover", 1.0); r.sim["EStopOk"] = False; r.run(1)
    check("E-stop saat changeover: FAULT, hanya A01", r.st == 90 and off(r) and r.seen == {"A01"})
    r = Rig(); r.start("A"); r.sim["FaultVfdA"] = r.sim["FaultVfdB"] = True; r.run(1)
    check("Dua fault pada saat yang sama: FAULT", r.st == 90 and "A08" in r.active() and off(r), r.states)
    r = Rig(); r.start("A"); r.hmi["ModeB"] = 2; r.run(.1); r.cmd("ManStartB"); r.run(3); r.sim["FaultVfdA"] = True; r.run(2)
    check("A08 tidak menghentikan pompa Manual", r.st == 90 and "A08" in r.active() and r.pumps["B"]["RunCmd"])
    r = Rig(); r.hmi["ModeA"] = 3; r.run(.1); r.cmd("CmdStart"); r.run(4)
    check("Giliran A tetapi A tidak tersedia: langsung B, tanpa TAKEOVER", r.duty == "B" and r.states == [0, 10, 20], r.states)
    r = Rig(); r.start("A"); r.cmd("CmdChangeover", SCAN); r.until(lambda: r.st == 20)
    r.until(lambda: r.pumps["A"]["SpeedAct"] < 4); r.cmd("CmdChangeover", SCAN); t = r.until(lambda: r.st == 20)
    check("Changeover balik saat pompa lama hampir berhenti (< 4%): tetap menunggu kecepatan", near(t, 4.1, .4) and not r.seen, f"{sec(t)} s")
    r = Rig(); r.run(1); r.hmi["CmdStart"] = r.hmi["CmdStop"] = True; r.run(1)
    check("Start dan Stop bersamaan: Stop menang", r.st == 0)
    r = Rig(); r.start("A"); r.sim["ForceLevel"] = .25; r.sim["EStopOk"] = False; r.run(2); r.sim["EStopOk"] = True; r.run(.3); r.cmd("CmdReset")
    a = r.st == 90; r.sim["ForceLevel"] = 2.0; r.run(.5); r.cmd("CmdReset")
    check("A16 dan E-stop: tetap FAULT sampai level pulih dan Reset", a and r.st == 0 and not r.active())
    r = Rig(); r.sim["Demand"] = 40.0; r.cmd("CmdStart"); t = r.until(lambda: r.al["PressArmed"]); r.run(1)
    check("A14/A15 aktif lewat 90 s jika tekanan tidak pernah 3,8 bar", near(t, 90, .5), f"{sec(t)} s")
    r = Rig(); r.start("A"); r.sim["StuckSpeedB"] = True; r.cmd("CmdChangeover", SCAN); r.run(12)
    check("Kecepatan B tertahan saat changeover: A07 setelah 8 s, A tetap duty", "A07" in r.active() and r.duty == "A" and r.st == 20)
    r = Rig(); r.start("A"); r.sim["EStopOk"] = False; r.run(1)
    w = r.al["Word1"], r.al["Word2"]
    check("Word1 bit 0 = A01", w[0] & 1 and w == (1, 0), w)
    r = Rig(); r.start("A"); r.sim["BreakerOkA"] = False; r.run(5)
    check("Word2 bit 1 dan 3 = A18 dan A20", r.al["Word1"] == 0 and r.al["Word2"] == 0b1010, bin(r.al["Word2"]))


def group_15():
    """Perintah HMI yang datang di tengah siklus (temuan FAT)"""
    points = ("setelah salin", "setelah alarm", "di dalam stasiun", "akhir siklus")
    bad = []

    def hook(r):
        duty = r.station.duty

        def spy(*a):
            r.press("di dalam stasiun")            # sesudah network 4 dan 5 membaca Start dan Stop
            return duty(*a)
        r.station.duty = spy
    for c in CMDS:
        for p in points:
            r = Rig(); hook(r); r.run(.1); seen = []
            alarms = r.alarms

            def count(*a, alarms=alarms, r=r, c=c, seen=seen):
                seen.append(r.cmds[c])
                return alarms(*a)
            r.alarms = count
            r.inject = {p: c}; r.run(.1)
            if sum(seen) != 1 or r.hmi[c] or r.cmds[c] and seen[-1] is False:
                bad.append((c, p, sum(seen)))
    check(f"{len(CMDS)} perintah x {len(points)} titik: terbaca tepat satu siklus, bit HMI terhapus", not bad, bad or "")
    lost = 0
    for p in points:
        r = Rig(); hook(r); r.sim["ForceLevel"] = .5; r.run(1); r.inject = {p: "CmdStart"}; r.run(.1)
        assert not r.inject, "perintah tidak terkirim"
        lost += not r.sta["StartRejected"]
    check("Start ditolak selalu memunculkan pesan, di titik mana pun ditekan", lost == 0, lost)


def run_group(i):
    """Satu kelompok di satu proses. Kelompok tidak saling bergantung."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            GROUPS[i]()
        except Exception:
            check(f"Kelompok '{GROUPS[i].__doc__}' berhenti karena error", False, traceback.format_exc())
    return out.getvalue(), results[:]


GROUPS = [group_1, group_2, group_3, group_4, group_5, group_6, group_7, group_8, group_9, group_10, group_11, group_12, group_13, group_14, group_15]

if __name__ == "__main__":
    workers = max(1, min(6, (os.cpu_count() or 2) // 2))
    with multiprocessing.Pool(workers, maxtasksperchild=1) as pool:
        for text, res in pool.imap(run_group, range(len(GROUPS)), chunksize=1):
            print(text, end="")
            results += res
    print(f"\n{sum(results)}/{len(results)} cocok. Hasil rancangan [S], bukan hasil uji PLC.")
    sys.exit(0 if all(results) else 1)
