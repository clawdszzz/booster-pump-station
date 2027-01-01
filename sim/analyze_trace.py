"""Hitung angka uji Tahap 5 dari CSV trace TIA (rekaman PLCSIM, bukan simulasi Python).

Pakai: python sim/analyze_trace.py docs/data/tahap5/nama.csv

Setiap perubahan (Demand, State, DutyB, word alarm, setpoint, PidState) dicetak
dengan waktunya. Untuk setiap ruas di antara perubahan Demand/State/Duty dihitung
tekanan terendah, tertinggi, dan waktu masuk pita setpoint +- 0,1 bar untuk
terakhir kali (waktu stabil).
"""
import csv
import sys

BAND = 0.1


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    names = [h.split(".", 1)[1] if "." in h and i > 1 else h for i, h in enumerate(rows[0])]
    names[1] = "t"
    data = [dict(zip(names, map(float, r))) for r in rows[1:] if len(r) == len(names)]
    t0 = data[0]["t"]
    for d in data:
        d["t"] = (d["t"] - t0) / 1000.0
    return data


def alarms(d):
    w1, w2 = int(d["Word1"]) & 0xFFFF, int(d["Word2"]) & 0xFFFF
    a = [f"A{i + 1:02d}" for i in range(16) if w1 >> i & 1]
    return a + [f"A{i + 17:02d}" for i in range(16) if w2 >> i & 1]


def main(path):
    data = load(path)
    gaps = [b["t"] - a["t"] for a, b in zip(data, data[1:])]
    print(f"{path}: {len(data)} sampel, {data[-1]['t']:.1f} s, "
          f"jarak sampel {min(gaps) * 1000:.0f}-{max(gaps) * 1000:.0f} ms")
    keys = ["Demand", "PressSp", "State", "PidState", "DutyB"]
    cuts = [0]
    prev = data[0]
    print("\nPeristiwa")
    for i, d in enumerate(data[1:], 1):
        ch = [f"{k} {prev[k]:g}->{d[k]:g}" for k in keys if d[k] != prev[k]]
        if alarms(d) != alarms(prev):
            ch.append(f"alarm {alarms(prev) or '-'} -> {alarms(d) or '-'}")
        if ch:
            print(f"  {d['t']:7.1f} s  P={d['PT101.Value']:.2f}  " + "; ".join(ch))
        if any(d[k] != prev[k] for k in ("Demand", "State", "DutyB", "PressSp")):
            cuts.append(i)
        prev = d
    cuts.append(len(data))
    print("\nRuas (waktu stabil dihitung dari awal ruas)")
    for a, b in zip(cuts, cuts[1:]):
        seg = data[a:b]
        if seg[-1]["t"] - seg[0]["t"] < 3:
            continue
        p = [d["PT101.Value"] for d in seg]
        out = [i for i, d in enumerate(seg) if abs(d["PT101.Value"] - d["PressSp"]) > BAND]
        if not out:
            st = "selalu di dalam pita"
        elif out[-1] == len(seg) - 1:
            st = "belum stabil"
        else:
            st = f"stabil {seg[out[-1] + 1]['t'] - seg[0]['t']:.1f} s"
        d = seg[0]
        print(f"  {d['t']:7.1f}-{seg[-1]['t']:6.1f} s  Demand {d['Demand']:g} State {d['State']:g} "
              f"Duty {'B' if d['DutyB'] else 'A'}: min {min(p):.3f} maks {max(p):.3f}, "
              f"kecepatan {min(x['AutoSpeed'] for x in seg):.1f}-{max(x['AutoSpeed'] for x in seg):.1f}%, {st}")


if __name__ == "__main__":
    main(sys.argv[1])
