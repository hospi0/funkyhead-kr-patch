# -*- coding: utf-8 -*-
"""그림 글자 6차 (2026-12-05): 벨트 이름판 BELTNAME.PHS 80×32 ×18 · «必殺ブロー一覧» VSBLOW.PCG 16×116
  BELTNAME 색 = VDP1 뱅크 0x750(선택 스테이트, 별명판과 같은 뱅크 — 벨트 화면 스테이트 없음, 미확인)
    판 안쪽 6~72열·5~26줄 = 은색 그라데이션(2~8) · 글자 몸통 15(진한 빨강) · 오른쪽 아래 흰 그림자 9 · 사이 a~e
    빈 판 = 18장에서 글자색(9~15) 뺀 화소 최빈값 공유(모자란 칸은 같은 줄 가까운 값)
    이름 = 짧은 이름판(48×14, 하스피 승인)과 같은 규칙: 성만
  VSBLOW 색 = 로딩 스테이트 VDP1 명령(텍스처 0x68000, 16×116) 색 뱅크 0x6E0 ✅
    회색 돌판 + 글자 14(진한 빨강) · 흰 테두리 3 · 사이 1·5·C → 판 = 글자색 뺀 이웃 메움, 세로 «필살블로일람»
python tools/plates6.py → work/check/plates6_preview.png"""
import os, sys, collections
import numpy as np
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nested, aa, vdp2render as V
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE
BELT = ['오카무라', '야베', '마사', '료', '아츠시', '케이지', '야마구치', '후지모토', '하라니시', '타케와카',
        '키무라', '미야카와', '호시다', '타카하시', '시마카와', '요코타', '몽키', 'AT 필드']


def inpaint(a, m, P, allowed):
    """m 칸을 이웃 평균 RGB 로 메운 뒤 allowed 중 최근접"""
    rgb = P[a].astype(float).copy(); known = ~m
    for _ in range(60):
        if known.all():
            break
        acc = np.zeros_like(rgb); cnt = np.zeros(a.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k2 = np.roll(np.roll(known, dy, 0), dx, 1); r2 = np.roll(np.roll(rgb, dy, 0), dx, 1)
            acc += r2 * k2[..., None]; cnt += k2
        f = (~known) & (cnt > 0); rgb[f] = acc[f] / cnt[f][:, None]; known |= f
    out = a.copy(); out[m] = aa.nearest(rgb, P, allowed)[m]
    return out


def vstack(text, font, H, gap):
    """세로 글자: 모든 글자를 «같은 글자 크기·같은 칸»에 그림(잉크 높이로 늘리지 않음 — 하스피 «로만 크고 줄 안 맞음»)"""
    from PIL import ImageDraw, ImageFont
    n = len(text); size = 200; f = ImageFont.truetype(font, size)
    cells = []
    for c in text:
        im = Image.new('L', (size * 2, size * 2), 0); ImageDraw.Draw(im).text((size // 2, size // 2), c, font=f, fill=255)
        cells.append(np.asarray(im) > 127)
    st = np.stack(cells); ys = np.nonzero(st.any((0, 2)))[0]; xs = np.nonzero(st.any((0, 1)))[0]
    cells = [c[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for c in cells]   # 공통 칸(전체 잉크 합집합)
    ch, cw = cells[0].shape; g = int(ch * gap)
    out = np.zeros((n * ch + (n - 1) * g, cw), bool)
    for k, c in enumerate(cells):
        out[k * (ch + g):k * (ch + g) + ch] = c
    th = int(H * S); tw = max(1, round(cw * th / out.shape[0]))
    return np.asarray(Image.fromarray(out.astype(np.uint8) * 255).resize((tw, th), Image.LANCZOS)) > 127


def main():
    items = []
    _, _, cs = V.load('select'); P = aa.pal_rgb(cs[0x750:0x760])
    fr = nested.frames(open(os.path.join(ROOT, 'work/unpk/BELTNAME.PHS'), 'rb').read())
    st = np.stack(fr); TXT = set(range(9, 16))
    blank = fr[0].copy(); y0, y1, x0, x1 = 5, 27, 6, 73
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = collections.Counter(v for v in st[:, y, x].tolist() if v not in TXT)
            blank[y, x] = c.most_common(1)[0][0] if c else 255
        row = blank[y, x0:x1]; ok = np.nonzero(row != 255)[0]
        if len(ok) < len(row) // 2:                     # 흰 줄(테두리) = 원본 그대로
            blank[y, x0:x1] = fr[0][y, x0:x1]; continue
        for x in np.nonzero(row == 255)[0]:
            row[x] = row[ok[np.argmin(abs(ok - x))]]
    W, H = x1 - x0, y1 - y0
    for k, (a, t) in enumerate(zip(fr, BELT)):
        g = np.pad(aa.fit(aa.big(t, GOTH, 16), W - 6), S * 2)
        x = x0 + (W - 1 - g.shape[1] / S) / 2; y = y0 + (H - 1 - g.shape[0] / S) / 2
        sh = aa.cover(g, 80, 32, x + 1, y + 1)
        b = aa.compose(blank, P, range(2, 16), aa.cover(g, 80, 32, x, y), P[15], sh, P[9])
        items.append((a, b, P)); OUT.append(('BELTNAME.PHS', k, a, b))
    # VSBLOW
    _, _, cl = V.load('load'); P = aa.pal_rgb(cl[0x6E0:0x6F0])
    a = nested.frames(open(os.path.join(ROOT, 'work/unpk/VSBLOW.PCG'), 'rb').read())[0]
    m = np.isin(a, [1, 3, 5, 12, 14]); m[:, 15] = False; m = aa.dilate(m, 1) & (np.arange(16)[None, :] < 15)
    plate = inpaint(a, m, P, [2, 4, 6, 7, 8, 9, 10, 11, 13])
    g = vstack('필살블로일람', GOTH, 110, 0.08)
    g = np.pad(aa.fit(g, 12), S * 2); e = aa.dilate(g, S)
    x = (15 - g.shape[1] / S) / 2; y = (116 - g.shape[0] / S) / 2
    b = aa.compose(plate, P, range(1, 15), aa.cover(g, 16, 116, x, y), P[14], aa.cover(e, 16, 116, x, y), P[3])
    b[:, 15] = a[:, 15]
    items.append((a, b, P)); OUT.append(('VSBLOW.PCG', 0, a, b))

    Z = 3; pad = 6
    belts = items[:18]; vb = items[18]
    cols = 3; cw = 80 * Z * 2 + pad * 3
    W = cols * cw + 16 * Z * 2 + pad * 4; Hh = max(6 * (32 * Z + pad), 116 * Z) + pad * 2
    im = Image.new('RGB', (W, Hh), (30, 30, 30))
    for k, (a, b, P) in enumerate(belts):
        c = P.astype(np.uint8).copy(); c[0] = (60, 70, 110)
        X = (k % cols) * cw; Y = pad + (k // cols) * (32 * Z + pad)
        for i, x in enumerate((a, b)):
            im.paste(Image.fromarray(c[x]).resize((80 * Z, 32 * Z), Image.NEAREST), (X + pad + i * (80 * Z + pad), Y))
    a, b, P = vb; c = P.astype(np.uint8).copy(); c[0] = (60, 70, 110)
    for i, x in enumerate((a, b)):
        im.paste(Image.fromarray(c[x]).resize((16 * Z, 116 * Z), Image.NEAREST), (cols * cw + pad + i * (16 * Z + pad), pad))
    out = os.path.join(ROOT, 'work/check/plates6_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
