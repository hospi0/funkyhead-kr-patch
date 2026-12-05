# -*- coding: utf-8 -*-
"""SJIS 문자열 추출 — 오버레이 PPB(해제본, 적재 0x06058000) + A.BIN(0x06004000) (2026-12-04)
  후보 = 0 으로 끝나는 구간이 «K.BIN 글꼴 코드 + \\n» 만으로 이뤄지고 가나·한자 1자 이상
  ref = 그 시작을 가리키는 32비트 포인터 위치들(2바이트 정렬 전부 훑음). 포인터 없는 후보도 따로 표시(고정 칸 표 등)
python tools/extract.py → work/tr/strings.tsv (id, 파일, 위치, 바이트, 포인터수, 포인터위치, 원문)"""
import os, re, struct, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

K = open(os.path.join(ROOT, 'work/disc1/K.BIN'), 'rb').read()
KS = set(struct.unpack_from('>%dH' % struct.unpack_from('>H', K)[0], K, 2))
MODS = [(fn, 0x06058000, os.path.join(ROOT, 'work/unpk', fn)) for fn in sorted(os.listdir(os.path.join(ROOT, 'work/unpk'))) if fn.endswith('.PPB')]
MODS.append(('A.BIN', 0x06004000, os.path.join(ROOT, 'work/disc1/A.BIN')))


def scan(d, base):
    ptr = {}
    for i in range(0, len(d) - 3, 2):
        v = struct.unpack_from('>I', d, i)[0]
        if base <= v < base + len(d):
            ptr.setdefault(v - base, []).append(i)
    def take(i):
        j = i; jp = 0
        while j < len(d) and d[j] != 0:
            if d[j] == 0x0A:
                j += 1; continue
            if j + 1 < len(d) and (d[j] << 8 | d[j + 1]) in KS:
                if d[j] >= 0x82 and not (d[j] == 0x82 and d[j + 1] < 0x9F):
                    jp += 1
                j += 2; continue
            return None
        return j if (j > i and jp and j < len(d)) else None
    rows = {}
    for o in ptr:                                  # 1) 포인터 대상(주)
        j = take(o)
        if j:
            rows[o] = (o, d[o:j], ptr[o])
    i = 0                                          # 2) 포인터 없는 후보(보조, 0 다음 시작만)
    while i < len(d) - 1:
        if (i == 0 or d[i - 1] == 0) and d[i] and i not in rows:
            j = take(i)
            if j and not any(a < i < a + len(b) for a, b, _ in [rows.get(k, (0, b'', 0)) for k in range(max(0, i - 200), i)] if b):
                rows[i] = (i, d[i:j], [])
                i = j + 1; continue
        i += 1
    rows = [rows[k] for k in sorted(rows)]
    return rows


def main():
    out = []
    for fn, base, path in MODS:
        d = open(path, 'rb').read()
        for o, b, refs in scan(d, base):
            s = b.decode('cp932')
            # 포인터 없고 짧은(1~2자) 것은 코드 우연 일치가 많음 — 표시만
            out.append((fn, o, len(b), refs, s))
    os.makedirs(os.path.join(ROOT, 'work/tr'), exist_ok=True)
    with open(os.path.join(ROOT, 'work/tr/strings.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('id\tfile\toff\tbytes\tnref\trefs\tsrc\n')
        for k, (fn, o, n, refs, s) in enumerate(out):
            f.write('%05d\t%s\t%05X\t%d\t%d\t%s\t%s\n' % (k, fn, o, n, len(refs), ','.join('%X' % r for r in refs), s.replace('\n', '\\n')))
    from collections import Counter
    c = Counter(); cc = Counter(); cn = Counter()
    for fn, o, n, refs, s in out:
        key = fn + (' P' if refs else ' -')
        c[key] += 1; cc[key] += len(s.replace('\n', '').replace('　', ''))
    for k in sorted(c):
        print('%-16s %4d개 %6d자' % (k, c[k], cc[k]))
    print('합계', len(out))


if __name__ == '__main__':
    main()
