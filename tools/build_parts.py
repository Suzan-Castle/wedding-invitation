"""꾸미기용 부위 그림 만들기

입력 (assets/characters/reference/)
  parts-body-1.png, parts-body-2.png : 민머리·민얼굴 몸 8명씩 (앞 6명이 하객)
  parts-hair.png                     : 헤어 12종 (배경 투명)
  parts-face.png                     : 눈 6, 코 4, 입 6, 볼터치 3

출력 (assets/characters/parts/)
  body-XX.png, hair-XX-<color>.png, eyes-XX.png, nose-XX.png, mouth-XX.png, blush-XX.png
  parts.json : 머리 기준점(가운데, 머리 꼭대기, 지름)과 발 위치

모든 몸은 머리 지름 D=84px, 머리 가운데 x=100, 머리 꼭대기 y=TOP 로 맞춰서
부위들을 같은 자리에 겹치기만 하면 되게 만든다. (화면에서는 절반 크기로 그림)
"""
import json, os
from collections import deque
import numpy as np
from PIL import Image

REF = "assets/characters/reference/"
OUT = "assets/characters/parts/"
os.makedirs(OUT, exist_ok=True)

D = 84            # 머리 지름 (2x 기준)
CW, CH = 200, 236 # 캔버스
CX, TOP = 100, 22 # 머리 가운데 x, 머리 꼭대기 y


def flood_bg(rgb, tol):
    """가장자리에서 배경색과 비슷한 픽셀을 따라 채워서 배경 마스크를 만든다"""
    h, w, _ = rgb.shape
    seen = np.zeros((h, w), bool)
    q = deque()
    for x in range(w):
        q.append((0, x)); q.append((h - 1, x))
    for y in range(h):
        q.append((y, 0)); q.append((y, w - 1))
    while q:
        y, x = q.popleft()
        if seen[y, x]:
            continue
        p = rgb[y, x]
        # 흰색이나 크림색 배경
        if min(np.abs(p - [254, 254, 254]).max(), np.abs(p - [254, 246, 236]).max()) > tol:
            continue
        seen[y, x] = True
        if y > 0: q.append((y - 1, x))
        if y < h - 1: q.append((y + 1, x))
        if x > 0: q.append((y, x - 1))
        if x < w - 1: q.append((y, x + 1))
    return seen


BGS = np.array([[254, 254, 254], [254, 246, 236]])


def defringe(rgba, passes=2):
    """배경을 지운 뒤 테두리에 남는 흰/크림색 번짐을 걷어내고 가장자리를 부드럽게.
    어두운 배경 위에서 캐릭터 둘레에 밝은 점선이 보이던 문제를 없앤다."""
    out = rgba.astype(float)
    a = out[:, :, 3] > 0

    def edge(m):
        n = np.zeros_like(m)
        n[1:] |= ~m[:-1]; n[:-1] |= ~m[1:]; n[:, 1:] |= ~m[:, :-1]; n[:, :-1] |= ~m[:, 1:]
        return m & n

    def bgdist(px):
        return np.min(np.abs(px[..., None, :3] - BGS).max(-1), -1)

    for _ in range(passes):
        e = edge(a)
        light = e & (bgdist(out) < 110)
        a &= ~light
    # 마지막 한 줄: 배경과 얼마나 다른지로 알파를 주고 배경색을 빼서 색을 되살림
    e = edge(a)
    d = bgdist(out)
    al = np.ones(a.shape)
    al[e] = np.clip(d[e] / 150, 0.35, 1)
    nearest = BGS[np.argmin(np.abs(out[..., None, :3] - BGS).max(-1), -1)]
    col = out[:, :, :3].copy()
    col[e] = np.clip((col[e] - (1 - al[e])[:, None] * nearest[e]) / al[e][:, None], 0, 255)
    res = np.dstack([col, np.where(a, al * 255, 0)])
    res[~a, :3] = 0
    return res.astype("uint8")


def columns(mask, min_w=30, merge_gap=12):
    occ = mask.any(0)
    segs, x, w = [], 0, len(occ)
    while x < w:
        if occ[x]:
            s = x
            while x < w and occ[x]:
                x += 1
            if x - s >= min_w:
                segs.append([s, x])
        x += 1
    out = []
    for s in segs:
        if out and s[0] - out[-1][1] < merge_gap:
            out[-1][1] = s[1]
        else:
            out.append(s)
    return out


def circle_fit(alpha, cx_hint=None):
    """위쪽 둥근 부분으로 원 반지름과 가운데를 추정 (귀·옆머리보다 위만 사용)"""
    ys, xs = np.nonzero(alpha)
    top = ys.min()
    if cx_hint is None:
        row = np.nonzero(alpha[top + 6])[0]
        cx_hint = (row.min() + row.max()) / 2
    rs, cs = [], []
    for d in range(8, 30, 2):
        row = alpha[top + d]
        xs_ = np.nonzero(row)[0]
        if len(xs_) == 0:
            continue
        # cx_hint 를 포함하는 연속 구간
        c = int(round(cx_hint))
        if not row[c]:
            continue
        l = c
        while l > 0 and row[l - 1]:
            l -= 1
        r = c
        while r < len(row) - 1 and row[r + 1]:
            r += 1
        wdt = r - l + 1
        rs.append((wdt * wdt / 4 + d * d) / (2 * d))
        cs.append((l + r) / 2)
    return top, float(np.median(rs)), float(np.median(cs))


def place(img, scale, ax, ay, tx, ty):
    """img 를 scale 배 하고 (ax,ay) 점이 캔버스 (tx,ty) 에 오게 놓는다 (밖으로 나가면 잘림)"""
    w, h = img.size
    im = img.convert("RGBa").resize((max(1, round(w * scale)), max(1, round(h * scale))),
                                    Image.LANCZOS).convert("RGBA")
    can = Image.new("RGBA", (CW, CH))
    ox, oy = round(tx - ax * scale), round(ty - ay * scale)
    sx0, sy0 = max(0, -ox), max(0, -oy)
    crop = im.crop((sx0, sy0, im.width, im.height))
    can.alpha_composite(crop, (max(0, ox), max(0, oy)))
    return can


meta = {"D": D, "canvas": [CW, CH], "cx": CX, "top": TOP, "bodies": [], "hair": [], "face": {}}

# ---------------- 몸 ----------------
body_names = [
    ("parts-body-1", ["mocha", "ribbon", "butter", "black", "sage", "rose"]),
    ("parts-body-2", ["navy", "tweed", "coral", "coat", "sky", "lilac"]),
]
bi = 0
for sheet, names in body_names:
    rgb = np.array(Image.open(REF + sheet + ".png").convert("RGB")).astype(int)
    bg = flood_bg(rgb, 28)
    rgba = defringe(np.dstack([rgb, np.where(bg, 0, 255)]).astype("uint8"))
    segs = columns(~bg)
    assert len(segs) >= 8, (sheet, len(segs))
    for i, name in enumerate(names):
        s, e = segs[i]
        sub = Image.fromarray(rgba[:, s:e])
        a = np.array(sub)[:, :, 3] > 0
        top, r, cx = circle_fit(a)
        bottom = np.nonzero(a.any(1))[0].max()
        scale = (D / 2) / r
        can = place(sub, scale, cx, top, CX, TOP)
        feet = round(TOP + (bottom - top) * scale)
        can.save(f"{OUT}body-{bi:02d}.png")
        meta["bodies"].append({"id": bi, "name": name, "feet": feet})
        bi += 1

# ---------------- 헤어 ----------------
COLORS = {
    "choco": None,
    "black": dict(v=0.42, s=0.45),
    "dark": dict(v=0.68, s=0.95),
    "milk": dict(v=1.22, s=0.78),
    "ash": dict(v=0.95, s=0.18, h=0.62),
    "rose": dict(v=1.05, s=0.55, h=0.98),
}


def recolor(img, spec):
    if spec is None:
        return img
    from matplotlib.colors import rgb_to_hsv, hsv_to_rgb
    a = np.array(img).astype(float) / 255
    hsv = rgb_to_hsv(a[:, :, :3])
    keep = (hsv[:, :, 1] < 0.2) & (hsv[:, :, 2] > 0.72)   # 리본처럼 밝은 무채색은 그대로
    nh = hsv.copy()
    if "h" in spec:
        nh[:, :, 0] = spec["h"]
    nh[:, :, 1] = np.clip(hsv[:, :, 1] * spec.get("s", 1), 0, 1)
    nh[:, :, 2] = np.clip(hsv[:, :, 2] * spec.get("v", 1), 0, 1)
    nh[keep] = hsv[keep]
    out = a.copy()
    out[:, :, :3] = hsv_to_rgb(nh)
    return Image.fromarray((out * 255).astype("uint8"))


hair = np.array(Image.open(REF + "parts-hair.png").convert("RGBA"))
alpha = hair[:, :, 3] > 40
ha = hair[:, :, 3].astype(float)
hair[:, :, 3] = np.where(alpha, np.clip((ha - 40) / 120, 0, 1) * 255, 0).astype("uint8")
hair[~alpha, :3] = 0
H_NAMES = ["long-bangs", "long-wave", "c-curl", "low-bun",
           "ponytail", "hush-cut", "short-bob", "half-ribbon",
           "two-block", "curtain", "dandy", "leaf"]
rows = [(0, 300), (300, 600), (600, 880)]
found = []
for (y0, y1) in rows:
    band = alpha[y0:y1]
    segs = columns(band, min_w=60, merge_gap=10)
    for (s, e) in segs[:4]:
        sub_a = band[:, s:e]
        ys = np.nonzero(sub_a.any(1))[0]
        sub = Image.fromarray(hair[y0 + ys.min():y0 + ys.max() + 1, s:e])
        sa = np.array(sub)[:, :, 3] > 0  # 계산용
        # 얼굴 구멍 가운데: 아래쪽에서 위로 올라가며 찾은 빈 구간의 가운데
        h_ = sa.shape[0]
        mid = sa.shape[1] // 2
        row = sa[int(h_ * 0.62)]
        l = mid
        while l > 0 and not row[l - 1]:
            l -= 1
        r_ = mid
        while r_ < len(row) - 1 and not row[r_ + 1]:
            r_ += 1
        hole_cx = (l + r_) / 2
        # 정수리: 구멍 가운데 세로줄에서 처음 나오는 머리카락
        crown = int(np.argmax(sa[:, int(round(hole_cx))]))
        top, R, cx = circle_fit(sa, cx_hint=hole_cx)
        found.append((sub, hole_cx, crown, R))

# 헤어는 모두 같은 머리 크기로 그려졌으니 배율은 하나로 (튀는 값은 중앙값으로 무시)
R_med = float(np.median([f[3] for f in found]))
scale = (D / 2 * 1.10) / R_med
lift = R_med * scale - D / 2        # 머리카락 두께만큼 정수리 위로
for hi, (sub, hole_cx, crown, R) in enumerate(found):
    for cname, spec in COLORS.items():
        can = place(recolor(sub, spec), scale, hole_cx, crown, CX, TOP - lift)
        can.save(f"{OUT}hair-{hi:02d}-{cname}.png")
    meta["hair"].append({"id": hi, "name": H_NAMES[hi]})
print("hair R", [round(f[3]) for f in found], "median", round(R_med))
meta["hairColors"] = list(COLORS.keys())

# ---------------- 얼굴 ----------------
face = np.array(Image.open(REF + "parts-face.png").convert("RGB")).astype(int)


def cut_cells(y0, y1, centers, half):
    parts = []
    for c in centers:
        x0, x1 = int(c - half), int(c + half)
        cell = face[y0:y1, x0:x1]
        bgm = flood_bg(cell, 12)
        a = ~bgm
        ys, xs = np.nonzero(a)
        rgba = defringe(np.dstack([cell, np.where(a, 255, 0)]).astype("uint8"), passes=1)
        im = Image.fromarray(rgba).crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        # 줄 가운데 기준 세로 위치(그림마다 높이 차이를 살림)
        cy = (ys.min() + ys.max()) / 2 - (y1 - y0) / 2
        parts.append((im, cy))
    return parts


eyes = cut_cells(130, 250, [40 + 181.7 * (i + 0.5) for i in range(6)], 88)
noses = cut_cells(345, 405, [348, 497, 659, 813], 60)
mouths = cut_cells(505, 585, [155, 328, 497, 669, 843, 1018], 80)
blush = cut_cells(685, 760, [282, 585, 885], 140)

eye_w = eyes[0][0].width
FS = (D * 0.60) / eye_w          # 얼굴 파츠 공통 배율
ROWY = {"eyes": 0.57, "nose": 0.71, "mouth": 0.80, "blush": 0.72}
for key, items in (("eyes", eyes), ("nose", noses), ("mouth", mouths), ("blush", blush)):
    meta["face"][key] = len(items)
    for i, (im, cy) in enumerate(items):
        w, h = im.size
        can = place(im, FS, w / 2, h / 2, CX, TOP + D * ROWY[key] + cy * FS)
        can.save(f"{OUT}{key}-{i:02d}.png")

json.dump(meta, open(OUT + "parts.json", "w"), ensure_ascii=False, indent=1)
print("bodies", len(meta["bodies"]), "hair", len(meta["hair"]), "face", meta["face"], "FS", round(FS, 3))
