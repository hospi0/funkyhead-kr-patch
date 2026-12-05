# -*- coding: utf-8 -*-
"""번역 검사 (2026-12-05): 부호 뒤 공백 지운 뒤 줄 폭 16칸·줄 4개 이하·글꼴 밖 글자 · 원문 표시(、 ［］ 개수 보존)
python tools/ko_check.py [ko.tsv]   (기본 work/tr/ko_draft.tsv, JP 는 my files/tsv/funky_*.tsv)"""
import csv, glob, os, re, struct, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 끼움 표시(docs §13 코드 확인): 번호 → [(표시, 원문 TRANER 위치, 끼움 뒤 창 W)]  — 뒤 자리부터 끼우므로 같은 문장 두 표시는 앞 표시 기준
SLOT = {'T0048': [('{해}', 0x198, 0x15), ('{달}', 0x198, 0x15)],
        'T0062': [('{기술}', 0x5E4, 0x1F)], 'T0068': [('{기술}', 0x7C0, 0x1F)], 'T0073': [('{기술}', 0x990, 0x1F)],
        'T0078': [('{기술}', 0xB2C, 0x1F)], 'T0085': [('{기술}', 0xD30, 0x1F)], 'T0091': [('{기술}', 0xF0C, 0x1F)],
        'T0065': [('{종목}', 0x6FC, 0x14)], 'T0083': [('{종목}', 0xCC0, 0x14)], 'T0088': [('{종목}', 0xE54, 0x14)],
        'T0109': [('{기술}', 0x13AC, 0x33), ('{입력}', 0x13AC, 0x1E)],
        'T0116': [('{이름}', 0x1564, 0x33)], 'T0120': [('{이름}', 0x166C, 0x33)], 'T0121': [('{이름}', 0x16D8, 0x33)],
        'T0122': [('{이름}', 0x1730, 0x33)], 'T0126': [('{이름}', 0x1818, 0x33)]}
# 넣는 말 가장 긴 것(한글 표) — 줄 폭 검사용 칸 수
LONG = {'{이름}': 4, '{종목}': 4, '{기술}': 8, '{입력}': 7, '{해}': 2, '{달}': 2}
MARK = set()
PUNCT = '、。．・：？！～‥）」』］'
K = open(os.path.join(ROOT, 'work/disc1/K.BIN'), 'rb').read()
n = struct.unpack_from('>H', K)[0]
SYM = {struct.pack('>H', c).decode('cp932') for c in struct.unpack_from('>%dH' % n, K, 2) if c < 0x889F and not 0x829F <= c <= 0x83FF}


def norm(s):
    return re.sub('([%s]) +' % re.escape(PUNCT), r'\1', s)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'work/tr/ko_draft.tsv')
    jp = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'my files/tsv/funky_*.tsv'))):
        for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
            jp[r['번호']] = r['JP']
    ko = dict(l.rstrip('\n').split('\t', 1) for l in open(src, encoding='utf-8') if '\t' in l)
    bad = 0
    for k, j in jp.items():
        if k not in ko:
            print(k, '번역 없음'); bad += 1; continue
        s = norm(ko[k])
        want = [m for m, _, _ in SLOT.get(k, [])]
        have = re.findall(r'\{[^n}][^}]*\}', s)
        if sorted(have) != sorted(want):
            print(k, '끼움 표시 %s ≠ %s' % (have, want)); bad += 1
        for m, off, W in SLOT.get(k, []):
            after = s.split(m, 1)[1] if m in s else ''
            after = re.sub(r'\{[^n}][^}]*\}', '', after).replace('{n}', '\n')
            nb = len(after.encode('cp949'))          # 한글 2·반각 1 바이트(빌더 인코딩과 같은 폭)
            if nb > W:
                print(k, '%s 뒤 %d바이트 > 창 %d(빌더가 W 늘려야)' % (m, nb, W))
        for m, w in LONG.items():
            s = s.replace(m, '가' * w)
        lines = s.split('{n}')
        for i, ln in enumerate(lines):
            if len(ln) > 16:
                print(k, '줄%d %d칸' % (i + 1, len(ln)), ln); bad += 1
        if len(lines) > 4:
            print(k, '줄 %d개' % len(lines)); bad += 1
        for ch in s.replace('{n}', ''):
            if not ('가' <= ch <= '힣' or ch == ' ' or ch in SYM):
                print(k, '글꼴 밖', repr(ch)); bad += 1
        for t in ('、［］' if k in MARK else '［］'):
            if j.count(t) != ko[k].count(t):
                print(k, '표시 %s 개수 %d≠%d' % (t, j.count(t), ko[k].count(t))); bad += 1
    syl = {c for v in ko.values() for c in v if '가' <= c <= '힣'}
    print('문제 %d · 한글 음절 %d종' % (bad, len(syl)))


if __name__ == '__main__':
    main()
