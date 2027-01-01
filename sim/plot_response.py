"""Grafik respons T03 dan T05 untuk README, dari rekaman trace PLCSIM (bukan simulasi Python).

Pakai: python sim/plot_response.py
Membaca docs/data/fat/, menulis docs/img/readme/respons_T03.svg dan respons_T05.svg.
"""
from pathlib import Path

from analyze_fat import merged

OUT = Path(__file__).resolve().parent.parent / "docs" / "img" / "readme"
BIRU, ORANYE, TINTA, REDUP, GRID = "#257de0", "#f47230", "#1f1f1f", "#666666", "#e6e6e6"
W, X0, X1 = 860, 62, 838


def panel(y0, h, lo, hi, ticks, title, sx, xt, unit_last):
    sy = lambda v: y0 + h - (v - lo) / (hi - lo) * h
    o = [f'<text x="{X0}" y="{y0 - 12}" font-size="14" font-weight="600" fill="{TINTA}">{title}</text>']
    for v in ticks:
        o.append(f'<line x1="{X0}" x2="{X1}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" stroke="{GRID}"/>'
                 f'<text x="{X0 - 8}" y="{sy(v) + 4:.1f}" font-size="12" text-anchor="end" fill="{REDUP}">{f"{v:g}".replace(".", ",")}</text>')
    if unit_last:
        for t in xt:
            o.append(f'<text x="{sx(t):.1f}" y="{y0 + h + 18}" font-size="12" text-anchor="middle" fill="{REDUP}">{t}</text>')
        o.append(f'<text x="{X1}" y="{y0 + h + 36}" font-size="12" text-anchor="end" fill="{REDUP}">detik setelah kejadian</text>')
    return o, sy


def path(d, key, sx, sy, color):
    pts = " ".join(f"{sx(q['s']):.1f},{sy(q[key]):.1f}" for q in d)
    return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'


def draw(name, rec, event, before, after, judul, sub, kejadian, ylo, yt, speeds):
    data = merged(rec)
    t0 = next(q["t"] for p, q in zip(data, data[1:]) if event(p, q))
    d = [{**q, "s": q["t"] - t0} for q in data if -before <= q["t"] - t0 <= after]
    sx = lambda t: X0 + (t + before) / (before + after) * (X1 - X0)
    xt = range(-before, after + 1, 5)
    a, sy = panel(104, 190, ylo, 4.3, yt, "Tekanan header (bar)", sx, xt, False)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 520" font-family="Segoe UI, Arial, sans-serif">',
         f'<rect width="{W}" height="520" fill="#ffffff"/>',
         f'<text x="{X0}" y="32" font-size="19" font-weight="600" fill="{TINTA}">{judul}</text>',
         f'<text x="{X0}" y="54" font-size="13" fill="{REDUP}">{sub}</text>',
         f'<rect x="{X0}" y="{sy(4.1):.1f}" width="{X1 - X0}" height="{sy(3.9) - sy(4.1):.1f}" fill="#f0f0f0"/>', *a,
         f'<line x1="{X0}" x2="{X1}" y1="{sy(4):.1f}" y2="{sy(4):.1f}" stroke="{TINTA}" stroke-dasharray="5 4"/>',
         f'<text x="{X1 - 4}" y="{sy(4.1) - 6:.1f}" font-size="12" text-anchor="end" fill="{REDUP}">setpoint 4,0 bar, pita ± 0,1 bar</text>']
    b, sv = panel(346, 116, 0, 105, (0, 50, 100), "Kecepatan pompa (%)", sx, xt, True)
    o += b
    for y1, y2 in ((104, 294), (346, 462)):
        o.append(f'<line x1="{sx(0):.1f}" x2="{sx(0):.1f}" y1="{y1}" y2="{y2}" stroke="{REDUP}"/>')
    o.append(f'<text x="{sx(0) + 6:.1f}" y="288" font-size="12" fill="{TINTA}">{kejadian}</text>')
    o.append(path(d, "PT101.Value", sx, sy, BIRU))
    m = min((q for q in d if q["s"] >= 0), key=lambda q: q["PT101.Value"])
    o.append(f'<circle cx="{sx(m["s"]):.1f}" cy="{sy(m["PT101.Value"]):.1f}" r="5" fill="{BIRU}" stroke="#fff" stroke-width="2"/>'
             f'<text x="{sx(m["s"]) + 10:.1f}" y="{sy(m["PT101.Value"]) + 14:.1f}" font-size="13" font-weight="600" fill="{TINTA}">'
             + f'minimum {m["PT101.Value"]:.2f} bar</text>'.replace(".", ","))
    for key, label, color, ts, dy in speeds:
        v = min(d, key=lambda q: abs(q["s"] - ts))[key]
        o.append(path(d, key, sx, sv, color))
        o.append(f'<circle cx="{sx(ts):.1f}" cy="{sv(v) + dy - 4:.1f}" r="4" fill="{color}"/>'
                 f'<text x="{sx(ts) + 9:.1f}" y="{sv(v) + dy:.1f}" font-size="12" fill="{TINTA}">{label}</text>')
    o.append("</svg>")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.svg").write_text("\n".join(o), encoding="utf-8", newline="\n")
    luar = [q["s"] for q in d if q["s"] >= 0 and abs(q["PT101.Value"] - q["PressSp"]) > 0.1]
    print(f"{name}: minimum {m['PT101.Value']:.3f} bar pada {m['s']:.1f} s, terakhir di luar pita {max(luar, default=0):.1f} s")


if __name__ == "__main__":
    draw("respons_T03", "R1", lambda p, q: (p["Demand"], q["Demand"]) == (10, 20), 5, 35,
         "T03 · Pemakaian naik 10 → 20 m³/h", "PID menaikkan kecepatan pompa. Tekanan tidak keluar dari pita ± 0,1 bar.",
         "pemakaian naik", 3.4, (3.4, 3.6, 3.8, 4.0, 4.2), [("ActSpeedA", "P-101A (duty)", BIRU, 22, 22), ("ActSpeedB", "P-101B (standby)", ORANYE, 22, -8)])
    draw("respons_T05", "R8", lambda p, q: q["FaultVfdA"] > p["FaultVfdA"], 5, 25,
         "T05 · VFD pompa duty fault pada pemakaian 15 m³/h", "P-101B mengambil alih otomatis. Stasiun tetap RUNNING.",
         "VFD-101A fault", 3.4, (3.4, 3.6, 3.8, 4.0, 4.2), [("ActSpeedA", "P-101A (fault)", BIRU, 15, -8), ("ActSpeedB", "P-101B (mengambil alih)", ORANYE, 15, 22)])
