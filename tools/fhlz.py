# -*- coding: utf-8 -*-
"""펑키 헤드 복서즈 플러스 워드 LZ (2026-12-04 확정: TRANER.PPB 해제 = 대사 스테이트 RAM 0x06058000 과 변수 45 B 빼고 일치)
  머리 u32 BE = 0x80000000 | 해제 워드 수
  [플래그 u16](MSB 먼저) 비트 1 = 리터럴 u16 · 0 = 토큰 u16: 길이 = (t & 15) + 3 워드, 거리 = t >> 4 워드(1‥4095)
  (끝 토큰 없음 — 워드 수로 끝. 마지막 무리 꼬리 워드는 버림)
python tools/fhlz.py all          → work/unpk/ 에 0x8000 머리 파일 전부 해제 + 재압축 왕복 검사
python tools/fhlz.py <파일> [출력]"""
import os, struct, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def is_packed(d):
    return len(d) >= 6 and d[0] == 0x80 and d[1] < 0x10 and (struct.unpack_from('>I', d)[0] & 0x7FFFFFFF) * 2 >= len(d) // 3


def decompress(d):
    nw = struct.unpack_from('>I', d)[0] & 0x7FFFFFFF
    out = bytearray(); p = 4; mask = 0; flag = 0
    while len(out) < nw * 2:
        mask >>= 1
        if not mask:
            flag = struct.unpack_from('>H', d, p)[0]; p += 2; mask = 0x8000
        w = struct.unpack_from('>H', d, p)[0]; p += 2
        if flag & mask:
            out += struct.pack('>H', w)
        else:
            n = (w & 15) + 3; dist = w >> 4
            if dist == 0:
                raise ValueError('거리 0 토큰 @%X' % (p - 2))
            for _ in range(n):
                s = len(out) - dist * 2
                out += out[s:s + 2] if s >= 0 else b'\0\0'
    return bytes(out[:nw * 2]), p


def compress(data):
    if len(data) % 2:
        data += b'\0'
    W = struct.unpack('>%dH' % (len(data) // 2), data)
    n = len(W); out = [struct.pack('>I', 0x80000000 | n)]
    # 해시로 후보 찾기(3워드 키)
    heads = {}; i = 0; group = []; flag = 0; nbit = 0
    def flush():
        nonlocal group, flag, nbit
        out.append(struct.pack('>H', flag << (16 - nbit) & 0xFFFF)); out.append(b''.join(struct.pack('>H', g) for g in group))
        group = []; flag = 0; nbit = 0
    def add(k):
        if k + 2 < n:
            heads.setdefault(W[k:k + 3], []).append(k)
    while i < n:
        bn = 0; bd = 0
        if i + 2 < n:
            for j in reversed(heads.get(W[i:i + 3], [])):
                if i - j > 4095:
                    break
                m = 3
                while m < 18 and i + m < n and W[j + m] == W[i + m]:
                    m += 1
                if m > bn:
                    bn, bd = m, i - j
                    if m == 18:
                        break
        if bn >= 3:
            group.append(bd << 4 | (bn - 3)); flag = flag << 1
            for k in range(i, i + bn):
                add(k)
            i += bn
        else:
            group.append(W[i]); flag = flag << 1 | 1; add(i); i += 1
        nbit += 1
        if nbit == 16:
            flush()
    if nbit:
        flush()
    return b''.join(out)


def compress_opt(data):
    """최적 파싱(뒤에서부터 DP: 항목 수 최소) — 2026-12-05 그림 덩어리 제자리 크기 맞춤용(느림, 작은 덩어리만)"""
    if len(data) % 2:
        data += b'\0'
    W = struct.unpack('>%dH' % (len(data) // 2), data); n = len(W)
    pos = {}
    for k in range(n - 2):
        pos.setdefault(W[k:k + 3], []).append(k)
    best = [0] * (n + 1); choice = [None] * (n + 1)
    for i in range(n - 1, -1, -1):
        best[i] = best[i + 1] + 1; choice[i] = None
        if i + 2 < n:
            for j in pos.get(W[i:i + 3], []):
                if j >= i:
                    break
                if i - j > 4095:
                    continue
                m = 3
                while m < 18 and i + m < n and W[j + m] == W[i + m]:
                    m += 1
                for L in range(3, m + 1):
                    if best[i + L] + 1 < best[i]:
                        best[i] = best[i + L] + 1; choice[i] = (i - j, L)
    out = [struct.pack('>I', 0x80000000 | n)]; group = []; flag = 0; nbit = 0; i = 0
    while i < n:
        c = choice[i]
        if c:
            group.append(c[0] << 4 | (c[1] - 3)); flag <<= 1; i += c[1]
        else:
            group.append(W[i]); flag = flag << 1 | 1; i += 1
        nbit += 1
        if nbit == 16:
            out.append(struct.pack('>H', flag)); out += [struct.pack('>H', g) for g in group]; group = []; flag = 0; nbit = 0
    if nbit:
        out.append(struct.pack('>H', flag << (16 - nbit) & 0xFFFF)); out += [struct.pack('>H', g) for g in group]
    return b''.join(out)


def main():
    if sys.argv[1] == 'all':
        src = os.path.join(ROOT, 'work', 'disc1'); dst = os.path.join(ROOT, 'work', 'unpk'); os.makedirs(dst, exist_ok=True)
        cnt = 0; bad = 0
        for fn in sorted(os.listdir(src)):
            d = open(os.path.join(src, fn), 'rb').read()
            if not is_packed(d):
                continue
            try:
                u, used = decompress(d)
            except Exception as e:
                print('실패', fn, e); bad += 1; continue
            open(os.path.join(dst, fn), 'wb').write(u); cnt += 1
            c = compress(u); ok = decompress(c)[0] == u
            if not ok or used < len(d) - 2:
                print('%-14s 압축 %7d 사용 %7d 해제 %7d 재압축 %7d %s' % (fn, len(d), used, len(u), len(c), '왕복OK' if ok else '왕복실패'))
                bad += not ok
        print('해제 %d개 · 문제 %d' % (cnt, bad))
    else:
        d = open(sys.argv[1], 'rb').read(); u, used = decompress(d)
        print('압축 %d 사용 %d 해제 %d' % (len(d), used, len(u)))
        if len(sys.argv) > 2:
            open(sys.argv[2], 'wb').write(u)


if __name__ == '__main__':
    main()
