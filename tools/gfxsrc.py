# -*- coding: utf-8 -*-
"""그림 글자 출처 찾기 (2026-12-05): 스테이트 VDP1 스프라이트 텍스처 → 해제본(work/unpk)·날 파일(work/disc1)에서 바이트 검색
python tools/gfxsrc.py <스테이트> [최소폭]   — 텍스처 가운데 32 B 조각 여러 개로 찾음"""
import os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vdp1cmd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = {}
for d in ('work/unpk', 'work/disc1'):
    for fn in os.listdir(os.path.join(ROOT, d)):
        if fn.endswith(('.AIF', '.CPK')) or (d == 'work/disc1' and fn in FILES):
            continue
        FILES[fn if d == 'work/unpk' else fn + '(날)'] = open(os.path.join(ROOT, d, fn), 'rb').read()


def main():
    st = sys.argv[1]; mw = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    v = vdp1cmd.load(os.path.join(ROOT, 'work/mem', st))
    for i, cmd, pm, col, sa, w, h, x, y in vdp1cmd.cmds(v):
        if w < mw:
            continue
        mode = (pm >> 3) & 7; bpp = {0: 4, 1: 4, 2: 8, 3: 8, 4: 8, 5: 16}.get(mode, 8)
        n = w * h * bpp // 8; tex = v[sa:sa + n]
        hits = {}
        for k in range(8):
            o = n * (k + 1) // 10 - 16
            piece = tex[o:o + 32]
            if len(set(piece)) < 4:
                continue
            for fn, d in FILES.items():
                j = d.find(piece)
                if j >= 0:
                    hits.setdefault(fn, []).append('%X' % (j - o))
        print('%3d srca %05X %3dx%-3d m%d at(%d,%d) → %s' % (i, sa, w, h, mode, x, y,
              ' '.join('%s@%s' % (f, ','.join(sorted(set(o)))) for f, o in hits.items()) or '없음'))


if __name__ == '__main__':
    main()
