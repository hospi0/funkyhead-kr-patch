# -*- coding: utf-8 -*-
"""오버레이(PPB) 안 «두 번 압축된» 그림 꺼내기 (2026-12-05)
  PPB 해제본 안 0x80 0x0? 머리 LZ 덩어리 → 해제 = [u16 폭][u16 높이][4bpp](장마다 머리 반복)
  ★팔레트 = 덩어리 바로 앞 32 B (RGB555 BE 16색, 12-05 CHRSELE 7624·7532·TRANER 93D0 이 스테이트 CRAM 과 일치)
python tools/nested.py → work/nest/<PPB>_<오프셋>.bin(+ .pal) + work/check/nest/<PPB>.png (실제 색, 칸마다 오프셋)"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fhlz
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frames(u):
    p = 0; out = []
    while p + 4 <= len(u):
        w, h = struct.unpack_from('>HH', u, p)
        if not (0 < w <= 512 and 0 < h <= 512) or w % 2:
            break
        n = w * h // 2
        a = np.frombuffer(u[p + 4:p + 4 + n].ljust(n, b'\0'), np.uint8)
        out.append(np.stack([a >> 4, a & 15], 1).ravel().reshape(h, w)); p += 4 + n
    return out


def scan(d):
    res = []; i = 0
    while i < len(d) - 8:
        if d[i] == 0x80 and d[i + 1] < 0x04 and (struct.unpack_from('>I', d, i)[0] & 0x7FFFFFFF) >= 64:
            try:
                u, used = fhlz.decompress(d[i:])
                if used <= len(d) - i and frames(u):
                    res.append((i, used, u)); i += used; continue
            except Exception:
                pass
        i += 2
    return res


def main():
    os.makedirs(os.path.join(ROOT, 'work/nest'), exist_ok=True); os.makedirs(os.path.join(ROOT, 'work/check/nest'), exist_ok=True)
    for fn in sorted(os.listdir(os.path.join(ROOT, 'work/unpk'))):
        if not fn.endswith('.PPB'):
            continue
        d = open(os.path.join(ROOT, 'work/unpk', fn), 'rb').read()
        items = []
        for off, used, u in scan(d):
            open(os.path.join(ROOT, 'work/nest', '%s_%05X.bin' % (fn[:-4], off)), 'wb').write(u)
            pal = d[off - 32:off]; open(os.path.join(ROOT, 'work/nest', '%s_%05X.pal' % (fn[:-4], off)), 'wb').write(pal)
            for k, a in enumerate(frames(u)[:24]):
                items.append(('%X.%d %dx%d' % (off, k, a.shape[1], a.shape[0]), a, pal))
        if not items:
            continue
        W = 1200; x = y = rh = 0; pos = []
        for lab, a, _ in items:
            h, w = a.shape; sc = 2 if w <= 160 and h <= 100 else 1
            if x + w * sc > W:
                x = 0; y += rh + 14; rh = 0
            pos.append((x, y, sc)); x += w * sc + 6; rh = max(rh, h * sc)
        im = Image.new('RGB', (W, y + rh + 14), (255, 0, 255)); dr = ImageDraw.Draw(im)
        for (lab, a, pal), (x, y, sc) in zip(items, pos):
            e = np.frombuffer(pal, '>u2').astype(int)
            rgb = np.stack([(e & 31) << 3, (e >> 5 & 31) << 3, (e >> 10 & 31) << 3], -1).astype(np.uint8); rgb[0] = (60, 70, 110)
            g = Image.fromarray(rgb[a])
            im.paste(g.resize((a.shape[1] * sc, a.shape[0] * sc), Image.NEAREST), (x, y + 12)); dr.text((x, y), lab, fill=(255, 255, 0))
        im.save(os.path.join(ROOT, 'work/check/nest', fn[:-4] + '.png')); print(fn, len(items), '장')


if __name__ == '__main__':
    main()
