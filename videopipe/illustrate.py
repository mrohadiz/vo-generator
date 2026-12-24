"""Rencana visual per denyut untuk animasi kartun vektor: AI (atau aturan) hanya memilih token dari kosakata tertutup.

Tiap denyut satu rencana (setting, props, cast + pose/ekspresi, cahaya, kamera). Tidak ada gambar yang dibuat di sini; modul
ini hanya menghasilkan JSON yang bisa diwujudkan jadi SVG secara deterministik (lihat rencana di docs/PLAN-cartoon.md).

Hasil disimpan ke berkas cache (mis. videos/<judul>-sNN/illustration.json) dan dipakai ulang selama sidik jari denyut, cast,
dan kosakata tidak berubah. Tanpa AI, jalur aturan kata kunci tetap menghasilkan rencana yang valid.
"""
import hashlib
import json
import os

from . import ai

VOCAB_VERSION = "cartoon-1"

# --- kosakata tertutup (slug -> keterangan untuk prompt) -----------------------------------------------------------
SETTINGS = {
    "kamar_malam": "kamar tidur malam, lampu meja, jendela gelap",
    "kamar_siang": "kamar tidur siang, tirai tipis, cahaya lembut",
    "ruang_tamu": "ruang tamu tua, sofa, rak foto",
    "dapur": "dapur kecil, piring, uap panas",
    "beranda": "beranda rumah, pintu kayu, halaman sempit",
    "lorong_rumah": "lorong rumah, pintu-pintu tertutup, lampu redup",
    "atap_rumah": "atap rumah malam, genteng, langit luas",
    "jalan_kota_malam": "jalan kota malam, lampu jalan, aspal basah",
    "jalan_kota_siang": "jalan kota siang, trotoar, orang lewat jauh",
    "halte_bus": "halte bus, papan jadwal, hujan rintik",
    "dalam_mobil": "dalam mobil, kaca jendela, lampu jalan melintas",
    "sekolah_koridor": "koridor sekolah, loker, jendela kelas",
    "taman_hujan": "taman kecil saat hujan, bangku basah, pohon",
    "pantai_senja": "pantai saat senja, ombak pelan, langit jingga",
    "hutan_berkabut": "hutan berkabut, pohon tinggi, cahaya samar",
    "bukit_bintang": "bukit malam, langit berbintang, siluet rumput",
    "warung_malam": "warung malam, lampu gantung, uap kopi",
    "pemakaman_senja": "area pemakaman saat senja, nisan, pohon rindang",
    "pabrik_chip": "ruang bersih pabrik semikonduktor, mesin litografi, cahaya biru",
    "ruang_server": "ruang server, rak-rak tinggi, lampu indikator",
    "kantor_korporat": "kantor korporat, dinding kaca, layar grafik",
    "pelabuhan_kontainer": "pelabuhan peti kemas, derek, kapal",
}

PROPS = (
    "jendela_hujan", "ponsel", "cangkir_kopi", "lilin", "buku_harian", "foto_lama", "payung", "tas_sekolah",
    "sepeda", "lampu_jalan", "pohon_besar", "bangku_taman", "bunga_kering", "kalender", "jam_dinding", "kaca_retak",
    "surat", "kunci", "jaket", "syal", "kotak_musik", "kue_ulang_tahun", "koper", "lampu_meja", "gelas", "radio",
    "pot_bunga", "cermin", "tangga", "pintu_terbuka", "rak_server", "wafer", "kontainer", "layar_grafik",
)

POSES = (
    "berdiri_membelakang", "duduk_membelakang", "duduk_menunduk", "duduk_memeluk_lutut", "duduk_menulis",
    "menatap_jendela", "memegang_ponsel", "berjalan", "berlari", "memeluk", "mengulurkan_tangan", "berbaring",
)

EXPRESSIONS = (
    "netral", "sedih", "hampa", "menahan_tangis", "marah_tertahan", "tenang", "hangat", "kaget", "rindu", "pasrah",
    "tersenyum_kecil",
)

LIGHTS = {
    "lampu_meja": "satu sumber kuning hangat dari bawah",
    "jendela_hujan": "cahaya biru dingin dari jendela",
    "bulan": "cahaya bulan biru pucat dari atas",
    "api_lilin": "nyala lilin hangat, bayangan bergoyang",
    "layar_ponsel": "cahaya putih kebiruan dari layar",
    "neon_jalan": "neon jalan, magenta dan sian",
    "senja": "cahaya jingga rendah dari samping",
    "lampu_jalan": "lampu jalan natrium, lingkaran cahaya",
    "gelap": "hampir tanpa sumber cahaya, siluet",
}

SHOTS = ("wide", "medium", "close", "detail", "over_shoulder")
PUSHES = ("in", "out", "none")

MAX_CAST, MAX_PROPS = 2, 3

# --- aturan kata kunci (cadangan tanpa AI) --------------------------------------------------------------------------
SETTING_RULES = (
    (("chip", "semikonduktor", "litografi", "asml", "pabrik", "fabrikasi"), "pabrik_chip"),
    (("server", "data", "komputasi", "cloud", "infrastruktur"), "ruang_server"),
    (("valuasi", "investor", "korporat", "saham", "perusahaan"), "kantor_korporat"),
    (("pelabuhan", "kontainer", "kapal", "pasokan"), "pelabuhan_kontainer"),
    (("jendela", "kasur", "tidur", "kamar"), "kamar_malam"),
    (("halte", "bus"), "halte_bus"),
    (("mobil", "perjalanan"), "dalam_mobil"),
    (("pantai", "laut", "ombak", "pasir"), "pantai_senja"),
    (("hutan", "kabut", "rimba"), "hutan_berkabut"),
    (("bukit", "bintang"), "bukit_bintang"),
    (("sekolah", "kelas", "koridor", "seragam"), "sekolah_koridor"),
    (("warung", "kopi"), "warung_malam"),
    (("makam", "pusara", "nisan"), "pemakaman_senja"),
    (("taman", "bangku", "rumput"), "taman_hujan"),
    (("dapur", "piring", "masak"), "dapur"),
    (("atap", "genteng"), "atap_rumah"),
    (("beranda", "teras"), "beranda"),
    (("lorong", "tangga"), "lorong_rumah"),
    (("jalan", "kota", "trotoar"), "jalan_kota_malam"),
)

PROP_RULES = {
    "ponsel": "ponsel", "telepon": "ponsel", "hp": "ponsel", "pesan": "ponsel", "chat": "ponsel",
    "kopi": "cangkir_kopi", "cangkir": "cangkir_kopi", "lilin": "lilin", "buku": "buku_harian",
    "diary": "buku_harian", "catatan": "buku_harian", "foto": "foto_lama", "kenangan": "foto_lama",
    "payung": "payung", "tas": "tas_sekolah", "sepeda": "sepeda", "bunga": "bunga_kering",
    "kalender": "kalender", "jam": "jam_dinding", "surat": "surat", "kunci": "kunci", "jaket": "jaket",
    "syal": "syal", "musik": "kotak_musik", "lagu": "kotak_musik", "kue": "kue_ulang_tahun",
    "ulang tahun": "kue_ulang_tahun", "koper": "koper", "radio": "radio", "cermin": "cermin",
    "gelas": "gelas", "jendela": "jendela_hujan", "hujan": "jendela_hujan", "kaca": "kaca_retak",
    "server": "rak_server", "chip": "wafer", "wafer": "wafer", "kontainer": "kontainer", "grafik": "layar_grafik",
}

POSE_RULES = (
    (("menangis", "tangis", "air mata"), "duduk_memeluk_lutut"),
    (("memeluk", "peluk"), "memeluk"),
    (("menulis", "surat"), "duduk_menulis"),
    (("ponsel", "pesan"), "memegang_ponsel"),
    (("menatap", "memandang"), "menatap_jendela"),
    (("berlari", "lari"), "berlari"),
    (("berjalan", "jalan", "pergi"), "berjalan"),
    (("tidur", "berbaring"), "berbaring"),
    (("duduk", "menunggu"), "duduk_membelakang"),
    (("tangan", "menggapai"), "mengulurkan_tangan"),
)

EXPR_RULES = {
    "sedih": "sedih", "kecewa": "hampa", "hampa": "hampa", "sepi": "hampa", "rindu": "rindu", "kangen": "rindu",
    "marah": "marah_tertahan", "benci": "marah_tertahan", "takut": "kaget", "kaget": "kaget", "pasrah": "pasrah",
    "tenang": "tenang", "hangat": "hangat", "senyum": "tersenyum_kecil", "bahagia": "hangat", "menangis": "menahan_tangis",
}

MOOD_LIGHT = {"cold": "bulan", "neutral": "jendela_hujan", "warm": "lampu_meja"}
MOOD_POSE = {"cold": "duduk_menunduk", "neutral": "berdiri_membelakang", "warm": "duduk_membelakang"}
MOOD_EXPR = {"cold": "sedih", "neutral": "tenang", "warm": "hangat"}
SIDE_X = {"left": 34, "right": 66}


def cast_ids(cast) -> list[str]:
    """Terima list id atau dict {nama: 'left'|'right'} (seperti scene.json "speakers")."""
    return [str(k) for k in (cast or [])]


def _x_for(cast, i: int, cid: str) -> float:
    """Posisi bawaan: dari sisi pembicara (dict) atau kiri/kanan bergantian (list)."""
    if isinstance(cast, dict):
        return SIDE_X.get(str(cast.get(cid, "")), 50)
    return (34, 66)[i % 2]


def _tokens(v) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip().lower() for x in (v or []) if str(x).strip()]


def _pick(value, allowed, default, field, i, fixes) -> str:
    v = str(value or "").strip().lower()
    if v in allowed:
        return v
    fixes.append(f"denyut {i + 1}: {field} '{v or '-'}' di luar kosakata -> {default}")
    return default


def _fingerprint(beats: list[dict], cast, context: str) -> str:
    h = hashlib.sha1(VOCAB_VERSION.encode())
    for b in beats:
        h.update((str(b.get("text", "")) + "\x1f" + str(b.get("mood", ""))).encode())
    h.update(("\x1e".join(cast_ids(cast)) + "\x1e" + context).encode())
    return h.hexdigest()[:16]


# --- jalur aturan ---------------------------------------------------------------------------------------------------
def _rule_plan(beat: dict, cast, i: int) -> dict:
    text = str(beat.get("text", "")).lower()
    mood = beat.get("mood") if beat.get("mood") in MOOD_LIGHT else "neutral"
    setting = next((s for kws, s in SETTING_RULES if any(k in text for k in kws)), "kamar_malam")
    props, seen = [], set()
    for word, prop in PROP_RULES.items():
        if word in text and prop not in seen:
            seen.add(prop)
            props.append(prop)
        if len(props) >= MAX_PROPS:
            break
    pose = next((p for kws, p in POSE_RULES if any(k in text for k in kws)), MOOD_POSE[mood])
    expr = next((e for k, e in EXPR_RULES.items() if k in text), MOOD_EXPR[mood])
    light = next((p for word, p in (("jendela", "jendela_hujan"), ("lilin", "api_lilin"), ("ponsel", "layar_ponsel"),
                                     ("jalan", "lampu_jalan"), ("senja", "senja"), ("lampu", "lampu_meja"))
                  if word in text), MOOD_LIGHT[mood])
    people = [{"id": c, "pose": pose, "expr": expr, "x": _x_for(cast, k, c)} for k, c in enumerate(cast_ids(cast)[:MAX_CAST])]
    return {"beat": i + 1, "setting": setting, "props": props or ["lampu_meja"], "cast": people, "light": light,
            "camera": {"shot": "medium", "push": "in" if i % 2 == 0 else "out"},
            "note": str(beat.get("name") or "")}


# --- jalur AI -------------------------------------------------------------------------------------------------------
SYSTEM = ("Kamu sutradara animasi kartun vektor vertikal (9:16) bernuansa gelap untuk cerita berbahasa Indonesia. "
          "Kamu tidak menggambar; kamu hanya memilih token dari daftar yang diberikan. Jawab HANYA JSON valid.")


def _vocab_block() -> str:
    def rows(d, fmt="{}"):
        return "; ".join(fmt.format(k) + f" ({v})" for k, v in d.items())
    return (f"- setting: {rows(SETTINGS)}\n"
            f"- props (maks {MAX_PROPS}): {', '.join(PROPS)}\n"
            f"- pose: {', '.join(POSES)}\n"
            f"- expr: {', '.join(EXPRESSIONS)}\n"
            f"- light: {rows(LIGHTS)}\n"
            f"- camera.shot: {', '.join(SHOTS)}\n"
            f"- camera.push: {', '.join(PUSHES)}")


def _prompt(beats: list[dict], cast, context: str) -> str:
    lines = "\n".join(
        f"{i + 1}. [{b.get('name') or 'denyut'}] mood {b.get('mood', 'neutral')} — \"{str(b.get('text', ''))[:300]}\""
        for i, b in enumerate(beats))
    ids = cast_ids(cast)
    people = ", ".join(ids) if ids else "(tidak ada tokoh; cukup lanskap dan siluet)"
    return f"""{context}

Buat rencana visual untuk {len(beats)} denyut berurutan. Tiap denyut akan digambar sebagai satu adegan kartun vektor.
Pilih HANYA token dari kosakata ini (token lain akan dibuang):
{_vocab_block()}

Tokoh yang tersedia: {people}
Aturan:
- Tepat {len(beats)} rencana, urut sesuai denyut.
- cast: maksimal {MAX_CAST} tokoh, hanya dari daftar di atas. x = posisi horizontal 0-100 (34 kiri, 66 kanan).
- Pilih pose dan ekspresi yang cocok dengan isi teks denyut, bukan sekadar mood umum.
- Variasikan setting dan camera.shot antar denyut agar tidak monoton; jaga satu sumber cahaya utama per denyut.
- props hanya benda yang benar-benar disebut atau tersirat kuat oleh teks.
- note: satu kalimat Indonesia tentang yang terlihat (untuk ditinjau manusia).

Denyut:
{lines}

Keluaran: {{"plans":[{{"setting":"kamar_malam","props":["jendela_hujan"],"cast":[{{"id":"{ids[0] if ids else 'tokoh'}","pose":"duduk_menunduk","expr":"sedih","x":34}}],"light":"jendela_hujan","camera":{{"shot":"medium","push":"in"}},"note":"..."}}]}}"""


def _clean(raw: dict, beat: dict, cast, i: int, fixes: list) -> dict:
    cid = cast_ids(cast)
    people = []
    for c in (raw.get("cast") or [])[:MAX_CAST]:
        if not isinstance(c, dict) or str(c.get("id")) not in cid:
            fixes.append(f"denyut {i + 1}: tokoh '{c.get('id') if isinstance(c, dict) else c}' tidak tersedia -> dibuang")
            continue
        try:
            x = max(0.0, min(100.0, float(c.get("x", _x_for(cast, len(people), str(c["id"]))))))
        except (TypeError, ValueError):
            x = _x_for(cast, len(people), str(c["id"]))
        people.append({"id": str(c["id"]), "pose": _pick(c.get("pose"), POSES, MOOD_POSE.get(beat.get("mood"), "berdiri_membelakang"),
                                                         "pose", i, fixes),
                       "expr": _pick(c.get("expr"), EXPRESSIONS, MOOD_EXPR.get(beat.get("mood"), "netral"), "expr", i, fixes),
                       "x": round(x, 1)})
    cam = raw.get("camera") if isinstance(raw.get("camera"), dict) else {}
    props = []
    for t in _tokens(raw.get("props")):
        if t in PROPS and t not in props:
            props.append(t)
        else:
            fixes.append(f"denyut {i + 1}: prop '{t}' di luar kosakata -> dibuang")
    return {"beat": i + 1, "setting": _pick(raw.get("setting"), SETTINGS, "kamar_malam", "setting", i, fixes),
            "props": props, "cast": people,
            "light": _pick(raw.get("light"), LIGHTS, MOOD_LIGHT.get(beat.get("mood"), "jendela_hujan"), "light", i, fixes),
            "camera": {"shot": _pick(cam.get("shot"), SHOTS, "medium", "camera.shot", i, fixes),
                       "push": _pick(cam.get("push"), PUSHES, "in", "camera.push", i, fixes)},
            "note": str(raw.get("note", ""))[:160]}


def make_plans(beats: list[dict], cast, context: str, use_ai: bool = True, cache_path: str | None = None,
               force: bool = False) -> dict:
    """Rencana visual per denyut. Baca cache bila sidik jari cocok; tulis cache bila `cache_path` diberikan.

    Kembalikan {"plans": [...], "info": {"mode","model","note","cache","fixes"}, "cast": [...], "fingerprint": str}.
    """
    fp = _fingerprint(beats, cast, context)
    info = {"mode": "rules", "model": None, "note": "", "cache": "baru", "fixes": []}
    if cache_path and os.path.exists(cache_path) and not force:
        try:
            old = json.load(open(cache_path, encoding="utf-8"))
            if old.get("vocab") == VOCAB_VERSION and old.get("fingerprint") == fp and len(old.get("plans") or []) == len(beats):
                old["info"] = dict(old.get("info") or {}, cache="dipakai ulang")
                return old
            info["note"] = "cache lama tidak cocok; dibuat ulang. "
        except Exception as e:
            info["note"] = f"cache rusak ({str(e)[:80]}); dibuat ulang. "

    plans = None
    if use_ai:
        def check(d):
            ps = d.get("plans")
            if not isinstance(ps, list) or len(ps) != len(beats):
                raise ValueError(f"jumlah rencana harus {len(beats)}")
            for p in ps:
                if not isinstance(p, dict):
                    raise ValueError("rencana bukan objek")
                if not isinstance(p.get("cast", []), list):
                    raise ValueError("cast bukan daftar")
        try:
            data, model = ai.ask_json(SYSTEM, _prompt(beats, cast, context), max_tokens=4000, validate=check)
            plans = [_clean(p, b, cast, i, info["fixes"]) for i, (p, b) in enumerate(zip(data["plans"], beats))]
            info.update(mode="ai", model=model)
        except Exception as e:
            info["note"] += f"AI gagal ({str(e)[:160]}); memakai aturan kata kunci."
    if plans is None:
        plans = [_rule_plan(b, cast, i) for i, b in enumerate(beats)]
    for i, (p, b) in enumerate(zip(plans, beats)):
        p["name"] = str(b.get("name") or p.get("name", ""))
        if "start" in b:
            p["start"], p["end"] = b.get("start"), b.get("end")

    out = {"vocab": VOCAB_VERSION, "fingerprint": fp, "cast": cast_ids(cast), "plans": plans, "info": info}
    if cache_path:
        os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
        tmp = cache_path + ".part"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, cache_path)
    return out


def plan_for(result: dict, i: int) -> dict:
    """Rencana denyut ke-i (0-based); aman bila rencana lebih sedikit dari denyut."""
    ps = result.get("plans") or []
    return ps[i] if 0 <= i < len(ps) else _rule_plan({"text": ""}, result.get("cast"), i)
