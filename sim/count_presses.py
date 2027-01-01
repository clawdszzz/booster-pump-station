"""Hitung denyut StartRejected di rekaman trace TIA (PLCSIM, bukan simulasi Python).

Pakai: python sim/count_presses.py R6 200

Pada level 0,5 m setiap tekanan Start harus menghasilkan satu denyut
StartRejected. Jumlah denyut dibandingkan dengan jumlah tekanan yang dikirim.
"""
import sys

from analyze_fat import ROOT, load


def edges(name, tag="StartRejected"):
    d = load(ROOT / f"{name}_proses.csv")
    return [(b["t"] - d[0]["t"]) / 1000 for a, b in zip(d, d[1:]) if b[tag] and not a[tag]], d


if __name__ == "__main__":
    name, sent = sys.argv[1], int(sys.argv[2])
    e, d = edges(name)
    gaps = [b - a for a, b in zip(e, e[1:])]
    print(f"{name}: {len(d)} sampel, {len(e)} denyut dari {sent} tekanan, hilang {sent - len(e)}")
    print("jarak antar denyut (s): min %.1f, maks %.1f" % (min(gaps), max(gaps)))
    med = sorted(gaps)[len(gaps) // 2]
    print("jarak di atas 1,6 x median:", [(round(a, 1), round(g, 1)) for a, g in zip(e, gaps) if g > 1.6 * med])
