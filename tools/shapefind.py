# -*- coding: utf-8 -*-
"""색 번호가 바뀐(팔레트 옮김) 그림 찾기 (2026-12-05): 화소 «같음/다름 모양»으로 4bpp·8bpp 흐름 검색
python tools/shapefind.py <스테이트> <srca hex> <폭> <높이> [x y 길이]"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vdp1cmd, fhlz
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blobs():
    out = {}
    for fn in os.listdir(os.path.join(ROOT, 'work/disc1')):
        if fn.endswith(('.AIF', '.CPK')):
            continue
        d = open(os.path.join(ROOT, 'work/disc1', fn), 'rb').read(); out[fn] = d; p = 0; k = 0
        while p < len(d) - 6 and fhlz.is_packed(d[p:]):
            try:
                u, used = fhlz.decompress(d[p:])
            except Exception:
                break
            out['%s#%d' % (fn, k)] = u; k += 1; p += used; p += p & 1
    return out


def find(B, t):
    n = len(B) - len(t)
    if n <= 0:
        return []
    ok = np.ones(n, bool)
    first = {}
    for j, v in enumerate(t):
        if v in first:
            ok &= B[j:j + n] == B[first[v]:first[v] + n]
        else:
            for u, f in first.items():          # 다른 색끼리는 달라야
                ok &= B[j:j + n] != B[f:f + n]
            first[v] = j
        if not ok.any():
            return []
    return np.nonzero(ok)[0].tolist()


def main():
    st, sa, w, h = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3]), int(sys.argv[4])
    x, y, L = (int(a) for a in sys.argv[5:8]) if len(sys.argv) > 7 else (0, h // 2, min(w, 32))
    v = vdp1cmd.load(os.path.join(ROOT, 'work/mem', st))
    row = np.frombuffer(v[sa + y * w // 2: sa + (y + 1) * w // 2], np.uint8)
    px = np.stack([row >> 4, row & 15], 1).ravel()[x:x + L].tolist()
    print('찾는 화소', ''.join('%x' % p for p in px))
    for fn, d in blobs().items():
        a = np.frombuffer(d, np.uint8)
        for kind, B in (('8bpp', a), ('4bpp', np.stack([a >> 4, a & 15], 1).ravel())):
            r = find(B, px)
            if r:
                print(fn, kind, ['%X' % (i if kind == '8bpp' else i // 2) for i in r[:5]], len(r))


if __name__ == '__main__':
    main()
