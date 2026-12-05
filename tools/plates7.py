# -*- coding: utf-8 -*-
"""그림 글자 7차 (2026-12-05): 대전 선택 이름 격자 VSSEL_050D4 0번 장 208×64 (52×16 칸 4×4)
  팔레트 = 덩어리 앞 32 B(노랑 사다리). 바탕 = 칸마다 다른 무늬(한 장짜리 배경) → 칸 복사 불가
  글자 = 테두리 14(검정) + 몸통 줄별 색(1→2→3→4 위에서 아래 그라데이션), 점 글꼴처럼 또렷(안티 없음, 0.5 기준)
  지우기 = 글자 화소(1·2·3·12·14 + 글자 옆 4) → 이웃 평균 메움(무늬 색 4~11·13 중 최근접), 새 글자가 대부분 덮음
  이름 = 짧은 이름판과 같은 규칙(성만)
python tools/plates7.py → work/check/plates7_preview.png"""
import os, sys, collections
import numpy as np
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plates3 as P3, plates6 as P6, aa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE
GRID = {(0, 0): '미야카와', (3, 0): '타카하시',
        (0, 1): '호시다', (1, 1): '오카무라', (2, 1): '야베', (3, 1): '시마카와',
        (0, 2): '료', (1, 2): '후지모토', (2, 2): '하라니시', (3, 2): '케이지',
        (0, 3): '아츠시', (1, 3): '타케와카', (2, 3): '키무라', (3, 3): '야마구치'}


def main():
    F, pal = P3.load('VSSEL_050D4'); P = aa.pal_rgb(pal); a = F[0]
    m0 = np.isin(a, [1, 2, 3, 12, 14])
    m = m0 | ((a == 4) & aa.dilate(m0, 1))
    m[:, [51, 103, 155, 207]] = False                     # 칸 구분 열(15)
    base = P6.inpaint(a, m, P, [4, 5, 6, 7, 8, 9, 10, 11, 13])
    # 칸 안 줄 → 몸통 색(원본 글자 안쪽 최빈)
    band = {}
    for yy in range(16):
        c = collections.Counter(v for j in range(4) for v in a[j * 16 + yy].tolist() if v in (1, 2, 3, 4) and m0[j * 16 + yy].any())
        band[yy] = c.most_common(1)[0][0] if c else 4
    b = base.copy()
    for (i, j), t in GRID.items():
        x0, y0 = i * 52, j * 16
        g = np.pad(aa.fit(aa.big(t, GOTH, 12), 48), S * 2); e = aa.dilate(g, S)
        x = (51 - g.shape[1] / S) / 2; y = (16 - g.shape[0] / S) / 2
        cb = aa.cover(g, 51, 16, x, y); ce = aa.cover(e, 51, 16, x, y)
        sub = b[y0:y0 + 16, x0:x0 + 51]
        sub[ce >= 0.5] = 14
        for yy in range(16):
            sub[yy][cb[yy] >= 0.5] = band[yy]
    OUT.append(('VSSEL_050D4', 0, a, b))
    Z = 4; pad = 8
    c = P.astype(np.uint8).copy(); c[0] = (60, 70, 110)
    im = Image.new('RGB', (208 * Z, 64 * Z * 2 + pad * 3), (30, 30, 30))
    for k, x in enumerate((a, b)):
        im.paste(Image.fromarray(c[x]).resize((208 * Z, 64 * Z), Image.NEAREST), (0, pad + k * (64 * Z + pad)))
    out = os.path.join(ROOT, 'work/check/plates7_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
