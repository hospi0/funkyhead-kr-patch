# -*- coding: utf-8 -*-
"""그림 글자 9차 (2026-12-05): 오류 화면 ERROR1.PCG · MEM.PCG (320×240 8bpp)
  색(12-05 코드 확인): TITLE.PPB 가 적재 — ERROR1 팔레트 0x060628B0 · MEM 0x060626B0 (각 256색, 0 검정·1 흰색에서 번호 클수록 어두움)
    ★예전 «회색 사다리» 가정은 틀림(밝기 순서가 거꾸로) — 원본 글자 = 흰색 안티, 테두리 없음
  ERROR1: 철망 바탕이 세로 39px 마다 완전히 같음 → 글자 줄을 78줄 아래에서 복사(깨끗)
  MEM: 마름모 무늬 바탕 = 상자 밖 같은 무늬 자리(주기 이동)에서 예측 → 실제 밝기로 예측보다 밝은 화소(글자) 둘레 2px 를 예측으로 바꿈
  글자 = 흰색(팔레트 1) 고해상도 안티, 테두리 없음(원본처럼)
python tools/plates9.py → work/check/plates9_preview.png"""
import os, sys, collections
import numpy as np
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
TP = open(os.path.join(ROOT, 'work/unpk/TITLE.PPB'), 'rb').read()


def pal(addr):
    return aa.pal_rgb(np.frombuffer(TP[addr - 0x06058000:addr - 0x06058000 + 512], '>u2'))
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE
ERR = ['기록을 제대로 읽어 들이지', '못했습니다.']
MEM = ['세이브에 필요한 RAM 용량이 부족합니다.', '이 게임을 세이브하는 데 필요한', '용량은 2블록입니다.',
       '저장 데이터 관리 화면에서 필요한 용량을', '확보해 주십시오.']


def load(f):
    d = open(os.path.join(ROOT, 'work/unpk', f), 'rb').read()
    return np.frombuffer(d[4:].ljust(76800, b'\0')[:76800], np.uint8).reshape(240, 320).copy()


def text_lines(base, P, lines, H, ys, maxw=300, bold=0):
    """흰 글자(P[1]) 고해상도 안티 → 바탕과 RGB 로 섞어 팔레트 1~255 최근접(글자 닿은 화소만)"""
    rgb = P[base].astype(float); cov = np.zeros(base.shape)
    for t, y0 in zip(lines, ys):
        g = np.pad(aa.fit(aa.dilate(aa.big(t, GOTH, H), bold), maxw), S * 2)
        x = (320 - g.shape[1] / S) / 2; y = y0 - 2
        cov = np.maximum(cov, aa.cover(g, 320, 240, x, y))
    out_rgb = rgb * (1 - cov[..., None]) + P[1] * cov[..., None]
    out = base.copy(); t = cov > 0.02
    out[t] = aa.nearest(out_rgb, P, list(range(1, 256)))[t]
    return out


def main():
    # ERROR1: 철망 바탕은 세로 39px 마다 «완전히» 같음(차 0) → 글자 줄(70~149)은 78줄 아래에서 그대로 복사
    a = load('ERROR1.PCG'); b = a.copy()
    b[70:150] = a[148:228]
    PE = pal(0x060628B0); PM = pal(0x060626B0)
    eb = text_lines(b, PE, ERR, 19, [84, 112], maxw=296, bold=S // 4)
    # MEM: 마름모 격자 주기(자기상관 0.86~0.92) — 글자 상자 밖 같은 무늬 자리에서 복사
    m = load('MEM.PCG')
    Y0, Y1, X0, X1 = 74, 166, 16, 304
    SH = [(171, 0), (-171, 0), (85, 171), (-85, -171), (85, -170), (-85, 170), (85, -85), (-85, 85), (85, 85), (-85, -85), (0, 171), (0, -171)]
    pred = m.copy()
    for y in range(Y0, Y1):
        for x in range(X0, X1):
            for dy, dx in SH:
                yy, xx = y + dy, x + dx
                if 0 <= yy < 240 and 0 <= xx < 320 and not (Y0 <= yy < Y1 and X0 <= xx < X1):
                    pred[y, x] = m[yy, xx]; break
    PM = pal(0x060626B0); L = PM @ np.array([0.3, 0.59, 0.11])
    box = np.zeros(m.shape, bool); box[Y0:Y1, X0:X1] = True
    # 글자 = 실제 팔레트 밝기로 예측보다 밝은 화소(흰 글자·안티 가장자리) → 덩어리로 넓힘
    txt = aa.dilate((L[m] - L[pred] > 18) & box, 2) & box
    mm = m.copy(); mm[txt] = pred[txt]
    mb = text_lines(mm, PM, MEM, 12, [80, 97, 114, 131, 148], maxw=296, bold=0)
    OUT.append(('ERROR1.PCG', 0, a, eb)); OUT.append(('MEM.PCG', 0, m, mb))

    U = lambda P, x: Image.fromarray(P.astype(np.uint8)[x])
    im = Image.new('RGB', (640 + 8, 480 + 8), (40, 40, 40))
    im.paste(U(PE, a), (0, 0)); im.paste(U(PE, eb), (328, 0))
    im.paste(U(PM, m), (0, 248)); im.paste(U(PM, mb), (328, 248))
    im = im.resize((im.size[0] * 2, im.size[1] * 2), Image.NEAREST)
    out = os.path.join(ROOT, 'work/check/plates9_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
