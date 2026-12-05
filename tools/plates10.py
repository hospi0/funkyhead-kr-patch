# -*- coding: utf-8 -*-
"""그림 글자 10차 (2026-12-05): 심판 머리 앞면 «レフリー»(세로) → «심판» 고해상도 안티 (하스피 «레프리 텍스쳐도 한글로 … 고해상도 심판으로»)
  출처: 스테이트 work/states/referee_1205.state VDP1 0x3A1E0 32×48 4bpp(뱅크 0x760) = REFEREE.PCS 11번째 압축 덩어리(파일 0xD4C~끝, 바이트 같음)
    REFEREE.PCS = 머리 32×48 덩어리 11개가 틈 없이 이어짐(각 [u16 32][u16 48] + 4bpp) — 바꾸는 것은 마지막 덩어리라 늘어나도 뒤 자료 없음
  색: 1 = 살색 바탕 · 14 = 검정 글자, 2~11 = 살색→검정 사다리 → 안티 화소는 이 사다리에서 최근접
python tools/plates10.py → work/check/plates10_preview.png (원본 | 한글, 실제 색 8배)"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aa, fhlz, vdp2render as V
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []   # 이 판은 PCS 라 tools/gfx_build.py 가 아니라 build_pcs() 로 넣음
GOTH = 'C:/claude/utils/font/nanum-gothic/NanumGothicExtraBold.ttf'
S = aa.SCALE
PCS = 'REFEREE.PCS'; CHUNK = 0xD4C; W, H = 32, 48


def load():
    d = open(os.path.join(ROOT, 'work/disc1', PCS), 'rb').read()
    u, n = fhlz.decompress(d[CHUNK:]); assert CHUNK + n == len(d) and u[:4] == bytes.fromhex('00200030')
    b = np.frombuffer(u[4:].ljust(W * H // 2, b'\x00')[:W * H // 2], np.uint8)   # 해제본이 마지막 2 B 모자람(770 B) — 게임도 못 읽는 끝 4화소
    return d, u, np.stack([b >> 4, b & 15], 1).ravel().reshape(H, W).astype(int)


def pal():
    _, _, c = V.load('ref'); return aa.pal_rgb(c[0x760:0x770])


def make():
    d, u, a = load(); P = pal()
    ys, xs = np.nonzero(a == 14)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1          # 원본 글자 범위 안에만
    # 하스피 «글자 판이 비뚤어져 … 줄 잘 맞춰줘» → 글자마다 같은 폭·같은 높이로 맞춰 쌓음(왼·오른쪽 끝과 세로획 줄 맞춤)
    bw, gap = (x1 - x0) - 1, 2
    hh = ((y1 - y0) - 2 - gap) / 2
    raw = [aa.dilate(aa.big(ch, GOTH, hh), S // 3) for ch in '심판']
    # 세로획(오른쪽 절반에서 가장 많이 칠한 열) 중심을 두 글자 같은 x 에 — 왼쪽 끝 0, 오른쪽은 판 폭 안
    def stroke(p):
        c = p.sum(0); h = p.shape[1] // 2; col = h + int(np.argmax(c[h:]))
        xs = np.nonzero(c >= c[col] * 0.9)[0]; xs = xs[xs >= h]; return (xs.min() + xs.max()) / 2
    T = min(bw * S * stroke(p) / p.shape[1] for p in raw)
    parts = []
    for p in raw:
        nw = int(round(p.shape[1] * T / stroke(p)))
        q = np.asarray(Image.fromarray(p.astype(np.uint8) * 255).resize((nw, int(hh * S)), Image.LANCZOS)) > 127
        parts.append(np.pad(q, ((0, 0), (0, int(bw * S) - nw))))
    g = np.concatenate([parts[0], np.zeros((gap * S, parts[0].shape[1]), bool), parts[1]])
    cov = aa.cover(g, W, H, x0 + ((x1 - x0) - g.shape[1] / S) / 2, y0 + ((y1 - y0) - g.shape[0] / S) / 2)
    rgb = P[1] * (1 - cov[..., None]) + P[14] * cov[..., None]
    b = np.full_like(a, 1); t = cov > 0.02
    b[t] = aa.nearest(rgb, P, [1] + list(range(2, 12)) + [14])[t]
    assert not (b[:y0].any() and (b[:y0] != 1).any()) and (b[a != 14] != 1).sum() <= ((a != 14) & t).sum()
    return d, u, a, b, P


def build_pcs():
    """새 REFEREE.PCS bytes (앞 덩어리 10개 그대로 + 마지막 덩어리 다시 압축)"""
    d, u, a, b, P = make()
    nu = (u[:4] + bytes((b[:, 0::2] << 4 | b[:, 1::2]).astype(np.uint8).ravel()))[:len(u)]
    C = fhlz.compress(nu); assert fhlz.decompress(C)[0] == nu
    out = d[:CHUNK] + C
    assert -(-len(out) // 2048) == -(-len(d) // 2048), ('섹터 수 늘어남', len(d), len(out))
    return out


def main():
    d, u, a, b, P = make()
    Pu = P.astype(np.uint8); Z = 8
    im = Image.new('RGB', (W * Z * 2 + 16, H * Z), (40, 40, 60))
    im.paste(Image.fromarray(Pu[a]).resize((W * Z, H * Z), Image.NEAREST), (0, 0))
    im.paste(Image.fromarray(Pu[b]).resize((W * Z, H * Z), Image.NEAREST), (W * Z + 16, 0))
    out = os.path.join(ROOT, 'work/check/plates10_preview.png'); im.save(out); print(out)
    print('REFEREE.PCS %d → %d B' % (len(d), len(build_pcs())))


if __name__ == '__main__':
    main()
