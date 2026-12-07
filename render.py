#!/usr/bin/env python3
"""NewEcon 데일리 증시 브리핑 렌더러.

data.json(그날의 콘텐츠) → 카드뉴스 JPG 5장(1080x1350) + 릴스 MP4(1080x1920).
사용: python3 render.py data.json out_dir
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.environ.get("NEWECON_FONT_DIR", os.path.join(HERE, "fonts"))
CJK_FALLBACK = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"

BG = (233, 233, 236)
WHITE = (255, 255, 255)
INK = (25, 25, 25)
SUB = (90, 90, 96)
ORANGE = (255, 110, 32)
BLUE = (46, 76, 243)
RED = (232, 52, 52)
LINE = (200, 200, 206)
W = 1080

_font_cache = {}


def font(weight, size):
    key = (weight, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(
            os.path.join(FONT_DIR, f"Pretendard-{weight}.otf"), size)
    return _font_cache[key]


def cjk(size):
    key = ("cjk", size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(CJK_FALLBACK, size)
    return _font_cache[key]


def is_hanja(ch):
    return 0x4E00 <= ord(ch) <= 0x9FFF


def run_width(d, text, f):
    w = 0
    for ch in text:
        ff = cjk(f.size) if is_hanja(ch) else f
        w += d.textlength(ch, font=ff)
    return w


def draw_runs(d, x_center, y, runs, weight, size):
    """runs: [(text, color)] — 한 줄을 가운데 정렬로 그린다. 한자는 대체 글꼴."""
    f = font(weight, size)
    total = sum(run_width(d, t, f) for t, _ in runs)
    x = x_center - total / 2
    for text, color in runs:
        for ch in text:
            ff = cjk(size) if is_hanja(ch) else f
            d.text((x, y), ch, font=ff, fill=color)
            x += d.textlength(ch, font=ff)


def text_c(d, xc, y, text, f, fill):
    w = d.textlength(text, font=f)
    d.text((xc - w / 2, y), text, font=f, fill=fill)


def wrap(d, text, f, max_w):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            t = (cur + " " + word).strip()
            if d.textlength(t, font=f) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def pill(d, x, y, text, f, bg, fg, pad_x=28, h=58):
    w = d.textlength(text, font=f) + pad_x * 2
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=bg)
    bbox = d.textbbox((0, 0), text, font=f)
    th = bbox[3] - bbox[1]
    d.text((x + pad_x, y + (h - th) / 2 - bbox[1]), text, font=f, fill=fg)
    return w


def base(H, page_no=None, last=False):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    if page_no is not None:
        d.rounded_rectangle((490, -30, 590, 82), radius=18, fill=ORANGE)
        text_c(d, 540, 18, f"{page_no:02d}", font("Black", 38), WHITE)
    # footer
    d.rectangle((0, H - 100, W, H), fill=BLUE)
    d.text((70, H - 68), "NewEcon", font=font("SemiBold", 30), fill=WHITE)
    right = "@newecon_guide" if last else "Next ▶▶"
    rf = font("Bold", 30)
    d.text((W - 70 - d.textlength(right, font=rf), H - 68), right, font=rf, fill=WHITE)
    return img, d


def card(d, top, bottom):
    d.rounded_rectangle((60, top, W - 60, bottom), radius=60, fill=WHITE)


def candles(d, x0, y0, w, h, n=9, seed_moves=None):
    """하락 마감을 표현한 단순 캔들 차트(파랑=하락, 빨강=상승)."""
    moves = seed_moves or [0.6, -0.4, 0.5, -0.3, 0.2, -0.8, -0.5, -1.0, -1.3]
    level = 0.0
    lv = []
    for m in moves:
        lv.append((level, level + m))
        level += m
    lo = min(min(a, b) for a, b in lv) - 0.4
    hi = max(max(a, b) for a, b in lv) + 0.4
    cw = w / n

    def Y(v):
        return y0 + h - (v - lo) / (hi - lo) * h

    for i, (o, c) in enumerate(lv):
        col = RED if c >= o else BLUE
        cx = x0 + cw * i + cw / 2
        d.line((cx, Y(max(o, c) + 0.25), cx, Y(min(o, c) - 0.25)), fill=col, width=6)
        top, bot = Y(max(o, c)), Y(min(o, c))
        d.rounded_rectangle((cx - cw * 0.28, top, cx + cw * 0.28, max(bot, top + 8)),
                            radius=6, fill=col)


# ---------------------------------------------------------------- slides

def slide_cover(D, H):
    img, d = base(H)
    content_h = 1060
    top = (H - 100 - content_h) // 2 + 10
    card(d, top, top + content_h)
    text_c(d, 540, top + 70, D["cover"]["kicker"], font("SemiBold", 40), SUB)
    draw_runs(d, 540, top + 140, [(D["cover"]["line1"], INK)], "Black", 128)
    line2 = D["cover"].get("line2_runs", [["한눈에 ", "orange"], ["정리", "blue"]])
    draw_runs(d, 540, top + 290, [(t, {"ink": INK, "orange": ORANGE, "blue": BLUE}[c]) for t, c in line2], "Black", 128)
    df = font("Bold", 34)
    dw = d.textlength(D["date_label"], font=df) + 60
    d.rounded_rectangle((540 - dw / 2, top + 460, 540 + dw / 2, top + 520), radius=30, fill=(236, 236, 240))
    text_c(d, 540, top + 470, D["date_label"], df, INK)
    candles(d, 170, top + 590, 740, 380)
    return img


def slide_market(D, H, key, page_no):
    M = D[key]
    img, d = base(H, page_no)
    content_h = 1000
    top = (H - 100 - content_h) // 2 + 20
    card(d, top, top + content_h)
    text_c(d, 540, top + 60, M["sub"], font("SemiBold", 40), SUB)
    colors = {"ink": INK, "orange": ORANGE, "blue": BLUE}
    if M.get("title_runs"):
        title = [(t, colors[c]) for t, c in M["title_runs"]]
    else:
        title = [(M["title"][0] + " ", INK), ("시장 ", ORANGE), ("마감", BLUE)]
    draw_runs(d, 540, top + 120, title, "Black", 104)
    y = top + 290
    for it in M["items"]:
        d.rounded_rectangle((130, y, W - 130, y + 300), radius=48, outline=LINE, width=5, fill=WHITE)
        text_c(d, 540, y + 36, it["name"], font("Medium", 34), INK)
        text_c(d, 540, y + 86, it["value"], font("Black", 120), INK)
        up = it["chg"].startswith("+")
        arrow = "▲" if up else "▼"
        col = RED if up else BLUE
        text_c(d, 540, y + 232, f"{arrow} {it['chg_pt']} ({it['chg']})", font("Bold", 38), col)
        y += 330
    return img


def slide_text(D, H, key, page_no, last=False):
    S = D[key]
    img, d = base(H, page_no, last=last)
    content_h = 1120
    top = max(115, (H - 100 - content_h) // 2 + 20)
    # 제목 두 줄은 카드 위 배경에, 카드는 제목 아래에서 시작 (겹침 금지)
    title_top = top
    draw_runs(d, 540, title_top, S["title1"], "Black", 92)
    draw_runs(d, 540, title_top + 108, S["title2"], "Black", 92)
    card_top = title_top + 108 + 92 + 40
    card(d, card_top, top + content_h)
    # visual area
    vy = card_top + 110
    if S.get("bars"):
        bars_chart(d, 130, vy, W - 260, 330, S["bars"])
    elif S.get("flow"):
        flow(d, 130, vy, W - 260, 330, S["flow"])
    # pills
    py = vy + 370
    x = 130
    for tag in S["tags"]:
        x += pill(d, x, py, tag, font("Bold", 32), ORANGE, WHITE) + 16
    # subtitle & body
    d.text((130, py + 90), S["subtitle"], font=font("ExtraBold", 46), fill=INK)
    bf = font("Regular", 36)
    by = py + 160
    for line in wrap(d, S["body"], bf, W - 260):
        d.text((130, by), line, font=bf, fill=(55, 55, 60))
        by += 54
    return img


def slide_term(D, H, page_no, last=True):
    """오늘의 경제 용어 전용: 사전(辭典) 카드 형식.
    term: word / en / definition / steps[2~3] / today / tags"""
    S = D["term"]
    img, d = base(H, page_no, last=last)
    content_h = 1100
    top = max(115, (H - 100 - content_h) // 2 + 20)
    card(d, top, top + content_h)
    x0, x1 = 130, W - 130
    # 머리 배지
    lf = font("Bold", 32)
    lw = d.textlength("오늘의 경제 용어", font=lf) + 60
    pill(d, 540 - lw / 2, top + 50, "오늘의 경제 용어", lf, BLUE, WHITE, pad_x=30)
    # 표제어
    wf = font("Black", 120)
    while run_width(d, S["word"], wf) > x1 - x0 and wf.size > 70:
        wf = font("Black", wf.size - 6)
    draw_runs(d, 540, top + 130, [(S["word"], INK)], "Black", wf.size)
    y = top + 130 + wf.size + 22
    if S.get("en"):
        text_c(d, 540, y, S["en"], font("SemiBold", 38), SUB)
        y += 60
    # 구분선
    d.line((x0 + 120, y + 10, x1 - 120, y + 10), fill=LINE, width=3)
    y += 40
    # 뜻 박스
    df = font("Bold", 40)
    lines = wrap(d, S["definition"], df, x1 - x0 - 60 - 110)
    bh = max(130, 50 + 56 * len(lines))
    d.rounded_rectangle((x0, y, x1, y + bh), radius=30, fill=(255, 240, 230))
    pill(d, x0 + 24, y + bh / 2 - 29, "뜻", font("Black", 32), ORANGE, WHITE, pad_x=24)
    ty = y + bh / 2 - 28 * len(lines)
    for ln in lines:
        d.text((x0 + 130, ty), ln, font=df, fill=INK)
        ty += 56
    y += bh + 36
    # 작동 순서
    sf = font("SemiBold", 36)
    for i, st in enumerate(S.get("steps", []), 1):
        sl = wrap(d, st, sf, x1 - x0 - 100)
        sh = max(70, 18 + 50 * len(sl))
        cy = y + 33
        d.ellipse((x0, cy - 26, x0 + 52, cy + 26), fill=BLUE)
        text_c(d, x0 + 26, cy - 22, str(i), font("Black", 34), WHITE)
        ty = y + 8
        for ln in sl:
            d.text((x0 + 80, ty), ln, font=sf, fill=(45, 45, 50))
            ty += 50
        y += sh + 14
    # 오늘은?
    if S.get("today"):
        tf = font("Medium", 34)
        tl = wrap(d, S["today"], tf, x1 - x0 - 60)
        th = 90 + 48 * len(tl)
        ty0 = top + content_h - 50 - th
        d.rounded_rectangle((x0, ty0, x1, ty0 + th), radius=30, fill=(244, 246, 255))
        d.text((x0 + 30, ty0 + 24), "오늘 시장에서는?", font=font("ExtraBold", 34), fill=BLUE)
        yy = ty0 + 74
        for ln in tl:
            d.text((x0 + 30, yy), ln, font=tf, fill=INK)
            yy += 48
    return img


def bars_chart(d, x, y, w, h, bars):
    d.rounded_rectangle((x, y, x + w, y + h), radius=36, fill=(244, 246, 255))
    n = len(bars)
    maxv = max(abs(b["v"]) for b in bars)
    row = (h - 40) / n
    lf = font("Bold", 32)
    vf = font("ExtraBold", 32)
    label_w = 210
    for i, b in enumerate(bars):
        cy = y + 20 + row * i + row / 2
        d.text((x + 30, cy - 20), b["label"], font=lf, fill=INK)
        bw = (w - label_w - 190) * abs(b["v"]) / maxv
        bx = x + 30 + label_w
        col = BLUE if b["v"] < 0 else RED
        d.rounded_rectangle((bx, cy - 18, bx + bw, cy + 18), radius=18, fill=col)
        d.text((bx + bw + 16, cy - 20), f"{b['v']:+.2f}%", font=vf, fill=col)


def flow(d, x, y, w, h, steps):
    d.rounded_rectangle((x, y, x + w, y + h), radius=36, fill=(244, 246, 255))
    n = len(steps)
    gap = 70
    bw = (w - 60 - gap * (n - 1)) / n
    for i, s in enumerate(steps):
        bx = x + 30 + i * (bw + gap)
        col = ORANGE if i < n - 1 else BLUE
        d.rounded_rectangle((bx, y + 50, bx + bw, y + h - 50), radius=30, fill=col)
        f = font("ExtraBold", 38)
        lines = s.split("\n")
        ty = y + h / 2 - len(lines) * 26
        for ln in lines:
            text_c(d, bx + bw / 2, ty, ln, f, WHITE)
            ty += 52
        if i < n - 1:
            ax = bx + bw + 14
            cy = y + h / 2
            d.polygon([(ax, cy - 22), (ax + gap - 28, cy), (ax, cy + 22)], fill=INK)


COLORS = {"ink": INK, "orange": ORANGE, "blue": BLUE}


def to_runs(arr):
    return [(t, COLORS[c]) for t, c in arr]


def coins(d, x0, y0, w, h):
    """주말 정보 표지용: 계단식으로 쌓이는 동전 기둥."""
    n = 5
    cw = w / n
    for i in range(n):
        stack = i + 2
        cx = x0 + cw * i + cw / 2
        for j in range(stack):
            cy = y0 + h - 30 - j * 42
            col = ORANGE if j == stack - 1 else (BLUE if i % 2 else (90, 115, 250))
            d.ellipse((cx - cw * 0.36, cy - 22, cx + cw * 0.36, cy + 22), fill=col, outline=WHITE, width=4)


def slide_info_cover(D, H):
    img, d = base(H)
    content_h = 1060
    top = (H - 100 - content_h) // 2 + 10
    card(d, top, top + content_h)
    C = D["cover"]
    text_c(d, 540, top + 70, C["kicker"], font("SemiBold", 40), SUB)
    draw_runs(d, 540, top + 140, to_runs(C["line1_runs"]), "Black", 128)
    draw_runs(d, 540, top + 290, to_runs(C["line2_runs"]), "Black", 128)
    df = font("Bold", 34)
    dw = d.textlength(D["date_label"], font=df) + 60
    d.rounded_rectangle((540 - dw / 2, top + 460, 540 + dw / 2, top + 520), radius=30, fill=(236, 236, 240))
    text_c(d, 540, top + 470, D["date_label"], df, INK)
    coins(d, 170, top + 600, 740, 380)
    return img


def slide_info(D, H, S, page_no, last=False):
    """sub / title_runs / points[{label,value}] (2~3개) / body."""
    img, d = base(H, page_no, last=last)
    content_h = 1080
    top = max(115, (H - 100 - content_h) // 2 + 20)
    card(d, top, top + content_h)
    text_c(d, 540, top + 60, S["sub"], font("SemiBold", 40), SUB)
    draw_runs(d, 540, top + 120, to_runs(S["title_runs"]), "Black", 96)
    pts = S["points"]
    n = len(pts)
    gap = 24
    bw = (W - 260 - gap * (n - 1)) / n
    py = top + 280
    for i, p in enumerate(pts):
        bx = 130 + i * (bw + gap)
        d.rounded_rectangle((bx, py, bx + bw, py + 250), radius=36, fill=(244, 246, 255))
        text_c(d, bx + bw / 2, py + 40, p["label"], font("SemiBold", 34), SUB)
        vf = font("Black", 68 if n == 3 else 84)
        val = p["value"]
        while d.textlength(val, font=vf) > bw - 30 and vf.size > 36:
            vf = font("Black", vf.size - 4)
        v = val.strip()
        col = BLUE if v.startswith(("-", "−", "▼")) else RED if v.startswith(("+", "▲")) else (BLUE if i % 2 else ORANGE)
        text_c(d, bx + bw / 2, py + 100, val, vf, col)
    bf = font("Regular", 42)
    by = py + 300
    for line in wrap(d, S["body"], bf, W - 260):
        d.text((130, by), line, font=bf, fill=(55, 55, 60))
        by += 64
    if S.get("tip"):
        tf = font("SemiBold", 36)
        lines = wrap(d, S["tip"], tf, W - 260 - 220)
        th = max(120, 44 + 52 * len(lines))
        ty0 = top + content_h - 60 - th
        d.rounded_rectangle((130, ty0, W - 130, ty0 + th), radius=30, fill=(255, 240, 230))
        pill(d, 160, ty0 + th / 2 - 29, "TIP", font("Black", 30), ORANGE, WHITE, pad_x=26)
        ty = ty0 + th / 2 - 26 * len(lines)
        for ln in lines:
            d.text((300, ty), ln, font=tf, fill=INK)
            ty += 52
    return img


def slide_checklist(D, H, S, page_no):
    img, d = base(H, page_no, last=True)
    content_h = 1080
    top = max(115, (H - 100 - content_h) // 2 + 20)
    card(d, top, top + content_h)
    text_c(d, 540, top + 60, S["sub"], font("SemiBold", 40), SUB)
    draw_runs(d, 540, top + 120, to_runs(S["title_runs"]), "Black", 96)
    y = top + 290
    f = font("Bold", 42)
    for item in S["items"]:
        lines = wrap(d, item, f, W - 330)
        h = 56 + 58 * len(lines)
        d.rounded_rectangle((130, y, W - 130, y + h), radius=30, fill=(244, 246, 255))
        d.ellipse((160, y + h / 2 - 22, 204, y + h / 2 + 22), fill=BLUE)
        d.line((170, y + h / 2, 180, y + h / 2 + 10, 196, y + h / 2 - 10), fill=WHITE, width=6)
        ty = y + 26
        for ln in lines:
            d.text((232, ty), ln, font=f, fill=INK)
            ty += 58
        y += h + 28
    return img


def render_info(D, H):
    slides = [slide_info_cover(D, H)]
    for i, S in enumerate(D["slides"], 1):
        slides.append(slide_info(D, H, S, i))
    slides.append(slide_checklist(D, H, D["checklist"], len(D["slides"]) + 1))
    return slides


def slide_breaking_cover(D, H):
    img, d = base(H)
    content_h = 1000
    top = (H - 100 - content_h) // 2 + 10
    card(d, top, top + content_h)
    C = D["cover"]
    # 속보 배지
    bf = font("Black", 54)
    bw = d.textlength("속보", font=bf) + 90
    d.rounded_rectangle((540 - bw / 2, top + 70, 540 + bw / 2, top + 160), radius=45, fill=RED)
    text_c(d, 540, top + 84, "속보", bf, WHITE)
    text_c(d, 540, top + 200, C["time_label"], font("SemiBold", 38), SUB)
    y = top + 290
    for line in C["headline_runs"]:
        draw_runs(d, 540, y, to_runs(line), "Black", 104)
        y += 140
    # 핵심 수치 띠
    if C.get("stat"):
        sy = top + content_h - 260
        d.rounded_rectangle((130, sy, W - 130, sy + 180), radius=40, fill=(244, 246, 255))
        text_c(d, 540, sy + 30, C["stat"]["label"], font("SemiBold", 36), SUB)
        up = C["stat"]["value"].strip().startswith("+")
        text_c(d, 540, sy + 78, C["stat"]["value"], font("Black", 72), RED if up else BLUE)
    return img


def render_breaking(D, H):
    slides = [slide_breaking_cover(D, H)]
    n = len(D["slides"])
    for i, S in enumerate(D["slides"], 1):
        slides.append(slide_info(D, H, S, i, last=(i == n)))
    return slides


def render_all(D, H):
    if D.get("type") == "breaking":
        return render_breaking(D, H)
    if D.get("type") == "info":
        return render_info(D, H)
    runs = lambda arr: [(t, {"ink": INK, "orange": ORANGE, "blue": BLUE}[c]) for t, c in arr]
    for k in ("issue", "term"):
        for t in ("title1", "title2"):
            if D[k].get(t) and isinstance(D[k][t][0], list):
                D[k][t] = runs(D[k][t])
    return [
        slide_cover(D, H),
        slide_market(D, H, "kr", 1),
        slide_market(D, H, "us", 2),
        slide_text(D, H, "issue", 3),
        slide_term(D, H, 4) if D["term"].get("word") else slide_text(D, H, "term", 4, last=True),
    ]


def make_video(frames, out_mp4, sec=3.2, fade=0.5):
    tmp = os.path.dirname(out_mp4)
    paths = []
    for i, im in enumerate(frames):
        p = os.path.join(tmp, f"_reel_{i}.png")
        im.save(p)
        paths.append(p)
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for p in paths:
        args += ["-loop", "1", "-t", str(sec), "-framerate", "30", "-i", p]
    args += ["-f", "lavfi", "-t", str(sec * len(paths)), "-i", "anullsrc=r=44100:cl=stereo"]
    # xfade 체인
    chain = []
    prev = "[0:v]"
    offset = sec - fade
    for i in range(1, len(paths)):
        out = f"[v{i}]"
        chain.append(f"{prev}[{i}:v]xfade=transition=slideleft:duration={fade}:offset={offset:.2f}{out}")
        prev = out
        offset += sec - fade
    chain.append(f"{prev}format=yuv420p[vout]")
    total = sec * len(paths) - fade * (len(paths) - 1)
    args += ["-filter_complex", ";".join(chain), "-map", "[vout]", "-map", f"{len(paths)}:a",
             "-t", f"{total:.2f}", "-c:v", "libx264", "-profile:v", "high", "-preset", "medium",
             "-crf", "20", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out_mp4]
    subprocess.run(args, check=True)
    for p in paths:
        os.remove(p)


def main():
    data_path, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    with open(data_path, encoding="utf-8") as fp:
        raw = fp.read()
    feed = render_all(json.loads(raw), 1350)
    for i, im in enumerate(feed, 1):
        im.save(os.path.join(out_dir, f"card_{i}.jpg"), quality=92)
    reel = render_all(json.loads(raw), 1920)
    reel[0].save(os.path.join(out_dir, "reel_cover.jpg"), quality=92)
    make_video(reel, os.path.join(out_dir, "reel.mp4"))
    print("ok", out_dir)


if __name__ == "__main__":
    main()
