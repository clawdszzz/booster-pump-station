"""Cetak urutan peristiwa FAT dari rekaman trace TIA (PLCSIM, bukan simulasi Python).

Pakai: python sim/analyze_fat.py R1 [t_awal t_akhir]

Membaca docs/data/fat/<nama>_proses.csv dan <nama>_simulasi.csv, lalu
menggabungkannya lewat jam CPU. Waktu dicetak dalam detik sejak awal rekaman
proses. Setiap ruas di antara peristiwa diberi tekanan terendah dan tertinggi,
serta waktu terakhir tekanan masuk pita setpoint +- 0,1 bar. Waktu itu dihitung
dari awal ruas, bukan dari gangguan. Jika ada peristiwa lain sesudah gangguan
(misalnya A18 pada T05), tambahkan selisihnya.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "docs" / "data" / "fat"
BAND = 0.1
QUIET = {"PT101.Value", "ActSpeedA", "ActSpeedB", "A.SpeedRef", "B.SpeedRef", "t"}
HEX = {"STW1_A", "STW1_B"}


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    names = ["n", "t"] + [h.split(".", 1)[1] for h in rows[0][2:]]
    out = []
    for r in rows[1:]:
        if len(r) == len(names):
            d = dict(zip(names, map(float, r)))
            del d["n"]
            out.append(d)
    return out


def alarms(d):
    w1, w2 = int(d["Word1"]) & 0xFFFF, int(d["Word2"]) & 0xFFFF
    return ({f"A{i + 1:02d}" for i in range(16) if w1 >> i & 1}
            | {f"A{i + 17:02d}" for i in range(16) if w2 >> i & 1})


def merged(name):
    """Sampel proses, ditambah nilai simulasi terakhir pada jam CPU yang sama."""
    proc, stim = load(ROOT / f"{name}_proses.csv"), load(ROOT / f"{name}_simulasi.csv")
    t0, j, out = proc[0]["t"], 0, []
    for d in proc:
        while j + 1 < len(stim) and stim[j + 1]["t"] <= d["t"] + 1:
            j += 1
        out.append({**{k: v for k, v in stim[j].items() if k != "t"}, **d, "t": (d["t"] - t0) / 1000})
    return out


def show(k, v):
    return f"16#{int(v) & 0xFFFF:04X}" if k in HEX else f"{v:g}"


def main(name, lo=0.0, hi=1e9):
    data = [d for d in merged(name) if lo <= d["t"] <= hi]
    print(f"{name}: {len(data)} sampel, {data[0]['t']:.1f}-{data[-1]['t']:.1f} s")
    prev, seg = data[0], [data[0]]

    def close():
        if seg[-1]["t"] - seg[0]["t"] < 3:
            return
        p = [d["PT101.Value"] for d in seg]
        out = [i for i, d in enumerate(seg) if abs(d["PT101.Value"] - d["PressSp"]) > BAND]
        band = ("di dalam pita" if not out else "di luar pita sampai akhir" if out[-1] == len(seg) - 1
                else f"masuk pita {seg[out[-1] + 1]['t'] - seg[0]['t']:.1f} s")
        e = seg[-1]
        print(f"{'':12}ruas {seg[-1]['t'] - seg[0]['t']:.1f} s: P min {min(p):.3f} maks {max(p):.3f} akhir {p[-1]:.3f}, "
              f"{band}; kecepatan akhir A {e['ActSpeedA']:.1f} B {e['ActSpeedB']:.1f}")

    for d in data[1:]:
        ch = [f"{k} {show(k, prev[k])}->{show(k, d[k])}" for k in d
              if k not in QUIET and k not in ("Word1", "Word2") and d[k] != prev[k]]
        a, b = alarms(prev), alarms(d)
        ch += [f"+{x}" for x in sorted(b - a)] + [f"-{x}" for x in sorted(a - b)]
        if ch:
            close()
            seg = []
            print(f"{d['t']:8.1f} s  P={d['PT101.Value']:.2f} vA={d['ActSpeedA']:.1f} vB={d['ActSpeedB']:.1f}  " + "; ".join(ch))
        seg.append(d)
        prev = d
    close()


if __name__ == "__main__":
    main(sys.argv[1], *map(float, sys.argv[2:4]))
