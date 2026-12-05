# -*- coding: utf-8 -*-
"""캐릭터 별명판(CF.PHS)·이름판(RN.PHS) 한글 (2026-12-05)
  형식: 해제본 = [u16 폭 112][u16 높이 16][4bpp 896 B] × 19장(장마다 머리) · 색 = VDP1 뱅크 0x750
  CF: 바탕 0(투명) · 글자 몸통 15(진한 빨강) 단색 · 테두리 9(흰색) 바깥 1px
  RN: 빈 판 = 19장 공유(글자 아닌 칸의 화소 최빈값) · 글자 15 + 테두리 9, 기울임(원본 이탤릭)
python tools/plates.py   → work/check/plates_preview.png (원본|한글 글자판, 실제 색)"""
import os, sys, struct, collections
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 빌더로 넘김: (대상 덩어리, 장 번호, 원본, 새것) — tools/gfx_build.py
FONT = 'C:/claude/utils/font/'

CF = ['원인 귀공자', '시속 10km의 폭주 기관차', '알몸의 총대장', '내일의 료', '초음속의 헛발질', '링의 포졸',
      '수수께끼의 불법 체류자', '신의 왼손 연인의 오른손', '폭주 원자로', '뇌내 마약의 나그네', '지옥의 부처님', '사랑의 불사조',
      '전광석화의 플라잉', '난공불락의 출렁다리', '바다의 선물', '달려온 암표범', '사상 최강의 원숭이', '우주에서 온 사자',
      '억의 얼굴을 가진 복서']
RN = ['몽키 바이슨 오카무라', '토마스 야베', '톱리스 마사', '허풍쟁이 료', '마하론도 아츠시', '제니가타 케이지',
      '월리 야마구치', '버닝 후지모토', '멜트다운 하라니시', '트리퍼 타케와카', '버디 키무라', '페틱스 미야카와',
      '플라잉 호시다', '나바론 타카하시', '카메다 시마카와', '재규어 요코타', '펑키 몽키', '인베이더・AT 필드', '도펠 겐가']


def frames(fn):
    d = open(os.path.join(ROOT, 'work/unpk', fn), 'rb').read() + b'\0\0'; p = 0; out = []
    while p + 4 <= len(d):
        w, h = struct.unpack_from('>HH', d, p)
        if not (0 < w <= 512 and 0 < h <= 256) or p + 4 + w * h // 2 > len(d) + 2:
            break
        a = np.frombuffer(d[p + 4:p + 4 + w * h // 2].ljust(w * h // 2, b'\0'), np.uint8)
        out.append(np.stack([a >> 4, a & 15], 1).ravel().reshape(h, w).astype(np.uint8)); p += 4 + w * h // 2
    return out


def ink(text, font, H, maxw, shear=0.0, thr=100):
    """글자 잉크(불): 잉크 높이가 H 이하가 되는 가장 큰 크기로 «제 크기» 렌더(줄이기 없음), 폭 넘으면 가로로만 좁힘"""
    for size in range(40, 6, -1):
        f = ImageFont.truetype(font, size)
        im = Image.new('L', (900, 80), 0); ImageDraw.Draw(im).text((20, 10), text, font=f, fill=255)
        a = np.asarray(im)
        ys, xs = np.nonzero(a > thr)
        if ys.max() - ys.min() + 1 <= H:
            break
    img = Image.fromarray(a[ys.min():ys.max() + 1, xs.min() - 2:xs.max() + 3])
    if shear:
        pad = int(abs(shear) * img.size[1]) + 2
        img2 = Image.new('L', (img.size[0] + pad, img.size[1]), 0); img2.paste(img, (pad if shear < 0 else 0, 0))
        img = img2.transform(img2.size, Image.AFFINE, (1, shear, 0, 0, 1, 0), Image.BILINEAR)
    m = np.asarray(img) > thr
    xs = np.nonzero(m.any(0))[0]; m = m[:, xs.min():xs.max() + 1]
    if m.shape[1] > maxw:
        m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((maxw, m.shape[0]), Image.BILINEAR)) > 90
    return m


def outline(m):
    o = np.zeros_like(m)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            o |= np.roll(np.roll(m, dy, 0), dx, 1)
    return o & ~m


def place(base, m, body=15, edge=9, x0=None):
    H, W = base.shape; h, w = m.shape
    canvas = np.zeros((H, W), bool)
    x = (W - w) // 2 if x0 is None else x0; y = (H - h) // 2
    canvas[y:y + h, x:x + w] = m
    out = base.copy(); out[outline(canvas)] = edge; out[canvas] = body
    return out


def main():
    cf = frames('CF.PHS'); rn = frames('RN.PHS')
    sys.path.insert(0, os.path.join(ROOT, 'tools')); import vdp2render as V, aa
    _, _, cram = V.load('select'); P = aa.pal_rgb(cram[0x750:0x760])
    MYEONG = FONT + 'nanum-myeongjo/NanumMyeongjoExtraBold.ttf'; GOTH = FONT + 'nanum-gothic/NanumGothicExtraBold.ttf'
    S = aa.SCALE

    def draw(base, text, font, H, maxw, shear=0.0, transparent=False, bold=0):
        g = aa.fit(aa.dilate(aa.big(text, font, H, shear=shear), bold), maxw)
        e = aa.dilate(np.pad(g, S * 2), S)                       # 흰 테두리 = 바깥 1px 고정
        g = np.pad(g, S * 2)
        x = (112 - g.shape[1] / S) / 2; y = (16 - g.shape[0] / S) / 2
        cb = aa.cover(g, 112, 16, x, y); ce = aa.cover(e, 112, 16, x, y)
        allowed = list(range(1, 16))
        return aa.compose(base, P, allowed, cb, P[15], ce, P[9], transparent=0 if transparent else None)

    new_cf = [draw(np.zeros_like(cf[0]), t, MYEONG, 13, 108, transparent=True, bold=3) for t in CF]
    # RN 빈 판: 글자 색(9·12~15) 아닌 칸의 최빈값을 19장에서
    st = np.stack(rn); blank = np.zeros_like(rn[0]); TXT = (9, 12, 13, 14, 15)
    for y in range(st.shape[1]):
        for x in range(st.shape[2]):
            c = collections.Counter(v for v in st[:, y, x].tolist() if v not in TXT)
            v, n = c.most_common(1)[0] if c else (255, 0)
            blank[y, x] = v if n >= 8 else 255          # 19장 중 8장 미만이면 믿지 않고 줄무늬 이웃으로
    for y, x in zip(*np.nonzero(blank == 255)):
        for dd in range(1, 40):
            cand = [(y + k, x + k) for k in (-dd, dd)] + [(y, x - dd), (y, x + dd)]
            vals = [blank[a2, b2] for a2, b2 in cand if 0 <= a2 < 16 and 0 <= b2 < 112 and blank[a2, b2] != 255]
            if vals:
                blank[y, x] = vals[0]; break
    new_rn = [draw(blank, t, GOTH, 13, 96, shear=-0.25, bold=3) for t in RN]
    OUT.extend(('CF.PHS', k, a, b) for k, (a, b) in enumerate(zip(cf, new_cf)))
    OUT.extend(('RN.PHS', k, a, b) for k, (a, b) in enumerate(zip(rn, new_rn)))
    pal = cram[0x750:0x760].astype(int)
    rgb = np.stack([(pal & 31) << 3, (pal >> 5 & 31) << 3, (pal >> 10 & 31) << 3], -1).astype(np.uint8)
    rgb[0] = (60, 70, 110)                                     # 투명 = 남색으로 표시
    Z = 3; rows = max(len(cf), len(rn)); cw = 112 * Z
    im = Image.new('RGB', (cw * 4 + 50, rows * (16 * Z + 4) + 20), (20, 20, 20))
    d = ImageDraw.Draw(im)
    for k, t in enumerate(['CF 원본', 'CF 한글', 'RN 원본', 'RN 한글']):
        d.text((k * (cw + 12) + 4, 3), t, fill=(255, 255, 0))
    for col, L in enumerate([cf, new_cf, rn, new_rn]):
        for r, a in enumerate(L):
            p = Image.fromarray(rgb[a]).resize((112 * Z, 16 * Z), Image.NEAREST)
            im.paste(p, (col * (cw + 12), 20 + r * (16 * Z + 4)))
    out = os.path.join(ROOT, 'work/check/plates_preview.png'); im.save(out); print(out)


if __name__ == '__main__':
    main()
