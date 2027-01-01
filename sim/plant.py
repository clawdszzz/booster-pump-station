"""
plant.py - dua model plant dengan antarmuka yang sama.

PlantRef : simulasi acuan, ditulis langsung dari persamaan di FDS bagian 16.
PlantScl : menjalankan file plc/scl/02_FB_PlantModel.scl yang asli lewat
           scl_interpreter.py, dengan STW1, NSOLL_A, dan nilai mentah analog.

Keduanya dipanggil setiap 100 ms, sama seperti OB30.
Hasil dari kedua model adalah hasil simulasi [S], BUKAN hasil uji PLC.
"""
from math import sqrt
from pathlib import Path

import scl_interpreter as scl

CYCLE = 0.1                      # siklus OB30 [s]
STW_STOP, STW_RUN, STW_ACK = 0x047E, 0x047F, 0x04FE
SCL_DIR = Path(__file__).resolve().parent.parent / "plc" / "scl"


class PlantRef:
    """Model acuan. Nilai desain [A] sama dengan FDS bagian 2 dan 16."""

    HEAD_MAX, PUMP_COEF, PRESS_NOM = 6.0, 0.003, 4.0
    VESSEL, RAMP, LAG = 40.0, 5.0, 0.3

    def __init__(self):
        self.press = self.pt = self.flow = 0.0
        self.speed = {"A": 0.0, "B": 0.0}
        self.stuck = {"A": False, "B": False}

    def step(self, run, ref, demand):
        """run dan ref: dict per pompa. ref dalam persen."""
        dt = CYCLE / 10
        for _ in range(10):
            pumped = 0.0
            for p in "AB":
                n = self.speed[p]
                target = (n if self.stuck[p] else ref[p] / 100) if run[p] else 0.0
                n += max(-dt / self.RAMP, min(dt / self.RAMP, target - n))
                self.speed[p] = n
                head = self.HEAD_MAX * n * n
                if head > self.press:
                    pumped += sqrt((head - self.press) / self.PUMP_COEF)
            self.flow = demand * sqrt(self.press / self.PRESS_NOM)
            self.press = max(0.0, self.press + (pumped - self.flow) / 3.6 / self.VESSEL * dt)
            self.pt += (self.press - self.pt) * dt / self.LAG

    def speed_pct(self, p):
        return self.speed[p] * 100

    def set_stuck(self, p, on):
        self.stuck[p] = on


class PlantScl:
    """FB_PlantModel.scl yang asli. DB_IO dan DB_Sim bisa diakses langsung."""

    def __init__(self):
        scl.TYPES.clear(), scl.BLOCKS.clear(), scl.GLOBALS.clear()
        scl.load(SCL_DIR / "01_DB_IO_Sim.scl")
        scl.load(SCL_DIR / "02_FB_PlantModel.scl")
        self.io, self.sim = scl.GLOBALS["DB_IO"], scl.GLOBALS["DB_Sim"]
        self.fb = scl.BLOCKS["FB_PlantModel"]
        self.inst = scl.make_instance("FB_PlantModel")
        self.io["STW1_A"] = self.io["STW1_B"] = STW_STOP
        self.call()

    def call(self, n=1):
        for _ in range(n):
            scl.run_block(self.fb, self.inst, {})

    def step(self, run, ref, demand):
        self.sim["Demand"] = float(demand)
        for p in "AB":
            self.io["STW1_" + p] = STW_RUN if run[p] else STW_STOP
            self.io["NSOLL_" + p] = round(ref[p] * 163.84) if run[p] else 0
        self.call()

    @property
    def pt(self):
        return self.io["PT101_Raw"] / 27648 * 10

    @property
    def flow(self):
        return self.sim["ActFlow"]

    def speed_pct(self, p):
        return self.io["NIST_" + p] / 163.84

    def set_stuck(self, p, on):
        self.sim["StuckSpeed" + p] = on


class PI:
    """PI dengan anti-windup, pengganti PID_Compact pada simulasi."""

    def __init__(self, kp=10.0, ti=5.0, lo=70.0, hi=100.0):
        self.kp, self.ti, self.lo, self.hi = kp, ti, lo, hi
        self.integral, self.out = 0.0, lo

    def step(self, sp, pv):
        e = sp - pv
        integral = self.integral + self.kp / self.ti * e * CYCLE
        out = self.kp * e + integral
        # Integral berhenti jika output sudah jenuh ke arah yang sama.
        if (out > self.hi and e > 0) or (out < self.lo and e < 0):
            integral = self.integral
        self.integral = integral
        self.out = max(self.lo, min(self.hi, out))
        return self.out
