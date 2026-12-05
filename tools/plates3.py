# -*- coding: utf-8 -*-
"""그림 글자 3차 (2026-12-05): 짧은 이름판 48×14 «M・岡村» (SAVE·LOAD·VSSEL 사본 6벌 + VSSEL 50D4 雅·横田) · «募集中!»
  원본 = work/nest/<PPB>_<오프셋>.bin, 팔레트 = 같은 이름 .pal(덩어리 앞 32 B; 0 뿐이면 같은 화면 이름판 팔레트로 미리보기)
  모양: 바탕 0(투명) · 테두리 1 · 몸통 = 줄마다 다른 색(세로 그라데이션, 원본 줄→색 그대로)
  한글 = tools/aa.py 고해상도 안티(몸통↔테두리 사이 섞음), 바깥은 투명이라 0.5 기준
python tools/plates3.py → work/check/plates3_preview.png"""
import os, sys, collections
import numpy as np
from PIL import Image, ImageDraw
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nested, aa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE

# 48px 칸에 «M・오카무라»는 못 읽음 → 성만(머리글자 뺌, 전부 같은 규칙)
NAMES14 = ['오카무라', '야베', '료', '아츠시', '케이지', '야마구치', '후지모토', '하라니시',
           '타케와카', '키무라', '미야카와', '호시다', '타카하시', '시마카와']
SETS = ['SAVE_03AC8', 'SAVE_056CC', 'LOAD_05118', 'LOAD_06D1C', 'VSSEL_07E4A', 'VSSEL_09A4E']


def load(nm):
    F = nested.frames(open(os.path.join(ROOT, 'work/nest', nm + '.bin'), 'rb').read())
    pal = np.frombuffer(open(os.path.join(ROOT, 'work/nest', nm + '.pal'), 'rb').read(), '>u2')
    return F, pal


def row_colors(frames):
    """줄 y → 몸통 색 번호(0·1 아닌 값 최빈)"""
    rc = {}
    for y in range(frames[0].shape[0]):
        c = collections.Counter(v for a in frames for v in a[y].tolist() if v > 1)
        if c:
            rc[y] = c.most_common(1)[0][0]
    return rc


def draw(shape, text, rc, P, H=11, maxw=46):
    h, w = shape
    g = aa.fit(aa.dilate(aa.big(text, GOTH, H), 1), maxw - 2)
    g = np.pad(g, S * 2); e = aa.dilate(g, S)
    x = (w - g.shape[1] / S) / 2; y = (h - g.shape[0] / S) / 2
    cb = aa.cover(g, w, h, x, y); ce = aa.cover(e, w, h, x, y)
    out = np.zeros(shape, np.uint8)
    # 하스피 «가운데 위아래 흰줄들 다 없애»: 줄 그라데이션(밝은 줄 = 흰 줄로 보임) 대신 몸통 단색 = 원본 그라데이션 중 가장 진한 색
    dark = min(set(rc.values()), key=lambda c: P[c].sum())
    body = np.full(h, dark)
    for yy in range(h):
        for xx in range(w):
            if ce[yy, xx] < 0.5:
                continue
            b = cb[yy, xx]
            rgb = P[1] * (1 - b) + P[body[yy]] * b
            cand = [1, body[yy]] + [v for v in range(2, 16) if v != body[yy]]
            out[yy, xx] = cand[int(np.argmin([((P[c] - rgb) ** 2).sum() for c in cand[:2]]))] if b < 0.15 or b > 0.85 else \
                min(range(1, 16), key=lambda c: ((P[c] - rgb) ** 2).sum())
    return out


def main():
    rows = []
    for nm in SETS:
        F, pal = load(nm); P = aa.pal_rgb(pal); rc = row_colors(F)
        rows.append((nm, F, [draw(F[0].shape, t, rc, P) for t in NAMES14], pal))
    F, pal = load('VSSEL_050D4'); F2, pal2 = load('VSSEL_07E4A'); P = aa.pal_rgb(pal if pal.any() else pal2)
    rc = row_colors(F[1:3]); rows.append(('VSSEL_050D4', F[1:3], [draw(F[1].shape, t, rc, P) for t in ('마사', '요코타')], pal if pal.any() else pal2))
    for nm, ref in (('SAVE_02964', 'SAVE_03AC8'), ('LOAD_03FB4', 'LOAD_05118'), ('VSSEL_06CE6', 'VSSEL_07E4A')):
        F, pal = load(nm); _, rp = load(ref); pal = pal if pal.any() else rp; P = aa.pal_rgb(pal)
        rc = row_colors([F[1]]); rows.append((nm + ' 募集中', [F[1]], [draw(F[1].shape, '모집 중!', rc, P)], pal))

    for nm, F, N, pal in rows:
        tgt = nm.split(' ')[0]
        for k, (a, b) in enumerate(zip(F, N)):
            OUT.append((tgt, (k + 1) if tgt in ('VSSEL_050D4', 'SAVE_02964', 'LOAD_03FB4', 'VSSEL_06CE6') else k, a, b))
    Z = 3; cw = 48 * Z + 6
    W = 14 * cw + 160; H = sum(2 * (14 * Z + 4) + 10 for _ in rows) + 10
    im = Image.new('RGB', (W, H), (30, 30, 30)); d = ImageDraw.Draw(im); y = 6
    for nm, F, N, pal in rows:
        rgb = aa.pal_rgb(pal).astype(np.uint8); rgb[0] = (60, 70, 110)
        d.text((4, y), nm.encode('ascii', 'replace').decode(), fill=(255, 255, 0))
        for k, (a, b) in enumerate(zip(F, N)):
            for r, x in enumerate((a, b)):
                im.paste(Image.fromarray(rgb[x]).resize((48 * Z, 14 * Z), Image.NEAREST), (160 + k * cw, y + r * (14 * Z + 4)))
        y += 2 * (14 * Z + 4) + 10
    out = os.path.join(ROOT, 'work/check/plates3_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
