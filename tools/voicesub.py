# -*- coding: utf-8 -*-
r"""시합 중 캐릭터 음성 자막 훅 (2026-12-05, 모노모노 tools/voicesub.py → 게임 천국 «END 견본 돌리기» 방식)
  ■ 게임(A.BIN, 램 0x06004000, SGL 2.10)
    · 음성 재생 = BOXING 0x0606987C(r4 = «KOE03_7.AIF» 이름, 0 = 멈춤) — 부르는 곳 11곳 전부 리터럴(BOXING_LITS)
    · SGL VBlank-OUT 처리기 0x06041902 (등록 리터럴 0x06041B14) — 모노모노와 바이트 같음
    · 간접 DMA 표 포인터 변수 0x060492E4(값 0x060C0000), 마지막 항목 = END 견본 0x0604F99A(리터럴 0x0604F9B4 = 0x8604F99A)
    · SGL VDP2 사본 0x060FFCC0, BGON(+0x20): 시합 0x13 · 대사·선택 0x1 · 로딩·타이틀 0
  ■ 훅: 리터럴 11곳 → vwrap(이름이 자막 표에 있으면 cur=번호·프레임 0·쪽 다시 그림, 아니면 그대로) → 원래 함수
        VBO 등록 리터럴 → vbo: sub(cur≥0 이면 프레임+1, BGON==0x13 이고 쪽 시간 안이면 TPL = 0x5000(건너뛰고 CMDV 로) 아니면 0x8000) → 원래 처리기
        END 견본 리터럴 → 0x80000000|TPL  (안 보일 땐 TPL = END 라 원래와 같음)
  ■ 선택 화면(12-05 추가): CHRSELE 음성 함수 0x06059A80 리터럴 2곳 → vwrapc · 보이는 조건 = BGON 0x13 또는 0x06058478 == 0x06059CC4(CHRSELE 올라옴)
  ■ VDP1 VRAM 0xD000~: CMDV(지역 좌표 0,0 · 스프라이트 · END) · LUT · 304×34 4비트 그림
      — 스테이트 5장 모두 «END 견본만 채워진» 명령표 꼬리 0xCA00~0xFE00(구로표 0xC000~0xC800 뒤)
  ■ 자리: BLOCK 0x06050000~0x06056000 = sbrk 힙 시작(A.BIN 끝 0x0604FF68) 위 — 힙 포인터 0x06029BBC 스테이트 5장 모두 0(malloc 안 씀)
      A.BIN 을 0 으로 늘려 붙이고 힙 시작 리터럴(A.BIN 0x1CB50)을 BLOCK 끝으로. 0x06056000~ = 게임 읽기 버퍼(피함)
  ■ 글자: 갈무리11 14줄, 흰 글자 + 8방향 검은 테두리(바탕 투명), 줄 폭 ≤ 290 px 두 줄 한 쪽
  python tools/voicesub.py  → 크기·글자 수 · (검산은 tools/test_voicesub.py)"""
import csv, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from sh2asm import A

BIN_BASE = 0x06004000; BIN_LEN = 311144
BLOCK = 0x06050000; BLOCK_END = 0x06056000
HEAP_LIT = 0x06020B50                                # sbrk 시작 리터럴(값 0x0604FF68)
VAR = BLOCK + 0x10                                  # 0 cur · 4 frame · 8 shown(쪽 주소, 0 = 다시 그림)
TPL = BLOCK + 0x40
CODE = BLOCK + 0x80
VOICE = 0x0606987C
CHR_VOICE = 0x06059A80                                # CHRSELE 음성 함수(BOXING 0x0606987C 와 같은 꼴, r4 = 이름)
CHR_LITS = [0x06058428, 0x06058618]                   # 그 함수 리터럴 2곳(0x06058366 KOE??_8 표 0x06059CC4 · 다른 하나)
CHR_SIG, CHR_SIG_VAL = 0x06058478, 0x06059CC4          # CHRSELE 이 올라와 있는지(이 자리 u32 — 다른 PPB 는 모두 다름)
BOXING_LITS = [0x0605903C, 0x0605D6F4, 0x0605D9C8, 0x0605DC80, 0x0605DCDC, 0x0605E784, 0x0605F5C4,
               0x06060798, 0x060646A4, 0x0606BDE4, 0x0606C118]
VBO_ORIG = 0x06041902; VBO_LIT = 0x06041B14
END_LIT = 0x0604F9B4; END_TPL = 0x0604F99A
BGON_SH = 0x060FFCC0 + 0x20; BGON_MATCH = 0x13
W_, H_ = 304, 34; ROWB = W_ // 2; BMPSZ = ROWB * H_
CMDVO = 0xD000; LUTO = CMDVO + 0x60; TEXO = CMDVO + 0x80
VR = 0x25C00000
GROWS = 14; FONT_B = 2 * GROWS
XA, YA = (320 - W_) // 2, 240 - H_ - 6
COLORS = (0x0000, 0x8000, 0xFFFF, 0x8000)          # 0 투명 · 1 (안 씀) · 2 글자 흰 · 3 테두리 검정
GALMURI = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.bdf'
NANUM = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
MAXW = 290; FPS = 60
LY = (1, 18)
NB = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
FW = str.maketrans({'、': ',', '．': '.', '！': '!', '？': '?', '～': '~', '　': ' '})
PUNCT_SP = re.compile(r'([,.!?:;)\]}~…]) +')


class S(A):
    """A + 중간 리터럴 풀(ltorg) — 모노모노 그대로"""
    def __init__(s, base): super().__init__(base); s.pools = []; s.cur = []
    def ld(s, rn, val): s.fix.append((len(s.c), 'lit', (rn, val, len(s.pools)))); s.c.append(0); s.cur.append(val)
    def ltorg(s):
        if (s.base + 2 * len(s.c)) % 4: s.c.append(0x0009)
        vals = list(dict.fromkeys(s.cur)); s.pools.append((len(s.c), vals)); s.c.extend([0, 0] * len(vals)); s.cur = []
    def build(s):
        if s.cur: s.ltorg()
        def val(v): return s.lab[v] if isinstance(v, str) else v
        for k, (at, vals) in enumerate(s.pools):
            for j, v in enumerate(vals):
                x = val(v) & 0xFFFFFFFF; s.c[at + 2 * j] = x >> 16; s.c[at + 2 * j + 1] = x & 0xFFFF
        for i, op, a in s.fix:
            pc = s.base + 2 * i
            if op == 'lit':
                rn, v, pk = a; at, vals = s.pools[pk]
                la = s.base + 2 * at + 4 * vals.index(v)
                d = la - ((pc & ~3) + 4); assert d >= 0 and d % 4 == 0 and d // 4 < 256, (hex(pc), d); s.c[i] = 0xD000 | (rn << 8) | d // 4
            else:
                d = (s.lab[a] - (pc + 4)) // 2
                if op in ('bra', 'bsr'): assert -2048 <= d < 2048; s.c[i] = (0xA000 if op == 'bra' else 0xB000) | (d & 0xFFF)
                else: assert -128 <= d < 128, (op, a, d); s.c[i] = {'bt': 0x8900, 'bf': 0x8B00, 'bts': 0x8D00, 'bfs': 0x8F00}[op] | (d & 0xFF)
        return b''.join(struct.pack('>H', x) for x in s.c)

    def mov(s, m, n): s.w(0x6003 | n << 8 | m << 4)
    def movi(s, i, n): s.w(0xE000 | n << 8 | (i & 0xFF))
    def addi(s, i, n): s.w(0x7000 | n << 8 | (i & 0xFF))
    def add(s, m, n): s.w(0x300C | n << 8 | m << 4)
    def sub(s, m, n): s.w(0x3008 | n << 8 | m << 4)
    def ldb(s, m, n): s.w(0x6000 | n << 8 | m << 4)
    def ldw(s, m, n): s.w(0x6001 | n << 8 | m << 4)
    def ldl(s, m, n): s.w(0x6002 | n << 8 | m << 4)
    def ldwp(s, m, n): s.w(0x6005 | n << 8 | m << 4)
    def stb(s, m, n): s.w(0x2000 | n << 8 | m << 4)
    def stw(s, m, n): s.w(0x2001 | n << 8 | m << 4)
    def stl(s, m, n): s.w(0x2002 | n << 8 | m << 4)
    def ldld(s, d, m, n): assert d % 4 == 0 and d < 64; s.w(0x5000 | n << 8 | m << 4 | d // 4)
    def stld(s, m, d, n): assert d % 4 == 0 and d < 64; s.w(0x1000 | n << 8 | m << 4 | d // 4)
    def ldwd(s, d, m): assert d % 2 == 0 and d < 32; s.w(0x8500 | m << 4 | d // 2)
    def extub(s, m, n): s.w(0x600C | n << 8 | m << 4)
    def extuw(s, m, n): s.w(0x600D | n << 8 | m << 4)
    def cmpeq(s, m, n): s.w(0x3000 | n << 8 | m << 4)
    def cmphs(s, m, n): s.w(0x3002 | n << 8 | m << 4)
    def cmpgt(s, m, n): s.w(0x3007 | n << 8 | m << 4)
    def cmpge(s, m, n): s.w(0x3003 | n << 8 | m << 4)
    def cmppz(s, n): s.w(0x4011 | n << 8)
    def tst(s, m, n): s.w(0x2008 | n << 8 | m << 4)
    def or_(s, m, n): s.w(0x200B | n << 8 | m << 4)
    def andi(s, i): s.w(0xC900 | i)
    def tsti(s, i): s.w(0xC800 | i)
    def cmpeqi(s, i): s.w(0x8800 | (i & 0xFF))
    def shll(s, n): s.w(0x4000 | n << 8)
    def shlr(s, n): s.w(0x4001 | n << 8)
    def shll2(s, n): s.w(0x4008 | n << 8)
    def shlr2(s, n): s.w(0x4009 | n << 8)
    def shll16(s, n): s.w(0x4028 | n << 8)
    def dt(s, n): s.w(0x4010 | n << 8)
    def push(s, n): s.w(0x2F06 | n << 4)
    def pop(s, n): s.w(0x60F6 | n << 8)
    def pushpr(s): s.w(0x4F22)
    def poppr(s): s.w(0x4F26)
    def jsr(s, m): s.w(0x400B | m << 8)
    def jmp(s, m): s.w(0x402B | m << 8)
    def rts(s): s.w(0x000B)
    def nop(s): s.w(0x0009)


def code(lay):
    a = S(CODE)
    # ── vwrap(r4 = 이름): 표(8 B 칸, NUL 앞까지 같고 다음 글자 '.' 이면 맞음) — r4~r7 보존, 원래 함수로 점프
    for tag, tgt in (('', VOICE), ('c', CHR_VOICE)):                # vwrap = BOXING, vwrapc = CHRSELE(선택 화면 KOE??_8)
        L = lambda n: n + tag
        a.L(L('vwrap'))
        for n in (4, 5, 6, 7): a.push(n)
        a.tst(4, 4); a.br('bt', L('vout'))
        a.ld(2, lay['NAMES']); a.ld(3, lay['NNAME']); a.movi(0, 7)
        a.L(L('nl')); a.tst(3, 3); a.br('bt', L('vout'))
        a.mov(4, 5); a.mov(2, 6)
        a.L(L('cl')); a.ldb(6, 0); a.tst(0, 0); a.br('bt', L('tend'))
        a.push(0); a.ldb(5, 0); a.pop(1)                     # r0 = 이름 글자, r1 = 표 글자
        a.cmpeq(1, 0); a.br('bf', L('mism'))
        a.addi(1, 5); a.addi(1, 6); a.br('bra', L('cl')); a.nop()
        a.L(L('tend')); a.ldb(5, 0); a.cmpeqi(0x2E); a.br('bf', L('mism'))
        a.ld(1, VAR); a.stld(7, 0, 1); a.movi(0, 0); a.stld(0, 4, 1); a.stld(0, 8, 1); a.br('bra', L('vout')); a.nop()
        a.L(L('mism')); a.addi(8, 2); a.addi(1, 7); a.addi(-1, 3); a.br('bra', L('nl')); a.nop()
        a.L(L('vout'))
        for n in (7, 6, 5, 4): a.pop(n)
        a.ld(0, tgt); a.jmp(0); a.nop()
        a.ltorg()
    # ── vbo: sub → 원래 처리기
    a.L('vbo'); a.pushpr(); a.br('bsr', 'sub'); a.nop(); a.ld(0, VBO_ORIG); a.jsr(0); a.nop(); a.poppr(); a.rts(); a.nop()
    a.ltorg()
    # ── sub: TPL 정하기
    a.L('sub'); a.ld(6, VAR)
    a.ldld(0, 6, 7); a.cmppz(7); a.br('bf', 'hide')
    a.ldld(4, 6, 3); a.addi(1, 3); a.stld(3, 4, 6)                                        # r3 = 프레임
    a.ld(1, lay['IDX']); a.mov(7, 0); a.shll2(0); a.add(1, 0); a.ldl(0, 1)                # r1 = 쪽 목록
    a.ldwp(1, 5); a.extuw(5, 5)                                                            # r5 = 쪽 수
    a.L('pl'); a.tst(5, 5); a.br('bt', 'kill')
    a.ldwd(2, 1); a.cmpge(0, 3); a.br('bf', 'hide')                                       # 프레임 < 시작
    a.ldwd(4, 1); a.cmpgt(3, 0); a.br('bt', 'found')                                      # 끝 > 프레임
    a.ldwd(0, 1); a.extuw(0, 0); a.add(0, 1); a.addi(-1, 5); a.br('bra', 'pl'); a.nop()
    a.L('found'); a.ld(2, BGON_SH); a.ldw(2, 0); a.extuw(0, 0); a.cmpeqi(BGON_MATCH); a.br('bt', 'onscr')
    a.ld(2, CHR_SIG); a.ldl(2, 0); a.ld(2, CHR_SIG_VAL); a.cmpeq(2, 0); a.br('bf', 'hide')   # 선택 화면(CHRSELE 올라옴)
    a.L('onscr')
    a.ldld(8, 6, 0); a.cmpeq(1, 0); a.br('bt', 'show')
    a.stld(1, 8, 6)
    a.pushpr(); a.mov(1, 4); a.br('bsr', 'render'); a.nop(); a.poppr()
    a.ld(1, lay['COMP']); a.ld(2, VR + TEXO); a.ld(5, BMPSZ // 4)
    a.L('cp'); a.ldl(1, 0); a.stl(0, 2); a.addi(4, 1); a.addi(4, 2); a.dt(5); a.br('bf', 'cp')
    a.ld(1, lay['CMDV']); a.ld(2, VR + CMDVO); a.movi(0x80 // 4, 5)                        # CMDV 3칸 + LUT
    a.L('cp2'); a.ldl(1, 0); a.stl(0, 2); a.addi(4, 1); a.addi(4, 2); a.dt(5); a.br('bf', 'cp2')
    a.L('show'); a.ld(1, TPL); a.ld(0, 0x5000); a.stw(0, 1); a.ld(0, (CMDVO >> 3)); a.addi(2, 1); a.stw(0, 1); a.rts(); a.nop()
    a.L('kill'); a.movi(-1, 0); a.stld(0, 0, 6)
    a.L('hide'); a.ld(1, TPL); a.ld(0, 0x8000); a.stw(0, 1); a.rts(); a.nop()
    a.ltorg()

    # ── render(r4 = 쪽) → COMP: r8~r14 보존. 쪽 = [u16 크기][시작][끝][줄 수] 줄마다 [x][y][글자 수][글자…]
    a.L('render')
    for n in (8, 9, 10, 11, 12, 13, 14): a.push(n)
    a.pushpr()
    a.mov(4, 12)
    a.ld(1, lay['COMP']); a.ld(2, BMPSZ // 4); a.movi(0, 0)
    a.L('rc'); a.stl(0, 1); a.addi(4, 1); a.dt(2); a.br('bf', 'rc')
    a.ldwd(6, 12); a.extuw(0, 0); a.push(0)                                                # 남은 줄
    a.addi(8, 12)
    a.L('ln'); a.ldl(15, 0); a.tst(0, 0); a.br('bt', 'rdone'); a.addi(-1, 0); a.stl(0, 15)
    a.ldwp(12, 8); a.extuw(8, 8)                                                           # 펜 x
    a.ldwp(12, 0); a.extuw(0, 0); a.push(0)                                                # 줄 y
    a.ldwp(12, 13); a.extuw(13, 13)                                                        # 글자 수
    a.tst(13, 13); a.br('bt', 'lend')
    a.L('gl'); a.ldw(12, 0); a.extuw(0, 0)
    a.mov(0, 1); a.shll2(1); a.shll2(0); a.shll2(0); a.shll(0); a.sub(1, 0)                # 번호×28
    a.ld(10, lay['FONT']); a.add(0, 10)
    a.ldl(15, 9); a.movi(GROWS, 11)
    a.L('grow'); a.ldwp(10, 14); a.extuw(14, 14); a.tst(14, 14); a.br('bt', 'gnext')
    a.shll16(14); a.mov(8, 4)
    a.L('gcol'); a.shll(14); a.br('bf', 'gskip')
    a.push(4)
    for dx, dy in NB:
        a.ldl(15, 4); a.addi(dx, 4); a.mov(9, 5); a.addi(dy, 5); a.movi(3, 6); a.movi(1, 7); a.br('bsr', 'pix'); a.nop()
    a.pop(4); a.mov(9, 5); a.movi(2, 6); a.movi(0, 7); a.br('bsr', 'pix'); a.nop()
    a.L('gskip'); a.addi(1, 4); a.tst(14, 14); a.br('bf', 'gcol')
    a.L('gnext'); a.addi(1, 9); a.dt(11); a.br('bf', 'grow')
    a.ldw(12, 0); a.extuw(0, 0); a.ld(1, lay['ADV']); a.add(0, 1); a.ldb(1, 0); a.extub(0, 0); a.add(0, 8)
    a.addi(2, 12); a.dt(13); a.br('bf', 'gl')
    a.L('lend'); a.pop(0); a.br('bra', 'ln'); a.nop()
    a.L('rdone'); a.pop(0); a.poppr()
    for n in (14, 13, 12, 11, 10, 9, 8): a.pop(n)
    a.rts(); a.nop()
    a.ltorg()
    # ── pix(r4 = x, r5 = y, r6 = 색, r7 = 1 이면 빈 칸(0)에만) — r0~r3 씀
    a.L('pix'); a.ld(0, W_); a.cmphs(0, 4); a.br('bt', 'pret'); a.movi(H_, 0); a.cmphs(0, 5); a.br('bt', 'pret')
    assert ROWB == 152
    a.mov(5, 2); a.shll2(2); a.shll(2)                                  # r2 = 8y
    a.mov(2, 3); a.shll(3); a.add(3, 2)                                 # r3 = 16y, r2 = 24y
    a.shll2(3); a.shll(3); a.add(3, 2)                                  # r3 = 128y, r2 = 152y
    a.mov(4, 1); a.shlr(1); a.add(1, 2); a.ld(0, lay['COMP']); a.add(0, 2)
    a.ldb(2, 1); a.extub(1, 1); a.mov(4, 0); a.tsti(1); a.br('bf', 'podd')
    a.mov(1, 3); a.shlr2(3); a.shlr2(3)
    a.tst(7, 7); a.br('bt', 'pe1'); a.tst(3, 3); a.br('bf', 'pret')
    a.L('pe1'); a.mov(1, 0); a.andi(0x0F); a.mov(6, 3); a.shll2(3); a.shll2(3); a.or_(3, 0); a.stb(0, 2); a.rts(); a.nop()
    a.L('podd'); a.mov(1, 0); a.andi(0x0F); a.mov(0, 3)
    a.tst(7, 7); a.br('bt', 'po1'); a.tst(3, 3); a.br('bf', 'pret')
    a.L('po1'); a.mov(1, 0); a.andi(0xF0); a.or_(6, 0); a.stb(0, 2)
    a.L('pret'); a.rts(); a.nop()
    return a


def layout(nfont, pages_len, nname):
    tmp = {'IDX': 0x0A0B0C00, 'COMP': 0x0A0B0D00, 'FONT': 0x0A0B0E00, 'ADV': 0x0A0B0F00, 'NAMES': 0x0A0B1000, 'NNAME': nname, 'CMDV': 0x0A0B1100}
    n0 = len(code(tmp).build())
    lay = {'NNAME': nname}; p = (CODE + n0 + 15) & ~15
    lay['CMDV'] = p; p += 0x80
    lay['IDX'] = p; p += 4 * nname
    lay['NAMES'] = p; p += 8 * nname
    lay['PAGES'] = p; p += (pages_len + 3) & ~3
    lay['FONT'] = p; p += FONT_B * nfont
    lay['ADV'] = p; p += nfont
    lay['COMP'] = (p + 15) & ~15; p = lay['COMP'] + BMPSZ
    lay['END'] = (p + 15) & ~15
    a = code(lay); c = a.build(); assert len(c) == n0
    return lay, a, c


def cmdv():
    """VRAM CMDV: 지역 좌표(0,0) · 스프라이트 · END + LUT(0x60~)"""
    b = struct.pack('>16H', 0x000A, 0, 0, 0, 0, 0, 0, 0, *[0] * 8)
    b += struct.pack('>16H', 0x0000, 0, 0x0088, LUTO >> 3, TEXO >> 3, (W_ // 8) << 8 | H_, XA & 0xFFFF, YA & 0xFFFF, *[0] * 8)
    b += struct.pack('>16H', 0x8000, *[0] * 15)
    b += struct.pack('>16H', *COLORS, *[0] * 12)
    assert len(b) == 0x80
    return b


def block(font_bits, advs, names, lists):
    body = b''; offs = {}
    for k in sorted(lists):
        offs[k] = len(body); body += lists[k] + (b'\0\0' if len(lists[k]) & 2 else b'')
    lay, a, c = layout(len(advs), len(body), len(names))
    blk = bytearray(lay['END'] - BLOCK)
    blk[0:4] = b'FHV1'
    struct.pack_into('>3I', blk, VAR - BLOCK, 0xFFFFFFFF, 0, 0)
    blk[TPL - BLOCK:TPL - BLOCK + 32] = struct.pack('>16H', 0x8000, *[0] * 15)
    blk[CODE - BLOCK:CODE - BLOCK + len(c)] = c
    blk[lay['CMDV'] - BLOCK:lay['CMDV'] - BLOCK + 0x80] = cmdv()
    for k, o in offs.items():
        struct.pack_into('>I', blk, lay['IDX'] - BLOCK + 4 * k, lay['PAGES'] + o)
    for k, nm in enumerate(names):
        e = nm.encode('latin1'); assert len(e) < 8; blk[lay['NAMES'] - BLOCK + 8 * k:lay['NAMES'] - BLOCK + 8 * k + len(e)] = e
    blk[lay['PAGES'] - BLOCK:lay['PAGES'] - BLOCK + len(body)] = body
    f = lay['FONT'] - BLOCK
    for i, g in enumerate(font_bits): blk[f + FONT_B * i:f + FONT_B * (i + 1)] = g
    blk[lay['ADV'] - BLOCK:lay['ADV'] - BLOCK + len(advs)] = bytes(advs)
    assert lay['END'] <= BLOCK_END, ('블록이 읽기 버퍼 0x06056000 을 넘음', hex(lay['END']))
    return bytes(blk), a.lab, lay


def patch_abin(a0, data=None):
    """A.BIN 원본 → 훅 넣고 늘린 바이트"""
    data = data or build_data()
    idx, bits, advs, names, lists, pages_all = data
    blk, lab, lay = block(bits, advs, names, lists)
    s = bytearray(a0); assert len(s) == BIN_LEN, 'A.BIN 크기가 원본과 다름'
    for lit, old, new in ((VBO_LIT, VBO_ORIG, lab['vbo']), (END_LIT, 0x80000000 | END_TPL, 0x80000000 | TPL),
                          (HEAP_LIT, BIN_BASE + BIN_LEN, BLOCK_END)):
        assert struct.unpack_from('>I', s, lit - BIN_BASE)[0] == old, hex(lit); struct.pack_into('>I', s, lit - BIN_BASE, new)
    s += bytes(BLOCK - BIN_BASE - len(s)); s += blk
    return bytes(s), lab, lay


def patch_chrsele(c0, lab):
    s = bytearray(c0)
    assert struct.unpack_from('>I', s, CHR_SIG - 0x06058000)[0] == CHR_SIG_VAL
    for lit in CHR_LITS:
        o = lit - 0x06058000
        assert struct.unpack_from('>I', s, o)[0] == CHR_VOICE, hex(lit); struct.pack_into('>I', s, o, lab['vwrapc'])
    return bytes(s)


def patch_boxing(b0, lab):
    s = bytearray(b0)
    for lit in BOXING_LITS:
        o = lit - 0x06058000
        assert struct.unpack_from('>I', s, o)[0] == VOICE, hex(lit); struct.pack_into('>I', s, o, lab['vwrap'])
    return bytes(s)


# ───────── 자료 ─────────
def build_font(chars):
    import bdffont
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np
    g = bdffont.Font(GALMURI)
    ys = [y for c in '가각힣맑앙' for x, y in g.draw(c)[0]]
    top, bot = min(ys), max(ys); off = -top + max(0, (GROWS - (bot - top + 1)) // 2)
    order = sorted(chars); idx = {c: i for i, c in enumerate(order)}
    bits, advs, miss = [], [], []
    for c in order:
        rows = [0] * GROWS
        if ord(c) in g.g:
            pts, w = g.draw(c)
            for x, y in pts:
                yy = y + off
                if 0 <= yy < GROWS and 0 <= x < 16: rows[yy] |= 0x8000 >> x
            adv = 4 if c == ' ' else max(1, min(16, w + 1))
        else:
            fb = ImageFont.truetype(NANUM, 56); im = Image.new('L', (64, 64), 0)
            ImageDraw.Draw(im).text((0, -fb.getbbox('가')[1]), c, font=fb, fill=255)
            cov = np.array(im.resize((16, 16), Image.BOX), float) / 255
            for y in range(GROWS):
                rows[y] = sum(0x8000 >> x for x in range(16) if cov[y, x] > 0.45)
            adv = max(1, min(16, int(round(ImageFont.truetype(NANUM, 14).getlength(c))) + 1)); miss.append(c)
        bits.append(b''.join(struct.pack('>H', r) for r in rows)); advs.append(adv)
    if miss: print('  갈무리11 에 없는 글자(나눔으로):', ''.join(miss))
    return idx, bits, advs


def wrap(t, W, maxw):
    out = []; cur = ''
    for w in t.split(' '):
        cand = (cur + ' ' + w) if cur else w
        if W(cand) <= maxw: cur = cand
        else:
            assert cur, ('낱말 하나가 폭 넘침', w); out.append(cur); cur = w
    if cur: out.append(cur)
    return out


def rows():
    dur = {r['file']: float(r['dur']) for r in csv.DictReader(open(os.path.join(ROOT, 'work/tr/voice_asr.tsv'), encoding='utf-8'), delimiter='\t')}
    out = []
    for r in csv.DictReader(open(os.path.join(ROOT, 'work/tr/voice_ko.tsv'), encoding='utf-8'), delimiter='\t'):
        ko = r['ko'].strip()
        if not ko:
            continue
        ko = PUNCT_SP.sub(r'\1', ko.translate(FW)).strip()
        assert not re.search(r'[぀-ヿ一-鿿]', ko), ('가나·한자 남음', r['file'], ko)
        out.append((r['file'], ko, dur[r['file']]))
    return out


def build_data():
    rs = rows()
    chars = set(''.join(ko for _, ko, _ in rs)) | {' '}
    idx, bits, advs = build_font(chars)
    W = lambda s: sum(advs[idx[c]] for c in s)
    names = []; lists = {}; pages_all = {}
    for n, (nm, ko, ln) in enumerate(rs):
        names.append(nm)
        ls = wrap(ko, W, MAXW)
        grp = [ls[k:k + 2] for k in range(0, len(ls), 2)]
        end = max(ln + 0.6, 1.5); tot = sum(len(''.join(g)) for g in grp); t = 0.0; pages = []
        for k, g in enumerate(grp):
            b = end if k == len(grp) - 1 else t + end * len(''.join(g)) / tot
            pages.append((int(t * FPS), max(int(b * FPS), int(t * FPS) + 1), g)); t = b
        body = struct.pack('>H', len(pages)); pp = []
        for f0, f1, g in pages:
            ys = LY if len(g) == 2 else LY[1:]
            lines = []
            for l, y in zip(g, ys):
                w = W(l); lines.append(((W_ - w) // 2, y, [idx[c] for c in l]))
            pb = struct.pack('>3H', f0, f1, len(lines))
            for x, y, gl in lines:
                pb += struct.pack('>3H', x, y, len(gl)) + b''.join(struct.pack('>H', k) for k in gl)
            pb = struct.pack('>H', 2 + len(pb)) + pb
            body += pb; pp.append((f0, f1, lines))
        lists[n] = body; pages_all[n] = pp
    return idx, bits, advs, names, lists, pages_all


def ref_render(page, font_bits, advs):
    """render 와 같은 결과(검산용): 글자 화소 2, 8방향 이웃 중 빈 칸 3"""
    f0, f1, lines = page
    px = [[0] * W_ for _ in range(H_)]
    ink = set()
    for x, ly, gl in lines:
        for g in gl:
            bits = font_bits[g]
            for r in range(GROWS):
                v = bits[2 * r] << 8 | bits[2 * r + 1]
                for c in range(16):
                    if v & (0x8000 >> c):
                        ink.add((x + c, ly + r))
            x += advs[g]
    for X, Y in ink:
        for dx, dy in NB:
            xx, yy = X + dx, Y + dy
            if 0 <= xx < W_ and 0 <= yy < H_ and px[yy][xx] == 0: px[yy][xx] = 3
    for X, Y in ink:
        if 0 <= X < W_ and 0 <= Y < H_: px[Y][X] = 2
    return bytes(px[y][x] << 4 | px[y][x + 1] for y in range(H_) for x in range(0, W_, 2))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    d = build_data(); idx, bits, advs, names, lists, pages_all = d
    a0 = open(os.path.join(ROOT, 'work/disc1/A.BIN'), 'rb').read()
    s, lab, lay = patch_abin(a0, d)
    print('자막 %d줄 · 글자 %d · 블록 0x%X~0x%X (%d B, 한도 0x%X) · A.BIN %d → %d B' % (
        len(names), len(advs), BLOCK, lay['END'], lay['END'] - BLOCK, BLOCK_END, BIN_LEN, len(s)))
    print('쪽 수 분포', sorted({len(p) for p in pages_all.values()}))
