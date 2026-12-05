# -*- coding: utf-8 -*-
"""그림 글자 8차 (2026-12-05): 타이틀 TITLE.PCG(320×240 8bpp, 색 = 타이틀 스테이트 CRAM 0~255) 로고 위 가타카나
  «ファンキーヘッドボクサーズ+» (x 76~268, y 27~47) → «펑키 헤드 복서즈+»
  지우기 = 상자 안에서 바탕(밝은 무채색)·로고(빨강·파랑) 아닌 화소 → 이웃 평균 메움 → 256색 중 최근접(0 제외)
  글자 = 원본처럼 기울임 · 금색 세로 그라데이션(원본 글자 줄별 평균) · 어두운 테두리 1px · 고해상도 안티
python tools/plates8.py → work/check/plates8_preview.png (원본 | 한글, 2배)"""
import os, sys
import numpy as np
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aa, vdp2render as V
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE
X0, X1, Y0, Y1 = 74, 270, 26, 48


def main():
    d = open(os.path.join(ROOT, 'work/unpk/TITLE.PCG'), 'rb').read()
    a = np.frombuffer(d[4:].ljust(76800, b'\0'), np.uint8).reshape(240, 320).copy()
    _, _, c = V.load('title'); P = aa.pal_rgb(c[0:256])
    rgb = P[a]; r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    lum = rgb @ np.array([0.3, 0.59, 0.11]); sat = rgb.max(-1) - rgb.min(-1)
    bg = (lum > 150) & (sat < 70)
    gold = (r > b + 50) & (g > b + 20)
    # 로고 = 상자 아래(로고 본체)에서 퍼져 올라온 비바탕·비금색 덩어리 중 빨강·파랑 화소(손 범람 채우기)
    ok = ~bg & ~gold; ok[:Y0 - 4] = False; ok[Y1 + 40:] = False
    seen = np.zeros(a.shape, bool); st = [(y, x) for y in range(Y1 + 6, Y1 + 10) for x in range(X0 - 10, X1 + 10) if ok[y, x]]
    for p in st:
        seen[p] = True
    while st:
        y, x = st.pop()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < 240 and 0 <= xx < 320 and ok[yy, xx] and not seen[yy, xx]:
                seen[yy, xx] = True; st.append((yy, xx))
    logo = seen & (((r > 150) & (g < 90) & (b < 110)) | ((b > 110) & (r < 70) & (sat > 90)))   # 진한 빨강·진한 파랑만
    logo[:Y1 - 8] = False                                    # 로고 끝은 상자 아래쪽 8줄 안에서만
    box = np.zeros(a.shape, bool); box[Y0:Y1, X0:X1] = True
    strong = ((r > 150) & (g < 90) & (b < 110)) | ((b > 110) & (r < 70) & (sat > 90))
    pale = (r > b + 20) & (g > b + 8)                         # 옅은 금색(ズ+ 끝)
    txt = box & aa.dilate(box & (gold | pale), 2) & ~bg & ~strong     # 글자 = 금색 + 둘레 2px 안 어두운 테두리(로고 진한 색 제외)
    m = aa.dilate(txt, 1) & box & ~strong
    # 원본 글자 금색 줄별 평균(글자 높이 비율로 다시 씀), 테두리 = 글자 어두운 화소 중앙값
    ys = np.nonzero((txt & gold).any(1))[0]
    G = txt & gold & (sat > 90); ys = np.nonzero(G.any(1))[0]
    grad = np.array([rgb[y][G[y]].mean(0) for y in ys])
    dark = rgb[txt & ~gold & (lum < 80)]; edge = (np.percentile(dark, 20, axis=0) if len(dark) else np.array([60, 40, 20.])); print('테두리', edge, '금색 줄', len(grad))
    # 지우기
    work = rgb.copy(); known = ~m & bg                       # 메움 재료 = 바탕만(로고 빨강 번짐 막음)
    src_only = ~m & ~bg
    for _ in range(80):
        if known.all():
            break
        acc = np.zeros_like(work); cnt = np.zeros(a.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k2 = np.roll(np.roll(known, dy, 0), dx, 1); w2 = np.roll(np.roll(work, dy, 0), dx, 1)
            acc += w2 * k2[..., None]; cnt += k2
        f = (~known) & (cnt > 0) & m; work[f] = acc[f] / cnt[f][:, None]; known |= f
        if not f.any():
            break
    # 글자
    # 하스피 «기울임 없애고 고해상도로 조금 더 작고 예쁘게» → 기울임 없음 · 13px · 늘리지 않음(제 비율)
    gl = aa.dilate(aa.big('펑키 헤드 복서즈+', GOTH, 13), S // 4)
    # 하스피 «그대로 좌우로 조금 넓혀줘» → 가로 1.2배
    gl = np.asarray(Image.fromarray(gl.astype(np.uint8) * 255).resize((int(gl.shape[1] * 1.2), gl.shape[0]), Image.LANCZOS)) > 127
    gl = np.pad(gl, S * 2); el = aa.dilate(gl, S)
    W, H = 320, 240
    x = X0 + (X1 - X0 - gl.shape[1] / S) / 2; y = Y0 + (Y1 - Y0 - gl.shape[0] / S) / 2 - 1
    cb = aa.cover(gl, W, H, x, y); ce = aa.cover(el, W, H, x, y)
    rows = np.nonzero(cb.any(1))[0]; t0, t1 = rows.min(), rows.max()
    body = np.zeros_like(work)
    for yy in range(t0, t1 + 1):
        body[yy] = grad[int(round((yy - t0) / max(1, t1 - t0) * (len(grad) - 1)))]
    out_rgb = work * (1 - ce[..., None]) + edge * ce[..., None]
    out_rgb = out_rgb * (1 - cb[..., None]) + body * cb[..., None]
    touched = m | (ce > 0.02)
    allowed = [i for i in range(1, 256)]
    new = a.copy(); new[touched] = aa.nearest(out_rgb, P, allowed)[touched]

    OUT.append(('TITLE.PCG', 0, a, new))
    Pu = P.astype(np.uint8)
    crop = lambda z: Image.fromarray(Pu[z[10:110, 40:290]]).resize((250 * 3, 100 * 3), Image.NEAREST)
    im = Image.new('RGB', (250 * 3, 100 * 3 * 2 + 8), (30, 30, 30))
    im.paste(crop(a), (0, 0)); im.paste(crop(new), (0, 300 + 8))
    out = os.path.join(ROOT, 'work/check/plates8_preview.png'); im.save(out); print(out)
    np.save(os.path.join(ROOT, 'work/check/title_new.npy'), new)


if __name__ == '__main__':
    main()
