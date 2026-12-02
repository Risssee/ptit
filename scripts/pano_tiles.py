"""
pano_tiles.py - Tach / ghep lai tile krpano de xoa vat the trong anh 360 (du an PTIT Campus 360).

Dat file nay trong  scripts/  cua du an. Chay tu thu muc goc du an (E:\\TMP):

  Tim canh:
      python scripts/pano_tiles.py list st_A1          (loc theo ten canh / ten thu muc)

  1) Tach 6 mat cube cua mot canh ra PNG:
      python scripts/pano_tiles.py extract scene_st_a1_1
         (chap nhan: ten scene "scene_st_a1_1", "st_a1_1", hoac ten thu muc "st_A1_1")
      -> tmp/pano_edit/<thu muc>/  gom f.png b.png l.png r.png u.png d.png
         f/b/l/r = truoc/sau/trai/phai, u = tran, d = day.

  2) Sua cac PNG (IOPaint/LaMa, Photoshop, GIMP...), LUU DE len chinh file do.

  3) Cat lai tile:
      python scripts/pano_tiles.py rebuild scene_st_a1_1
      -> chi ghi lai mat da thay doi (moi muc phan giai + preview.jpg).
         Ban goc sao luu mot lan vao tmp/pano_backup/<thu muc>.tiles/

  Khoi phuc ban goc:
      python scripts/pano_tiles.py restore scene_st_a1_1

Kich thuoc mat va so muc phan giai duoc doc tu campus/scenes/*.xml (multires) cua tung canh,
nen dung duoc cho ca canh khuon vien (campus/panos) lan canh lab (labs/<lab>/panos).
tmp/ da nam trong .gitignore nen ban sua va ban sao luu khong bi commit.

Yeu cau: Python 3 + Pillow  (pip install pillow)
"""
import glob
import io
import hashlib
import os
import re
import shutil
import sys

from PIL import Image, ImageFilter

FACES = ["f", "b", "l", "r", "u", "d"]
PREVIEW_ORDER = ["l", "f", "r", "b", "u", "d"]  # thu tu dai preview.jpg cua krpano
JPEG_Q = 85

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # scripts/.. = goc du an
SCENES_DIR = os.path.join(ROOT, "campus", "scenes")
EDIT = os.path.join(ROOT, "tmp", "pano_edit")
BACKUP = os.path.join(ROOT, "tmp", "pano_backup")

SCENE_RE = re.compile(r'<scene\s[^>]*name="([^"]+)".*?</scene>', re.S)
CUBE_RE = re.compile(r'<cube\s[^>]*url="([^"]+)"[^>]*multires="([^"]+)"')


# ---------------------------------------------------------------- tim canh
def strip_suffix(t, suf):
    return t[: -len(suf)] if t.endswith(suf) else t


def strip_prefix(t, pre):
    return t[len(pre):] if t.startswith(pre) else t

def load_scenes():
    scenes = []
    for xml in sorted(glob.glob(os.path.join(SCENES_DIR, "*.xml"))):
        text = io.open(xml, encoding="utf-8").read()
        for m in SCENE_RE.finditer(text):
            c = CUBE_RE.search(m.group(0))
            if not c:
                continue
            url, multires = c.groups()
            base = url.split("%s")[0].rstrip("/")  # .../xxx.tiles
            if base.startswith("/"):
                tdir = os.path.join(ROOT, base.lstrip("/"))
            else:
                tdir = os.path.normpath(os.path.join(os.path.dirname(xml), base))
            vals = [int(v) for v in multires.split(",")]
            scenes.append({
                "scene": m.group(1),
                "folder": os.path.basename(tdir)[: -len(".tiles")],
                "tdir": tdir,
                "tile": vals[0],
                "levels": {i + 1: s for i, s in enumerate(vals[1:])},
                "xml": os.path.basename(xml),
            })
    return scenes


def find(arg):
    a = strip_suffix(arg.lower(), ".tiles")
    hits = [s for s in load_scenes()
            if a in (s["scene"].lower(), strip_prefix(s["scene"].lower(), "scene_"), s["folder"].lower())]
    if not hits:
        sys.exit("Khong tim thay canh '{}'. Thu: python scripts/pano_tiles.py list {}".format(arg, arg))
    s = hits[0]
    if not os.path.isdir(s["tdir"]):
        sys.exit("Khong thay thu muc tile: {}".format(s['tdir']))
    return s


# ---------------------------------------------------------------- tile
def tile_path(s, level, face, v, h):
    return os.path.join(s["tdir"], face, "l{}".format(level), str(v), "l{}_{}_{}_{}.jpg".format(level, face, v, h))


def assemble(s, face, level):
    size, T = s["levels"][level], s["tile"]
    n = -(-size // T)
    img = Image.new("RGB", (size, size))
    for v in range(1, n + 1):
        for h in range(1, n + 1):
            img.paste(Image.open(tile_path(s, level, face, v, h)).convert("RGB"), ((h - 1) * T, (v - 1) * T))
    return img


def cut(s, img, face, level):
    size, T = s["levels"][level], s["tile"]
    if img.size != (size, size):
        img = img.resize((size, size), Image.LANCZOS)
    n = -(-size // T)
    for v in range(1, n + 1):
        for h in range(1, n + 1):
            p = tile_path(s, level, face, v, h)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            img.crop(((h - 1) * T, (v - 1) * T, min(h * T, size), min(v * T, size))).save(
                p, "JPEG", quality=JPEG_Q, optimize=True)


def digest(img):
    return hashlib.md5(img.tobytes()).hexdigest()


# ---------------------------------------------------------------- lenh
def cmd_list(arg=""):
    a = arg.lower()
    for s in load_scenes():
        if a in s["scene"].lower() or a in s["folder"].lower():
            top = max(s["levels"])
            print("{:40} {:30} {}px  ({})".format(s['scene'], s['folder'], s['levels'][top], s['xml']))


def cmd_extract(arg):
    s = find(arg)
    top = max(s["levels"])
    out = os.path.join(EDIT, s["folder"])
    os.makedirs(out, exist_ok=True)
    sums = []
    for f in FACES:
        img = assemble(s, f, top)
        img.save(os.path.join(out, f + ".png"))
        sums.append("{} {}".format(f, digest(img)))
    open(os.path.join(out, ".original.md5"), "w").write("\n".join(sums))
    print("{}: da tach 6 mat {}x{} vao\n  {}".format(s['scene'], s['levels'][top], s['levels'][top], out))


def cmd_rebuild(arg):
    s = find(arg)
    src = os.path.join(EDIT, s["folder"])
    orig = dict(l.split() for l in open(os.path.join(src, ".original.md5")) if l.strip())
    faces = {f: Image.open(os.path.join(src, f + ".png")).convert("RGB") for f in FACES}
    top = s["levels"][max(s["levels"])]
    for f, img in faces.items():
        if img.size != (top, top):
            sys.exit("{}.png co kich thuoc {}, phai la {}x{}. Dung cat/doi kich thuoc anh.".format(f, img.size, top, top))
    changed = [f for f in FACES if digest(faces[f]) != orig[f]]
    if not changed:
        print("Khong co mat nao thay doi.")
        return

    bak = os.path.join(BACKUP, s["folder"] + ".tiles")
    if not os.path.exists(bak):
        shutil.copytree(s["tdir"], bak)
        print("Da sao luu ban goc: {}".format(bak))

    for f in changed:
        for level in s["levels"]:
            cut(s, faces[f], f, level)

    strip = Image.new("RGB", (256, 256 * 6))
    for i, f in enumerate(PREVIEW_ORDER):
        strip.paste(faces[f].resize((256, 256), Image.LANCZOS), (0, i * 256))
    strip.filter(ImageFilter.GaussianBlur(1.5)).save(os.path.join(s["tdir"], "preview.jpg"), "JPEG", quality=80)

    open(os.path.join(src, ".original.md5"), "w").write("\n".join("{} {}".format(f, digest(faces[f])) for f in FACES))
    print("{}: da cat lai mat {} -> {}".format(s['scene'], ', '.join(changed), s['tdir']))
    print("Mo tour va nhan Ctrl+F5 de khong bi cache anh cu.")


def cmd_restore(arg):
    s = find(arg)
    bak = os.path.join(BACKUP, s["folder"] + ".tiles")
    if not os.path.exists(bak):
        sys.exit("Khong co ban sao luu cho canh nay.")
    shutil.rmtree(s["tdir"])
    shutil.copytree(bak, s["tdir"])
    print("Da khoi phuc ban goc cho {}".format(s['scene']))


if __name__ == "__main__":
    cmds = {"list": cmd_list, "extract": cmd_extract, "rebuild": cmd_rebuild, "restore": cmd_restore}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds or (sys.argv[1] != "list" and len(sys.argv) != 3):
        print(__doc__)
        sys.exit(1)
    cmds[sys.argv[1]](*sys.argv[2:])
