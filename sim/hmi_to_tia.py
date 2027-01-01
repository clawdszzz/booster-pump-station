"""Mengubah tabel HMI di docs/ menjadi file impor WinCC Basic V20 (Openness).

Pakai : python sim/hmi_to_tia.py <folder keluaran>
Lalu  : impor tag table, text list, grafis, dan layar lewat Openness (Import dari ImportOptions)
Sumber: docs/05_HMI_Tags.csv dan docs/05_HMI_Objects.csv (keduanya dari sim/hmi_layout.py)

File hasilnya sementara dan tidak perlu disimpan di repo.
Hanya untuk pembuatan pertama. Mengimpor ulang layar menghapus tren dan daftar alarm,
jadi perubahan berikutnya dikerjakan di editor TIA.
alarms.xlsx diimpor dari editor HMI alarms, bukan lewat Openness.
Tidak bisa diimpor, jadi dibuat di editor TIA:
tren, daftar alarm, ikon alarm, batas nilai tag, kelas alarm, dan event AlarmViewAcknowledgeAlarm.
"""
import csv
import re
import sys
import zipfile
from itertools import count
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
GFX_ZIP = Path(r"C:\Program Files\Siemens\Automation\Portal V20\Lib\Graphics\Graphics_All.zip")
LANG = "en-US"                      # satu-satunya bahasa di project
SCREEN_BG = "D4D6D8"
HEAD = '<?xml version="1.0" encoding="utf-8"?>\n<Document>\n<Engineering version="V20" />\n'
MANUAL = ("Trend", "AlarmView", "AlarmInd")

BIT_LISTS = {
    "TL_DutyA": ("Duty", "Standby"), "TL_DutyB": ("Standby", "Duty"),
    "TL_PermAlarm": "Tidak ada alarm kritis: |KURANG|OK", "TL_PermEStop": "E-stop sehat: |KURANG|OK",
    "TL_PermLocalStop": "Tombol stop panel lepas: |KURANG|OK", "TL_PermLevel": "Level di atas 0,6 m: |KURANG|OK",
    "TL_PermPump": "Ada pompa tersedia: |KURANG|OK", "TL_StbyAvail": "Pompa standby siap: |KURANG|OK",
    "TL_FltVfd": "VFD: |OK|FAULT", "TL_FltStart": "Start: |OK|FAULT",
    "TL_FltDev": "Deviasi kecepatan: |OK|FAULT", "TL_FltBreaker": "Breaker: |OK|TERBUKA",
    "TL_FltComm": "Komunikasi: |OK|PUTUS", "TL_Inhibited": "Switch-on inhibited: |tidak|ya",
    "TL_Interlock": "Interlock stasiun: |tidak|AKTIF", "TL_Horn": "Sirine: |mati|BUNYI"}
STATES = {0: "STOPPED", 10: "STARTING", 20: "RUNNING", 30: "TAKEOVER", 90: "FAULT"}

GREY, RED, YELLOW, WHITE, BLACK = "E3E5E7", "C62828", "FFD84D", "FFFFFF", "202020"
RANGES = {                          # teks animasi di CSV -> [(nilai, latar, huruf)]
    "Latar: 90 merah, 30 kuning, selain itu abu-abu gelap": [(90, RED, WHITE), (30, YELLOW, BLACK)],
    "Latar: 0 kuning, 1 abu-abu": [(0, YELLOW, BLACK), (1, "EDEEEF", BLACK)],
    "Latar: 1 merah, 0 abu-abu": [(1, RED, WHITE), (0, GREY, BLACK)],
    "Latar: 1 kuning, 0 abu-abu": [(1, YELLOW, BLACK), (0, GREY, BLACK)],
    **{f"Latar biru jika nilai = {n}": [(n, "1565C0", WHITE)] for n in (1, 2, 3)}}


def rgb(h):
    return ", ".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def hmi(tag):
    return tag.replace(".", "_")


def graphic_name(path):
    return "BP_" + Path(path).stem


class Xml:
    """Pembuat XML dengan ID berurutan (heksadesimal). Anak ditulis sebagai fungsi."""

    def __init__(self):
        self.ids = count(0)

    def node(self, tag, comp=None, attrs=None, links=None, children=()):
        s = f'<{tag} ID="{next(self.ids):X}"' + (f' CompositionName="{comp}"' if comp else "") + ">"
        if attrs:
            s += "<AttributeList>"
            for k, v in attrs.items():
                k0 = k.split()[0]       # "Value Type=..." -> penutup "Value"
                s += f"<{k}>{v}</{k0}>" if v != "" else f"<{k} />"
            s += "</AttributeList>"
        if links:
            s += "<LinkList>"
            for k, v in links.items():
                s += (f'<{k} TargetID="{v}" />' if v.startswith("#")
                      else f'<{k} TargetID="@OpenLink"><Name>{escape(v)}</Name></{k}>')
            s += "</LinkList>"
        kids = "".join(c() for c in children)
        return s + (f"<ObjectList>{kids}</ObjectList>" if kids else "") + f"</{tag}>"

    def n(self, *a, **k):
        return lambda: self.node(*a, **k)

    def text(self, comp, value):
        body = f"<body><p>{escape(value)}</p></body>" if value else ""
        return self.n("MultilingualText", comp, children=[
            self.n("MultilingualTextItem", "Items", {"Culture": LANG, "Text": body})])

    def font(self, style):
        size = max(9, round(float(style.get("s", 9)) * 96 / 72))    # pt -> piksel
        return self.n("Hmi.Globalization.MultiLingualFont", "Font", children=[
            self.n("Hmi.Globalization.FontItem", "Items",
                   {"Culture": LANG, "FontFamily": "Tahoma", "FontSize": size,
                    "FontStyle": "Bold" if "b" in style else "Regular"})])

    def trigger(self, comp, tag):
        return self.n("Hmi.Dynamic.TagElementTrigger", comp, None, {"Tag": hmi(tag)})

    def value(self, tag):
        return self.n("Hmi.Screen.Property", "Properties", {"Name": "ProcessValue"}, children=[
            self.n("Hmi.Dynamic.TagConnectionDynamic", "Dynamic", {"Indirect": "false"}, {"Tag": hmi(tag)})])

    def animation(self, o):
        a = o["animation"]
        if not a:
            return []
        if a in RANGES:
            return [self.n("Hmi.Dynamic.RangeAppearanceAnimation", "Animations",
                           {"Name": "RangeAppearanceAnimation"}, children=[
                               self.trigger("RangeTag", o["tag"]),
                               *(self.n("Hmi.Dynamic.Range", "RangeValues",
                                        {"BackColor": rgb(bg), "FlashingType": "No", "ForeColor": rgb(fg),
                                         "LowerLimit": v, "UpperLimit": v}) for v, bg, fg in sorted(RANGES[a]))])]
        m = re.fullmatch(r"Terlihat jika (?:(DB_[\w.]+) = )?([01])", a)
        if not m:
            raise ValueError(f"animasi tidak dikenal: {a}")
        return [self.n("Hmi.Dynamic.VisibilityAnimation", "Animations",
                       {"Name": "VisibilityAnimation", "RangeEnd": m[2], "RangeStart": m[2], "Visible": "true"},
                       children=[self.trigger("VisibilityTag", m[1] or o["tag"])])]

    def events(self, o):
        def func(name, *params):
            return self.n("Hmi.Event.FunctionListEntry", "FunctionListEntries",
                          {"Name": name, "Type": "SystemFunction"}, children=[
                              self.n("Hmi.Event.FunctionListEntryParameter", "Parameters", at, ln)
                              for at, ln in params])
        out = []
        for e in o["event"].removeprefix("Click: ").split("; "):
            if e == "SetBit":
                out.append(func("SetBit", ({"Name": "Tag"}, {"Value": hmi(o["tag"])})))
            elif e.startswith("SetTag = "):
                out.append(func("SetTag", ({"Name": "Tag"}, {"Value": hmi(o["tag"])}),
                                ({"Name": "Value", 'Value Type="System.Double"': e[9:]}, None)))
            elif e.startswith("ActivateScreen "):
                s = e[15:]
                out.append(func("ActivateScreen",
                                ({"Name": "Screen name"}, {"Value": "#0" if s == o["screen"] else s}),
                                ({"Name": "Object number", 'Value Type="System.Int32"': 0}, None)))
        return [self.n("Hmi.Event.Event", "Events", {"Name": "Click"}, children=[
            self.n("Hmi.Event.FunctionListEventHandler", "EventHandler", children=out)])] if out else []

    def item(self, o, tab):
        """Satu objek layar."""
        st = dict((p.split("=") + [""])[:2] for p in o["style"].split(";") if p)
        t, name = o["type"], o["name"]
        box = {"Height": o["h"], "Left": o["x"], "ObjectName": name, "Top": o["y"], "Width": o["w"]}
        fg = rgb(st.get("fg", BLACK))
        align = {"c": "Center", "r": "Right"}.get(st.get("a"), "Left")
        anim = self.animation(o)

        def make(kind, attrs, links=None, children=()):
            a = {**attrs, **box}
            if kind != "GraphicView":       # GraphicView tidak punya atribut ini
                a["UseDesignColorSchema"] = "false"
            return self.n(f"Hmi.Screen.{kind}", "ScreenItems", dict(sorted(a.items())), links, children)
        field = {"BackFillStyle": "Solid", "BottomMargin": 0, "CornerRadius": 0, "EdgeStyle": "Solid",
                 "FitToLargest": "false", "ForeColor": fg, "HorizontalAlignment": align, "LeftMargin": 3,
                 "RightMargin": 3, "TopMargin": 0, "VerticalAlignment": "Middle", "BorderColor": rgb("7A7F85"),
                 "BorderBackColor": rgb("7A7F85"), "BorderWidth": 0, "BackColor": rgb(st.get("bg", SCREEN_BG))}
        if t == "Rect":
            return make("Rectangle", {"BackColor": rgb(st["bg"]), "BackFillStyle": "Solid",
                                      "BorderColor": rgb("7A7F85"), "BorderWidth": 1 if "line" in st else 0,
                                      "RoundCornerHeight": 0, "RoundCornerWidth": 0}, None, anim)
        if t == "Text":
            return make("TextField", {**field, "BackFillStyle": "Solid" if "bg" in st else "Transparent"},
                        None, [*anim, self.font(st), self.text("Text", o["content"])])
        if t in ("IO", "IOin"):
            pat, unit = o["content"].split(" ", 1)
            return make("IOField", {**field, "BorderWidth": 1, "DataFormat": "Decimal", "FormatPattern": pat,
                                    "Mode": "InOutput" if t == "IOin" else "Output", "Unit": " " + unit,
                                    "TabIndex": tab if t == "IOin" else -1},
                        None, [*anim, self.font(st), self.value(o["tag"])])
        if t == "Sym":
            return make("SymbolicIOField", {**field, "Mode": "Output", "ShowDropDownButton": "false",
                                            "TabIndex": -1},
                        {"TextList": o["content"]}, [*anim, self.font(st), self.value(o["tag"])])
        if t == "Clock":
            return make("DateTimeField", {**field, "DisplaySystemTime": "true", "Mode": "Output",
                                          "ShowDate": "true", "ShowTime": "true", "TabIndex": -1},
                        None, [self.font(st)])
        if t == "Graphic":
            return make("GraphicView", {"AutoSizing": "StretchPicture", "BackFillStyle": "Transparent",
                                        "BorderWidth": 0}, {"Picture": graphic_name(o["content"])}, anim)
        if t == "Bar":
            return make("Bar", {"BackColor": rgb("30353A"), "BarBackColor": rgb("30353A"), "BarOrientation": "Up",
                                "BorderWidth": 1, "BorderColor": rgb("7A7F85"), "BorderBackColor": rgb("7A7F85"),
                                "CornerRadius": 0, "EdgeStyle": "Solid", "ForeColor": rgb("29B6F6"),
                                "MaximumValue": 3, "MinimumValue": 0, "RangeNormalColor": rgb("29B6F6"),
                                "ShowLimitLines": "false", "ShowLimitMarkers": "false",
                                "ShowLimitRanges": "false", "ShowScale": "false", "ShowTickLabels": "false"},
                        None, [self.value(o["tag"])])
        if t == "Button":
            # Tombol mode: warna biru hanya dari animasi, jadi warna dasarnya selalu abu-abu.
            bg, fg = ("C4C7CB", BLACK) if o["animation"] in RANGES else (st.get("bg", "C4C7CB"), st.get("fg", BLACK))
            return make("Button", {"BackColor": rgb(bg), "BackFillStyle": "Solid", "BorderColor": rgb("7A7F85"),
                                   "BorderBackColor": rgb("7A7F85"), "BorderWidth": 1, "ForeColor": rgb(fg),
                                   "HorizontalAlignment": "Center", "VerticalAlignment": "Middle", "Mode": "Text",
                                   "TabIndex": tab},
                        None, [*anim, *self.events(o), self.font(st), self.text("TextOff", o["content"]),
                               self.text("TextOn", o["content"])])
        raise ValueError(f"jenis objek tidak dikenal: {t}")

    def layer(self, objs):
        items = [self.item(o, i + 1) for i, o in enumerate(objs)]
        return self.n("Hmi.Screen.ScreenLayer", "Layers", {"Index": 0, "Name": "", "VisibleES": "true"},
                      children=items)


def screen_xml(name, number, objs):
    x = Xml()
    return HEAD + x.node("Hmi.Screen.Screen", None,
                         {"ActiveLayer": 0, "BackColor": rgb(SCREEN_BG), "GridColor": "0, 0, 0", "Height": 480,
                          "Name": name, "Number": number, "Visible": "true", "Width": 800},
                         {"Template": "Template_1"}, [x.layer(objs)]) + "</Document>"


def template_xml(objs):
    x = Xml()
    return HEAD + x.node("Hmi.Screen.ScreenTemplate", None,
                         {"ActiveLayer": 0, "BackColor": rgb(SCREEN_BG), "GridColor": "0, 0, 0", "Height": 480,
                          "Name": "Template_1", "SetTabOrderInFront": "true", "Width": 800},
                         None, [x.layer(objs)]) + "</Document>"


def tags_xml(rows):
    x = Xml()
    spec = {"Bool": ("Binary", 1, "Bool"), "Int": ("Binary", 2, "Int"), "Word": ("Binary", 2, "UInt"),
            "DInt": ("Binary", 4, "DInt"), "Real": ("IEEE754Float", 4, "Real")}

    def tag(r):
        code, n, typ = spec[r["data_type"]]
        return x.n("Hmi.Tag.Tag", "Tags",
                   {"AcquisitionTriggerMode": "Visible", "AddressAccessMode": "Symbolic", "Coding": code,
                    "Length": n, "Name": r["hmi_tag"]},
                   {"AcquisitionCycle": r["acquisition"], "Connection": "HMI_Connection_1",
                    "ControllerTag": r["plc_tag"], "DataType": r["data_type"], "HmiDataType": typ})
    return HEAD + x.node("Hmi.Tag.TagTable", None, {"Name": "BoosterPump"},
                         children=[tag(r) for r in rows]) + "</Document>"


def textlist_xml(name, kind, entries):
    x = Xml()
    return HEAD + x.node("Hmi.TextGraphicList.TextList", None, {"ListRange": kind, "Name": name}, children=[
        x.n("Hmi.TextGraphicList.TextListEntry", "Entries",
            {"DefaultEntry": "false", "EntryType": "SingleValue", "From": v, "To": v},
            children=[x.text("Text", t)]) for v, t in entries]) + "</Document>"


def graphic_xml(name, file):
    return HEAD + Xml().node("Hmi.Globalization.MultiLingualGraphic", None,
                             {"DefaultDithering": "false", 'DefaultImageStream external="path"': file,
                              "DefaultSmoothness": "false", "Name": name}) + "</Document>"


def alarms_xlsx(path, rows):
    """Format ekspor/impor editor HMI alarms (sheet DiscreteAlarms). Ditulis tanpa pustaka tambahan.

    Kritis dan Tinggi masuk satu alarm group, supaya satu acknowledge berlaku untuk semuanya.
    """
    none = "<No value>"
    head = ["ID", "Name", f"Alarm text [{LANG}], Alarm text", "FieldInfo [Alarm text]", "Class", "Trigger tag",
            "Trigger bit", "Acknowledgement tag", "Acknowledgement bit", "PLC acknowledgement tag",
            "PLC acknowledgement bit", "Group", "Report", f"Info text [{LANG}], Info text"]
    table = [head] + [
        [i, r["id"], f"{r['id']} {r['text']}", "", r["priority"], hmi(r["trigger_tag"]), int(r["bit"]), none, 0,
         none, 0, "Alarm_group_1" if r["priority"] in ("Kritis", "Tinggi") else none, "True", none]
        for i, r in enumerate(rows, 1)]
    strings, xml = [], ""
    for n, row in enumerate(table, 1):
        xml += f'<x:row r="{n}">'
        for col, v in zip("ABCDEFGHIJKLMN", row):
            t = "n"
            if isinstance(v, str):
                if v not in strings:
                    strings.append(v)
                t, v = "s", strings.index(v)
            xml += f'<x:c r="{col}{n}" s="0" t="{t}"><x:v>{v}</x:v></x:c>'
        xml += "</x:row>"
    decl = '<?xml version="1.0" encoding="utf-8"?>'
    ns = 'xmlns:x="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    ct = "application/vnd.openxmlformats-officedocument"
    parts = {
        "[Content_Types].xml": f'{decl}<Types xmlns="{pkg}/content-types">'
        f'<Default Extension="xml" ContentType="{ct}.spreadsheetml.sheet.main+xml" />'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />'
        f'<Override PartName="/xl/styles.xml" ContentType="{ct}.spreadsheetml.styles+xml" />'
        f'<Override PartName="/docProps/custom.xml" ContentType="{ct}.custom-properties+xml" />'
        f'<Override PartName="/xl/worksheets/sheet.xml" ContentType="{ct}.spreadsheetml.worksheet+xml" />'
        f'<Override PartName="/xl/sharedStrings.xml" ContentType="{ct}.spreadsheetml.sharedStrings+xml" /></Types>',
        "_rels/.rels": f'{decl}<Relationships xmlns="{pkg}/relationships">'
        f'<Relationship Type="{rel}/officeDocument" Target="/xl/workbook.xml" Id="R1" />'
        f'<Relationship Type="{rel}/custom-properties" Target="/docProps/custom.xml" Id="R2" /></Relationships>',
        "docProps/custom.xml": f'{decl}<op:Properties '
        'xmlns:op="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties">'
        '<op:property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="TIA_Version">'
        '<vt:lpwstr xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">1.1</vt:lpwstr>'
        "</op:property></op:Properties>",
        "xl/workbook.xml": f'{decl}<x:workbook {ns}><x:sheets><x:sheet name="DiscreteAlarms" sheetId="1" r:id="R1" '
        f'xmlns:r="{rel}" /></x:sheets></x:workbook>',
        "xl/_rels/workbook.xml.rels": f'{decl}<Relationships xmlns="{pkg}/relationships">'
        f'<Relationship Type="{rel}/worksheet" Target="/xl/worksheets/sheet.xml" Id="R1" />'
        f'<Relationship Type="{rel}/styles" Target="/xl/styles.xml" Id="R2" />'
        f'<Relationship Type="{rel}/sharedStrings" Target="/xl/sharedStrings.xml" Id="R3" /></Relationships>',
        "xl/styles.xml": f'{decl}<x:styleSheet {ns}><x:fonts count="1"><x:font><x:sz val="11" />'
        '<x:name val="Calibri" /></x:font></x:fonts><x:fills count="1"><x:fill><x:patternFill patternType="none" />'
        '</x:fill></x:fills><x:borders count="1"><x:border /></x:borders><x:cellStyleXfs count="1">'
        '<x:xf numFmtId="0" fontId="0" fillId="0" borderId="0" /></x:cellStyleXfs><x:cellXfs count="1">'
        '<x:xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" /></x:cellXfs></x:styleSheet>',
        "xl/worksheets/sheet.xml": f"{decl}<x:worksheet {ns}><x:sheetData>{xml}</x:sheetData></x:worksheet>",
        "xl/sharedStrings.xml": f'{decl}<x:sst uniqueCount="{len(strings)}" {ns}>' + "".join(
            f'<x:si><x:t xml:space="preserve">{escape(v)}</x:t></x:si>' for v in strings) + "</x:sst>"}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, v in parts.items():
            z.writestr(n, v)


def read(name):
    with open(ROOT / "docs" / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    out = Path(sys.argv[1])
    for d in ("graphics", "textlists", "blank", "screens"):
        (out / d).mkdir(parents=True, exist_ok=True)

    def write(rel, text):
        (out / rel).write_text(text, encoding="utf-8")
    objs = read("05_HMI_Objects.csv")
    write("tags.xml", tags_xml(read("05_HMI_Tags.csv")))
    write("textlists/TL_State.xml", textlist_xml("TL_State", "Decimal", [(v, f"State: {t}") for v, t in STATES.items()]))
    for n, v in BIT_LISTS.items():
        if isinstance(v, str):
            pre, off, on = v.split("|")
            v = (pre + off, pre + on)
        write(f"textlists/{n}.xml", textlist_xml(n, "Bit", enumerate(v)))
    lists = {"TL_State", *BIT_LISTS}
    alarms_xlsx(out / "alarms.xlsx", read("04_Alarm_List.csv"))
    missing = {o["content"] for o in objs if o["type"] == "Sym"} ^ lists
    if missing:
        sys.exit(f"text list tidak cocok dengan tabel objek: {missing}")
    with zipfile.ZipFile(GFX_ZIP) as z:
        for g in sorted({o["content"] for o in objs if o["type"] == "Graphic"}):
            n = graphic_name(g)
            (out / "graphics" / f"{n}.emf").write_bytes(z.read(f"Equipment/Automation [EMF]/{g}"))
            write(f"graphics/{n}.xml", graphic_xml(n, f"{n}.emf"))
    auto = [o for o in objs if o["type"] not in MANUAL]
    write("template.xml", template_xml([o for o in auto if o["screen"] == "Overview" and o["name"].startswith("Hdr")]))
    for i, s in enumerate(dict.fromkeys(o["screen"] for o in objs)):
        write(f"blank/{s}.xml", screen_xml(s, 10 + i, []))
        own = [o for o in auto if o["screen"] == s and not o["name"].startswith("Hdr")]
        write(f"screens/{s}.xml", screen_xml(s, 10 + i, own))
        print(f"{s:9s} {len(own)} objek impor, manual: "
              + (", ".join(o["name"] for o in objs if o["screen"] == s and o["type"] in MANUAL) or "-"))


if __name__ == "__main__":
    main()
