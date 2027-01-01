"""
run_scenarios.py - skenario tekanan untuk model acuan dan FB_PlantModel.scl.

Jalankan dari folder proyek:
    python sim/run_scenarios.py

Hasilnya simulasi [S], BUKAN hasil uji PLC. Exit code 0 jika semua cocok.
"""
import os
import sys
from multiprocessing import Pool

from plant import CYCLE, PI, PlantRef, PlantScl

SP = 4.0
T0 = 200.0                       # gangguan diberikan setelah stasiun stabil [s]


def simulate(plant, duration, demand, command, pi=None, fixed=None):
    """command(t, out, plant) -> (run, ref). Hasil: daftar (t, PT, out, flow)."""
    pi = pi or PI()
    log = []
    for i in range(round(duration / CYCLE)):
        t = i * CYCLE
        out = fixed if fixed is not None else pi.step(SP, plant.pt)
        run, ref = command(t, out, plant)
        plant.step(run, ref, demand(t))
        log.append((t + CYCLE, plant.pt, out, plant.flow))
    return log


def measure(log, start, band=0.1):
    part = [x for x in log if x[0] > start]
    settle = max((x[0] for x in part if abs(x[1] - SP) > band), default=start) - start
    return min(x[1] for x in part), max(x[1] for x in part), settle


def only_a(t, out, plant):
    return {"A": True, "B": False}, {"A": out, "B": 0.0}


def takeover(delay):
    def command(t, out, plant):
        a, b = t < T0, t >= T0 + delay
        return {"A": a, "B": b}, {"A": out, "B": out}
    return command


def changeover(tol, info):
    """Pompa lama berhenti setelah selisih kecepatan pompa baru <= tol."""
    def command(t, out, plant):
        if t < T0:
            return only_a(t, out, plant)
        if "swap" not in info and t > T0 and abs(plant.speed_pct("B") - out) <= tol:
            info["swap"] = t - T0
        return {"A": "swap" not in info, "B": True}, {"A": out, "B": out}
    return command


def stuck_a(info):
    """T07: kecepatan A tertahan, dihitung sejak selisih melewati 10%."""
    def command(t, out, plant):
        if t >= T0:
            plant.set_stuck("A", True)
            if "dev" not in info and abs(out - plant.speed_pct("A")) > 10:
                info["dev"] = t - T0
        return only_a(t, out, plant)
    return command


def step_demand(before, after):
    return lambda t: before if t < T0 else after


def const(value):
    return lambda t: value


# Skenario tekanan: (durasi, mulai diukur, pemakaian, perintah)
CASES = {
    "T02 start, 12 m3/h": lambda: (150, 0, const(12), only_a),
    "T03 10 -> 20 m3/h": lambda: (300, T0, step_demand(10, 20), only_a),
    "T04 20 -> 10 m3/h": lambda: (300, T0, step_demand(20, 10), only_a),
    "T05 takeover 15 m3/h, 1 s": lambda: (300, T0, const(15), takeover(1.0)),
    "T05 takeover 20 m3/h, 2,5 s": lambda: (300, T0, const(20), takeover(2.5)),
    "T05 takeover 15 m3/h, 0,1 s": lambda: (300, T0, const(15), takeover(0.1)),
    "T33 0 -> 15 m3/h": lambda: (300, T0, step_demand(0, 15), only_a),
}
MODELS = {"acuan": PlantRef, "scl": PlantScl}


def job(args):
    """Satu simulasi. Dijalankan di proses terpisah supaya cepat."""
    kind, key, model = args
    make = MODELS[model]
    if kind == "case":
        name, lo = key
        duration, start, demand, command = CASES[name]()
        return measure(simulate(make(), duration, demand, command, PI(lo=lo)), start)
    if kind == "speed":
        return simulate(make(), 300, const(key), only_a)[-1][2]
    if kind == "T10":
        info = {}
        return measure(simulate(make(), 260, const(key), changeover(5.0, info)), T0), info["swap"]
    if kind == "T07":
        info = {}
        log = simulate(make(), 240, step_demand(10, 20), stuck_a(info))
        return info["dev"], min(x[1] for x in log if T0 < x[0] <= T0 + info["dev"] + 8)
    if kind == "T12":
        return next(x[0] for x in simulate(make(), 90, const(0), only_a, fixed=100.0) if x[1] >= 5.5)
    if kind == "T20":
        return max(x[1] for x in simulate(make(), 120, const(0), only_a, fixed=93.0))
    if kind == "T13":
        log = simulate(make(), 300, step_demand(10, 60), only_a, fixed=key)
        return next(x[0] for x in log if x[0] > T0 and x[1] <= 2.0) - T0, log[-1][1]
    raise ValueError(kind)


# Brief bagian 12: (min, maks, kembali). None berarti tidak disebut di brief.
BRIEF = {
    "T02 start, 12 m3/h": (None, 4.35, 49),
    "T03 10 -> 20 m3/h": (3.75, 4.02, 23),
    "T04 20 -> 10 m3/h": (4.00, 4.27, 19),
    "T05 takeover 15 m3/h, 1 s": (3.50, 4.19, 32),
    "T05 takeover 20 m3/h, 2,5 s": (3.17, 4.16, 41),
}
# Batas kriteria FAT: (min, maks, kembali)
FAT = {
    "T02 start, 12 m3/h": (None, 4.7, 70),
    "T03 10 -> 20 m3/h": (3.6, None, 35),
    "T04 20 -> 10 m3/h": (None, 4.4, 35),
    "T05 takeover 15 m3/h, 1 s": (3.2, None, 45),
    "T05 takeover 15 m3/h, 0,1 s": (3.2, None, 45),
    "T33 0 -> 15 m3/h": (3.2, None, None),
}
TOL_BAR, TOL_S = 0.06, 2.0       # toleransi terhadap brief
TOL_SCL_BAR, TOL_SCL_S = 0.02, 1.0   # toleransi SCL terhadap acuan

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)
    return "cocok" if ok else "BEDA"


def near(a, b, bar, sec):
    return all(y is None or abs(x - y) <= tol for x, y, tol in zip(a, b, (bar, bar, sec)))


def show(v, start=False):
    lo = "   -" if start else f"{v[0]:.2f}"
    return f"{lo} / {v[1]:.2f} bar, {v[2]:3.0f} s"


def main():
    keys = ([("case", (n, lo)) for lo in (50.0, 70.0) for n in CASES]
            + [("speed", q) for q in (5, 10, 15, 20, 25)]
            + [("T10", 10), ("T10", 20), ("T07", None), ("T12", None), ("T20", None), ("T13", None), ("T13", 88.0)])
    jobs = [(kind, key, m) for kind, key in keys for m in MODELS]
    # Sisakan sebagian inti CPU untuk program lain, misalnya TIA Portal.
    with Pool(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        done = dict(zip(jobs, pool.map(job, jobs, chunksize=1)))
    both = lambda kind, key=None: [done[kind, key, m] for m in MODELS]

    for lo in (50.0, 70.0):
        print(f"\nOutput PID minimum {lo:.0f}%   (min / maks, waktu kembali ke +-0,1 bar)")
        print(f"{'Skenario':<30}{'Acuan Python':<26}{'FB_PlantModel.scl':<26}SCL vs acuan  Acuan vs brief  Kriteria FAT")
        for name in CASES:
            r, f = both("case", (name, lo))
            start = name.startswith("T02")
            a = check(f"SCL {name} {lo:.0f}%", near(f, r, TOL_SCL_BAR, TOL_SCL_S))
            b = check(f"brief {name} {lo:.0f}%", near(r, BRIEF[name], TOL_BAR, TOL_S)) if name in BRIEF else "-"
            c = "-"
            if lo == 70.0 and name in FAT:
                mn, mx, sec = FAT[name]
                ok = all((mn is None or x[0] >= mn) and (mx is None or x[1] <= mx) and (sec is None or x[2] <= sec)
                         for x in (r, f))
                c = check(f"FAT {name}", ok)
            print(f"{name:<30}{show(r, start):<26}{show(f, start):<26}{a:<14}{b:<16}{c}")

    print("\nKecepatan yang dibutuhkan pada 4,0 bar (%)")
    exact = (4.0 / 6.0) ** 0.5 * 100      # tanpa aliran, tekanan tidak mengikuti kecepatan
    print(f"   0 m3/h: rumus {exact:.1f}, brief 81.6  {check('kecepatan 0', abs(exact - 81.6) < 0.15)}")
    for q, brief in zip((5, 10, 15, 20, 25), (82.4, 84.7, 88.3, 93.1, 99.0)):
        v = both("speed", q)
        ok = check(f"kecepatan {q}", all(abs(x - brief) < 0.15 for x in v))
        print(f"  {q:>2} m3/h: acuan {v[0]:.1f}, SCL {v[1]:.1f}, brief {brief}  {ok}")

    print("\nUji lain (output PID minimum 70%)       Acuan          SCL")
    for q in (10, 20):
        rows = both("T10", q)
        ok = check(f"T10 {q}", all(r[0][0] > 3.9 and r[0][1] < 4.1 for r in rows))
        print(f"  T10 changeover {q} m3/h, min-maks     "
              + "      ".join(f"{r[0][0]:.2f}-{r[0][1]:.2f}" for r in rows)
              + f"   tukar setelah {rows[1][1]:.1f} s  {ok}")
    rows = both("T07")
    print("  T07 selisih > 10% setelah             " + "       ".join(f"{r[0]:5.1f} s" for r in rows)
          + f"   tekanan min sebelum A06 {rows[1][1]:.2f} bar  {check('T07', all(r[1] > 3.0 for r in rows))}")
    trip = both("T12")
    print("  T12 Manual 100%, 5,5 bar pada         " + "       ".join(f"{t:5.1f} s" for t in trip)
          + f"   {check('T12', abs(trip[0] - trip[1]) <= 0.5)}")
    peak = both("T20")
    print("  T20 Manual 93%, tekanan akhir         " + "      ".join(f"{x:.2f} bar" for x in peak)
          + f"   {check('T20', all(5.1 < x < 5.4 for x in peak))}")
    for fixed, label in ((None, "PID"), (88.0, "tetap 88%")):
        rows = both("T13", fixed)
        ok = check(f"T13 {label}", all(r[1] < 2.0 for r in rows))
        print(f"  T13 {label:<10} < 2,0 bar setelah       " + "       ".join(f"{r[0]:5.1f} s" for r in rows)
              + f"   tekanan akhir {rows[1][1]:.2f} bar  {ok}")

    print(f"\n{'SEMUA COCOK' if not failures else 'TIDAK COCOK: ' + '; '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
