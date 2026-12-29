#!/usr/bin/env python3
"""NewEcon 스토리형(사진 + 자막 상자 + 말풍선) 카드/릴스 렌더러.

사용: python3 -I story.py data.json out_dir
data.json: {"type": "story", "slides": [...]}  (examples/story_example.json 참고)
출력: card_1..N.jpg (1080x1350), reel.mp4 + reel_cover.jpg (1080x1920)
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import make_video  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
CJK_FALLBACK = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
W = 1080
WHITE = (255, 255, 255)
INK = (20, 20, 20)
PURPLE = (124, 58, 237)
RED = (232, 52, 52)
BLUE = (60, 110, 255)
_fc = {}


def font(weight, size):
    k = (weight, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(os.path.join(FONT_DIR, f"Pretendard-{weight}.otf"), size)
    return _fc[k]


def cjk(size):
    k = ("cjk", size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(CJK_FALLBACK, size)
    return _fc[k]


def ff(ch, f):
    return cjk(f.size) if 0x4E00 <= ord(ch) <= 0x9FFF else f


def tw(d, text, f):
    return sum(d.textlength(c, font=ff(c, f)) for c in text)


def draw_txt(d, x, y, text, f, fill):
    for c in text:
        g = ff(c, f)
        d.text((x, y), c, font=g, fill=fill)
        x += d.textlength(c, font=g)


def wrap(d, text, f, max_w):
    out = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            t = (cur + " " + word).strip()
            if tw(d, t, f) <= max_w:
                cur = t
            else:
                if cur:
                    out.append(cur)
                cur = word
        out.append(cur)
    return out


def dark_bg(H):
    # fallback background when no photo: navy-to-black vertical gradient
    g = Image.new("RGB", (1, 256))
    for i in range(256):
        t = i / 255
        g.putpixel((0, i), (int(30 * (1 - t) + 8 * t), int(34 * (1 - t) + 8 * t), int(66 * (1 - t) + 14 * t)))
    return g.resize((W, H))


def cover_fit(path, H, focus=(0.5, 0.5)):
    if not path or not os.path.exists(path):
        return dark_bg(H)
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)), Image.LANCZOS)
    fx, fy = focus
    x = int(min(max(fx * im.width - W / 2, 0), im.width - W))
    y = int(min(max(fy * im.height - H / 2, 0), im.height - H))
    return im.crop((x, y, x + W, y + H))


def shade(img, dark=0.25, grad_from=0.45, grad_to=0.92):
    """전체를 살짝 어둡게 + 아래쪽 검은 그라데이션."""
    H = img.height
    ov = Image.new("L", (1, H), 0)
    for yy in range(H):
        t = yy / H
        a = dark
        if t > grad_from:
            a = dark + (grad_to - dark) * min(1, (t - grad_from) / (1 - grad_from)) ** 1.3
        ov.putpixel((0, yy), int(255 * a))
    ov = ov.resize((W, H))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    return Image.composite(black, img, ov)


def shadow_text_layer(img, items):
    """items: [(x, y, text, font, fill)] — 흰 글씨 + 부드러운 그림자."""
    sh = Image.new("L", img.size, 0)
    sd = ImageDraw.Draw(sh)
    for x, y, t, f, _ in items:
        for c in t:
            g = ff(c, f)
            sd.text((x + 3, y + 4), c, font=g, fill=255)
            x += sd.textlength(c, font=g)
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    img.paste((0, 0, 0), (0, 0), sh.point(lambda v: int(v * 0.85)))
    d = ImageDraw.Draw(img)
    for x, y, t, f, fill in items:
        draw_txt(d, x, y, t, f, fill)


def headline(img, lines, y_bottom, size=78, gap=20):
    """lines: [[[text, 'w'|'hl'|'red'|'blue'], ...], ...] — 하단 정렬 큰 제목, hl = 보라 형광펜."""
    d = ImageDraw.Draw(img)
    f = font("Black", size)
    lh = size + gap
    y = y_bottom - lh * len(lines)
    items = []
    for line in lines:
        x = 64
        for text, style in line:
            w = tw(d, text, f)
            if style == "hl":
                d.rectangle((x - 6, y + 4, x + w + 6, y + size + 14), fill=PURPLE)
            col = {"red": (255, 92, 92), "blue": (120, 160, 255)}.get(style, WHITE)
            items.append((x, y, text, f, col))
            x += w
        y += lh
    shadow_text_layer(img, items)


def caption_box(d, text, y, align="center", size=40, max_w=900, dark=False):
    f = font("Medium", size)
    lines = wrap(d, text, f, max_w - 80)
    lw = max(tw(d, l, f) for l in lines)
    bw = lw + 80
    bh = len(lines) * (size + 16) + 44
    if align == "left":
        x0 = 54
    elif align == "right":
        x0 = W - 54 - bw
    else:
        x0 = (W - bw) / 2
    bg, fg = ((20, 20, 20), WHITE) if dark else (WHITE, INK)
    d.rectangle((x0, y, x0 + bw, y + bh), fill=bg, outline=INK, width=4)
    ty = y + 22
    for l in lines:
        draw_txt(d, x0 + (bw - tw(d, l, f)) / 2, ty, l, f, fg)
        ty += size + 16
    return y + bh


def bubble(d, text, cx, cy, tail=(1, 1), size=36):
    f = font("Regular", size)
    lines = text.split("\n")
    lw = max(tw(d, l, f) for l in lines)
    rx = lw / 2 + 56
    ry = len(lines) * (size + 10) / 2 + 34
    tx, ty = tail
    # 꼬리
    bx, by = cx + tx * rx * 0.35, cy + ty * ry * 0.6
    tip = (cx + tx * (rx * 0.75), cy + ty * (ry + 60))
    d.polygon([(bx - 26, by), (bx + 26, by), tip], fill=WHITE, outline=INK)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=WHITE, outline=INK, width=3)
    d.polygon([(bx - 23, by - 6), (bx + 23, by - 6), (tip[0], tip[1] - 8)], fill=WHITE)
    y = cy - len(lines) * (size + 10) / 2 + 2
    for l in lines:
        draw_txt(d, cx - tw(d, l, f) / 2, y, l, f, INK)
        y += size + 10


def brand(d, H, credit=None):
    f = font("Bold", 30)
    t = "NewEcon"
    w = tw(d, t, f)
    d.rounded_rectangle((44, 44, 44 + w + 44, 44 + 54), radius=27, fill=(0, 0, 0, 0), outline=WHITE, width=3)
    draw_txt(d, 66, 54, t, f, WHITE)
    if credit:
        cf = font("Regular", 22)
        draw_txt(d, W - 44 - tw(d, credit, cf), H - 44, credit, cf, (220, 220, 220))


def slide_photo(S, H):
    img = cover_fit(S["photo"], H, tuple(S.get("focus", (0.5, 0.5))))
    img = shade(img, S.get("dark", 0.2), S.get("grad_from", 0.45), S.get("grad_to", 0.92))
    d = ImageDraw.Draw(img)
    k = H / 1350
    if S.get("quote"):
        qf = font("ExtraBold", 50)
        ql = wrap(d, S["quote"], qf, W - 160)
        y = int(S.get("quote_y", 0.13) * H)
        items = []
        for l in ql:
            items.append(((W - tw(d, l, qf)) / 2, y, l, qf, WHITE))
            y += 66
        shadow_text_layer(img, items)
        d = ImageDraw.Draw(img)
    for b in S.get("boxes", []):
        caption_box(d, b["text"], int(b["y"] * H), b.get("align", "center"), b.get("size", 40),
                    b.get("max_w", 900), b.get("dark", False))
    for bb in S.get("bubbles", []):
        bubble(d, bb["text"], bb["x"] * W, bb["y"] * H, tuple(bb.get("tail", (1, 1))), bb.get("size", 36))
    if S.get("title"):
        headline(img, S["title"], int(S.get("title_bottom", 0.93) * H), S.get("title_size", 78))
        d = ImageDraw.Draw(img)
    if S.get("stats"):
        y = int(S.get("stats_y", 0.70) * H)
        sf = font("Black", 54)
        lf = font("SemiBold", 30)
        n = len(S["stats"])
        bw = (W - 108 - 20 * (n - 1)) / n
        for i, st in enumerate(S["stats"]):
            x = 54 + i * (bw + 20)
            d.rounded_rectangle((x, y, x + bw, y + 150 * min(k, 1.2)), radius=24, fill=(15, 15, 20), outline=(90, 90, 100), width=2)
            draw_txt(d, x + (bw - tw(d, st["label"], lf)) / 2, y + 22, st["label"], lf, (200, 200, 210))
            v = st["value"]
            col = (120, 160, 255) if v.startswith("-") else (255, 92, 92) if v.startswith("+") else WHITE
            draw_txt(d, x + (bw - tw(d, v, sf)) / 2, y + 66, v, sf, col)
    if S.get("tag"):
        tf = font("Black", 40)
        t = S["tag"]
        y0 = int(S.get("title_bottom", 0.93) * H) - (S.get("title_size", 78) + 20) * len(S.get("title", [])) - 86
        d.rounded_rectangle((60, y0, 60 + tw(d, t, tf) + 48, y0 + 64), radius=12, fill=RED)
        draw_txt(d, 84, y0 + 8, t, tf, WHITE)
    brand(d, H)  # 출처는 카드에 넣지 않고 캡션에 표기
    return img


def slide_diagram(S, H):
    img = Image.new("RGB", (W, H), (245, 245, 247))
    d = ImageDraw.Draw(img)
    k = H / 1350
    top = int(90 * k) + 40
    caption_box(d, S["head"], top, "center", 42)
    cx, cy = W / 2, top + 300 * k
    r = 115

    def node(x, y, label, sub, col):
        d.ellipse((x - r, y - r, x + r, y + r), fill=WHITE, outline=col, width=10)
        f = font("Black", 40)
        draw_txt(d, x - tw(d, label, f) / 2, y - 26, label, f, INK)
        sf = font("SemiBold", 28)
        draw_txt(d, x - tw(d, sub, sf) / 2, y + r + 18, sub, sf, (70, 70, 80))

    left = (cx - 300, cy + 330 * k)
    right = (cx + 300, cy + 330 * k)
    for (x, y), col in ((left, PURPLE), (right, (40, 160, 90))):
        d.line((cx, cy + r, cx, cy + r + 60, x, cy + r + 60, x, y - r), fill=col, width=8, joint="curve")
    node(cx, cy, S["center"]["label"], S["center"]["sub"], INK)
    node(*left, S["left"]["label"], S["left"]["sub"], PURPLE)
    node(*right, S["right"]["label"], S["right"]["sub"], (40, 160, 90))
    y = int(right[1] + r + 110 * k)
    bf = font("Black", 44)
    for line in S["bottom"]:
        x = (W - sum(tw(d, t, bf) for t, _ in line)) / 2
        for t, style in line:
            w = tw(d, t, bf)
            if style == "hl":
                d.rectangle((x - 4, y + 2, x + w + 4, y + 56), fill=PURPLE)
                draw_txt(d, x, y, t, bf, WHITE)
            else:
                draw_txt(d, x, y, t, bf, INK)
            x += w
        y += 70
    if S.get("note"):
        nf = font("Regular", 24)
        for l in wrap(d, S["note"], nf, W - 140):
            draw_txt(d, (W - tw(d, l, nf)) / 2, H - 120 * k, l, nf, (110, 110, 120))
            y += 34
    f = font("Bold", 30)
    d.rounded_rectangle((44, 44, 44 + tw(d, "NewEcon", f) + 44, 98), radius=27, outline=INK, width=3)
    draw_txt(d, 66, 54, "NewEcon", f, INK)
    return img


def render(D, H):
    out = []
    for S in D["slides"]:
        out.append(slide_diagram(S, H) if S.get("kind") == "diagram" else slide_photo(S, H))
    if D.get("outro", True):  # 모든 게시물·릴스 끝에 시그니처 장 ("outro": false 로 끔)
        from outro import outro
        out.append(outro(H))
    return out


ROOT = os.path.dirname(os.path.abspath(__file__))


def add_music(mp4, music, start=0.0, lufs=-18):
    """Mux a CC0 background track into mp4 (loops if short, fades in/out, loudness-normalised)."""
    import subprocess
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                               capture_output=True, text=True).stdout.strip())
    tmp = mp4 + ".tmp.mp4"
    af = (f"[1:a]atrim=0:{dur:.2f},asetpts=PTS-STARTPTS,loudnorm=I={lufs}:TP=-1.5,"
          f"afade=t=in:d=0.8,afade=t=out:st={max(dur - 1.5, 0):.2f}:d=1.5[a]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", mp4,
                    "-stream_loop", "-1", "-ss", str(start), "-i", music,
                    "-filter_complex", af, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-t", f"{dur:.2f}", "-movflags", "+faststart", tmp],
                   check=True)
    os.replace(tmp, mp4)


def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    D = json.load(open(src))
    base = os.path.dirname(os.path.abspath(src))
    for S in D["slides"]:
        p = S.get("photo")
        if p and not os.path.isabs(p):
            # relative to the data file, else relative to the repo root (e.g. photos/library/x.jpg)
            a = os.path.join(base, p)
            S["photo"] = a if os.path.exists(a) else os.path.join(ROOT, p)
    for i, im in enumerate(render(D, 1350), 1):
        im.save(os.path.join(out, f"card_{i}.jpg"), quality=92)
    frames = render(D, 1920)
    frames[0].save(os.path.join(out, "reel_cover.jpg"), quality=92)
    make_video(frames, os.path.join(out, "reel.mp4"), sec=D.get("sec", 3.6))
    m = D.get("music")  # {"file": "music/library/bgm_01.mp3", "start": 20}
    if m:
        p = m["file"] if os.path.isabs(m["file"]) else os.path.join(ROOT, m["file"])
        add_music(os.path.join(out, "reel.mp4"), p, m.get("start", 0))
    print("ok", out)


if __name__ == "__main__":
    main()
