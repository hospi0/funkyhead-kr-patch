# -*- coding: utf-8 -*-
"""그림 글자 5차 (2026-12-05): 세이브·로드 묻는 말 · 시합 중 버튼 안내
  팔레트 = 코드 포인터 표에서 덩어리 바로 옆 포인터(확인):
    SAVE_064DA → SAVE.PPB 0x6DFC · LOAD_07E44 → LOAD.PPB 0x7C9C
    BOXING_3CB48(タイミングよく) → BOXING.PPB 0x3CB04 (= 시합 스테이트 CRAM 0x630 과 같음)
    BOXING_3E01C(押せ!/回せ!) → BOXING.PPB 0x3E2AE (줄 색 순환 — 0x3E2CE 가 한 칸 돈 판)
  1) 묻는 말 112×16 ×5: 투명 바탕, 몸통 = 가장 밝은 색 안티, 아래 1px 그림자 15(원본처럼)
  2) «타이밍 맞춰 / 버튼을 눌러!!» 72×32: 투명, 몸통 5 · 테두리 1 · 사이 2~4 안티
  3) 세로 «눌러!»·«돌려!» 32×66: 줄마다 색 번호(1~14, 순환 그라데이션) + 테두리 15 — 번호 순환이라 안티 없이 0.5 기준
python tools/plates5.py → work/check/plates5_preview.png"""
import os, sys, collections
import numpy as np
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nested, aa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
GOTHB = 'C:/claude/utils/font/nanum-gothic/NanumGothicBold.ttf'
S = aa.SCALE

ASK = {'SAVE_064DA': ('SAVE.PPB', 0x6DFC, ['여기로 할까요?', '세이브할까요?', '어디로 할까요?']),
       'LOAD_07E44': ('LOAD.PPB', 0x7C9C, ['이걸로 할까요?', '어느 것으로 할까요?'])}


def pal(ppb, off):
    d = open(os.path.join(ROOT, 'work/unpk', ppb), 'rb').read()
    return aa.pal_rgb(np.frombuffer(d[off:off + 32], '>u2'))


def frames(nm):
    return nested.frames(open(os.path.join(ROOT, 'work/nest', nm + '.bin'), 'rb').read())


def lum(P):
    return P @ np.array([0.3, 0.59, 0.11])


def main():
    items = []
    # 1) 묻는 말
    for nm, (ppb, po, texts) in ASK.items():
        P = pal(ppb, po); L = lum(P)
        hi = max(range(1, 15), key=lambda i: L[i])
        for k, (a, t) in enumerate(zip(frames(nm), texts)):
            h, w = a.shape
            g = np.pad(aa.fit(aa.dilate(aa.big(t, GOTH, 11), 2), 106), S * 2)
            x = (w - g.shape[1] / S) / 2; y = (h - 1 - g.shape[0] / S) / 2
            sh = aa.cover(g, w, h, x, y + 1)                       # 그림자 = 1px 아래
            b = aa.compose(np.zeros_like(a), P, range(1, 16), aa.cover(g, w, h, x, y), P[hi], sh, P[15], transparent=0)
            items.append((a, b, P)); OUT.append((nm, k, a, b))
    # 2) タイミングよく ボタンを押せ!!
    d = open(os.path.join(ROOT, 'work/unpk/BOXING.PPB'), 'rb').read()
    P = aa.pal_rgb(np.frombuffer(d[0x3CB04:0x3CB24], '>u2'))
    a = frames('BOXING_3CB48')[0]; h, w = a.shape
    lines = ['타이밍 맞춰', '버튼을 눌러!!']; b = np.zeros_like(a)
    for k, t in enumerate(lines):
        g = np.pad(aa.fit(aa.dilate(aa.big(t, GOTH, 12), 2), 70), S * 2); e = aa.dilate(g, S)
        x = (w - g.shape[1] / S) / 2; y = 1 + k * 15 - 2
        cb = aa.cover(g, w, h, x, y); ce = aa.cover(e, w, h, x, y)
        b[(ce >= 0.5) & (b == 0)] = 4; b[cb >= 0.5] = 10      # 하스피 «거의 안 보임» → 같은 팔레트의 밝은 10(흰 노랑) + 진한 남색 테두리 4
    items.append((a, b, P)); OUT.append(('BOXING_3CB48', 0, a, b))
    # 3) 세로 押せ! / 回せ!
    P = aa.pal_rgb(np.frombuffer(d[0x3E2AE:0x3E2CE], '>u2'))
    F = frames('BOXING_3E01C'); h, w = F[0].shape
    band = {}
    for y in range(h):
        c = collections.Counter(v for f in F for v in f[y].tolist() if v not in (0, 15))
        if c:
            band[y] = c.most_common(1)[0][0]
    ys = sorted(band)
    # 원본 칸: 첫 글자 2~25줄 · 둘째 글자 26~47줄 · «!» 48~65줄(원본 그대로 둠)
    for k, (a, t) in enumerate(zip(F, ['눌러!', '돌려!'])):
        out = np.zeros_like(a); out[48:] = a[48:]
        for ch, (y0, y1) in zip(t[:2], ((2, 26), (26, 48))):
            g = aa.big(ch, GOTHB, y1 - y0 - 3)
            g = np.pad(aa.fit(g, w - 9), S); e = aa.dilate(g, S)
            x = (w - g.shape[1] / S) / 2; y = y0 + (y1 - y0 - g.shape[0] / S) / 2
            cb = aa.cover(g, w, h, x, y); ce = aa.cover(e, w, h, x, y)
            for yy in range(y0, y1):
                idx = band.get(yy, band[min(ys, key=lambda q: abs(q - yy))])
                for xx in range(w):
                    if cb[yy, xx] >= 0.5:
                        out[yy, xx] = idx
                    elif ce[yy, xx] >= 0.5:
                        out[yy, xx] = 15
        items.append((a, out, P)); OUT.append(('BOXING_3E01C', k, a, out))

    Z = 3; pad = 6
    W = 2 * 112 * Z + 3 * pad; H = sum(a.shape[0] * Z + pad for a, _, _ in items) + pad
    im = Image.new('RGB', (W, H), (30, 30, 30)); y = pad
    for a, b, P in items:
        c = P.astype(np.uint8).copy(); c[0] = (60, 70, 110)
        for i, x in enumerate((a, b)):
            im.paste(Image.fromarray(c[x]).resize((x.shape[1] * Z, x.shape[0] * Z), Image.NEAREST), (pad + i * (112 * Z + pad), y))
        y += a.shape[0] * Z + pad
    out = os.path.join(ROOT, 'work/check/plates5_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
