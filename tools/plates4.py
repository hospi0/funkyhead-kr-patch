# -*- coding: utf-8 -*-
"""그림 글자 4차 (2026-12-05): 랭킹 화면(RANK.PPB 안 덩어리)
  팔레트 = RANK.PPB 표: B740 금(세계)·B7A0 파랑(동양)·B7C0 빨강(일본)·F63E 회색(이름판·乱入者)
  1) 순위판 288×24 ×15(630E 세계 5·81DC 동양 5·9B90 일본 6): 반짝이 바탕 + 어두운 기울임 명조
     지우기 = 어두운 색(+둘레 1px) → 반짝이판은 같은 줄 x+150 화소 복사, 챔피언판(매끈)은 줄·열 이웃 메움
  2) 이름판 144×20 ×16(B86C·C7B2·D7F0·E756 각 4장): 빈 판 = 16장 화소 최빈값 공유, 글자 = 가장 밝은 색 + 어두운 테두리
  3) «乱入者現る!!» 192×49(F6A0): 투명 바탕 + 밝은 몸통·어두운 테두리
python tools/plates4.py → work/check/plates4_preview.png"""
import os, sys, collections
import numpy as np
from PIL import Image, ImageDraw
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nested, aa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
F = 'C:/claude/utils/font/'
MYEONG = F + 'nanum-myeongjo/NanumMyeongjoBold.ttf'; GOTH = F + 'nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE
RK = open(os.path.join(ROOT, 'work/unpk/RANK.PPB'), 'rb').read()

RANKS = {'RANK_0630E': (0xB740, ['세계 챔피언'] + ['세계 랭킹 %d위' % i for i in range(1, 5)]),
         'RANK_081DC': (0xB7A0, ['동양 챔피언'] + ['동양 랭킹 %d위' % i for i in range(1, 5)]),
         'RANK_09B90': (0xB7C0, ['일본 챔피언'] + ['일본 랭킹 %d위' % i for i in range(1, 6)])}
NAMES = ['톱리스 마사', '몽키 바이슨 오카무라', '토마스 야베', '버닝 후지모토', '멜트다운 하라니시', '트리퍼 타케와카',
         '버디 키무라', '페틱스 미야카와', '플라잉 호시다', '나바론 타카하시', '카메다 시마카와', '허풍쟁이 료',
         '마하론도 아츠시', '제니가타 케이지', '월리 야마구치', '도펠 겐가']


def pal(off):
    return aa.pal_rgb(np.frombuffer(RK[off:off + 32], '>u2'))


def frames(nm):
    return nested.frames(open(os.path.join(ROOT, 'work/nest', nm + '.bin'), 'rb').read())


def lum(P):
    return P @ np.array([0.3, 0.59, 0.11])


def rank_plate(a, P, text, champion):
    L = lum(P); dark = [i for i in range(1, 16) if L[i] < np.percentile(L[1:], 35)]
    m = np.isin(a, dark)
    if not champion:
        m[:, 144:] = False                             # 글자는 왼쪽 0~143 안(반짝이 알갱이까지 덮여도 바탕으로 다시 채워짐)
    m = aa.dilate(m, 1) & (a != 0)
    if not champion:
        m[:, 144:] = False
    xs = np.nonzero(m.any(0))[0]; x1 = xs.max() + 1 if len(xs) else 150
    b = a.copy(); h, w = a.shape
    if not champion:                                   # 반짝이: 같은 줄 오른쪽 글자 없는 곳에서 복사
        for y, x in zip(*np.nonzero(m)):
            b[y, x] = a[y, x + 144]                    # 같은 줄 144 오른쪽(글자 없는 반짝이)
    else:                                              # 매끈: 이웃 평균 → 최근접 색
        rgb = P[a].copy(); known = ~m
        for _ in range(40):
            if known.all():
                break
            acc = np.zeros_like(rgb); cnt = np.zeros(a.shape)
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                k2 = np.roll(np.roll(known, dy, 0), dx, 1); r2 = np.roll(np.roll(rgb, dy, 0), dx, 1)
                acc += r2 * k2[..., None]; cnt += k2
            fill = (~known) & (cnt > 0)
            rgb[fill] = acc[fill] / cnt[fill][:, None]; known |= fill
        bi = aa.nearest(rgb, P, range(1, 16)); b[m] = bi[m]
    g = aa.dilate(aa.big(text, MYEONG, 15), 3)      # 하스피 «기울임 제거»
    g = np.pad(aa.fit(g, 200), S)
    cov = aa.cover(g, w, h, 5, (h - g.shape[0] / S) / 2)
    body = min(range(1, 16), key=lambda i: L[i])
    return aa.compose(b, P, range(1, 16), cov, P[body])


def main():
    items = []
    for nm, (po, texts) in RANKS.items():
        P = pal(po)
        for k, (a, t) in enumerate(zip(frames(nm), texts)):
            items.append((nm, a, rank_plate(a, P, t, k == 0), P)); OUT.append((nm, k, a, items[-1][2]))
    # 이름판
    P = pal(0xF63E); L = lum(P)
    fr = [f for nm in ('RANK_0B86C', 'RANK_0C7B2', 'RANK_0D7F0', 'RANK_0E756') for f in frames(nm)]
    st = np.stack(fr); blank = np.zeros_like(fr[0])
    hi = max(range(1, 16), key=lambda i: L[i]); lo = min(range(1, 16), key=lambda i: L[i])
    # 하스피 «이름판들 판부터 다시»: 판 안쪽(1~18줄, 1~138열) = 16장에서 글자색(1·3·8·9·C) 뺀 밝기 중앙값
    #   → 가로 9칸 평균(가로 결) → 판 색(2·4·5·6·7·A·B·D·E·F) 최근접. 테두리 줄·열은 원본 그대로
    TXT = {1, 3, 8, 9, 12}; PLATE = [2, 4, 5, 6, 7, 10, 11, 13, 14, 15]
    Lmap = np.full(st.shape[1:], np.nan)
    for y in range(1, 19):
        for x in range(1, 139):
            v = [L[c] for c in st[:, y, x].tolist() if c not in TXT]
            if v:
                Lmap[y, x] = np.median(v)
    for y in range(1, 19):                               # 빈 칸 = 같은 줄 보간
        row = Lmap[y, 1:139]; ok = ~np.isnan(row)
        row[~ok] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], row[ok]); Lmap[y, 1:139] = row
    sm = Lmap.copy()
    for y in range(1, 19):
        r = Lmap[y, 1:139]; k = np.ones(9) / 9
        sm[y, 1:139] = np.convolve(np.pad(r, 4, mode='edge'), k, 'valid')
    blank = fr[0].copy()
    for y in range(1, 19):
        for x in range(1, 139):
            blank[y, x] = min(PLATE, key=lambda c: abs(L[c] - sm[y, x]))
    srcn = [(nm, k) for nm in ('RANK_0B86C', 'RANK_0C7B2', 'RANK_0D7F0', 'RANK_0E756') for k in range(len(frames(nm)))]
    for (snm, sk), a, t in zip(srcn, fr, NAMES):
        g = np.pad(aa.fit(aa.dilate(aa.big(t, GOTH, 15), 2), 134), S * 2); e = aa.dilate(g, S)
        x = (144 - g.shape[1] / S) / 2; y = (20 - g.shape[0] / S) / 2
        b = aa.compose(blank, P, range(1, 16), aa.cover(g, 144, 20, x, y), P[hi], aa.cover(e, 144, 20, x, y), P[lo])
        items.append(('name', a, b, P)); OUT.append((snm, sk, a, b))
    # 乱入者現る!!
    a = frames('RANK_0F6A0')[0]
    g = np.pad(aa.fit(aa.dilate(aa.big('난입자 등장!!', GOTH, 40), 4), 186), S * 3); e = aa.dilate(g, S * 2)
    x = (192 - g.shape[1] / S) / 2; y = (49 - g.shape[0] / S) / 2
    b = aa.compose(np.zeros_like(a), P, range(1, 16), aa.cover(g, 192, 49, x, y), P[hi], aa.cover(e, 192, 49, x, y), P[lo], transparent=0)
    items.append(('rannyu', a, b, P)); OUT.append(('RANK_0F6A0', 0, a, b))

    Z = 2; pad = 4
    W = 2 * 288 * Z + 3 * pad; H = sum(a.shape[0] * Z + pad for _, a, _, _ in items) + pad
    im = Image.new('RGB', (W, H), (30, 30, 30)); y = pad
    for _, a, b, P in items:
        c = P.astype(np.uint8).copy(); c[0] = (60, 70, 110)
        for i, x in enumerate((a, b)):
            im.paste(Image.fromarray(c[x]).resize((x.shape[1] * Z, x.shape[0] * Z), Image.NEAREST), (pad + i * (288 * Z + pad), y))
        y += a.shape[0] * Z + pad
    out = os.path.join(ROOT, 'work/check/plates4_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
