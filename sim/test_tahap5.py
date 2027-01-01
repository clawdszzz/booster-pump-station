"""
test_tahap5.py - uji rancangan FB_PressureCtrl bersama seluruh logika stasiun.

Jalankan dari folder proyek:
    python sim/test_tahap5.py

Bagian 1: uji FAT Tahap 5 di docs/06_FAT_Test_Plan.md. Setiap uji dijalankan
dengan parameter awal (Kp 10, Ti 5 s) dan parameter final hasil Fine tuning.
Model PID-nya sudah dicek terhadap rekaman PLCSIM: sim/check_pid_model.py.
Bagian 2: semua uji Tahap 4 diulang dengan kecepatan dari PID (parameter final).

Hasilnya [S]: membuktikan rancangan, BUKAN ladder di TIA dan BUKAN hasil FAT.
"""
import contextlib
import io
import multiprocessing
import os
import sys
import traceback

import test_tahap4 as t4
from ladder_model import SCAN, PidCompact, PressureCtrl
from test_tahap4 import check, near, off, sec

PARAM = {"awal": PidCompact.AWAL, "final": PidCompact.FINAL}


class Rig(t4.Rig):
    """Seperti Rig Tahap 4, tetapi OB30 memanggil FB_PressureCtrl lebih dulu."""
    param = "final"

    def fresh(self):
        super().fresh()
        self.sta["AutoSpeed"] = 70.0       # nilai awal DB_Station
        if hasattr(self, "pid"):
            self.pid.restart()
        else:
            self.pid = PidCompact(PARAM[self.param])
        self.ctrl = PressureCtrl(self.pid)

    def ob30(self):
        self.ctrl(self.sta, self.par, self.hmi)
        assert 70.0 <= self.sta["AutoSpeed"] <= 100.0
        self.m.call()

    @property
    def pv(self):
        return self.sta["PT101"]["Value"]

    def watch(self, seconds, band=0.1):
        """(min, maks, waktu kembali ke setpoint +- band) sejak sekarang."""
        lo = hi = self.pv
        back = 0.0
        for i in range(round(seconds / SCAN)):
            self.run()
            lo, hi = min(lo, self.pv), max(hi, self.pv)
            if abs(self.pv - self.hmi["PressSp"]) > band:
                back = (i + 1) * SCAN
        return lo, hi, back


def show(v):
    return f"{v[0]:.2f}-{v[1]:.2f} bar, {v[2]:.0f} s"


def fat_1(b):
    r = Rig(); r.sim["Demand"] = 12.0; r.cmd("CmdStart", SCAN); v = r.watch(120)
    check(f"T02 start 12 m3/h [{b}]", v[1] < 4.7 and v[2] <= 70 and r.st == 20 and not r.seen, show(v))
    r.cmd("CmdStop"); a = r.st == 0 and off(r) and r.sta["PidState"] == 0 and r.sta["AutoSpeed"] == 70
    check(f"T02 stop: STOPPED, PID inactive, AutoSpeed 70% [{b}]", a)


def fat_2(b):
    r = Rig(); r.start("A", 120); r.sim["Demand"] = 20.0; v = r.watch(80)
    check(f"T03 10 ke 20 m3/h [{b}]", v[0] >= 3.6 and v[2] <= 35 and not r.seen, show(v))
    r.sim["Demand"] = 10.0; v = r.watch(80)
    check(f"T04 20 ke 10 m3/h [{b}]", v[1] <= 4.4 and v[2] <= 35 and not r.seen, show(v))


def fat_3(b):
    for d, o, code in (("A", "B", "A02"), ("B", "A", "A03")):
        r = Rig(); r.sim["Demand"] = 15.0; r.start(d, 120); r.sim["FaultVfd" + d] = True; v = r.watch(90)
        check(f"T05 takeover {d} ke {o}, PID tetap automatic [{b}]", v[0] >= 3.2 and v[2] <= 45 and r.duty == o and code in r.seen
              and "A14" not in r.seen and r.sta["PidState"] == 3 and r.pid.mode == 3, show(v))


def fat_4(b):
    for d, o in ("AB", "BA"):
        for q in (10.0, 20.0):
            r = Rig(); r.sim["Demand"] = q; r.start(d, 120); r.cmd("CmdChangeover", SCAN); v = r.watch(40)
            check(f"T10 changeover {d} ke {o}, {q:.0f} m3/h [{b}]", r.duty == o and r.states == [20, 30, 20] and not r.seen
                  and v[0] > 3.0, show(v))


def fat_5(b):
    for d, o, code in (("A", "B", "A06"), ("B", "A", "A07")):
        r = Rig(); r.start(d, 120); r.sim["StuckSpeed" + d] = True; r.run(.5); r.sim["Demand"] = 20.0
        p = r.pumps[d]
        t1 = r.until(lambda: abs(p["SpeedRef"] - p["SpeedAct"]) > 10); t2 = r.until(lambda: code in r.active(), 20)
        r.run(60)
        check(f"T07 kecepatan {d} tertahan: {code}, {o} jalan [{b}]", near(t2, 8, .15) and r.duty == o and r.st == 20
              and "A15" not in r.seen, f"selisih > 10% setelah {sec(t1)} s, {code} {sec(t2)} s kemudian, {sorted(r.seen)}")


def fat_6(b):
    for d0, name in ((0.0, "start pada 0 m3/h"), (10.0, "turun dari 10 m3/h")):
        r = Rig(); r.sim["Demand"] = d0; r.start("A", 60); r.sim["Demand"] = 0.0; r.run(120); p0 = r.pv
        r.clear(); r.sim["Demand"] = 15.0; v = r.watch(80)
        check(f"T33 0 ke 15 m3/h, {name} [{b}]", v[0] >= 3.2 and p0 < 5.0 and "A14" not in r.seen, f"awal {p0:.2f} bar, " + show(v))


def fat_7(b):
    r = Rig(); r.start("A", 60); r.sim["BreakPT101"] = True; t = r.until(lambda: r.st == 90); r.run(1)
    check(f"T14 PT-101 putus: FAULT, PID inactive [{b}]", near(t, 1.05, .15) and r.seen == {"A09"} and r.sta["PidState"] == 0)
    r = Rig(); r.start("A", 60); r.restart(); s0 = r.sta["PidState"]; r.run(5)
    check(f"T18 CPU restart: STOPPED, PidState 0 [{b}]", s0 == 0 and r.sta["PidState"] == 0 and r.st == 0 and off(r))
    r.cmd("CmdStart"); r.run(60)
    check(f"T18 start lagi: PidState 3, tekanan kembali [{b}]", r.sta["PidState"] == 3 and abs(r.pv - 4) < .15, f"{r.pv:.2f} bar")


def misc_1():
    r = Rig(); r.hmi["ModeA"] = 2; r.hmi["ManSpeedA"] = 100.0; r.sim["Demand"] = 0.0; r.run(.2); r.cmd("ManStartA")
    t = r.until(lambda: "A12" in r.active()); r.run(1); a = r.st == 90 and off(r); p = r.pv
    r.cmd("CmdReset"); held = r.st == 90; r.sim["Demand"] = 10.0; r.until(lambda: not r.sta["PT101"]["HH"]); r.run(.1); r.cmd("CmdReset"); r.run(3)
    check("T12 Manual 100%: A12, FAULT, Reset baru berhasil setelah tekanan turun", a and held and r.st == 0 and off(r), f"A12 setelah {sec(t)} s, puncak {p:.2f} bar")
    r = Rig(); r.hmi["ModeA"] = 2; r.hmi["ManSpeedA"] = 93.0; r.sim["Demand"] = 0.0; r.run(.2); r.cmd("ManStartA"); v = r.watch(150)
    check("T20 Manual 93%: A13, tanpa A12", 5.0 < r.pv < 5.5 and r.seen == {"A13"}, f"{r.pv:.2f} bar {sorted(r.seen)}")


def misc_2():
    r = Rig(); r.hmi["PressSp"] = 5.0; r.run(.2); a = r.hmi["PressSp"]; r.hmi["PressSp"] = 3.0; r.run(.2); b = r.hmi["PressSp"]
    r.hmi["PressSp"] = 4.2; r.hmi["ModeB"] = 3; r.run(.2); r.cmd("CmdStart"); r.run(60); d, h = r.duty, r.station.vfd["A"].sec_total
    r.restart(); r.run(1)
    check("T31 setpoint 5,0 dan 3,0 dibatasi ke 4,5 dan 3,5", (a, b) == (4.5, 3.5), (a, b))
    check("T31 retain: setpoint 4,2, ModeB 3, duty, jam", r.hmi["PressSp"] == 4.2 and r.hmi["ModeB"] == 3 and r.duty == d and r.station.vfd["A"].sec_total == h > 0)
    r = Rig(); r.start("A", 90); r.hmi["PressSp"] = 4.5; v = r.watch(80); r.hmi["PressSp"] = 3.5; w = r.watch(80)
    check("Setpoint 4,5 lalu 3,5: tekanan mengikuti, tanpa alarm", v[1] < 5.0 and w[0] > 3.0 and max(v[2], w[2]) < 60 and not r.seen, show(v) + " | " + show(w))


def misc_3():
    r = Rig(); r.start("A", 30); r.pid.state = 0; r.run(.35)
    check("PID dibuat inactive dari luar saat RUNNING: kembali automatic", r.sta["PidState"] == 3)
    r = Rig(); r.start("A", 60); r.pid.state = 2; r.run(5); a = r.sta["PidState"] == 2 and not r.ctrl.mode_act; r.cmd("CmdStop")
    check("Tuning (state 2) tidak diganggu, tetapi Stop mengakhirinya", a and r.sta["PidState"] == 0)
    r = Rig(); seen = []
    r.cmd("CmdStart", SCAN)
    for _ in range(60):
        r.run(.1); seen.append(r.ctrl.mode_act)
    check("ModeActivate hanya satu siklus per perpindahan", sum(seen) == 1, sum(seen))
    r = Rig(); ok = True
    for i in range(12):
        r.cmd("CmdStart" if i % 2 == 0 else "CmdStop", .13); r.run(.17)
        r.run(.3); ok &= (r.sta["PidState"] == 3) == bool(r.sta["Active"])
    check("Start dan Stop cepat bergantian: PID selalu mengikuti Active", ok)
    r = Rig(); r.sim["Demand"] = 25.0; r.start("A", 120)
    check("25 m3/h (batas kemampuan satu pompa): 4 bar tercapai", abs(r.pv - 4) < .1 and not r.seen, f"{r.pv:.2f} bar, {r.sta['AutoSpeed']:.1f}%")


def run_job(job):
    """Satu uji di satu proses. Uji tidak saling bergantung."""
    kind, i, param = job
    out, t4.results[:] = io.StringIO(), []
    Rig.param = param or "final"
    t4.Rig = Rig
    with contextlib.redirect_stdout(out):
        try:
            {"fat": lambda: FAT[i](param), "misc": lambda: MISC[i](), "t4": lambda: t4.GROUPS[i]()}[kind]()
        except Exception:
            check(f"{kind} {i} berhenti karena error", False, traceback.format_exc())
    return kind, out.getvalue(), t4.results[:]


FAT = [fat_1, fat_2, fat_3, fat_4, fat_5, fat_6, fat_7]
MISC = [misc_1, misc_2, misc_3]

if __name__ == "__main__":
    jobs = ([("fat", i, b) for i in range(len(FAT)) for b in PARAM] + [("misc", i, None) for i in range(len(MISC))]
            + [("t4", i, None) for i in range(len(t4.GROUPS))])
    results, last = [], None
    with multiprocessing.Pool(max(1, min(6, (os.cpu_count() or 2) // 2)), maxtasksperchild=1) as pool:
        for kind, text, res in pool.imap(run_job, jobs, chunksize=1):
            if kind == "t4" and last != "t4":
                print("\nUji Tahap 4 diulang dengan PID:")
            last = kind
            print(text, end="")
            results += res
    print(f"\n{sum(results)}/{len(results)} cocok. Hasil rancangan [S], bukan hasil uji PLC.")
    sys.exit(0 if all(results) else 1)
