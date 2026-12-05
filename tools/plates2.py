# -*- coding: utf-8 -*-
"""그림 글자 2차 (2026-12-05): 달 판 1月~12月 · 대사 화면 능력치 가로 라벨 · 선택 화면 능력치 세로 라벨
  원본 = work/nest/<PPB>_<오프셋>.bin (tools/nested.py) · 색 = 스테이트 CRAM 뱅크
  글자 지우기 = 줄마다 최빈값과 다른 화소(글자) → 같은 열 ±2·±4 줄(디더 위상 같음)의 바탕 값으로 메움
  한글 = 단색(그 칸 원래 글자에서 가장 많이 쓴 색), 원래 글자 잉크 범위 안
python tools/plates2.py → work/check/plates2_preview.png (원본|한글, 실제 색)"""
import os, sys, collections
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nested, vdp2render as V, aa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
G = 'C:/claude/utils/font/Galmuri-v2.40.3/'
B11 = (G + 'Galmuri11-Bold.ttf', 12)     # 잉크 높이 11
R9 = (G + 'Galmuri9.ttf', 10)            # 잉크 높이 9(세로 라벨)
LABEL = ['파워', '맷집', '테크닉', '풋워크', '체력', '근성']      # 원본 순서 パワー タフ テクニック フットワーク スタミナ ガッツ


def load(name):
    return nested.frames(open(os.path.join(ROOT, 'work/nest', name), 'rb').read())


def text_mask(a):
    """줄마다 최빈값과 다른 화소"""
    m = np.zeros(a.shape, bool)
    for y in range(a.shape[0]):
        mode = collections.Counter(a[y].tolist()).most_common(1)[0][0]
        m[y] = a[y] != mode
    return m


def erase(a, m):
    out = a.copy(); h, w = a.shape
    for y, x in zip(*np.nonzero(m)):
        for dy in (2, -2, 4, -4, 6, -6, 1, -1, 3, -3):
            yy = y + dy
            if 0 <= yy < h and not m[yy, x]:
                out[y, x] = a[yy, x]; break
    return out


def glyph(text, font, maxw=999):
    """픽셀 글꼴 제 크기(줄이기 없음), 폭 넘으면 가로로만 좁힘"""
    im = Image.new('L', (400, 40), 0); ImageDraw.Draw(im).text((4, 4), text, font=ImageFont.truetype(*font), fill=255)
    a = np.asarray(im) > 128; ys, xs = np.nonzero(a); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    if a.shape[1] > maxw:
        a = np.asarray(Image.fromarray(a.astype(np.uint8) * 255).resize((maxw, a.shape[0]), Image.NEAREST)) > 128
    return a


def vglyph(text, font, maxw):
    gl = [glyph(c, font, maxw) for c in text]; W = max(g.shape[1] for g in gl)
    out = np.zeros((sum(g.shape[0] for g in gl) + len(gl) - 1, W), bool); y = 0
    for g in gl:
        x = (W - g.shape[1]) // 2; out[y:y + g.shape[0], x:x + g.shape[1]] = g; y += g.shape[0] + 1
    return out


def put(a, box, glyph, color):
    """box = (x0, y0, x1, y1) 원래 글자 잉크 범위 — 그 가운데에"""
    x0, y0, x1, y1 = box; h, w = glyph.shape
    x = x0 + (x1 - x0 - w) // 2; y = y0 + (y1 - y0 - h) // 2
    sub = a[y:y + h, x:x + w]; sub[glyph] = color


def clean_rows(sub):
    """세로 라벨 칸: 값 2종 이하 줄 = 바탕 줄 → 다른 줄은 같은 위상(±2k)의 가장 가까운 바탕 줄로"""
    h = sub.shape[0]; ok = [len(set(sub[y].tolist())) <= 2 for y in range(h)]
    out = sub.copy()
    for y in range(h):
        if ok[y]:
            continue
        for d in range(2, h, 2):
            for yy in (y - d, y + d):
                if 0 <= yy < h and ok[yy]:
                    out[y] = sub[yy]; break
            else:
                continue
            break
    return out


GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'


def redraw_column(sub, pal):
    """세로 라벨 칸 판 다시 그리기: 줄 최빈색 → 세로 5줄 평균(매끈한 금속 그라데이션) → 그 칸 바탕 번호 중 두 가까운 색 2×2 디더"""
    h, w = sub.shape
    modes = [collections.Counter(sub[y].tolist()).most_common(1)[0][0] for y in range(h)]
    allowed = sorted(set(modes))
    tgt = np.array([pal[m] for m in modes])
    sm = np.array([tgt[max(0, y - 2):y + 3].mean(0) for y in range(h)])
    P = pal[allowed]; out = np.zeros((h, w), np.uint8)
    for y in range(h):
        d = ((P - sm[y]) ** 2).sum(1); o = np.argsort(d); i0, i1 = o[0], o[1]
        c0, c1 = P[i0], P[i1]; seg = c1 - c0
        t = float(np.clip(((sm[y] - c0) * seg).sum() / max(1e-6, (seg * seg).sum()), 0, 1))
        for x in range(w):
            thr = (0.25, 0.75)[(x + y) & 1]             # 2×2 체커 디더
            out[y, x] = allowed[i1] if t > thr else allowed[i0]
    return out


def main():
    items = []                                    # (제목, 원본, 한글, 팔레트)
    _, _, ct = V.load('talk'); _, _, cs = V.load('select')
    # 1) 달 판 40×16: 바탕 1(흰) · 글자 검정(15), 회색 사다리(2~14)로 안티
    pal = aa.pal_rgb(ct[0x730:0x740]); allowed = list(range(1, 16))
    months = load('TRANER_08E5C.bin') + load('TRANER_090BC.bin')
    for k, a in enumerate(months):
        b = a.copy(); m = (a != 1); m[:, 38:] = False; b[m] = 1
        g = aa.fit(aa.big('%d월' % (k + 1), GOTH, 11), 33)
        cov = aa.cover(g, 40, 16, (38 - g.shape[1] / aa.SCALE) / 2, 2.5)
        b = aa.compose(b, pal, allowed, cov, pal[15])
        items.append(('%d month' % (k + 1), a, b, ct[0x730:0x740])); OUT.append(('TRANER_08E5C' if k < 6 else 'TRANER_090BC', k % 6, a, b))
    # 2) 대사 화면 가로 라벨: 빈 칸 공유(줄 최빈값) + 글자 15 안티
    pal = aa.pal_rgb(ct[0x740:0x750])
    srcs = [load(nm)[0] for nm in ('TRANER_09848.bin', 'LOAD_0838C.bin')]
    pos = [(1, 1), (1, 17), (1, 33), (113, 1), (113, 17), (113, 33)]          # パワー タフ テクニック / フットワーク スタミナ ガッツ
    stack = np.stack([a[y:y + 14, x:x + 46] for a in srcs for x, y in pos])
    blank = np.zeros(stack.shape[1:], np.uint8)
    for yy in range(14):
        blank[yy, :] = collections.Counter(stack[:, yy, 1:-1].ravel().tolist()).most_common(1)[0][0]
        for xx in (0, 45):
            blank[yy, xx] = collections.Counter(stack[:, yy, xx].tolist()).most_common(1)[0][0]
    allowed = sorted(set(np.unique(blank).tolist()) | {15, 14, 13, 12})
    for nm, a in zip(('TRANER_09848', 'LOAD_0838C'), srcs):
        b = a.copy()
        for k, (x, y) in enumerate(pos):
            g = aa.fit(aa.big(LABEL[k], GOTH, 11), 42)
            cov = aa.cover(g, 46, 14, (46 - g.shape[1] / aa.SCALE) / 2, 1.5)
            b[y:y + 14, x:x + 46] = aa.compose(blank, pal, allowed, cov, pal[15])
        items.append((nm, a, b, ct[0x740:0x750])); OUT.append((nm, 0, a, b))
    # 3) 선택 화면 세로 라벨 80×34: 칸 판 새로 그림 + 세로 글자 15 안티
    pal = aa.pal_rgb(cs[0x720:0x730])
    a = load('CHRSELE_06BF2.bin')[1]; b = a.copy()
    for k in range(6):
        x0 = 4 + k * 12
        plate = redraw_column(a[1:31, x0:x0 + 11], pal)
        g = aa.fit(aa.big(LABEL[k], GOTH, 28 if len(LABEL[k]) == 3 else 21, vertical=True, gap=1.5), 9)
        cov = aa.cover(g, 11, 30, (11 - g.shape[1] / aa.SCALE) / 2, (30 - g.shape[0] / aa.SCALE) / 2)
        allowed = sorted(set(np.unique(plate).tolist()) | {15, 14, 12, 13})
        src = a[1:31, x0:x0 + 11]; txt = collections.Counter()
        for y in range(30):
            top2 = {v for v, _ in collections.Counter(src[y].tolist()).most_common(2)}
            txt.update(v for v in src[y].tolist() if v not in top2)
        tc = min((v for v, _ in txt.most_common(4)), key=lambda v: pal[v].sum())   # 그 칸 원래 글자색 중 가장 진한 것
        allowed = sorted(set(allowed) | {tc})
        b[1:31, x0:x0 + 11] = aa.compose(plate, pal, allowed, cov, pal[tc])
    items.append(('CHRSELE vertical', a, b, cs[0x720:0x730])); OUT.append(('CHRSELE_06BF2', 1, a, b))

    Z = 3; pad = 8
    W = max(it[1].shape[1] for it in items) * Z * 2 + pad * 3 + 120
    H = sum(it[1].shape[0] * Z + pad for it in items) + pad
    im = Image.new('RGB', (W, H), (30, 30, 30)); d = ImageDraw.Draw(im); y = pad
    for title, a, b, pal in items:
        rgb = aa.pal_rgb(pal).astype(np.uint8); rgb[0] = (60, 70, 110)
        d.text((4, y), title, fill=(255, 255, 0))
        for i, x in enumerate((a, b)):
            p = Image.fromarray(rgb[x]).resize((x.shape[1] * Z, x.shape[0] * Z), Image.NEAREST)
            im.paste(p, (120 + i * (a.shape[1] * Z + pad), y))
        y += a.shape[0] * Z + pad
    out = os.path.join(ROOT, 'work/check/plates2_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
