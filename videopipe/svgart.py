"""Gambar adegan kartun vektor (SVG 1080x1920) dari satu rencana `illustrate.py`.

Murni deterministik: rencana (setting, props, cast[pose/expr/x], light, camera) + nama tokoh menjadi markup SVG. Tidak ada
gambar raster dan tidak ada AI di sini, jadi hasil untuk rencana yang sama selalu sama.

Komposisi 9:16: langit/dinding gelap di dua pertiga atas (tempat caption), lantai/tanah di y=1490, tokoh berdiri di
baseline 1790. Cahaya utama dari `light` sebagai gradien radial + rim light tipis pada tokoh.
"""
import random

W, H = 1080, 1920
FLOOR, BASE = 1490, 1790
INK = "#0A0D12"

PAL = {
    "wall": "#111823", "wall2": "#0D131C", "floor": "#0B1017", "line": "#1C2530",
    "skin": "#B99A80", "hair": "#191A21", "jacket": "#2B3340", "jacket2": "#3A2E2B",
    "accent": "#D08B5B", "glass": "#7E93A8", "cold": "#6C86A8", "warm": "#E0A46A",
    "leaf": "#16211F", "stone": "#1A222C", "moon": "#9FB0C4",
}
LIGHT_COLOR = {"lampu_meja": "#E0A46A", "jendela_hujan": "#7C99BF", "bulan": "#9FB0C4", "api_lilin": "#E8A85F",
               "layar_ponsel": "#BFD3E6", "neon_jalan": "#C86FA8", "senja": "#E39A63", "lampu_jalan": "#E0A46A",
               "gelap": "#3A4655"}
LIGHT_POS = {"lampu_meja": (0.78, 0.70), "jendela_hujan": (0.22, 0.42), "bulan": (0.70, 0.20), "api_lilin": (0.5, 0.74),
             "layar_ponsel": (0.5, 0.72), "neon_jalan": (0.30, 0.36), "senja": (0.62, 0.52), "lampu_jalan": (0.26, 0.34),
             "gelap": (0.5, 0.3)}
ROOM = {"kamar_malam", "kamar_siang", "ruang_tamu", "dapur", "beranda", "lorong_rumah"}
STREET = {"jalan_kota_malam", "jalan_kota_siang", "halte_bus", "warung_malam", "dalam_mobil"}
NATURE = {"pantai_senja", "hutan_berkabut", "bukit_bintang", "taman_hujan", "pemakaman_senja", "atap_rumah"}
TECH = {"pabrik_chip", "ruang_server", "kantor_korporat", "pelabuhan_kontainer"}

POSTURE = {"berdiri_membelakang": "stand", "duduk_membelakang": "sit", "duduk_menunduk": "sit_hunch",
           "duduk_memeluk_lutut": "curl", "duduk_menulis": "write", "menatap_jendela": "stand",
           "memegang_ponsel": "hold", "berjalan": "walk", "berlari": "run", "memeluk": "hug",
           "mengulurkan_tangan": "reach", "berbaring": "lie"}
BODY_H = {"stand": 470, "sit": 330, "sit_hunch": 300, "curl": 250, "write": 320, "walk": 465, "run": 450,
          "hug": 460, "reach": 480, "lie": 210}
HANDHELD = {"ponsel", "cangkir_kopi", "buku_harian", "foto_lama", "surat", "lilin", "gelas", "kotak_musik"}
LOOKS = [{"hair": "#191A21", "jacket": "#2B3340", "arm": "#3A4553", "skin": "#B99A80", "height": 1.0, "long": False},
         {"hair": "#241A1C", "jacket": "#3A2E2B", "arm": "#4A3C36", "skin": "#C4A489", "height": 0.97, "long": True},
         {"hair": "#1B2027", "jacket": "#2F3A3C", "arm": "#3D4A4C", "skin": "#AE9078", "height": 1.03, "long": False}]


def esc(t: str) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def cast_look(ids: list[str]) -> dict:
    """Gaya tokoh stabil per nama (tanpa berkas kit): urutan kemunculan menentukan rambut, jaket, tinggi."""
    out = {}
    base = 0
    for n, cid in enumerate(ids):
        out[cid] = dict(LOOKS[n % len(LOOKS)], base=base + n)
    return out


# --- latar ----------------------------------------------------------------------------------------------------------
def _grad(gid, top, bottom, y2=0.62) -> str:
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{top}"/><stop offset="{y2}" stop-color="{bottom}"/></linearGradient>')


def _sky(top="#0B1220", bottom="#1A2433") -> str:
    return f'<rect width="{W}" height="{H}" fill="url(#sky)"/>'


def _stars(rnd, n=40, y0=120, y1=760) -> str:
    return "".join(f'<circle cx="{rnd.uniform(60, W - 60):.0f}" cy="{rnd.uniform(y0, y1):.0f}" '
                   f'r="{rnd.uniform(1.2, 2.8):.1f}" fill="#C9D6E4" opacity="{rnd.uniform(0.18, 0.6):.2f}"/>' for _ in range(n))


def _moon(x=760, y=330, r=70, col="#9FB0C4") -> str:
    return (f'<circle cx="{x}" cy="{y}" r="{r * 2.6:.0f}" fill="url(#glow)" opacity="0.30"/>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}" opacity="0.85"/>')


def _hills(rnd, y=FLOOR - 40, col="#131B26", n=3, amp=70) -> str:
    out = []
    for k in range(n):
        yy = y - k * 60
        pts = [f"{x},{(yy - abs(((x * (k + 3)) % 520) - 260) * amp / 260):.0f}" for x in range(-40, W + 80, 60)]
        out.append(f'<polygon points="{" ".join(pts)} {W + 80},{H} -40,{H}" fill="{col}" opacity="{0.9 - k * 0.18:.2f}"/>')
    return "".join(out)


def _buildings(rnd, y=FLOOR, col="#101823", light="#D8B37A", n=7) -> str:
    out, x = [], -30
    while x < W + 60:
        bw, bh = rnd.uniform(110, 220), rnd.uniform(180, 520)
        out.append(f'<rect x="{x:.0f}" y="{y - bh:.0f}" width="{bw:.0f}" height="{bh:.0f}" fill="{col}"/>')
        for wy in range(int(y - bh + 40), int(y - 40), 90):
            for wx in range(int(x + 24), int(x + bw - 30), 64):
                if rnd.random() < 0.35:
                    out.append(f'<rect x="{wx}" y="{wy}" width="22" height="30" fill="{light}" opacity="0.30"/>')
        x += bw + rnd.uniform(14, 40)
    return "".join(out)


def _tree(x, y= BASE, s=1.0, col="#16211F", trunk="#141A1C") -> str:
    return (f'<path d="M{x - 9 * s},{y} L{x - 4 * s},{y - 150 * s} L{x + 4 * s},{y - 150 * s} L{x + 9 * s},{y}Z" fill="{trunk}"/>'
            f'<ellipse cx="{x}" cy="{y - 210 * s}" rx="{64 * s}" ry="{72 * s}" fill="{col}"/>'
            f'<ellipse cx="{x - 42 * s}" cy="{y - 168 * s}" rx="{40 * s}" ry="{44 * s}" fill="{col}"/>'
            f'<ellipse cx="{x + 44 * s}" cy="{y - 178 * s}" rx="{42 * s}" ry="{46 * s}" fill="{col}"/>')


def _rain(rnd, gid, n=90, col="#8FA6BE", op=0.22) -> str:
    lines = "".join(f'<line x1="{rnd.uniform(0, W):.0f}" y1="{rnd.uniform(-200, H):.0f}" '
                    f'x2="{rnd.uniform(0, W) - 6:.0f}" y2="{rnd.uniform(0, H):.0f}"/>' for _ in range(n))
    return (f'<g id="{gid}" class="fx-rain" stroke="{col}" stroke-width="2" opacity="{op}" '
            f'stroke-linecap="round">{lines}</g>')


def _window(x=150, y=470, w=300, h=420, pal=PAL, rain_gid=None) -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#glass)" opacity="0.55"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{pal["line"]}" stroke-width="10"/>'
            f'<line x1="{x + w / 2}" y1="{y}" x2="{x + w / 2}" y2="{y + h}" stroke="{pal["line"]}" stroke-width="8"/>'
            f'<line x1="{x}" y1="{y + h / 2}" x2="{x + w}" y2="{y + h / 2}" stroke="{pal["line"]}" stroke-width="8"/>'
            f'<g clip-path="url(#winclip)" opacity="0.5">'
            + "".join(f'<line x1="{x + 12 + i * 34}" y1="{y}" x2="{x + 2 + i * 34}" y2="{y + h}" stroke="#9DB4CC" '
                      f'stroke-width="2" opacity="0.5"/>' for i in range(9)) + '</g>')


def _bg(plan: dict, rnd, pal, fx: list) -> str:
    setting, light = plan["setting"], plan.get("light", "gelap")
    lx, ly = LIGHT_POS.get(light, (0.5, 0.4))
    parts = [_defs(light, pal)]
    if setting in ROOM:
        parts.append(_sky("#0C121B", "#151D28"))
        parts.append(f'<rect x="0" y="0" width="{W}" height="{FLOOR}" fill="url(#wall)"/>')
        parts.append(f'<rect x="0" y="{FLOOR}" width="{W}" height="{H - FLOOR}" fill="{pal["floor"]}"/>'
                     f'<rect x="0" y="{FLOOR}" width="{W}" height="4" fill="{pal["line"]}" opacity="0.8"/>')
        for i in range(9):                              # papan lantai
            parts.append(f'<line x1="0" y1="{FLOOR + 40 + i * 46}" x2="{W}" y2="{FLOOR + 40 + i * 46}" '
                         f'stroke="#0F151D" stroke-width="3" opacity="0.7"/>')
        if setting in ("kamar_malam", "kamar_siang", "lorong_rumah"):
            parts.append(_window(120, 430, 320, 430, pal))
            if setting == "kamar_malam":
                fx.append("rain")
        if setting == "beranda":
            parts.append(f'<rect x="620" y="300" width="360" height="760" fill="#0B1119"/>'
                         f'<rect x="640" y="320" width="320" height="720" fill="url(#glass)" opacity="0.18"/>')
            fx.append("rain")
        if setting in ("ruang_tamu", "kamar_malam", "kamar_siang"):
            parts.append(f'<rect x="150" y="1330" width="470" height="150" rx="18" fill="#131B25"/>'
                         f'<rect x="150" y="1290" width="470" height="60" rx="16" fill="#161F2B"/>')
        if setting == "dapur":
            parts.append(f'<rect x="80" y="1120" width="920" height="26" fill="#1A222C"/>'
                         f'<rect x="120" y="1146" width="360" height="330" fill="#121A24"/>')
        if setting == "lorong_rumah":
            for k in range(3):
                parts.append(f'<rect x="{700 + k * 60}" y="{900 + k * 40}" width="{150 - k * 20}" height="{520 - k * 40}" '
                             f'fill="#0E141D" opacity="0.9"/>')
    elif setting in STREET:
        parts.append(_sky("#080D16", "#141E2B"))
        parts.append(_buildings(rnd, FLOOR - 10))
        parts.append(f'<rect x="0" y="{FLOOR}" width="{W}" height="{H - FLOOR}" fill="#0C1219"/>'
                     f'<rect x="0" y="{FLOOR + 150}" width="{W}" height="10" fill="#2A3542" opacity="0.5"/>')
        if setting in ("jalan_kota_malam", "halte_bus", "warung_malam"):
            for lxp, sc in ((150, 1.0), (900, 0.8)):
                parts.append(f'<rect x="{lxp - 5}" y="{FLOOR - 620 * sc}" width="10" height="{620 * sc}" fill="#141C25"/>'
                             f'<path d="M{lxp - 5},{FLOOR - 620 * sc} q0,-40 60,-40" fill="none" stroke="#141C25" stroke-width="10"/>'
                             f'<circle cx="{lxp + 55}" cy="{FLOOR - 655 * sc}" r="18" fill="{LIGHT_COLOR['lampu_jalan']}"/>'
                             f'<circle cx="{lxp + 55}" cy="{FLOOR - 655 * sc}" r="120" fill="url(#glow)" opacity="0.35"/>')
            parts.append(_rain(rnd, "rain-r", 70))
            fx.append("rain")
        if setting == "dalam_mobil":
            parts.append(f'<rect x="0" y="700" width="{W}" height="500" fill="#0A0F17" opacity="0.55"/>'
                         f'<rect x="60" y="760" width="960" height="380" rx="30" fill="url(#glass)" opacity="0.22"/>')
            fx.append("rain")
        if setting == "warung_malam":
            parts.append(f'<rect x="560" y="1180" width="440" height="300" fill="#11171F"/>'
                         f'<rect x="580" y="1200" width="400" height="60" fill="#1A212B"/>')
    elif setting in NATURE:
        top, bot = ("#101A22", "#2A2A28") if setting == "pantai_senja" else ("#070C14", "#101A26")
        parts.append(_sky(top, bot))
        if setting == "bukit_bintang":
            parts.append(_stars(rnd, 55))
        if setting in ("bukit_bintang", "atap_rumah", "hutan_berkabut"):
            parts.append(_moon(740, 330, 64 if setting != "hutan_berkabut" else 40))
        if setting == "pantai_senja":
            parts.append(f'<circle cx="640" cy="980" r="86" fill="#E39A63" opacity="0.9"/>'
                         f'<circle cx="640" cy="980" r="240" fill="url(#glow)" opacity="0.5"/>'
                         f'<rect x="0" y="1050" width="{W}" height="440" fill="#131A22"/>')
            for k in range(9):
                parts.append(f'<line x1="0" y1="{1080 + k * 46}" x2="{W}" y2="{1080 + k * 46}" stroke="#2A3644" '
                             f'stroke-width="4" opacity="{0.5 - k * 0.04:.2f}"/>')
        elif setting == "atap_rumah":
            parts.append(f'<polygon points="-40,{FLOOR + 120} {W // 2},1050 {W + 40},{FLOOR + 120}" fill="#131B24"/>')
            for k in range(14):
                parts.append(f'<line x1="{k * 90 - 40}" y1="{FLOOR + 120}" x2="{W // 2}" y2="1050" stroke="#0C131A" '
                             f'stroke-width="6" opacity="0.6"/>')
        else:
            parts.append(_hills(rnd, FLOOR, "#18232F"))
        if setting == "pemakaman_senja":
            for k in range(7):
                x = 90 + k * 150 + rnd.uniform(-20, 20)
                parts.append(f'<rect x="{x:.0f}" y="{1480 - rnd.uniform(90, 150):.0f}" width="54" height="150" rx="26" '
                             f'fill="{pal["stone"]}"/>')
        if setting in ("hutan_berkabut", "taman_hujan"):
            for k in range(6):
                parts.append(_tree(70 + k * 190, BASE - 40, 0.7 + (k % 3) * 0.16))
        if setting == "taman_hujan":
            parts.append(f'<rect x="120" y="{FLOOR + 40}" width="330" height="26" rx="8" fill="#1B232C"/>'
                         f'<rect x="140" y="{FLOOR + 66}" width="20" height="90" fill="#1B232C"/>'
                         f'<rect x="410" y="{FLOOR + 66}" width="20" height="90" fill="#1B232C"/>')
            parts.append(_rain(rnd, "rain-n", 60))
            fx.append("rain")
    elif setting in TECH:
        parts.append(_sky("#070C15", "#0F1824"))
        if setting == "pabrik_chip":
            parts.append(f'<rect x="0" y="0" width="{W}" height="{FLOOR}" fill="#0E1723"/>'
                         f'<rect x="0" y="{FLOOR}" width="{W}" height="{H - FLOOR}" fill="#0B121A"/>')
            for k in range(4):                                  # deret mesin litografi
                mx, mw = 90 + k * 250, 200
                parts.append(f'<rect x="{mx}" y="{1090 + k * 12}" width="{mw}" height="{400 - k * 12}" fill="#1B2A3A"/>'
                             f'<rect x="{mx + 16}" y="{1110 + k * 12}" width="{mw - 32}" height="60" fill="#28455A"/>'
                             f'<rect x="{mx + 30}" y="{1270 + k * 10}" width="{mw - 60}" height="120" fill="#16232F"/>'
                             f'<circle cx="{mx + mw / 2}" cy="{1250 + k * 10}" r="20" fill="{LIGHT_COLOR["jendela_hujan"]}" opacity="0.8"/>')
            parts.append(f'<rect x="0" y="1050" width="{W}" height="10" fill="#2A3B4C" opacity="0.7"/>'
                         f'<rect x="0" y="1470" width="{W}" height="14" fill="#22303F"/>'
                         + "".join(f'<circle cx="{60 + i * 96}" cy="1477" r="9" fill="#2E4152"/>' for i in range(11)))
        elif setting == "ruang_server":
            for k in range(6):
                x = 70 + k * 165
                top = 980 + (k % 3) * 30
                parts.append(f'<rect x="{x}" y="{top}" width="120" height="{FLOOR - top}" fill="#111A24" stroke="#1B2733" stroke-width="3"/>')
                for j in range(9):
                    parts.append(f'<rect x="{x + 14}" y="{top + 24 + j * 46}" width="92" height="30" fill="#0C141C"/>'
                                 f'<circle cx="{x + 96}" cy="{top + 39 + j * 46}" r="3" fill="{LIGHT_COLOR["layar_ponsel"]}" opacity="0.8"/>')
            parts.append(f'<rect x="0" y="{FLOOR}" width="{W}" height="{H - FLOOR}" fill="#0A1017"/>')
        elif setting == "kantor_korporat":
            parts.append(f'<rect x="0" y="0" width="{W}" height="{FLOOR}" fill="#0F1822"/>')
            parts.append(_buildings(rnd, FLOOR, "#16222E", "#B9CDE0", 9))
            parts.append(f'<rect x="0" y="760" width="{W}" height="{FLOOR - 760}" fill="url(#glass)" opacity="0.12"/>')
            for k in range(4):                                  # tiang kaca kantor
                parts.append(f'<rect x="{k * 270}" y="760" width="14" height="{FLOOR - 760}" fill="#0C131B" opacity="0.9"/>')
            parts.append(f'<rect x="0" y="1180" width="{W}" height="12" fill="#0C131B" opacity="0.85"/>')
            parts.append(f'<rect x="0" y="{FLOOR}" width="{W}" height="{H - FLOOR}" fill="#0B1118"/>'
                         f'<rect x="100" y="1520" width="880" height="26" rx="6" fill="#1A2430"/>'
                         f'<rect x="130" y="1546" width="30" height="244" fill="#141C25"/>'
                         f'<rect x="920" y="1546" width="30" height="244" fill="#141C25"/>')
            parts.append(f'<rect x="700" y="1420" width="14" height="110" fill="#151E28"/>'
                         f'<ellipse cx="707" cy="1420" rx="16" ry="9" fill="#151E28"/>')
        else:
            parts.append(_hills(rnd, FLOOR - 120, "#101A24", 2, 40))
            parts.append(f'<rect x="0" y="{FLOOR - 60}" width="{W}" height="440" fill="#0C141C"/>')
            for k, (cx, cw) in enumerate(((80, 210), (330, 180), (550, 240), (830, 190))):
                parts.append(f'<rect x="{cx}" y="{1120 + (k % 2) * 40}" width="{cw}" height="190" fill="#1A2531"/>'
                             + "".join(f'<line x1="{cx + 14 + i * 22}" y1="{1124 + (k % 2) * 40}" x2="{cx + 14 + i * 22}" '
                                       f'y2="{1310 + (k % 2) * 40}" stroke="#0E1620" stroke-width="6"/>'
                                       for i in range(cw // 22)))
            for k in range(3):                                  # derek
                px = 190 + k * 330
                parts.append(f'<rect x="{px}" y="620" width="12" height="880" fill="#1A2431"/>'
                             f'<path d="M{px + 6},640 L{px + 300},700 L{px + 300},716 L{px + 6},660 Z" fill="#1A2431"/>'
                             f'<line x1="{px + 285}" y1="710" x2="{px + 285}" y2="900" stroke="#1A2431" stroke-width="6"/>')
    else:  # sekolah_koridor
        parts.append(_sky("#0D141D", "#18212C"))
        parts.append(f'<polygon points="0,{FLOOR} 430,1080 650,1080 {W},{FLOOR}" fill="#101821"/>'
                     f'<rect x="0" y="{FLOOR}" width="{W}" height="{H - FLOOR}" fill="#0B1118"/>')
        for k in range(5):
            parts.append(f'<rect x="{60 + k * 190}" y="{1120 + k * 40}" width="160" height="{300 - k * 30}" fill="#0B121A"/>')
    return "".join(parts)


def _defs(light: str, pal: dict) -> str:
    lx, ly = LIGHT_POS.get(light, (0.5, 0.4))
    col = LIGHT_COLOR.get(light, "#7C8CA6")
    return (f'<defs>'
            f'{_grad("sky", "#0A0F18", "#151E2A")}'
            f'{_grad("wall", "#0D141D", "#141C27")}'
            f'{_grad("glass", "#1B2836", "#101822")}'
            f'<radialGradient id="glow"><stop offset="0" stop-color="{col}" stop-opacity="0.85"/>'
            f'<stop offset="0.55" stop-color="{col}" stop-opacity="0.18"/>'
            f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="vign"><stop offset="0.45" stop-color="#000" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="0.62"/></radialGradient>'
            f'<clipPath id="winclip"><rect x="0" y="0" width="{W}" height="{H}"/></clipPath>'
            f'</defs>'
            f'<ellipse id="lightpool" cx="{W * lx:.0f}" cy="{H * ly:.0f}" rx="640" ry="700" fill="url(#glow)" opacity="0.5"/>')


def _light_overlay(plan: dict) -> str:
    lx, ly = LIGHT_POS.get(plan.get("light", "gelap"), (0.5, 0.4))
    return (f'<ellipse id="lightpool2" cx="{W * lx:.0f}" cy="{H * ly:.0f}" rx="760" ry="820" fill="url(#glow)" opacity="0.28"/>'
            f'<rect width="{W}" height="{H}" fill="url(#vign)"/>')


# --- tokoh ----------------------------------------------------------------------------------------------------------
def _face(expr: str, hx, hy, r, pal) -> str:
    eye = max(2.0, r * 0.075)
    dark = "#0B0F14"
    if expr in ("sedih", "hampa", "menahan_tangis", "rindu", "pasrah"):
        eyes = (f'<path d="M{hx - r * 0.42},{hy} q{r * 0.16},{r * 0.12} {r * 0.3},0" stroke="{dark}" stroke-width="{eye}" fill="none"/>'
                f'<path d="M{hx + r * 0.12},{hy} q{r * 0.16},{r * 0.12} {r * 0.3},0" stroke="{dark}" stroke-width="{eye}" fill="none"/>')
        mouth = f'<path d="M{hx - r * 0.13},{hy + r * 0.42} q{r * 0.13},{r * 0.06} {r * 0.26},0" stroke="{dark}" stroke-width="{eye}" fill="none"/>'
    elif expr == "kaget":
        eyes = (f'<circle cx="{hx - r * 0.26}" cy="{hy}" r="{eye * 1.5}" fill="{dark}"/>'
                f'<circle cx="{hx + r * 0.26}" cy="{hy}" r="{eye * 1.5}" fill="{dark}"/>')
        mouth = f'<ellipse cx="{hx}" cy="{hy + r * 0.44}" rx="{r * 0.1}" ry="{r * 0.13}" fill="{dark}"/>'
    elif expr == "marah_tertahan":
        eyes = (f'<line x1="{hx - r * 0.4}" y1="{hy - r * 0.06}" x2="{hx - r * 0.1}" y2="{hy + r * 0.04}" stroke="{dark}" stroke-width="{eye}"/>'
                f'<line x1="{hx + r * 0.1}" y1="{hy + r * 0.04}" x2="{hx + r * 0.4}" y2="{hy - r * 0.06}" stroke="{dark}" stroke-width="{eye}"/>')
        mouth = f'<line x1="{hx - r * 0.14}" y1="{hy + r * 0.44}" x2="{hx + r * 0.14}" y2="{hy + r * 0.44}" stroke="{dark}" stroke-width="{eye}"/>'
    else:
        eyes = (f'<circle cx="{hx - r * 0.26}" cy="{hy}" r="{eye}" fill="{dark}"/>'
                f'<circle cx="{hx + r * 0.26}" cy="{hy}" r="{eye}" fill="{dark}"/>')
        mouth = (f'<path d="M{hx - r * 0.12},{hy + r * 0.4} q{r * 0.12},{r * 0.09} {r * 0.24},0" stroke="{dark}" stroke-width="{eye}" fill="none"/>'
                 if expr in ("hangat", "tersenyum_kecil", "tenang") else
                 f'<line x1="{hx - r * 0.12}" y1="{hy + r * 0.42}" x2="{hx + r * 0.12}" y2="{hy + r * 0.42}" stroke="{dark}" stroke-width="{eye}"/>')
    return eyes + mouth


def _figure(entry: dict, look: dict, pal: dict, light_col: str) -> str:
    pose, expr = entry.get("pose", "berdiri_membelakang"), entry.get("expr", "netral")
    post = POSTURE.get(pose, "stand")
    h = BODY_H[post] * look.get("height", 1.0)
    hair, jacket, skin = look["hair"], look["jacket"], look["skin"]
    hx, hy, r = 0, -h + h * 0.115, h * 0.115
    rim = f'stroke="{light_col}" stroke-width="4" opacity="0.35" fill="none"'
    body, legs, arms = [], [], []
    if post in ("stand", "walk", "run", "reach", "hug", "hold"):
        lean = {"walk": -0.03, "run": 0.05}.get(post, 0.0) * h
        hipy = -h * 0.46
        body.append(f'<path d="M{-h * 0.135},{hipy} L{-h * 0.115},{-h * 0.79} Q0,{-h * 0.86} {h * 0.115},{-h * 0.79} '
                    f'L{h * 0.135},{hipy} Z" fill="{jacket}" transform="translate({lean:.1f},0)"/>')
        if post == "run":
            legs.append(f'<path d="M{-h * 0.09},{hipy} L{-h * 0.2},{h * 0.02} L{-h * 0.1},{h * 0.04} L{-h * 0.01},{hipy} Z" fill="#141A22"/>'
                        f'<path d="M{h * 0.03},{hipy} L{h * 0.16},{h * 0.055} L{h * 0.25},{h * 0.02} L{h * 0.11},{hipy} Z" fill="#141A22"/>')
        elif post == "walk":
            legs.append(f'<path d="M{-h * 0.08},{hipy} L{-h * 0.16},{h * 0.03} L{-h * 0.05},{h * 0.035} L{h * 0.0},{hipy} Z" fill="#141A22"/>'
                        f'<path d="M{h * 0.03},{hipy} L{h * 0.09},{h * 0.035} L{h * 0.19},{h * 0.03} L{h * 0.1},{hipy} Z" fill="#141A22"/>')
        else:
            legs.append(f'<rect x="{-h * 0.09}" y="{hipy}" width="{h * 0.07}" height="{-hipy}" fill="#141A22"/>'
                        f'<rect x="{h * 0.02}" y="{hipy}" width="{h * 0.07}" height="{-hipy}" fill="#141A22"/>')
        shoulder = -h * 0.78
        if post == "reach":
            arms.append(f'<path d="M{h * 0.1},{shoulder} Q{h * 0.3},{shoulder - h * 0.02} {h * 0.34},{shoulder - h * 0.16}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.055}" fill="none" stroke-linecap="round"/>'
                        f'<circle cx="{h * 0.34}" cy="{shoulder - h * 0.16}" r="{h * 0.033}" fill="{skin}"/>')
            arms.append(f'<path d="M{-h * 0.11},{shoulder} Q{-h * 0.17},{shoulder + h * 0.14} {-h * 0.15},{shoulder + h * 0.26}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.055}" fill="none" stroke-linecap="round"/>')
        elif post == "hold":
            arms.append(f'<path d="M{-h * 0.11},{shoulder} Q{-h * 0.2},{shoulder + h * 0.12} {-h * 0.1},{shoulder + h * 0.22}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.055}" fill="none" stroke-linecap="round"/>'
                        f'<path d="M{h * 0.11},{shoulder} Q{h * 0.2},{shoulder + h * 0.12} {h * 0.05},{shoulder + h * 0.24}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.055}" fill="none" stroke-linecap="round"/>')
        elif post == "hug":
            arms.append(f'<path d="M{-h * 0.11},{shoulder} Q{-h * 0.24},{shoulder + h * 0.16} {-h * 0.05},{shoulder + h * 0.24}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.06}" fill="none" stroke-linecap="round"/>'
                        f'<path d="M{h * 0.11},{shoulder} Q{h * 0.24},{shoulder + h * 0.16} {h * 0.05},{shoulder + h * 0.24}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.06}" fill="none" stroke-linecap="round"/>')
        else:
            arms.append(f'<path d="M{-h * 0.12},{shoulder} Q{-h * 0.17},{shoulder + h * 0.15} {-h * 0.13},{shoulder + h * 0.28}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.05}" fill="none" stroke-linecap="round"/>'
                        f'<path d="M{h * 0.12},{shoulder} Q{h * 0.17},{shoulder + h * 0.15} {h * 0.13},{shoulder + h * 0.28}" '
                        f'stroke="{jacket}" stroke-width="{h * 0.05}" fill="none" stroke-linecap="round"/>')
        body.append(f'<path d="M{-h * 0.115},{-h * 0.79} Q0,{-h * 0.86} {h * 0.115},{-h * 0.79}" {rim} transform="translate({lean:.1f},0)"/>')
    elif post in ("sit", "sit_hunch", "write"):
        hipy = -h * 0.34
        body.append(f'<path d="M{-h * 0.15},{hipy} L{-h * 0.12},{-h * 0.8} Q0,{-h * 0.87} {h * 0.12},{-h * 0.8} L{h * 0.15},{hipy} Z" '
                    f'fill="{jacket}" transform="rotate({-6 if post != 'sit' else -2} 0 {hipy})"/>')
        legs.append(f'<path d="M{-h * 0.15},{hipy} L{-h * 0.3},{h * 0.0} L{-h * 0.18},{h * 0.03} L{h * 0.02},{hipy + h * 0.04} Z" fill="#141A22"/>'
                    f'<path d="M{h * 0.02},{hipy} L{h * 0.2},{h * 0.01} L{h * 0.31},{h * 0.03} L{h * 0.16},{hipy + h * 0.05} Z" fill="#141A22"/>')
        arms.append(f'<path d="M{-h * 0.1},{-h * 0.72} Q{-h * 0.27},{-h * 0.5} {-h * 0.2},{hipy + h * 0.08}" '
                    f'stroke="{look.get("arm", jacket)}" stroke-width="{h * 0.058}" fill="none" stroke-linecap="round"/>'
                    f'<path d="M{h * 0.1},{-h * 0.72} Q{h * 0.27},{-h * 0.5} {h * 0.18},{hipy + h * 0.04}" '
                    f'stroke="{look.get("arm", jacket)}" stroke-width="{h * 0.058}" fill="none" stroke-linecap="round"/>'
                    f'<circle cx="{-h * 0.2}" cy="{hipy + h * 0.08}" r="{h * 0.032}" fill="{skin}"/>'
                    f'<circle cx="{h * 0.18}" cy="{hipy + h * 0.04}" r="{h * 0.032}" fill="{skin}"/>')
    elif post == "curl":
        body.append(f'<path d="M{-h * 0.32},{0} Q{-h * 0.34},{-h * 0.62} 0,{-h * 0.66} Q{h * 0.34},{-h * 0.62} {h * 0.32},{0} Z" fill="{jacket}"/>'
                    f'<path d="M{-h * 0.3},{0} Q0,{-h * 0.24} {h * 0.3},{0}" fill="#141A22" opacity="0.85"/>')
        arms.append(f'<path d="M{-h * 0.24},{-h * 0.42} Q{-h * 0.1},{-h * 0.2} {h * 0.06},{-h * 0.06}" stroke="{jacket}" '
                    f'stroke-width="{h * 0.07}" fill="none" stroke-linecap="round"/>')
    else:  # lie
        body.append(f'<path d="M{-h * 0.62},0 L{-h * 0.6},{-h * 0.34} Q{-h * 0.2},{-h * 0.44} {h * 0.34},{-h * 0.36} '
                    f'L{h * 0.36},{0} Z" fill="{jacket}"/>')
    if post in ("stand", "walk", "run", "reach", "hug", "hold"):
        head_x, head_y = 0.0, hy
    elif post in ("sit", "sit_hunch", "write"):
        head_x, head_y = 0.0, -h * 0.86
    elif post == "curl":
        head_x, head_y = 0.0, -h * 0.58
    else:                                                       # lie
        head_x, head_y = h * 0.42, -h * 0.44
    r = r if post != "lie" else r * 0.95
    hair_fill = look.get("arm", jacket)
    longhair = (f'<path d="M{-r * 1.05},{-r * 0.05} Q{-r * 1.2},{r * 0.95} {-r * 0.72},{r * 1.15} L{-r * 0.5},{r * 0.6} '
                f'L{-r * 0.55},{-r * 0.05} Z" fill="{hair}"/>'
                f'<path d="M{r * 1.05},{-r * 0.05} Q{r * 1.2},{r * 0.95} {r * 0.72},{r * 1.15} L{r * 0.5},{r * 0.6} '
                f'L{r * 0.55},{-r * 0.05} Z" fill="{hair}"/>') if look.get("long") else ""
    return ("".join(body) + "".join(legs) + "".join(arms) +
            f'<circle cx="{head_x:.1f}" cy="{head_y + r * 0.86:.1f}" r="{r * 0.42:.1f}" fill="{skin}" opacity="0.9"/>'  # leher
            f'<g transform="translate({head_x:.1f},{head_y:.1f})">'
            f'{longhair}'
            f'<circle r="{r}" fill="{skin}"/>'
            f'<path d="M{-r * 1.04},{-r * 0.12} Q{-r * 1.06},{-r * 1.12} 0,{-r * 1.12} Q{r * 1.02},{-r * 1.12} {r * 1.04},{-r * 0.1} '
            f'Q{r * 0.72},{-r * 0.34} {r * 0.42},{-r * 0.44} Q{r * 0.1},{-r * 0.62} {-r * 0.16},{-r * 0.42} '
            f'Q{-r * 0.62},{-r * 0.3} {-r * 1.04},{-r * 0.12} Z" fill="{hair}"/>'
            f'{_face(expr, 0, r * 0.02, r, PAL)}'
            f'<path d="M{-r * 1.02},{-r * 0.05} Q{-r * 0.98},{r * 0.55} {-r * 0.3},{r * 0.9}" stroke="{light_col}" '
            f'stroke-width="3.5" opacity="0.4" fill="none"/>'
            f'</g></g>')


# --- prop -----------------------------------------------------------------------------------------------------------
def _prop(name: str, x: float, y: float, s: float, pal: dict) -> str:
    """Siluet sederhana; (x, y) = titik dasar (bawah) benda, s = skala relatif."""
    u = 100 * s
    o = pal["accent"]
    if name == "jendela_hujan":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 1.3}" y="{-u * 1.7}" width="{u * 2.6}" height="{u * 1.7}" '
                f'fill="url(#glass)" opacity="0.55" stroke="{pal["line"]}" stroke-width="6"/>'
                f'<line x1="0" y1="{-u * 1.7}" x2="0" y2="0" stroke="{pal["line"]}" stroke-width="5"/></g>')
    if name == "ponsel":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.22}" y="{-u * 0.72}" width="{u * 0.44}" height="{u * 0.72}" '
                f'rx="{u * 0.06}" fill="#0E141C" stroke="#2A3440" stroke-width="3"/>'
                f'<rect x="{-u * 0.17}" y="{-u * 0.64}" width="{u * 0.34}" height="{u * 0.56}" rx="{u * 0.03}" fill="#BFD3E6" opacity="0.55"/></g>')
    if name == "cangkir_kopi" or name == "gelas":
        return (f'<g transform="translate({x},{y})"><path d="M{-u * 0.22},0 L{-u * 0.17},{-u * 0.44} L{u * 0.17},{-u * 0.44} '
                f'L{u * 0.22},0 Z" fill="#222A34"/>'
                f'<ellipse cx="0" cy="{-u * 0.44}" rx="{u * 0.17}" ry="{u * 0.05}" fill="#2E3742"/>'
                f'<ellipse cx="0" cy="{-u * 0.24}" rx="{u * 0.13}" ry="{u * 0.16}" fill="url(#glow)" opacity="0.5"/></g>')
    if name == "lilin":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.09}" y="{-u * 0.5}" width="{u * 0.18}" height="{u * 0.5}" fill="#2A3038"/>'
                f'<ellipse cx="0" cy="{-u * 0.6}" rx="{u * 0.06}" ry="{u * 0.11}" fill="{o}"/>'
                f'<circle cx="0" cy="{-u * 0.6}" r="{u * 0.5}" fill="url(#glow)" opacity="0.4"/></g>')
    if name == "buku_harian":
        return (f'<g transform="translate({x},{y})"><path d="M{-u * 0.5},{-u * 0.12} L0,{-u * 0.2} L{u * 0.5},{-u * 0.12} '
                f'L{u * 0.46},{u * 0.04} L0,{-u * 0.04} L{-u * 0.46},{u * 0.04} Z" fill="#2B333E"/>'
                f'<path d="M0,{-u * 0.2} L0,{-u * 0.04}" stroke="#1A212A" stroke-width="3"/></g>')
    if name == "foto_lama":
        return (f'<g transform="translate({x},{y}) rotate(-6)"><rect x="{-u * 0.34}" y="{-u * 0.46}" width="{u * 0.68}" '
                f'height="{u * 0.46}" fill="#3A322B"/><rect x="{-u * 0.28}" y="{-u * 0.41}" width="{u * 0.56}" height="{u * 0.36}" fill="#5A4A3C"/>'
                f'<circle cx="0" cy="{-u * 0.26}" r="{u * 0.08}" fill="#2A2420"/></g>')
    if name == "payung":
        return (f'<g transform="translate({x},{y})"><path d="M{-u * 0.42},{-u * 1.0} Q0,{-u * 1.45} {u * 0.42},{-u * 1.0} '
                f'Q{u * 0.2},{-u * 0.9} 0,{-u * 1.0} Q{-u * 0.2},{-u * 0.9} {-u * 0.42},{-u * 1.0} Z" fill="#2E3742"/>'
                f'<line x1="0" y1="{-u * 1.0}" x2="0" y2="0" stroke="#1E252E" stroke-width="5"/>'
                f'<path d="M0,0 q{-u * 0.1},{-u * 0.1} {-u * 0.18},0" stroke="#1E252E" stroke-width="5" fill="none"/></g>')
    if name == "lampu_meja":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.3}" y="{-u * 0.05}" width="{u * 0.6}" height="{u * 0.05}" fill="#1E252E"/>'
                f'<rect x="{-u * 0.02}" y="{-u * 0.5}" width="{u * 0.04}" height="{u * 0.45}" fill="#1E252E"/>'
                f'<path d="M{-u * 0.22},{-u * 0.5} L{u * 0.22},{-u * 0.5} L{u * 0.14},{-u * 0.72} L{-u * 0.14},{-u * 0.72} Z" fill="#22303C"/>'
                f'<ellipse cx="0" cy="{-u * 0.48}" rx="{u * 0.55}" ry="{u * 0.42}" fill="url(#glow)" opacity="0.55"/></g>')
    if name == "lampu_jalan":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.03}" y="{-u * 2.0}" width="{u * 0.06}" height="{u * 2.0}" fill="#141C25"/>'
                f'<path d="M0,{-u * 2.0} q0,{-u * 0.2} {u * 0.3},{-u * 0.2}" stroke="#141C25" stroke-width="{u * 0.05}" fill="none"/>'
                f'<circle cx="{u * 0.3}" cy="{-u * 2.22}" r="{u * 0.12}" fill="{o}"/>'
                f'<circle cx="{u * 0.3}" cy="{-u * 2.22}" r="{u * 1.0}" fill="url(#glow)" opacity="0.5"/></g>')
    if name == "pohon_besar":
        return _tree(x, y, s * 1.5)
    if name == "bangku_taman":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.5}" y="{-u * 0.34}" width="{u}" height="{u * 0.07}" fill="#1B232C"/>'
                f'<rect x="{-u * 0.5}" y="{-u * 0.2}" width="{u}" height="{u * 0.07}" fill="#1B232C"/>'
                f'<rect x="{-u * 0.44}" y="{-u * 0.66}" width="{u * 0.88}" height="{u * 0.06}" fill="#1B232C"/>'
                f'<rect x="{-u * 0.42}" y="{-u * 0.34}" width="{u * 0.05}" height="{u * 0.34}" fill="#161D25"/>'
                f'<rect x="{u * 0.37}" y="{-u * 0.34}" width="{u * 0.05}" height="{u * 0.34}" fill="#161D25"/></g>')
    if name == "bunga_kering":
        return (f'<g transform="translate({x},{y})"><path d="M0,0 q{u * 0.03},{-u * 0.4} {u * 0.14},{-u * 0.6}" stroke="#3A443C" '
                f'stroke-width="4" fill="none"/><circle cx="{u * 0.14}" cy="{-u * 0.6}" r="{u * 0.1}" fill="#5A4A3C"/></g>')
    if name == "kalender" or name == "jam_dinding":
        if name == "jam_dinding":
            return (f'<g transform="translate({x},{y})"><circle r="{u * 0.32}" fill="#1A222C" stroke="#2C3742" stroke-width="5"/>'
                    f'<line x1="0" y1="0" x2="0" y2="{-u * 0.2}" stroke="#8A97A6" stroke-width="4"/>'
                    f'<line x1="0" y1="0" x2="{u * 0.12}" y2="{u * 0.05}" stroke="#8A97A6" stroke-width="4"/></g>')
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.28}" y="{-u * 0.42}" width="{u * 0.56}" height="{u * 0.42}" fill="#222A34"/>'
                f'<rect x="{-u * 0.28}" y="{-u * 0.42}" width="{u * 0.56}" height="{u * 0.12}" fill="#3A2E2B"/></g>')
    if name == "kaca_retak":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.34}" y="{-u * 0.5}" width="{u * 0.68}" height="{u * 0.5}" '
                f'fill="url(#glass)" opacity="0.6"/><path d="M0,{-u * 0.5} L{-u * 0.1},{-u * 0.3} L{u * 0.12},{-u * 0.15} L0,0" '
                f'stroke="#D5DEE8" stroke-width="3" fill="none" opacity="0.7"/></g>')
    if name == "surat":
        return (f'<g transform="translate({x},{y}) rotate(-4)"><rect x="{-u * 0.3}" y="{-u * 0.2}" width="{u * 0.6}" height="{u * 0.4}" '
                f'fill="#3B342C"/><path d="M{-u * 0.3},{-u * 0.2} L0,{u * 0.04} L{u * 0.3},{-u * 0.2}" stroke="#6A5C4C" '
                f'stroke-width="3" fill="none"/></g>')
    if name == "kunci":
        return (f'<g transform="translate({x},{y})"><circle cx="{-u * 0.1}" cy="{-u * 0.1}" r="{u * 0.1}" fill="none" stroke="#7C8794" stroke-width="4"/>'
                f'<line x1="{-u * 0.02}" y1="{-u * 0.02}" x2="{u * 0.2}" y2="{u * 0.16}" stroke="#7C8794" stroke-width="4"/></g>')
    if name in ("jaket", "syal", "tas_sekolah", "koper"):
        return (f'<g transform="translate({x},{y})"><path d="M{-u * 0.3},0 L{-u * 0.24},{-u * 0.5} Q0,{-u * 0.6} {u * 0.24},{-u * 0.5} '
                f'L{u * 0.3},0 Z" fill="#2A3038"/></g>')
    if name == "kotak_musik":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.3}" y="{-u * 0.3}" width="{u * 0.6}" height="{u * 0.3}" fill="#33292A"/>'
                f'<line x1="{-u * 0.3}" y1="{-u * 0.3}" x2="{u * 0.3}" y2="{-u * 0.3}" stroke="#8A7159" stroke-width="4"/>'
                f'<circle cx="{u * 0.38}" cy="{-u * 0.16}" r="{u * 0.05}" fill="none" stroke="#8A7159" stroke-width="4"/></g>')
    if name == "kue_ulang_tahun":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.34}" y="{-u * 0.26}" width="{u * 0.68}" height="{u * 0.26}" fill="#3A2E2B"/>'
                f'<rect x="{-u * 0.3}" y="{-u * 0.38}" width="{u * 0.6}" height="{u * 0.12}" fill="#4A3A33"/>'
                f'<line x1="{-u * 0.12}" y1="{-u * 0.38}" x2="{-u * 0.12}" y2="{-u * 0.52}" stroke="{o}" stroke-width="4"/>'
                f'<line x1="{u * 0.12}" y1="{-u * 0.38}" x2="{u * 0.12}" y2="{-u * 0.52}" stroke="{o}" stroke-width="4"/></g>')
    if name == "radio" or name == "pot_bunga":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.24}" y="{-u * 0.3}" width="{u * 0.48}" height="{u * 0.3}" fill="#222A34"/>'
                f'<circle cx="{u * 0.08}" cy="{-u * 0.18}" r="{u * 0.06}" fill="#3E4A56"/></g>')
    if name == "cermin":
        return (f'<g transform="translate({x},{y})"><ellipse cx="0" cy="{-u * 0.5}" rx="{u * 0.26}" ry="{u * 0.38}" fill="#26303C" '
                f'stroke="#39434F" stroke-width="5"/></g>')
    if name == "tangga":
        return (f'<g transform="translate({x},{y})">' + "".join(
            f'<path d="M{-u * 0.4 + i * u * 0.12},{-i * u * 0.18} h{u * 0.28} v{u * 0.04} h{-u * 0.28} Z" fill="#1A222C"/>'
            for i in range(5)) + '</g>')
    if name == "pintu_terbuka":
        return (f'<g transform="translate({x},{y})"><polygon points="{-u * 0.3},0 {-u * 0.3},{-u * 1.5} {u * 0.1},{-u * 1.42} '
                f'{u * 0.1},{u * 0.08}" fill="#0E141C" stroke="#232D38" stroke-width="5"/></g>')
    if name == "rak_server":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.26}" y="{-u * 2.0}" width="{u * 0.52}" height="{u * 2.0}" '
                f'fill="#111A24" stroke="#1B2733" stroke-width="4"/>'
                + "".join(f'<rect x="{-u * 0.18}" y="{-u * 1.9 + j * u * 0.3}" width="{u * 0.36}" height="{u * 0.22}" fill="#0C141C"/>'
                          f'<circle cx="{u * 0.12}" cy="{-u * 1.79 + j * u * 0.3}" r="{u * 0.03}" fill="#BFD3E6"/>' for j in range(6))
                + '</g>')
    if name == "wafer":
        return (f'<g transform="translate({x},{y})"><ellipse cx="0" cy="{-u * 0.12}" rx="{u * 0.34}" ry="{u * 0.12}" fill="#26313D"/>'
                f'<ellipse cx="0" cy="{-u * 0.14}" rx="{u * 0.26}" ry="{u * 0.09}" fill="#3B5A74" opacity="0.85"/>'
                f'<ellipse cx="0" cy="{-u * 0.14}" rx="{u * 0.8}" ry="{u * 0.3}" fill="url(#glow)" opacity="0.4"/></g>')
    if name == "kontainer":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.5}" y="{-u * 0.34}" width="{u}" height="{u * 0.34}" fill="#1E2A36"/>'
                + "".join(f'<line x1="{-u * 0.44 + i * u * 0.16}" y1="{-u * 0.34}" x2="{-u * 0.44 + i * u * 0.16}" '
                          f'y2="{-u * 0.02}" stroke="#101A24" stroke-width="4"/>' for i in range(7))
                + '</g>')
    if name == "layar_grafik":
        return (f'<g transform="translate({x},{y})"><rect x="{-u * 0.44}" y="{-u * 0.9}" width="{u * 0.88}" height="{u * 0.56}" '
                f'fill="#101A24" stroke="#26323E" stroke-width="4"/>'
                f'<path d="M{-u * 0.34},{-u * 0.46} L{-u * 0.16},{-u * 0.6} L{u * 0.02},{-u * 0.5} L{u * 0.22},{-u * 0.74} L{u * 0.34},{-u * 0.66}" '
                f'stroke="{o}" stroke-width="4" fill="none"/>'
                f'<rect x="{-u * 0.05}" y="{-u * 0.34}" width="{u * 0.1}" height="{u * 0.34}" fill="#26323E"/></g>')
    if name == "sepeda":
        return (f'<g transform="translate({x},{y})"><circle cx="{-u * 0.35}" cy="{-u * 0.3}" r="{u * 0.3}" fill="none" stroke="#2A3440" stroke-width="6"/>'
                f'<circle cx="{u * 0.35}" cy="{-u * 0.3}" r="{u * 0.3}" fill="none" stroke="#2A3440" stroke-width="6"/>'
                f'<path d="M{-u * 0.35},{-u * 0.3} L0,{-u * 0.62} L{u * 0.35},{-u * 0.3} M0,{-u * 0.62} L0,{-u * 0.3}" '
                f'stroke="#2A3440" stroke-width="5" fill="none"/></g>')
    return f'<circle cx="{x}" cy="{y - u * 0.2}" r="{u * 0.16}" fill="#232C37"/>'   # prop tak dikenal


# --- satu adegan ----------------------------------------------------------------------------------------------------
def build(plan: dict, cast_meta: dict, seed: int = 0) -> dict:
    """SVG satu adegan dari rencana. Kembalikan {"svg": markup, "fx": [...]} (fx: "rain","glow")."""
    rnd = random.Random(1000 + seed)
    pal = PAL
    fx: list[str] = []
    light = plan.get("light", "gelap")
    lcol = LIGHT_COLOR.get(light, "#7C8CA6")
    out = [_bg(plan, rnd, pal, fx)]
    # tanah bayangan
    for entry in plan.get("cast", []):
        x = max(120, min(W - 120, W * float(entry.get("x", 50)) / 100))
        look = cast_meta.get(entry["id"], LOOKS[0])
        h = BODY_H.get(POSTURE.get(entry.get("pose", ""), "stand"), 470) * look.get("height", 1.0)
        out.append(f'<ellipse cx="{x}" cy="{BASE + 8}" rx="{h * 0.3:.0f}" ry="{h * 0.05:.0f}" fill="#05080C" opacity="0.55"/>')
        flip = x > W / 2
        out.append(f'<g transform="translate({x},{BASE}) scale({-1 if flip else 1},1)">{_figure(entry, look, pal, lcol)}</g>')
        # benda genggam menempel di dada
        held = [p for p in plan.get("props", []) if p in HANDHELD]
        for k, p in enumerate(held[:1]):
            hy = -h * 0.58
            hx = (1 if not flip else -1) * h * 0.16
            out.append(f'<g transform="translate({x + hx:.0f},{BASE + hy:.0f}) scale({1.25 if not flip else -1.25},1.25)">'
                       f'{_prop(p, 0, 0, 0.9, pal)}</g>')
    # prop di lantai
    floor_props = [p for p in plan.get("props", []) if p not in HANDHELD]
    slots = [250, 830, 540]
    for k, p in enumerate(floor_props[:3]):
        x = slots[k % len(slots)]
        if any(abs(x - W * float(c.get("x", 50)) / 100) < 120 for c in plan.get("cast", [])):
            x = 160 if x < W / 2 else 920
        out.append(_prop(p, x, BASE - 30, 1.1 if p not in ("pohon_besar", "lampu_jalan") else 0.9, pal))
    out.append(_light_overlay(plan))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice" data-layout-allow-overflow>'
           + "".join(out) + '</svg>')
    return {"svg": svg, "fx": sorted(set(fx))}
