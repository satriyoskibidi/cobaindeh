import io, itertools, os, random, re, sqlite3, uuid
from flask import Flask, Response, abort, flash, g, redirect, render_template, request, url_for
from PIL import Image
import swift_store as swift

DATA_DIR = os.environ.get("DATA_DIR", "/mnt/data")  # <- volume Cinder di-mount di sini
DB_PATH = os.path.join(DATA_DIR, "wardrobe.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

CATEGORIES = ["atasan", "bawahan", "outer", "sepatu"]
STYLES = ["casual", "formal", "sport"]
WARMTH = ["ringan", "sedang", "hangat"]
WEATHERS = ["panas", "normal", "hujan", "dingin"]
OCCASIONS = ["kuliah", "santai", "nongkrong", "formal", "olahraga"]
OCC = {  # skor kecocokan gaya per acara
    "kuliah": {"casual": 2, "formal": 1}, "santai": {"casual": 2, "sport": 1},
    "nongkrong": {"casual": 3}, "formal": {"formal": 3}, "olahraga": {"sport": 3},
}
PALETTE = {
    "hitam": (25, 25, 25), "putih": (240, 240, 240), "abu-abu": (130, 130, 130),
    "navy": (30, 40, 90), "krem": (222, 202, 168), "coklat": (110, 70, 40),
    "biru": (50, 100, 200), "hijau": (50, 150, 80), "olive": (110, 120, 50),
    "kuning": (235, 200, 50), "oranye": (235, 130, 40), "merah": (200, 40, 40),
    "pink": (235, 150, 180), "ungu": (120, 60, 150),
}
NEUTRAL = {"hitam", "putih", "abu-abu", "navy", "krem", "coklat"}
WARM = {"merah", "oranye", "kuning", "pink", "olive"}


# ---------- Database (SQLite di volume Cinder) ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    with sqlite3.connect(DB_PATH) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS items(
          id INTEGER PRIMARY KEY, name TEXT, category TEXT, color TEXT, style TEXT,
          warmth TEXT, image_key TEXT, wear_count INTEGER DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS outfits(
          id INTEGER PRIMARY KEY, name TEXT, item_ids TEXT, weather TEXT, occasion TEXT,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);""")


init_db()


@app.context_processor
def helpers():
    return dict(rgb=lambda n: "rgb(%d,%d,%d)" % PALETTE.get(n, (200, 200, 200)))


def pick(v, opts, default):
    return v if v in opts else default


# ---------- Deteksi warna otomatis ----------
def prepare(data):
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((800, 800))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return im, buf.getvalue()


def detect_color(im):
    s = im.copy()
    s.thumbnail((100, 100))
    w, h = s.size
    s = s.crop((w // 4, h // 4, w * 3 // 4, h * 3 // 4)).quantize(colors=5)
    pal = s.getpalette()
    _, i = max(s.getcolors())
    rgb = pal[i * 3:i * 3 + 3]
    return min(PALETTE, key=lambda k: sum((a - b) ** 2 for a, b in zip(PALETTE[k], rgb)))


# ---------- Mesin rekomendasi outfit ----------
def cscore(a, b):
    if a in NEUTRAL or b in NEUTRAL:
        return 3
    if a == b:
        return 2
    return 2 if (a in WARM) == (b in WARM) else 0


def build_outfits(weather, occasion, limit=4):
    rows = db().execute("SELECT * FROM items").fetchall()
    by = {c: [r for r in rows if r["category"] == c] for c in CATEGORIES}
    target = {"panas": 0, "normal": 1, "hujan": 1, "dingin": 2}[weather]
    pref = OCC[occasion]

    def fit(r):
        return pref.get(r["style"], 0) + 2 - abs(WARMTH.index(r["warmth"]) - target) + 2 / (1 + r["wear_count"])

    results = []
    for t, b in itertools.product(by["atasan"], by["bawahan"]):
        if not pref.get(t["style"]) or not pref.get(b["style"]):
            continue
        parts, notes = [t, b], []
        score = fit(t) + fit(b) + cscore(t["color"], b["color"]) * 1.5
        if cscore(t["color"], b["color"]) >= 3:
            notes.append("Warna netral, mudah dipadukan")
        elif cscore(t["color"], b["color"]) == 2:
            notes.append("Warna masih satu tone")
        if weather in ("dingin", "hujan") and by["outer"]:
            o = max(by["outer"], key=lambda r: fit(r) + cscore(r["color"], t["color"]))
            score += fit(o) + 2
            parts.append(o)
            notes.append("Ditambah outer untuk cuaca " + weather)
        if by["sepatu"]:
            s = max(by["sepatu"], key=lambda r: fit(r) + cscore(r["color"], b["color"]))
            score += fit(s) * 0.5
            parts.append(s)
        if (t["wear_count"] + b["wear_count"]) <= 1:
            notes.append("Baju yang jarang dipakai")
        notes.append("Cocok untuk " + occasion)
        results.append({"items": parts, "score": score + random.random(), "notes": notes})
    results.sort(key=lambda x: -x["score"])
    return results[:limit]


# ---------- Halaman ----------
@app.route("/")
def index():
    cat = request.args.get("cat")
    if cat in CATEGORIES:
        items = db().execute("SELECT * FROM items WHERE category=? ORDER BY id DESC", (cat,)).fetchall()
    else:
        items = db().execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    return render_template("index.html", items=items, cat=cat, cats=CATEGORIES)


@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        f = request.files.get("photo")
        if not f or not f.filename:
            flash("Pilih foto pakaian dulu.")
            return redirect(url_for("add"))
        try:
            im, jpg = prepare(f.read())
        except Exception:
            flash("File bukan gambar yang valid. Gunakan JPG atau PNG.")
            return redirect(url_for("add"))
        color = request.form.get("color")
        if color not in PALETTE:
            color = detect_color(im)
        key = uuid.uuid4().hex + ".jpg"
        try:
            swift.upload(key, jpg)
        except Exception as e:
            flash("Gagal upload ke Swift: %s. Cek file .env dan layanan Swift." % e)
            return redirect(url_for("add"))
        db().execute(
            "INSERT INTO items(name,category,color,style,warmth,image_key) VALUES(?,?,?,?,?,?)",
            (request.form.get("name") or "Tanpa nama", pick(request.form.get("category"), CATEGORIES, "atasan"),
             color, pick(request.form.get("style"), STYLES, "casual"),
             pick(request.form.get("warmth"), WARMTH, "sedang"), key))
        db().commit()
        flash("Tersimpan di lemari. Warna: %s." % color)
        return redirect(url_for("index"))
    return render_template("add.html", cats=CATEGORIES, styles=STYLES, warmth=WARMTH, colors=list(PALETTE))


@app.route("/delete/<int:iid>", methods=["POST"])
def delete(iid):
    r = db().execute("SELECT image_key FROM items WHERE id=?", (iid,)).fetchone()
    if r:
        try:
            swift.delete(r["image_key"])
        except Exception:
            pass
        db().execute("DELETE FROM items WHERE id=?", (iid,))
        db().commit()
    return redirect(url_for("index"))


@app.route("/img/<key>")
def img(key):
    if not re.fullmatch(r"[a-f0-9]{32}\.jpg", key):
        abort(404)
    try:
        data = swift.download(key)  # gambar selalu diambil dari Swift
    except Exception:
        abort(404)
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.route("/recommend", methods=["GET", "POST"])
def recommend():
    weather = pick(request.form.get("weather"), WEATHERS, "normal")
    occasion = pick(request.form.get("occasion"), OCCASIONS, "kuliah")
    results = build_outfits(weather, occasion) if request.method == "POST" else None
    return render_template("recommend.html", results=results, weather=weather, occasion=occasion,
                           weathers=WEATHERS, occasions=OCCASIONS)


@app.route("/outfits")
def outfits():
    out = []
    for o in db().execute("SELECT * FROM outfits ORDER BY id DESC").fetchall():
        ids = o["item_ids"].split(",")
        items = db().execute("SELECT * FROM items WHERE id IN (%s)" % ",".join("?" * len(ids)), ids).fetchall()
        out.append((o, items))
    return render_template("outfits.html", outfits=out)


@app.route("/outfits/save", methods=["POST"])
def save_outfit():
    ids = ",".join(re.findall(r"\d+", request.form.get("ids", "")))
    if not ids:
        abort(400)
    occ = pick(request.form.get("occasion"), OCCASIONS, "kuliah")
    db().execute("INSERT INTO outfits(name,item_ids,weather,occasion) VALUES(?,?,?,?)",
                 (request.form.get("name") or "Outfit " + occ, ids,
                  pick(request.form.get("weather"), WEATHERS, "normal"), occ))
    db().commit()
    flash("Outfit disimpan.")
    return redirect(url_for("outfits"))


@app.route("/outfits/<int:oid>/wear", methods=["POST"])
def wear(oid):
    o = db().execute("SELECT item_ids FROM outfits WHERE id=?", (oid,)).fetchone()
    if not o:
        abort(404)
    ids = o["item_ids"].split(",")
    db().execute("UPDATE items SET wear_count=wear_count+1 WHERE id IN (%s)" % ",".join("?" * len(ids)), ids)
    db().commit()
    flash("Dicatat: outfit dipakai hari ini.")
    return redirect(url_for("outfits"))


@app.route("/outfits/<int:oid>/delete", methods=["POST"])
def delete_outfit(oid):
    db().execute("DELETE FROM outfits WHERE id=?", (oid,))
    db().commit()
    return redirect(url_for("outfits"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
