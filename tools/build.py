# -*- coding: utf-8 -*-
"""정식 빌더 1단계 — 대사 글꼴·문자열·끼움 자리 (2026-12-05)
  입력: 번역 work/tr/ko_draft.tsv(번호→KO) + 위치 my files/tsv/funky_*.tsv + 원본 해제본 work/unpk + K.BIN
  1) K.BIN: 코드표 그대로, 가나·한자 칸 1,276 전부 덮음(한글 음절 앞부터, 남는 칸 빈칸) · 、 = 쉼표 모양
  2) TRANER: 문자열 구역 0x6C~0x18D8 통째 다시 깔기(포인터 0x41xxx 표 전부 고침, 문자열 앞 0x09 꼬리·4 정렬 유지)
     - {n} = 줄 16칸 미만이면 \\n, 16칸이면 없음(자동 줄넘김) · 띄어쓰기 = 전각 공백
     - 끼움 표시 → 위치 즉치값·u16/u8 표 고침, 길이 표(성·명령·기술 u16, 종목 MOV #imm) 고침, 칸 = 끼움자리+W+가장 긴 말
     - 게임 끼움 고리 흉내로 모든 넣는 말 × 문장 결과 = 기대 문장 검산 + 칸 밖 쓰기 0
  3) BOXING: 기술 이름 구역 다시 깔기 + 글자 수 표 0xA918 · 명령 20 B 칸 제자리(8칸 오른쪽 맞춤)
  4) LOAD: 기술 이름 24 B 칸 제자리(10칸 왼쪽, 뒤 전각 공백)
  5) 재압축 → 트랙 1 사본에 제자리(섹터 수 안) + ECC
python tools/build.py            → 검사만(디스크 안 씀) + 글자판 work/check/build_glyphs.png
python tools/build.py --build    → work/build/fhb_kr_track1.bin"""
import csv, glob, os, re, struct, sys, shutil
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdf, fhlz
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = 0x06058000
PUNCT = '、。．・：？！～‥）」』］'
SP = '　'
MASA = '마사'          # 雅(원본 글꼴에 없는 글자) 자리 한글

# ── 끼움 자리(docs §13) ───────────────────────────────────────────────
# (번호, 표시, 창 W, 넣는 말 종류, 고칠 곳) — 고칠 곳: ('imm', 파일위치, 더할값) MOV #imm 하위 바이트 = 자리+더할값 / ('u16', 위치) / ('u8', 위치) / ('zero',) 자리 0 고정
SITES = [
    ('T0116', '{이름}', 0x33, 'name', ('imm', 0x0605CF68 - B, 0x33)),
    ('T0126', '{이름}', 0x33, 'name', ('zero',)),
    ('T0122', '{이름}', 0x33, 'name', ('u16', 0x41B8C)),
    ('T0121', '{이름}', 0x33, 'name', ('u16', 0x41B8E)),
    ('T0120', '{이름}', 0x33, 'name', ('u16', 0x41B90)),
    ('T0065', '{종목}', 0x14, 'train', ('imm', 0x0605A53A - B, 0)),
    ('T0083', '{종목}', 0x14, 'train', ('imm', 0x0605A550 - B, 0)),
    ('T0088', '{종목}', 0x14, 'train', ('imm', 0x0605A558 - B, 0)),
    ('T0062', '{기술}', 0x1F, 'move', ('u16', 0x41BEC)),
    ('T0068', '{기술}', 0x1F, 'move', ('u16', 0x41BEE)),
    ('T0073', '{기술}', 0x1F, 'move', ('u16', 0x41BF0)),
    ('T0078', '{기술}', 0x1F, 'move', ('u16', 0x41BF2)),
    ('T0085', '{기술}', 0x1F, 'move', ('u16', 0x41BF4)),
    ('T0091', '{기술}', 0x1F, 'move', ('u16', 0x41BF6)),
    ('T0109', '{입력}', 0x1E, 'cmd', ('imm', 0x0605AF5E - B, 0x1E)),     # 뒤 자리 먼저
    ('T0109', '{기술}', 0x33, 'move', ('imm', 0x0605AFAC - B, 0x33)),
    ('T0048', '{해}', 0x15, 'digit', ('u8', 0x41934)),                   # 해 먼저
    ('T0048', '{달}', 0x15, 'digit', ('u8', 0x41935)),                   # 달 = u8 + 해 길이(코드가 더함) → u8 = 표시 뺀 문장 좌표
]
# 넣는 말 표: (종류, 포인터 배열, 개수, 길이 표(u16) 또는 None)
WORDS = {'name': (0x41B50, 15, 0x41B92), 'cmd': (0x418A4, 18, 0x41936), 'move': (0x41AC0, 18, 0x41BF8),
         'train': (0x41A90, 6, None), 'digit': (0x41A5C, 13, None)}
# 종목 길이 = 스택 표 MOV #imm (0x0605A50C~): 0·1번은 원래 R2 하나를 같이 씀 → 1번을 R0 로 따로(0x0605A510~ 3명령 바꿈)
TRAIN_LEN = [0x0605A50C - B, None, 0x0605A51A - B, 0x0605A522 - B, 0x0605A52A - B, 0x0605A532 - B]


def load_tr():
    jp, loc = {}, {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'my files/tsv/funky_*.tsv'))):
        for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
            jp[r['번호']] = r['JP']; loc[r['번호']] = r['위치']
    ko = dict(l.rstrip('\n').split('\t', 1) for l in open(os.path.join(ROOT, 'work/tr/ko_draft.tsv'), encoding='utf-8') if '\t' in l)
    by_loc = {}
    for k, l in loc.items():
        for part in l.split(','):
            f, o = part.split(':')
            by_loc[(f if '.' in f else f + '.PPB', int(o, 16))] = k
    return jp, ko, by_loc


def norm(s):
    return re.sub('([%s]) +' % re.escape(PUNCT), r'\1', s)


# ── 글꼴 ─────────────────────────────────────────────────────────────
def glyph(ch):
    big = bdf.bitmap('Galmuri11', ch, 16, 16, top=2); small = bdf.bitmap('Galmuri11', ch, 12, 12, top=0)
    assert big and small, ch
    assert sum(bin(r).count('1') for r in big) == sum(bin(r).count('1') for r in small), '칸 밖 잉크 ' + ch
    return [[3 if (small[y] >> (11 - x)) & 1 else 0 for x in range(12)] for y in range(12)]


def comma():
    """、 칸 → 쉼표(왼쪽 아래, 갈무리11 ',' 모양을 원래 、 자리 높이에)"""
    px = [[0] * 12 for _ in range(12)]
    for y, x in ((8, 2), (8, 3), (9, 2), (9, 3), (10, 3), (11, 2)):
        px[y][x] = 3
    return px


def pack(px):
    v = 0
    for y in range(12):
        for x in range(12):
            v = v << 2 | px[y][x]
    return v.to_bytes(36, 'big')


def unpack(b):
    v = int.from_bytes(b, 'big')
    return [[(v >> (286 - 2 * (y * 12 + x))) & 3 for x in range(12)] for y in range(12)]


class Font:
    def __init__(self, texts):
        K = bytearray(open(os.path.join(ROOT, 'work/disc1/K.BIN'), 'rb').read())
        n = struct.unpack_from('>H', K)[0]; self.codes = list(struct.unpack_from('>%dH' % n, K, 2)); G = 2 + 2 * n
        self.sym = {struct.pack('>H', c).decode('cp932'): c for c in self.codes if c < 0x829F}
        syl = sorted({c for t in texts for c in t if '가' <= c <= '힣'})
        slots = [i for i in range(n) if self.codes[i] >= 0x829F]
        assert len(syl) <= len(slots), (len(syl), len(slots))
        self.map = {}; self.old = bytes(K)
        blank = bytes(36)
        for k, i in enumerate(slots):
            if k < len(syl):
                K[G + i * 36:G + i * 36 + 36] = pack(glyph(syl[k])); self.map[syl[k]] = self.codes[i]
            else:
                K[G + i * 36:G + i * 36 + 36] = blank
        ci = self.codes.index(0x8141)                     # 、
        K[G + ci * 36:G + ci * 36 + 36] = pack(comma())
        self.K = bytes(K); self.G = G; self.syl = syl; self.n = n
        print('글꼴: 한글 %d자 / 가나·한자 칸 %d (빈칸 %d)' % (len(syl), len(slots), len(slots) - len(syl)))

    def enc(self, s):
        out = b''
        for ch in s:
            if ch == '\n':
                out += b'\n'
            elif ch == ' ':
                out += struct.pack('>H', 0x8140)
            elif ch in self.map:
                out += struct.pack('>H', self.map[ch])
            elif ch in self.sym:
                out += struct.pack('>H', self.sym[ch])
            else:
                raise SystemExit('글꼴 밖 글자 %r' % ch)      # 인코딩 누락 = 빌드 실패
        return out

    def preview(self, path):
        pal = [(30, 40, 110), (110, 120, 190), (190, 195, 235), (255, 255, 255)]
        show = self.syl + ['、']
        cols = 32; Z = 3; rows = -(-len(show) // cols)
        im = Image.new('RGB', (cols * 14 * Z, rows * 14 * Z), (20, 20, 50))
        for k, ch in enumerate(show):
            c = 0x8141 if ch == '、' else self.map[ch]; i = self.codes.index(c)
            px = unpack(self.K[self.G + i * 36:self.G + i * 36 + 36])
            g = Image.new('RGB', (12, 12)); g.putdata([pal[v] for r in px for v in r])
            im.paste(g.resize((12 * Z, 12 * Z), Image.NEAREST), (((k % cols) * 14 + 1) * Z, ((k // cols) * 14 + 1) * Z))
        im.save(path); print(path)


# ── 문장 → 바이트 ────────────────────────────────────────────────────
MARK = re.compile(r'\{(이름|종목|기술|입력|해|달)\}')
LONG = {'이름': 4, '종목': 4, '기술': 8, '입력': 7, '해': 2, '달': 2}   # 넣는 말 가장 긴 칸 수(ko_check 와 같음)


def layout(s):
    """번역 한 줄 → (게임 문자열(표시 남김), 줄 폭 검사용)"""
    s = norm(s); lines = s.split('{n}'); out = ''
    for i, ln in enumerate(lines):
        w = len(MARK.sub('', ln))
        if i < len(lines) - 1:
            assert not (MARK.search(ln) and w + sum(LONG[x] for x in MARK.findall(ln)) >= 16), '표시 줄 + 가장 긴 말이 16칸 닿음: ' + ln
            out += ln + ('' if w == 16 and not MARK.search(ln) else '\n')
        else:
            out += ln
    return out


def split_marks(font, s):
    """표시 낀 문장 → (바이트, {표시: 바이트 위치})"""
    out = b''; pos = {}
    for part in re.split(r'(\{(?:이름|종목|기술|입력|해|달)\})', s):
        if MARK.fullmatch(part):
            pos[part] = len(out)
        else:
            out += font.enc(part)
    return out, pos


def insert(buf, pos, W, word, cap):
    """게임 고리 그대로: j = W..0, p = pos+j · j==W 면 str[p+len]=0 · 아니면 str[p+len]=str[p], str[p]=word[j]"""
    L = len(word); ext = word + b'\xEE' * (W + 1)
    for j in range(W, -1, -1):
        p = pos + j
        assert p + L < cap, '칸 밖 쓰기 %d ≥ %d' % (p + L, cap)
        if j == W:
            buf[p + L] = 0
        else:
            buf[p + L] = buf[p]; buf[p] = ext[j]


# ── 다시 깔기 ────────────────────────────────────────────────────────
def repack(U, a, b, items, refs_of):
    """구역 [a,b) 에 items(원래 위치, 새 바이트, 칸 크기, 앞 0x09 여부) 순서대로 4 정렬 · 포인터 고침 · 남는 자리 0"""
    out = bytearray(); new_at = {}
    for o, data, size, tab in items:
        while (a + len(out) + (1 if tab else 0)) % 4:
            out += b'\0'
        if tab:
            out += b'\x09'
        new_at[o] = a + len(out); out += data + b'\0' * (size - len(data))
    assert a + len(out) <= b, '구역 넘침 %d > %d' % (len(out), b - a)
    U[a:b] = out + b'\0' * (b - a - len(out))
    for o, at in new_at.items():
        for r in refs_of[o]:
            assert struct.unpack_from('>I', U, r)[0] == B + o
            struct.pack_into('>I', U, r, B + at)
    return new_at, len(out), b - a


def refs_in(U, a, b, lo=0, hi=None):
    hi = hi or len(U); refs = {}
    for i in range(lo, hi - 3, 2):
        v = struct.unpack_from('>I', U, i)[0]
        if B + a <= v < B + b:
            refs.setdefault(v - B, []).append(i)
    return refs


def cstr(U, o):
    return bytes(U[o:U.index(0, o)])


def build_traner(font, ko, by_loc):
    U = bytearray(open(os.path.join(ROOT, 'work/unpk/TRANER.PPB'), 'rb').read())
    A, E = 0x6C, 0x18D8
    refs = refs_in(U, A, E, 0x40000)                 # 포인터는 전부 0x41xxx 데이터 표(조사: 코드 리터럴 0)
    assert all(r >= 0x41000 for rs in refs.values() for r in rs)
    # 구역 안 0·0x09 아닌 바이트는 전부 포인터 대상 문자열이어야
    cov = bytearray(E)
    for o in refs:
        cov[o:o + len(cstr(U, o)) + 1] = b'\1' * (len(cstr(U, o)) + 1)
    stray = [i for i in range(A, E) if not cov[i] and U[i] not in (0, 9)]
    assert not stray, ['%X' % i for i in stray[:10]]

    # 넣는 말(한글) 표
    def word_list(kind):
        pt, n, _ = WORDS[kind]; ws = []
        for k in range(n):
            o = struct.unpack_from('>I', U, pt + 4 * k)[0] - B
            t = by_loc.get(('TRANER.PPB', o))
            if kind == 'name' and o == 0x18C4:
                ws.append(font.enc(MASA))
            elif t and t in ko:
                ws.append(font.enc(norm(ko[t]).replace(' ', SP)))
            else:
                ws.append(cstr(U, o))                    # 숫자 등 그대로
        return ws
    WL = {k: word_list(k) for k in WORDS}

    # 문장별 새 바이트·표시 위치
    sites = {}
    for t, m, W, kind, fix in SITES:
        sites.setdefault(t, []).append((m, W, kind, fix))
    new = {}; marks = {}
    for o in sorted(refs):
        t = by_loc.get(('TRANER.PPB', o))
        if t and t in ko:
            s = layout(ko[t])
            data, pos = split_marks(font, s)
            assert set(pos) == {m for m, *_ in sites.get(t, [])}, (t, pos)
            new[o] = data; marks[o] = (t, pos)
        elif o == 0x18C4:
            new[o] = font.enc(MASA)
        else:
            new[o] = cstr(U, o)
    # 칸 크기: 끼움 문장은 흉내로 최대 끝 자리
    size = {o: len(d) + 1 for o, d in new.items()}
    for o, (t, pos) in marks.items():
        if not pos:
            continue
        order = sites[t]                               # 게임 순서(뒤 자리 먼저)
        need = 0
        for combo in combos(order, WL):
            buf = bytearray(new[o] + b'\0' * 400); hi = 0
            for p, W, w in sim_steps(order, pos, combo):
                insert(buf, p, W, w, len(buf)); hi = max(hi, p + W + len(w) + 1)
            need = max(need, hi, buf.index(0) + 1)
        size[o] = need
    tab = {o: U[o - 1] == 9 for o in refs}
    items = [(o, new[o], size[o], tab[o]) for o in sorted(refs)]
    new_at, used, cap = repack(U, A, E, items, refs)
    print('TRANER 문자열 구역 %d / %d B' % (used, cap))

    # 끼움 자리·길이 표 고침
    for t, m, W, kind, fix in SITES:
        p = marks[[o for o in marks if marks[o][0] == t][0]][1][m]
        if fix[0] == 'imm':
            v = p + fix[2]; assert 0 <= v <= 127, (t, m, v)
            assert U[fix[1]] in (0xE7, 0xE3, 0xE1), (t, hex(U[fix[1]]))
            U[fix[1] + 1] = v
        elif fix[0] == 'u16':
            struct.pack_into('>H', U, fix[1], p)
        elif fix[0] == 'u8':
            assert p < 256; U[fix[1]] = p
        else:
            assert p == 0, (t, m, p)
    # 달 자리: 코드가 «해 길이 + u8» 로 셈 → u8 = 해 끼우기 전 좌표에서 해 자리만큼 뺀 값이 아니라 원래 꼴(7 = «\n年目の» 길이) 그대로 «해 표시 없는 문장 좌표»
    for kind in ('name', 'cmd', 'move'):
        pt, n, lt = WORDS[kind]
        for k, w in enumerate(WL[kind]):
            struct.pack_into('>H', U, lt + 2 * k, len(w))
    # 종목 길이: 0x0605A50C MOV #a,R2 · MOV.W R2,@R14 · [A510] MOV #b,R0 · MOV.W R0,@(2,R14) · NOP
    tl = [len(w) for w in WL['train']]
    assert all(0 < v < 128 for v in tl)
    o = 0x0605A50C - B
    assert U[o:o + 10] == bytes.fromhex('E20C2E2161E371022121'), U[o:o + 10].hex()
    U[o + 1] = tl[0]
    U[o + 4:o + 10] = bytes([0xE0, tl[1], 0x81, 0xE1, 0x00, 0x09])
    for k in (2, 3, 4, 5):
        assert U[TRAIN_LEN[k]] == 0xE1; U[TRAIN_LEN[k] + 1] = tl[k]

    # 검산: 새 파일에서 문장마다 모든 넣는 말 흉내 → 기대 문장
    check_inserts(U, font, ko, marks, new_at, sites, WL, size)
    return bytes(U)


def combos(order, WL):
    """넣는 말 조합: 종류마다 가장 긴 것·가장 짧은 것·전부(둘이면 길이 극단만)"""
    import itertools
    lists = []
    for m, W, kind, fix in order:
        ws = sorted(set(WL[kind]), key=len)
        lists.append(ws if len(order) == 1 else [ws[0], ws[-1]])
    return itertools.product(*lists)


def sim_steps(order, pos, combo):
    """게임 순서대로 (자리, W, 말) — {달} 은 코드가 해 길이를 더함"""
    yl = 0
    for (m, W, kind, fix), w in zip(order, combo):
        p = pos[m]
        if m == '{해}':
            yl = len(w)
        if m == '{달}':
            p += yl
        yield p, W, w


def check_inserts(U, font, ko, marks, new_at, sites, WL, size):
    n = 0
    for o, (t, pos) in marks.items():
        if not pos:
            continue
        at = new_at[o]; order = sites[t]
        rpos = {m: read_pos(U, fix, pos[m]) for m, W, kind, fix in order}     # 게임이 읽는 자리 = 고친 표·즉치값
        for combo in combos(order, WL):
            buf = bytearray(U)
            for p, W, w in sim_steps(order, rpos, combo):
                insert(buf, at + p, W, w, len(buf))
            diff = [i for i in range(at - 64, at + size[o] + 64) if buf[i] != U[i] and not at <= i < at + size[o]]
            assert not diff, (t, '칸 밖 쓰기', diff[:4])
            got = bytes(buf[at:buf.index(0, at)])
            exp = layout(ko[t])
            for (m, W, kind, fix), w in zip(order, combo):
                exp = exp.replace(m, '' + w.hex() + '', 1)
            want = b''
            for part in re.split('([0-9a-f]*)', exp):
                want += bytes.fromhex(part[1:-1]) if part.startswith('') else font.enc(part)
            assert got == want, (t, got.hex(), want.hex())
            n += 1
    print('끼움 흉내 검산 %d가지 OK' % n)


def read_pos(U, fix, p_expected):
    if fix[0] == 'imm':
        p = U[fix[1] + 1] - fix[2]
    elif fix[0] == 'u16':
        p = struct.unpack_from('>H', U, fix[1])[0]
    elif fix[0] == 'u8':
        p = U[fix[1]]
    else:
        p = 0
    assert p == p_expected, (fix, p, p_expected)
    return p


def build_boxing(font, ko, by_loc):
    U = bytearray(open(os.path.join(ROOT, 'work/unpk/BOXING.PPB'), 'rb').read())
    # 기술 이름 26개: 구역 0xA4BC~0xA640, 포인터 0xA640×26, 글자 수 u8 0xA918×26
    A, E = 0xA4BC, 0xA640
    refs = refs_in(U, A, E, 0xA640, 0xA6A8)
    names = sorted(refs); assert len(names) == 26
    items = []; cnt = []
    for o in names:
        t = by_loc.get(('BOXING.PPB', o))
        s = norm(ko[t]) if t and t in ko else None
        d = font.enc(s) if s else cstr(U, o)
        items.append((o, d, len(d) + 1, U[o - 1] == 9)); cnt.append(len(s) if s else U[0xA918 + names.index(o)])
    order = [struct.unpack_from('>I', U, 0xA640 + 4 * k)[0] - B for k in range(26)]
    assert [U[0xA918 + k] for k in range(26)] == [len(cstr(U, o)) // 2 for o in order]
    lens = {o: c for o, c in zip(names, cnt)}
    new_at, used, cap = repack(U, A, E, items, refs)
    for k, o in enumerate(order):
        U[0xA918 + k] = lens[o]
    print('BOXING 기술 이름 %d / %d B' % (used, cap))
    # 명령 26개: 20 B 칸 제자리, 8칸 오른쪽 맞춤(원본 꼴)
    n = 0
    for k in range(26):
        o = struct.unpack_from('>I', U, 0xA8B0 + 4 * k)[0] - B
        t = by_loc.get(('BOXING.PPB', o))
        if not (t and t in ko):
            continue
        s = norm(ko[t]); assert len(s) <= 8
        d = font.enc(SP * (8 - len(s)) + s) + b'\0'
        assert len(d) <= 0x14
        U[o:o + 0x14] = d + b'\0' * (0x14 - len(d)); n += 1
    print('BOXING 명령 %d개' % n)
    return bytes(U)


def build_load(font, ko, by_loc):
    U = bytearray(open(os.path.join(ROOT, 'work/unpk/LOAD.PPB'), 'rb').read())
    n = 0
    for k in range(26):
        o = struct.unpack_from('>I', U, 0x2804 + 4 * k)[0] - B
        if not (0x25AC <= o <= 0x27EC):
            break
        t = by_loc.get(('LOAD.PPB', o))
        if not (t and t in ko):
            continue
        s = norm(ko[t]); assert len(s) <= 10, s
        d = font.enc(s + SP * (10 - len(s))) + b'\0'
        assert len(d) == 21 and U[o + 20] == 0
        U[o:o + 21] = d; n += 1
    print('LOAD 기술 이름 %d개' % n)
    return bytes(U)


def main(build):
    jp, ko, by_loc = load_tr()
    font = Font([norm(v) for v in ko.values()] + [MASA])
    os.makedirs(os.path.join(ROOT, 'work/check'), exist_ok=True)
    font.preview(os.path.join(ROOT, 'work/check/build_glyphs.png'))
    out = {'K.BIN': font.K,
           'TRANER.PPB': build_traner(font, ko, by_loc),
           'BOXING.PPB': build_boxing(font, ko, by_loc),
           'LOAD.PPB': build_load(font, ko, by_loc)}
    # 번역 안 넣은 위치(번호 있는데 KO 없음) 0
    miss = [k for k in jp if k not in ko]
    assert not miss, miss
    # 그림 글자(tools/plates*.py → tools/gfx_build.py): 글자 넣은 TRANER·BOXING·LOAD 위에 덮음 + 나머지 PPB·PHS·PCG
    import gfx_build
    gfiles = gfx_build.originals(); gfiles.update({k: v for k, v in out.items() if k in gfiles})
    out.update(gfx_build.apply(gfiles))
    # 시합 음성 자막 훅(tools/voicesub.py): A.BIN 늘림 + BOXING 음성 리터럴 11곳 + CHRSELE 2곳
    import voicesub, iso
    disc = iso.Disc(1); files = {p.lstrip('/').upper(): (l, s) for p, l, s in disc.files}
    a0 = disc.sec(files['A.BIN'][0], -(-files['A.BIN'][1] // 2048))[:files['A.BIN'][1]]
    abin, vlab, vlay = voicesub.patch_abin(a0)
    out['A.BIN'] = abin
    out['BOXING.PPB'] = voicesub.patch_boxing(out['BOXING.PPB'], vlab)
    # 선택 화면 음성(KOE??_8, CHRSELE 0x06059A80) 도 자막(하스피 12-05 «이 장면 자막도»)
    out['CHRSELE.PPB'] = voicesub.patch_chrsele(out.get('CHRSELE.PPB') or gfiles['CHRSELE.PPB'], vlab)
    # 심판 머리 «レフリー» → «심판»(tools/plates10.py, REFEREE.PCS 마지막 덩어리 — 압축 그대로 파일로)
    import plates10
    out['REFEREE.PCS'] = plates10.build_pcs()
    # OP 동영상 자막(tools/moviesub.py OP → work/kr/OP.CPK, 원래 크기 0 채움 — 제자리)
    if '--op' in sys.argv:                             # 하스피 12-05 «오프닝 빼고 구워» → 기본은 OP 안 넣음
        op = os.path.join(ROOT, 'work/kr/OP.CPK'); assert os.path.exists(op), '먼저 python tools/moviesub.py OP'
        out['OP.CPK'] = open(op, 'rb').read(); assert len(out['OP.CPK']) == files['OP.CPK'][1], 'OP.CPK 크기 다름'
    print('음성 자막: 블록 0x%X~0x%X · A.BIN %d → %d B' % (voicesub.BLOCK, vlay['END'], len(a0), len(abin)))
    packed = {}
    for nm, data in out.items():
        if nm.endswith('.PPB') or nm in gfx_build.TOP4 + gfx_build.TOP8:
            C = fhlz.compress(data); assert fhlz.decompress(C)[0] == data; packed[nm] = C
        else:
            packed[nm] = data
    # 옮기는 파일(고정 자리 — 빌드마다 같은 LBA): A.BIN 바로 뒤 TXT 3개·BOXING 을 트랙 1 끝 빈 섹터(DON_ED.CPK 뒤 84234~84383)로
    #  → A.BIN 은 제자리(31~)에서 BOXING 옛 자리 끝(274)까지 늘릴 수 있음
    for nm in ('CPY.TXT', 'ABS.TXT', 'BIB.TXT'):
        l, sz = files[nm]; packed[nm] = disc.sec(l)[:sz]
    MOVE = {'CPY.TXT': 84234, 'ABS.TXT': 84235, 'BIB.TXT': 84236, 'BOXING.PPB': 84240,   # BOXING 자리 84240~84339(100섹터)
            'MEM.PCG': 84340}                                                                # 그림 글자로 2KB 넘침 → 84340~84383
    GAP = (84234, 84384)
    last = max(l + -(-s // 2048) for p, l, s in disc.files if l < GAP[0])
    assert last == GAP[0], last
    a_lba = files['A.BIN'][0]; a_room = files['BOXING.PPB'][0] + -(-files['BOXING.PPB'][1] // 2048) - a_lba
    plan = {}
    for nm, data in packed.items():
        lba, size = files[nm]; n = -(-len(data) // 2048)
        if nm in MOVE:
            lba = MOVE[nm]; lim = min([v for v in MOVE.values() if v > lba] + [GAP[1]])
            assert lba >= GAP[0] and lba + n <= lim, (nm, lba, n, lim)
        elif nm == 'A.BIN':
            assert n <= a_room, ('A.BIN 자리 넘침', n, a_room)
        else:
            assert n <= -(-size // 2048), (nm, '섹터 넘침')
        plan[nm] = (lba, data)
        print('%-11s LBA %5d %7d → %7d B' % (nm, lba, size, len(data)))
    # 겹침 검사: 새 자리끼리·옮기지 않은 파일과
    occ = {}
    for p, l, s in disc.files:
        nm = p.lstrip('/').upper()
        if nm not in plan:
            for k in range(l, l + -(-s // 2048)): occ[k] = nm
    for nm, (lba, data) in plan.items():
        for k in range(lba, lba + max(1, -(-len(data) // 2048))):
            assert k not in occ, ('섹터 겹침', nm, k, occ[k]); occ[k] = nm
    if not build:
        print('검사만 끝(디스크 안 씀) — 빌드: python tools/build.py --build'); return
    import cdrom_ecc
    dst = os.path.join(ROOT, 'work/build/fhb_kr_track1.bin')
    os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(iso.ROMS[1], dst)
    with open(dst, 'r+b') as f:
        for nm, (lba, data) in plan.items():
            rl, ro = disc.record(nm)
            f.seek(rl * 2352); sec = bytearray(f.read(2352))
            struct.pack_into('<I', sec, 16 + ro + 2, lba); struct.pack_into('>I', sec, 16 + ro + 6, lba)
            struct.pack_into('<I', sec, 16 + ro + 10, len(data)); struct.pack_into('>I', sec, 16 + ro + 14, len(data))
            f.seek(rl * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec)))
            pad = data + b'\0' * (-len(data) % 2048)
            for k in range(0, len(pad), 2048):
                f.seek((lba + k // 2048) * 2352); sec = bytearray(f.read(2352))
                sec[16:2064] = pad[k:k + 2048]
                f.seek((lba + k // 2048) * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec)))
    # 되읽기: 디렉터리로 다시 찾아 바이트 대조
    iso.ROMS[9] = dst; chk = iso.Disc(9); cf = {p.lstrip('/').upper(): (l, s) for p, l, s in chk.files}
    for nm, (lba, data) in plan.items():
        l, sz = cf[nm]; assert (l, sz) == (lba, len(data)) and chk.sec(l, -(-sz // 2048))[:sz] == data, nm
    print('되읽기 OK', dst)


if __name__ == '__main__':
    main('--build' in sys.argv)
