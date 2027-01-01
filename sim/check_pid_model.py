"""Cek model PidCompact terhadap rekaman trace PLCSIM.

Tekanan dan setpoint dari rekaman diputar ulang ke model. Keluarannya dibandingkan
dengan AutoSpeed yang benar-benar dihitung PID_Compact di PLC.

    python sim/check_pid_model.py
"""
import os
import sys

from analyze_trace import load
from ladder_model import PidCompact

DATA = os.path.join(os.path.dirname(__file__), "..", "docs", "data", "tahap5")
FILES = {"C3-C8_Kp10_Ti5.csv": PidCompact.AWAL, "C9-C11_Kp10_Ti5.csv": PidCompact.AWAL,
         "C3-C6_FineTuning.csv": PidCompact.FINAL, "C7-C11_FineTuning.csv": PidCompact.FINAL}

ok = True
for name, par in FILES.items():
    pid, worst, total, n = PidCompact(par), 0.0, 0.0, 0
    for d in load(os.path.join(DATA, name)):
        on = d["PidState"] == 3
        out, _ = pid(d["PressSp"], d["PT101.Value"], 3 if on else 0, on != (pid.state == 3))
        if on:
            err = abs(out - d["AutoSpeed"])
            worst, total, n = max(worst, err), total + err, n + 1
    good = worst < 1.0
    ok &= good
    print(f"{'cocok' if good else 'BEDA '}  {name}: selisih kecepatan rata-rata {total / n:.3f}%, terbesar {worst:.2f}% ({n} sampel)")
sys.exit(0 if ok else 1)
