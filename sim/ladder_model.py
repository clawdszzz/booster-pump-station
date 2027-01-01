"""
ladder_model.py - tiruan network ladder di Python: FB_AnalogIn, FB_PumpVFD,
FB_Alarms, FB_DutyStandby, FB_Station, dan FB_PressureCtrl.

Setiap kelas meniru network di docs/07_Ladder_Guide.md satu per satu, dengan
urutan yang sama. Dipakai oleh test_tahap3.py, test_tahap4.py,
dan test_tahap5.py.
Hasilnya [S]: membuktikan rancangan, BUKAN ladder di TIA.
"""
SCAN = 0.01          # siklus OB1 [s]. PLCSIM sekitar 1 ms, di sini 10 ms supaya cepat


class Ton:
    def __init__(self):
        self.et, self.q = 0.0, False

    def __call__(self, on, pt):
        self.et = min(self.et + SCAN, pt) if on else 0.0
        self.q = on and self.et >= pt - 1e-9
        return self.q


class Tp:
    def __init__(self):
        self.et, self.q, self.old = 0.0, False, False

    def __call__(self, on, pt):
        if self.q:
            self.et += SCAN
            self.q = self.et < pt - 1e-9
        elif on and not self.old:
            self.et, self.q = 0.0, True
        self.old = on
        return self.q


def sr(state, s, r1):
    """Kotak SR: R1 dominan."""
    return False if r1 else (True if s else state)


def limit(lo, x, hi):
    return max(lo, min(hi, x))


class AnalogIn:
    def __init__(self):
        self.t_bad = Ton()

    def __call__(self, sig, par, raw, rng, HH=1e6, H=1e6, L=-1e6, LL=-1e6, LLReset=-1e6, Hyst=0.0):
        in_range = par["RawMin"] <= raw <= par["RawMax"]                             # N1
        sig["Bad"] = self.t_bad(not in_range, par["BadTime"])                        # N2
        if in_range:                                                                 # N3
            sig["Value"] = limit(0.0, raw / 27648 * rng, rng)
        v = sig["Value"]
        sig["HH"] = sr(sig["HH"], v >= HH, v < HH - Hyst)                            # N4, N5
        sig["H"] = sr(sig["H"], v >= H, v < H - Hyst)                                # N6
        sig["L"] = sr(sig["L"], v <= L, v > L + Hyst)                                # N7
        sig["LL"] = sr(sig["LL"], v <= LL, v > LLReset)                              # N8


class PumpVfd:
    def __init__(self):
        self.t_ack, self.t_comm, self.t_start, self.t_dev, self.t_sec = Tp(), Ton(), Ton(), Ton(), Ton()
        self.man_run = False
        self.sec_total = self.sec_service = 0

    def __call__(self, p, par, x):
        """p: UDT_PumpVFD, x: dict input. Mengembalikan STW1, NSOLL."""
        p["ModeAuto"], p["ModeManual"] = x["Mode"] == 1, x["Mode"] == 2              # N1, N2
        in_service = p["ModeAuto"] or p["ModeManual"]                                # N3
        zsw = x["ZSW1"]
        p["Running"], vfd_fault, p["Inhibited"] = bool(zsw & 4), bool(zsw & 8), bool(zsw & 64)   # N4
        p["SpeedAct"] = x["NIST"] / 16384 * 100                                      # N5
        ack = self.t_ack(x["Reset"] and vfd_fault, par["AckPulse"])                  # N6
        p["FltVfd"] = sr(p["FltVfd"], in_service and vfd_fault,                      # N7
                         not vfd_fault and (x["Reset"] or ack))
        p["FltBreaker"] = sr(p["FltBreaker"], in_service and not x["BreakerOk"],     # N8
                             x["Reset"] and x["BreakerOk"])
        q = self.t_comm(in_service and x["BreakerOk"] and not x["VfdCommOk"], par["CommTimeout"])  # N9
        p["FltComm"] = sr(p["FltComm"], q, x["Reset"] and x["VfdCommOk"])
        q = self.t_start(p["RunCmd"] and not p["Running"], par["StartTimeout"])      # N10
        p["FltStart"] = sr(p["FltStart"], q, x["Reset"] and not q)
        dev = abs(p["SpeedRef"] - p["SpeedAct"])                                     # N11, N12
        q = self.t_dev(p["RunCmd"] and p["Running"] and dev > par["SpeedDevMax"], par["SpeedDevTime"])
        p["FltDev"] = sr(p["FltDev"], q, x["Reset"] and not q)
        p["Fault"] = any(p[k] for k in ("FltVfd", "FltStart", "FltDev", "FltBreaker", "FltComm"))  # N13
        p["Available"] = not x["Interlock"] and not p["Fault"] and p["ModeAuto"]     # N14
        self.man_run = sr(self.man_run, x["ManStart"], x["Interlock"] or not x["LocalStop"]        # N15
                          or p["Fault"] or not p["ModeManual"] or x["ManStop"])
        p["RunCmd"] = (not x["Interlock"] and not p["Fault"]                         # N16
                       and (p["ModeAuto"] and x["AutoRun"] or self.man_run))
        raw = limit(par["ManSpeedMin"], x["ManSpeed"], par["ManSpeedMax"]) if p["ModeManual"] else x["AutoSpeed"]  # N17
        p["SpeedRef"] = limit(0.0, raw, 100.0) if p["RunCmd"] else 0.0               # N18
        nsoll = round(p["SpeedRef"] * 163.84)                                        # N19
        stw = 0x04FE if ack else (0x047F if p["RunCmd"] else 0x047E)                 # N20
        if self.t_sec(p["Running"] and not self.t_sec.q, 1.0):                       # N21, N22
            self.sec_total += 1
            self.sec_service += 1
        if x["ServiceReset"]:                                                        # N23
            self.sec_service = 0
        p["HoursTotal"], p["HoursService"] = self.sec_total // 3600, self.sec_service // 3600      # N24
        return stw, nsoll                                                            # N25: hapus perintah HMI


CMDS = ("CmdStart", "CmdStop", "CmdChangeover", "CmdReset", "CmdAck",
        "ManStartA", "ManStopA", "ServiceResetA", "ManStartB", "ManStopB", "ServiceResetB")


def hmi_cmd(hmi, cmd):
    """FC_HmiCmd. Dipanggil PERTAMA di OB1. Bit HMI dibaca satu kali per siklus."""
    for c in CMDS:
        cmd[c] = hmi[c]
        if cmd[c]:
            hmi[c] = False


class Edge:
    """Kontak -|P|-: 1 selama satu siklus pada tepi naik."""

    def __init__(self):
        self.old = False

    def __call__(self, x):
        q, self.old = bool(x) and not self.old, bool(x)
        return q


class Alarms:
    """FB_Alarms. Dipanggil SEBELUM Station."""

    CRIT = ("A01", "A08", "A09", "A10", "A12", "A15", "A16")

    def __init__(self):
        self.t = {k: Ton() for k in ("Arm", "A12", "A13", "A14", "A15", "A16", "A17", "A18")}
        self.edge = {k: Edge() for k in self.CRIT}

    def __call__(self, al, sta, pumps, par, cmd, io):
        w1, w2, a, b = al["W1"], al["W2"], pumps["A"], pumps["B"]
        pt, lt, ft, rst, t = sta["PT101"], sta["LT101"], sta["FT101"], cmd["CmdReset"], self.t
        w1["A01"] = sr(w1["A01"], not io["EStopOk"], rst and io["EStopOk"])                         # N1
        w1["A09"] = sr(w1["A09"], pt["Bad"], rst and not pt["Bad"])                                # N2
        w1["A10"] = sr(w1["A10"], lt["Bad"], rst and not lt["Bad"])                                # N3
        w1["A11"] = ft["Bad"]                                                                      # N4
        q = t["A12"](pt["HH"], par["PressHHTime"])                                                 # N5
        w1["A12"] = sr(w1["A12"], q, rst and not pt["HH"])
        w1["A13"] = t["A13"](pt["H"], par["PressHTime"])                                           # N6
        q = t["Arm"](sta["Active"], par["PressArmTime"])                                           # N7
        al["PressArmed"] = sr(al["PressArmed"], sta["Active"] and (pt["Value"] >= par["PressArm"] or q),
                              not sta["Active"])
        w1["A14"] = t["A14"](al["PressArmed"] and pt["L"], par["PressLTime"])                      # N8
        q = t["A15"](al["PressArmed"] and pt["LL"], par["PressLLTime"])                            # N9
        w1["A15"] = sr(w1["A15"], q, rst and not q)
        w1["A16"] = t["A16"](lt["LL"] and not lt["Bad"], par["LevelLLTime"])                       # N10
        w2["A17"] = t["A17"](lt["L"] and not lt["Bad"], par["LevelLTime"])                         # N11
        w1["A02"], w1["A04"], w1["A06"], w2["A20"], w2["A22"] = (                                  # N12
            a["FltVfd"], a["FltStart"], a["FltDev"], a["FltBreaker"], a["FltComm"])
        w1["A03"], w1["A05"], w1["A07"], w2["A21"], w2["A23"] = (                                  # N13
            b["FltVfd"], b["FltStart"], b["FltDev"], b["FltBreaker"], b["FltComm"])
        w1["A08"] = sr(w1["A08"], sta["Active"] and not a["Available"] and not b["Available"],     # N14
                       rst and not sta["Active"])
        w2["A18"] = t["A18"](sta["State"] == 20 and not sta["StbyAvail"], par["StbyTime"])         # N15
        w2["A19"] = a["HoursService"] >= par["ServiceHours"] or b["HoursService"] >= par["ServiceHours"]  # N16
        al["Trip"] = any(w1[k] for k in ("A01", "A09", "A10", "A12", "A15"))                       # N17
        al["CritFault"] = al["Trip"] or w1["A08"]
        al["Critical"] = al["CritFault"] or w1["A16"]
        new = [self.edge[k](w1[k]) for k in self.CRIT]                                             # N18
        io["Horn"] = sr(io["Horn"], any(new), cmd["CmdAck"] or rst)
        io["LampRun"] = a["Running"] or b["Running"]                                               # N19
        io["LampFault"] = al["Critical"] or a["Fault"] or b["Fault"]                               # N20
        for w, n in (("W1", "Word1"), ("W2", "Word2")):                                            # N21
            al[n] = sum(1 << i for i, v in enumerate(al[w].values()) if v)


class DutyStandby:
    """FB_DutyStandby. Membaca state sebelum transisi siklus ini."""

    def __init__(self):
        self.t_rej = Tp()

    def __call__(self, sta, pumps, par, cmd, start_accept):
        a, b, duty_b = pumps["A"], pumps["B"], sta["DutyB"]
        sta["DutyAvail"] = not duty_b and a["Available"] or duty_b and b["Available"]              # N1
        sta["StbyAvail"] = not duty_b and b["Available"] or duty_b and a["Available"]              # N2
        duty_running = not duty_b and a["Running"] or duty_b and b["Running"]                      # N3
        takeover = sta["Active"] and not sta["DutyAvail"] and sta["StbyAvail"]                     # N4
        chg_accept = (sta["State"] == 20 and cmd["CmdChangeover"]                                  # N5
                      and sta["DutyAvail"] and sta["StbyAvail"])
        sta["ChgRejected"] = self.t_rej(cmd["CmdChangeover"] and not chg_accept, par["MsgTime"])   # N6
        ref, act = (a["SpeedRef"], a["SpeedAct"]) if duty_b else (b["SpeedRef"], b["SpeedAct"])    # N7
        dev = abs(ref - act)
        stby_running = not duty_b and b["Running"] or duty_b and a["Running"]                      # N8
        chg_done = (sta["ChgActive"] and sta["DutyAvail"] and sta["StbyAvail"]                     # N9
                    and stby_running and dev <= par["ChgSpeedTol"])
        sta["ChgActive"] = sr(sta["ChgActive"], chg_accept,                                        # N10
                              chg_done or takeover or not sta["StbyAvail"] or not sta["Active"])
        swap = takeover or chg_done                                                                # N11
        to_b = (start_accept and b["Available"] and (not duty_b or not a["Available"])             # N12
                or swap and not duty_b)
        to_a = (start_accept and a["Available"] and (duty_b or not b["Available"])                 # N13
                or swap and duty_b)
        sta["DutyB"] = sr(duty_b, to_b, to_a)                                                      # N14
        return duty_running, takeover, chg_accept


class Station:
    """FB_Station. Memanggil DutyStandby dan dua PumpVfd."""

    def __init__(self):
        self.duty, self.t_rej, self.p_start = DutyStandby(), Tp(), Edge()
        self.vfd = {k: PumpVfd() for k in "AB"}

    def __call__(self, sta, al, pumps, par, hmi, cmd, io):
        sta["Interlock"] = al["Trip"] or al["W1"]["A16"]                                           # N1
        sta["PermAlarm"] = not al["Critical"]                                                      # N2
        sta["PermEStop"], sta["PermLocalStop"] = io["EStopOk"], io["LocalStop"]
        sta["PermLevel"] = sta["LT101"]["Value"] > par["LevelReset"]
        sta["PermPump"] = pumps["A"]["Available"] or pumps["B"]["Available"]
        sta["StartOk"] = all(sta["Perm" + k] for k in ("Alarm", "EStop", "LocalStop", "Level", "Pump"))   # N3
        start = cmd["CmdStart"] or self.p_start(io["LocalStart"])                                  # N4
        stop = cmd["CmdStop"] or not io["LocalStop"]                                               # N5
        accept = sta["State"] == 0 and start and not stop and sta["StartOk"]                       # N6
        sta["StartRejected"] = self.t_rej(start and not sta["Active"] and not accept, par["MsgTime"])     # N7
        running, takeover, chg = self.duty(sta, pumps, par, cmd, accept)                           # N8
        nxt = st = sta["State"]                                                                    # N9
        if accept: nxt = 10                                                                        # N10
        if st in (10, 30) and not sta["ChgActive"] and sta["DutyAvail"] and running: nxt = 20      # N11
        if takeover or chg: nxt = 30                                                               # N12
        if st == 90 and cmd["CmdReset"] and not al["Critical"]: nxt = 0                            # N13
        if st != 90 and (stop or al["W1"]["A16"]): nxt = 0                                         # N14
        if al["CritFault"]: nxt = 90                                                               # N15
        sta["State"] = nxt                                                                         # N16
        sta["Active"] = 10 <= nxt <= 30                                                            # N17
        sta["AutoRunA"] = sta["Active"] and (not sta["DutyB"] or sta["ChgActive"])                 # N18
        sta["AutoRunB"] = sta["Active"] and (sta["DutyB"] or sta["ChgActive"])                     # N19
        for k in "AB":                                                                             # N20, N21
            x = dict(Mode=hmi["Mode" + k], AutoRun=sta["AutoRun" + k], AutoSpeed=sta["AutoSpeed"],
                     ManSpeed=hmi["ManSpeed" + k], Interlock=sta["Interlock"], LocalStop=io["LocalStop"],
                     Reset=cmd["CmdReset"], BreakerOk=io["BreakerOk" + k], VfdCommOk=io["VfdCommOk" + k],
                     ZSW1=io["ZSW1_" + k], NIST=io["NIST_" + k], ManStart=cmd["ManStart" + k],
                     ManStop=cmd["ManStop" + k], ServiceReset=cmd["ServiceReset" + k])
            io["STW1_" + k], io["NSOLL_" + k] = self.vfd[k](pumps[k], par, x)
            for c in ("ManStart", "ManStop", "ServiceReset"):
                cmd[c + k] = False


class PidCompact:
    """Pengganti PID_Compact V3.0, hanya bagian yang dipakai FB_PressureCtrl.

    Mode berpindah pada tepi naik ModeActivate. Saat inactive output 0,0.
    Manual tidak menulis rincian integralnya. Perilaku di bawah dibaca dari
    rekaman trace PLCSIM (docs/data/tahap5) dan dicek ulang dengan
    sim/check_pid_model.py:
      - saat mulai, integral diisi supaya P + I tepat di dalam batas output
      - sesudahnya integral berhenti selama P + I jenuh ke arah error yang sama
    """
    CYCLE = 0.1
    AWAL = (10.0, 5.0, 1.0)                    # Kp, Ti, bobot P sebelum tuning
    FINAL = (68.63721, 4.814001, 0.8)          # hasil Fine tuning 25 Desember 2026

    def __init__(self, par=FINAL):
        self.kp, self.ti, self.b = par
        self.lo, self.hi = 70.0, 100.0
        self.mode, self.state, self.isum, self.old = 4, 0, 0.0, False

    def restart(self):
        """RunModeByStartup = FALSE: selalu mulai dari inactive."""
        self.state, self.old = 0, False

    def __call__(self, sp, pv, mode, activate):
        e, p = sp - pv, self.kp * (self.b * sp - pv)
        if activate and not self.old:
            if mode == 3 and self.state == 0:
                i0 = self.kp * (1 - self.b) * pv             # IntegralResetMode = 4
                self.isum = limit(self.lo, p + i0, self.hi) - p
            self.mode = self.state = mode
        self.old = activate
        if self.state == 0:
            return 0.0, 0
        raw = p + self.isum
        if not (raw >= self.hi and e > 0 or raw <= self.lo and e < 0):
            self.isum += self.kp / self.ti * e * self.CYCLE
        return limit(self.lo, p + self.isum, self.hi), self.state


class PressureCtrl:
    """FB_PressureCtrl. Dipanggil di OB30, SEBELUM FB_PlantModel."""

    def __init__(self, pid):
        self.pid, self.mode, self.mode_act = pid, 0, False

    def __call__(self, sta, par, hmi):
        hmi["PressSp"] = limit(par["PressSpMin"], hmi["PressSp"], par["PressSpMax"])               # N1
        req_auto = sta["Active"] and sta["PidState"] == 0                                          # N2
        req_off = not sta["Active"] and sta["PidState"] != 0                                       # N3
        if req_auto: self.mode = 3                                                                 # N4
        if req_off: self.mode = 0
        self.mode_act = (req_auto or req_off) and not self.mode_act                                # N5
        out, sta["PidState"] = self.pid(hmi["PressSp"], sta["PT101"]["Value"], self.mode, self.mode_act)  # N6
        sta["AutoSpeed"] = limit(self.pid.lo, out, self.pid.hi)                                    # N7
