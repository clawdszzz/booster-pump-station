"""Tata letak HMI KTP900 Basic: satu sumber untuk tabel objek, tabel tag, dan gambar rancangan.

Pakai : python sim/hmi_layout.py
Hasil : docs/05_HMI_Objects.csv, docs/05_HMI_Tags.csv
Lalu  : powershell -ExecutionPolicy Bypass -File sim/Render-HmiMockup.ps1  (gambar di docs/img/hmi)

Skrip ini juga memeriksa: tag ada di DB, objek di dalam layar, jumlah objek,
panjang teks alarm, dan bit alarm terhadap 04_Data_Alarm.scl.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 800, 480
MAX_OBJECTS = 100       # batas KTP900 Basic per layar, lihat 05_HMI_Spec.md bagian 2
MAX_TAGS = 100
MAX_ALARM_TEXT = 80
MIN_TOUCH = 34          # tinggi minimum objek sentuh [px]

COLS = ["screen", "name", "type", "x", "y", "w", "h", "content", "tag",
        "animation", "event", "mock", "style"]
rows = []


def add(screen, name, typ, x, y, w, h, content="", tag="", animation="", event="",
        mock="", style=""):
    rows.append(dict(zip(COLS, [screen, name, typ, x, y, w, h, content, tag,
                                animation, event, mock, style])))


PIPE = "Pipes/{}_light.emf"
PUMP = "Pumps/HorizontalPumpLeft2_{}.emf"


def frame(screen, title, state, alarms):
    """Header dan navigasi. Di TIA: header di template, navigasi di setiap layar."""
    add(screen, "HdrBar", "Rect", 0, 0, 800, 36, style="bg=4A4F56")
    add(screen, "HdrTitle", "Text", 10, 6, 270, 24, "Booster Pump Station", style="fg=FFFFFF;b;s=13")
    add(screen, "HdrState", "Sym", 290, 6, 200, 24, "TL_State", "DB_Station.State",
        "Latar: 90 merah, 30 kuning, selain itu abu-abu gelap", mock=f"State: {state}",
        style="fg=FFFFFF;s=11;a=c;bg=" + ("C62828" if state == "FAULT" else "4A4F56"))
    add(screen, "HdrAlarm", "AlarmInd", 246, 0, 37, 53, "Jumlah alarm aktif. Hanya tampilan, di Global screen",
        mock=alarms or "hide", style="s=10")
    add(screen, "HdrClock", "Clock", 604, 6, 190, 24, "Tanggal dan jam HMI",
        mock="12/25/2026 10:24:05 AM", style="fg=FFFFFF;s=10;a=r;bg=4A4F56")
    for i, s in enumerate(("Overview", "Pompa", "Alarm")):
        act = s == title
        add(screen, f"Nav{s}", "Button", 8 + 264 * i, 440, 256, 36, s,
            event=f"Click: ActivateScreen {s}",
            style="bg=FFFFFF;b;s=11" if act else "bg=8B929B;fg=FFFFFF;s=11")


def pump(screen, u, x, y, w, h, tx, ty, tw, step, mock):
    """Empat lapis gambar dan empat teks. Lapis yang ditulis terakhir ada paling atas."""
    p = f"DB_Pumps.{u}"
    layers = [("Grey", "grey", "", "", "Berhenti, siap"),
              ("Yellow", "yellow", f"{p}.Available", "Terlihat jika 0", "Berhenti, tidak siap"),
              ("Green", "green", f"{p}.Running", "Terlihat jika 1", "Jalan"),
              ("Red", "red", f"{p}.Fault", "Terlihat jika 1", "FAULT")]
    top = {"grey": 0, "yellow": 1, "green": 2, "red": 3}[mock]
    for i, (n, col, tag, anim, _) in enumerate(layers):
        add(screen, f"Pump{u}_{n}", "Graphic", x, y, w, h, PUMP.format(col), tag, anim,
            mock="" if i == top else "hide")
    fg = {"grey": "202020", "yellow": "202020", "green": "202020", "red": "FFFFFF"}
    bg = {"grey": "D4D6D8", "yellow": "FFD84D", "green": "D4D6D8", "red": "C62828"}
    for i, (n, col, tag, anim, txt) in enumerate(layers):
        add(screen, f"Txt{u}_{n}", "Text", tx, ty, tw, step, txt, tag, anim,
            mock="" if i == top else "hide", style=f"bg={bg[col]};fg={fg[col]};s=8.5;a=c")


# ---------------------------------------------------------------- Overview
S = "Overview"
frame(S, S, "RUNNING", "")
# Daftar pembantu di belakang panel Syarat start: AlarmViewAcknowledgeAlarm milik Reset butuh objek di layar yang sama.
add(S, "Alarm view_1", "AlarmView", 562, 242, 220, 140, "Tersembunyi. Kelas Kritis dan Tinggi", mock="hide")
add(S, "Tank", "Graphic", 15, 142, 98, 174, "Tanks/Tank_tall_light.emf")
add(S, "LevelBar", "Bar", 53, 166, 22, 132, "Skala 0-3 m", "DB_Station.LT101.Value", mock="0.67")
# Tebal pipa di dalam gambar hanya sekitar setengah kotaknya, jadi kotak 36 px = pipa 17 px.
for n, g, *r in [("Pipe1", "Pipe_horizontal", 112, 283, 22, 36),
                 ("Pipe2", "Pipe_tee_down", 134, 283, 36, 36),
                 ("Pipe3", "Pipe_horizontal", 170, 283, 28, 36),
                 ("Pipe4", "Pipe_vertical", 134, 176, 36, 107),
                 ("Pipe5", "90_degree_bend_2", 134, 140, 36, 36),
                 ("Pipe6", "Pipe_horizontal", 170, 140, 28, 36),
                 ("Pipe7", "Pipe_horizontal", 294, 114, 33, 36),
                 ("Pipe8", "90_degree_bend_1", 327, 114, 36, 36),
                 ("Pipe9", "Pipe_vertical", 327, 150, 36, 34),
                 ("Pipe10", "Pipe_tee_left", 327, 184, 36, 36),
                 ("Pipe11", "Pipe_vertical", 327, 220, 36, 37),
                 ("Pipe12", "90_degree_bend_4", 327, 257, 36, 36),
                 ("Pipe13", "Pipe_horizontal", 294, 257, 33, 36),
                 ("Pipe14", "Pipe_horizontal", 363, 184, 180, 36)]:
    add(S, n, "Graphic", *r, PIPE.format(g))
for u, y, m, sp in (("A", 119, "green", "88,0 %"), ("B", 262, "grey", "0,0 %")):
    add(S, f"Name{u}", "Text", 166, y - 51, 166, 17, f"P-101{u}", style="b;s=11;a=c")
    add(S, f"Duty{u}", "Sym", 166, y - 34, 166, 15, f"TL_Duty{u}", "DB_Station.DutyB",
        mock="Duty" if u == "A" else "Standby", style="s=9;a=c;bg=D4D6D8")
    pump(S, u, 196, y, 100, 72, 184, y - 18, 130, 15, m)
    add(S, f"Speed{u}", "IO", 206, y + 73, 80, 17, "999.9 %", f"DB_Pumps.{u}.SpeedAct",
        mock=sp, style="s=9;a=c;bg=FFFFFF")
for n, lab, x, y, fmt, tag, mock in (
        ("Level", "Level tangki", 15, 84, "9.99 m", "DB_Station.LT101", "2,00 m"),
        ("Press", "Tekanan", 400, 128, "99.99 bar", "DB_Station.PT101", "4,00 bar"),
        ("Flow", "Flow", 400, 224, "99.9 m³/h", "DB_Station.FT101", "10,0 m³/h")):
    add(S, f"Lbl{n}", "Text", x, y, 110, 15, lab, style="s=9")
    add(S, f"Val{n}", "IO", x, y + 15, 110, 26, fmt, f"{tag}.Value", mock=mock,
        style="b;s=12;a=r;bg=FFFFFF")
    add(S, f"Bad{n}", "Text", x, y + 15, 110, 26, "SINYAL RUSAK", f"{tag}.Bad", "Terlihat jika 1",
        mock="hide", style="b;s=9;a=c;bg=C62828;fg=FFFFFF")
# Status level di bawah tangki. LEVEL KRITIS ditulis terakhir, jadi menutup LEVEL RENDAH.
add(S, "TankL", "Text", 8, 320, 112, 20, "LEVEL RENDAH", "DB_Station.LT101.L", "Terlihat jika 1",
    mock="hide", style="b;s=9;a=c;bg=FFD84D")
add(S, "TankLL", "Text", 8, 320, 112, 20, "LEVEL KRITIS", "DB_Station.LT101.LL", "Terlihat jika 1",
    mock="hide", style="b;s=9;a=c;bg=C62828;fg=FFFFFF")
add(S, "LblSp", "Text", 400, 68, 140, 15, "Setpoint (3,5-4,5 bar)", style="s=9")
add(S, "InSp", "IOin", 400, 83, 110, 36, "99.99 bar", "DB_Hmi.PressSp",
    event="Batas tag HMI: 3,5 dan 4,5", mock="4,00 bar", style="b;s=12;a=r;bg=FFFFFF")
add(S, "PidErr", "Text", 400, 46, 110, 18, "PID ERROR", "DB_Station.PidError", "Terlihat jika 1",
    mock="hide", style="b;s=9;a=c;bg=C62828;fg=FFFFFF")
add(S, "Trend", "Trend", 552, 44, 240, 166,
    "120 s. Kiri 0-6 bar, kanan 0-100 %",
    "DB_Station.PT101.Value; DB_Hmi.PressSp; DB_Pumps.A.SpeedAct; DB_Pumps.B.SpeedAct")
for n, t, x, c in (("LegP", "Tekanan", 552, "1565C0"), ("LegSp", "Setpoint", 614, "202020"),
                   ("LegA", "Speed A", 676, "8A5A00"), ("LegB", "Speed B", 734, "7B1FA2")):
    add(S, n, "Text", x, 211, 60, 15, t, style=f"b;s=8;fg={c}")
add(S, "PermBox", "Rect", 552, 230, 240, 158, style="bg=EDEEEF;line")
add(S, "PermTitle", "Text", 558, 233, 226, 16, "Syarat start", style="b;s=9;bg=EDEEEF")
perm = [("PermAlarm", "Tidak ada alarm kritis"), ("PermEStop", "E-stop sehat"),
        ("PermLocalStop", "Tombol stop panel lepas"), ("PermLevel", "Level di atas 0,6 m"),
        ("PermPump", "Ada pompa tersedia")]
for i, (t, lab) in enumerate(perm):
    add(S, t, "Sym", 558, 251 + 19 * i, 228, 17, f"TL_{t}", f"DB_Station.{t}",
        "Latar: 0 kuning, 1 abu-abu", mock=f"{lab}: OK", style="s=8.5;bg=EDEEEF")
add(S, "ChgTitle", "Text", 558, 349, 226, 16, "Syarat changeover", style="b;s=9;bg=EDEEEF")
add(S, "StbyAvail", "Sym", 558, 367, 228, 17, "TL_StbyAvail", "DB_Station.StbyAvail",
    "Latar: 0 kuning, 1 abu-abu", mock="Pompa standby siap: OK", style="s=8.5;bg=EDEEEF")
for n, t, tag, bg in (
        ("MsgChg", "Changeover sedang berjalan", "DB_Station.ChgActive", "FFFFFF"),
        ("MsgStart", "Start ditolak. Lihat syarat start yang KURANG di kanan.", "DB_Station.StartRejected", "FFD84D"),
        ("MsgChgRej", "Changeover ditolak. Perlu state RUNNING dan standby siap.", "DB_Station.ChgRejected", "FFD84D")):
    add(S, n, "Text", 8, 364, 536, 24, t, tag, "Terlihat jika 1", mock="hide",
        style=f"b;s=10;a=c;bg={bg}")
for i, (n, tag, col) in enumerate((("Start", "CmdStart", "2E7D32"), ("Stop", "CmdStop", "C62828"),
                                   ("Changeover", "CmdChangeover", "1565C0"), ("Reset", "CmdReset", "757575"))):
    add(S, f"Mark{n}", "Rect", 8 + 198 * i, 394, 8, 42, style=f"bg={col}")
    add(S, f"Btn{n}", "Button", 16 + 198 * i, 394, 182, 42, n, f"DB_Hmi.{tag}",
        event=("Click: AlarmViewAcknowledgeAlarm Alarm view_1; SetBit" if n == "Reset" else "Click: SetBit"),
        style="b;s=12")

# ---------------------------------------------------------------- Pompa
S = "Pompa"
frame(S, S, "RUNNING", "2")
for u, d, m in (("A", 0, "green"), ("B", 396, "red")):
    p, run = f"DB_Pumps.{u}", m == "green"
    add(S, f"Box{u}", "Rect", 8 + d, 42, 388, 394, style="bg=E3E5E7;line")
    add(S, f"Name{u}", "Text", 16 + d, 47, 80, 20, f"P-101{u}", style="b;s=12;bg=E3E5E7")
    add(S, f"Duty{u}", "Sym", 100 + d, 47, 90, 20, f"TL_Duty{u}", "DB_Station.DutyB",
        mock="Duty" if run else "Standby", style="s=10;bg=E3E5E7")
    pump(S, u, 20 + d, 72, 110, 79, 14 + d, 154, 122, 17, m)
    for i, (n, lab, fmt, tag, mock) in enumerate((
            ("Act", "Kecepatan aktual", "999.9 %", "SpeedAct", "88,0 %" if run else "0,0 %"),
            ("Ref", "Setpoint kecepatan", "999.9 %", "SpeedRef", "88,0 %" if run else "0,0 %"),
            ("Hrs", "Jam operasi total", "999999 h", "HoursTotal", "1520 h" if run else "1488 h"),
            ("Svc", "Jam sejak servis", "999999 h", "HoursService", "320 h" if run else "288 h"))):
        add(S, f"Lbl{n}{u}", "Text", 150 + d, 74 + 25 * i, 130, 20, lab, style="s=9;bg=E3E5E7")
        add(S, f"{n}{u}", "IO", 284 + d, 72 + 25 * i, 104, 22, fmt, f"{p}.{tag}", mock=mock,
            style="b;s=10;a=r;bg=FFFFFF")
    add(S, f"LblMode{u}", "Text", 16 + d, 176, 120, 15, "Mode", style="b;s=9;bg=E3E5E7")
    for i, (n, lab) in enumerate((("Auto", "Auto"), ("Man", "Manual"), ("Oos", "Out of Service"))):
        add(S, f"Mode{n}{u}", "Button", 16 + 125 * i + d, 193, 121, 40, lab, f"DB_Hmi.Mode{u}",
            f"Latar biru jika nilai = {i + 1}", f"Click: SetTag = {i + 1}",
            style="b;s=10;" + ("bg=1565C0;fg=FFFFFF" if i == 0 else ""))
    add(S, f"LblMan{u}", "Text", 16 + d, 246, 190, 20, "Kecepatan manual (50-100 %)", style="s=9;bg=E3E5E7")
    add(S, f"ManSp{u}", "IOin", 284 + d, 238, 104, 34, "999.9 %", f"DB_Hmi.ManSpeed{u}",
        event="Batas tag HMI: 50 dan 100", mock="88,0 %", style="b;s=11;a=r;bg=FFFFFF")
    add(S, f"ManHint{u}", "Text", 16 + d, 278, 372, 40, "Start dan Stop manual muncul di mode Manual",
        f"{p}.ModeManual", "Terlihat jika 0", style="s=9;a=c;bg=E3E5E7;fg=505050")
    for i, n in enumerate(("Start", "Stop")):
        add(S, f"Man{n}{u}", "Button", 16 + 190 * i + d, 278, 182, 40, f"{n} manual", f"DB_Hmi.Man{n}{u}",
            None, "Click: SetBit", mock="hide", style="b;s=10")
        rows[-1]["animation"] = f"Terlihat jika {p}.ModeManual = 1"
    add(S, f"LblDiag{u}", "Text", 16 + d, 324, 180, 16, "Diagnosa", style="b;s=9;bg=E3E5E7")
    diag = (("FltVfd", "VFD"), ("FltStart", "Start"), ("FltDev", "Deviasi kecepatan"),
            ("FltBreaker", "Breaker"), ("FltComm", "Komunikasi"))
    for i, (t, lab) in enumerate(diag):
        bad = t == "FltVfd" and not run
        add(S, f"{t}{u}", "Sym", 16 + d, 341 + 18 * i, 180, 17, f"TL_{t}", f"{p}.{t}",
            "Latar: 1 merah, 0 abu-abu", mock=f"{lab}: {'FAULT' if bad else 'OK'}",
            style="s=9;" + ("bg=C62828;fg=FFFFFF" if bad else "bg=E3E5E7"))
    add(S, f"Inh{u}", "Sym", 206 + d, 341, 182, 17, "TL_Inhibited", f"{p}.Inhibited",
        "Latar: 1 kuning, 0 abu-abu", mock="Switch-on inhibited: tidak", style="s=9;bg=E3E5E7")
    add(S, f"Ilk{u}", "Sym", 206 + d, 359, 182, 17, "TL_Interlock", "DB_Station.Interlock",
        "Latar: 1 kuning, 0 abu-abu", mock="Interlock stasiun: tidak", style="s=9;bg=E3E5E7")
    add(S, f"BtnSvc{u}", "Button", 206 + d, 392, 182, 38, "Nolkan jam servis", f"DB_Hmi.ServiceReset{u}",
        event="Click: SetBit", style="s=10")

# ---------------------------------------------------------------- Alarm
S = "Alarm"
frame(S, S, "FAULT", "4")
add(S, "Alarm view_1", "AlarmView", 8, 56, 784, 330, "Alarm aktif. Kolom: kelas, waktu, tanggal, status, alarm")
add(S, "BtnAck", "Button", 8, 394, 256, 42, "Acknowledge", "DB_Hmi.CmdAck",
    event="Click: SetBit; AlarmViewAcknowledgeAlarm Alarm view_1", style="b;s=12")
add(S, "Horn", "Sym", 280, 394, 200, 42, "TL_Horn", "DB_IO.Horn", "Latar: 1 merah, 0 abu-abu",
    mock="Sirine: BUNYI", style="b;s=11;a=c;bg=C62828;fg=FFFFFF")
add(S, "HintReset", "Text", 496, 394, 296, 42, "Reset alarm ada di layar Overview", style="s=9;a=r")


# ================================================================ pemeriksaan
def scl_tags():
    """Nama lengkap -> tipe untuk semua anggota DB, termasuk anggota UDT."""
    text = "\n".join(re.sub(r"//.*", "", p.read_text(encoding="utf-8-sig"))
                     for p in sorted((ROOT / "plc/scl").glob("0[134]*.scl")))
    member = re.compile(r'^\s*(\w+)\s*:\s*"?(\w+)"?', re.M)
    udt = {n: member.findall(b) for n, b in
           re.findall(r'TYPE\s+"(\w+)".*?STRUCT(.*?)END_STRUCT', text, re.S)}
    out = {}
    for db, body in re.findall(r'DATA_BLOCK\s+"(\w+)"(.*?)BEGIN', text, re.S):
        for block in re.findall(r"VAR(?:\s+RETAIN)?\s*\n(.*?)END_VAR", body, re.S):
            for n, t in member.findall(block):
                if t in udt:
                    out.update({f"{db}.{n}.{m}": mt for m, mt in udt[t]})
                else:
                    out[f"{db}.{n}"] = t
    return out


def main():
    err = []
    tags = scl_tags()
    used = {}
    for r in rows:
        r["animation"] = r["animation"] or ""
        where = f"{r['screen']}.{r['name']}"
        if r["x"] < 0 or r["y"] < 0 or r["x"] + r["w"] > W or r["y"] + r["h"] > H:
            err.append(f"{where}: keluar layar")
        if r["type"] in ("Button", "IOin") and r["h"] < MIN_TOUCH:
            err.append(f"{where}: terlalu kecil untuk disentuh")
        found = [t for t in re.split(r";\s*", r["tag"]) if t]
        found += re.findall(r"DB_\w+(?:\.\w+)+", r["animation"])
        for t in found:
            if t not in tags:
                err.append(f"{where}: tag {t} tidak ada di DB")
            used.setdefault(t, set()).add(r["screen"])
            if r["type"] in ("Button", "IOin") and not t.startswith("DB_Hmi.") and t in r["tag"]:
                err.append(f"{where}: menulis ke {t}, bukan DB_Hmi")
    for s in dict.fromkeys(r["screen"] for r in rows):
        names = [r["name"] for r in rows if r["screen"] == s]
        if len(names) != len(set(names)):
            err.append(f"{s}: nama objek ganda")
        n, nt = len(names), sum(s in v for v in used.values())
        print(f"{s:9s} {n:3d} objek (batas {MAX_OBJECTS}), {nt:2d} tag (batas {MAX_TAGS})")
        if n > MAX_OBJECTS or nt > MAX_TAGS:
            err.append(f"{s}: melewati batas panel")
        # objek sentuh tidak boleh saling menindih
        t = [r for r in rows if r["screen"] == s and r["type"] in ("Button", "IOin")]
        for i, a in enumerate(t):
            for b in t[i + 1:]:
                if (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
                        and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]):
                    err.append(f"{s}: {a['name']} menindih {b['name']}")
    # semua perintah harus punya objek
    for t in tags:
        if t.startswith("DB_Hmi.") and t not in used:
            err.append(f"{t} belum dipakai di layar mana pun")
    # alarm
    scl = (ROOT / "plc/scl/04_Data_Alarm.scl").read_text(encoding="utf-8-sig")
    bits = {}
    for w in ("1", "2"):
        body = re.search(rf'"UDT_AlarmWord{w}".*?STRUCT(.*?)END_STRUCT', scl, re.S)[1]
        for i, n in enumerate(re.findall(r"^\s*(\w+)\s*:\s*Bool", body, re.M)):
            bits[n] = (f"Word{w}", i)
    with open(ROOT / "docs/04_Alarm_List.csv", encoding="utf-8-sig", newline="") as f:
        alarms = list(csv.DictReader(f))
    for a in alarms:
        if bits[a["id"]] != (a["word"], int(a["bit"])):
            err.append(f"{a['id']}: bit tidak cocok dengan SCL")
        if len(f"{a['id']} {a['text']}") > MAX_ALARM_TEXT:
            err.append(f"{a['id']}: teks terlalu panjang")
        used.setdefault(a["trigger_tag"], set()).add("Discrete alarm")
    print(f"{len(alarms)} alarm, teks terpanjang "
          f"{max(len(a['id'] + ' ' + a['text']) for a in alarms)} karakter (batas {MAX_ALARM_TEXT})")

    if err:                     # CSV tidak ditulis kalau ada kesalahan
        print("\n".join(err))
        return True
    with open(ROOT / "docs/05_HMI_Objects.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    fast = re.compile(r"State$|Running$|Fault$|Rejected$|ChgActive$|Word[12]$|Horn$|Mode[AB]$|ModeManual$")
    limit = {"DB_Hmi.PressSp": ("3.5", "4.5"), "DB_Hmi.ManSpeedA": ("50", "100"), "DB_Hmi.ManSpeedB": ("50", "100")}
    with open(ROOT / "docs/05_HMI_Tags.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hmi_tag", "plc_tag", "data_type", "access", "acquisition", "min", "max", "used_in"])
        for t in sorted(used):
            w.writerow([t.replace(".", "_"), t, tags[t], "Baca/tulis" if t.startswith("DB_Hmi.") else "Baca",
                        "500 ms" if fast.search(t) else "1 s", *limit.get(t, ("", "")), "; ".join(sorted(used[t]))])
    print(f"{len(used)} tag HMI (batas 800)")
    print("SEMUA COCOK")
    return False


if __name__ == "__main__":
    sys.exit(main())
