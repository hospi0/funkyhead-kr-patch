# -*- coding: utf-8 -*-
"""시합 음성 자막 훅 검산(2026-12-05, 모노모노 test_voicesub 꼴) — 패치 A.BIN 을 흉내기 램에 올려
   ① 리터럴(VBO·END 견본·힙 시작·BOXING 11곳) ② vwrap: «KOE..._n.AIF» → cur·프레임 0·쪽 0, r4~r7 보존·원래 함수 / 표 밖·0 → 그대로
   ③ 전 음성 프레임마다 vbo: TPL(0x5000+CMDV 링크 / 0x8000) · VRAM 그림 = ref_render · CMDV·LUT · 끝나면 cur −1
   ④ BGON ≠ 0x13 → TPL END ⑤ 미리보기 work/check/vsub_preview.png (자막 몇 줄 실제 색)
   python tools/test_voicesub.py"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2sim as S, voicesub as H

NAMEBUF = 0x060A0000


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    data = H.build_data(); idx, bits, advs, names, lists, pages_all = data
    a0 = open(os.path.join(ROOT, 'work/disc1/A.BIN'), 'rb').read()
    s, lab, lay = H.patch_abin(a0, data)
    b0 = open(os.path.join(ROOT, 'work/unpk/BOXING.PPB'), 'rb').read()
    bx = H.patch_boxing(b0, lab)
    m = S.Mem(); ram = m.add(0x06000000, 0x100000); vr = m.add(0x25C00000, 0x80000)
    ram[0x4000:0x4000 + len(s)] = s
    ram[0x58000:0x58000 + len(bx)] = bx
    ok = True
    c0 = (m.r32(H.VBO_LIT) == lab['vbo'] and m.r32(H.END_LIT) == 0x80000000 | H.TPL and m.r32(H.HEAP_LIT) == H.BLOCK_END
          and all(m.r32(l) == lab['vwrap'] for l in H.BOXING_LITS))
    print('① 리터럴(VBO·END 견본·힙 시작·BOXING 11곳)', c0); ok &= c0
    called = []

    def vw(nm):
        for i, ch in enumerate(nm.encode('latin1') + b'\0'): m.w8(NAMEBUF + i, ch)
        r4 = NAMEBUF if nm else 0
        S.run(m, lab['vwrap'], regs=[0, 0, 0, 0, r4, 0x5555, 0x6666, 0x7777, 0x8888],
              calls={H.VOICE: lambda r, mm: called.append((r[4], r[5], r[6], r[7], r[8]))})
        return r4

    def frame(bgon=H.BGON_MATCH):
        m.w16(H.BGON_SH, bgon)
        S.run(m, lab['vbo'], calls={H.VBO_ORIG: lambda r, mm: None})

    def tpl():
        return m.r16(H.TPL), m.r16(H.TPL + 2)

    # ②
    r4 = vw(names[0] + '.AIF')
    c1 = called[-1] == (r4, 0x5555, 0x6666, 0x7777, 0x8888) and m.r32(H.VAR) == 0 and m.r32(H.VAR + 4) == 0
    print('② vwrap %s.AIF → cur 0·원래 함수(r4~r8 보존)' % names[0], c1); ok &= c1
    vw(names[3] + '.AIF'); vw('REF_03.AIF')
    c1b = m.r32(H.VAR) == 3
    vw(''); c1c = m.r32(H.VAR) == 3 and called[-1][0] == 0
    vw(names[1][:-1] + '.AIF'); c1d = m.r32(H.VAR) == 3                     # «KOE00_.AIF» 같은 앞부분만 맞는 이름
    print('   표 밖(REF_03)·0·앞부분만 맞는 이름 → 그대로', c1b and c1c and c1d); ok &= c1b and c1c and c1d
    # ③
    bad_all = 0; shots = []
    want_cmdv = H.cmdv()
    for no, nm in enumerate(names):
        vw(nm + '.AIF')
        if m.r32(H.VAR) != no: print('  ✗ 번호', nm); bad_all += 1; continue
        pages = pages_all[no]; seen = []; bad = 0
        for f in range(pages[-1][1] + 3):
            frame()
            fr = S.s32(m.r32(H.VAR + 4))
            cur = next((k for k, p in enumerate(pages) if p[0] <= fr < p[1]), None)
            t = tpl()
            if cur is None:
                if t[0] != 0x8000: bad += 1
                continue
            if t != (0x5000, H.CMDVO >> 3): bad += 1
            if not seen or seen[-1] != cur:
                seen.append(cur)
                tex = bytes(vr[H.TEXO:H.TEXO + H.BMPSZ]); ref = H.ref_render(pages[cur], bits, advs)
                if tex != ref or bytes(vr[H.CMDVO:H.CMDVO + 0x80]) != want_cmdv:
                    print('  ✗ %s 쪽 %d 그림/명령 다름' % (nm, cur)); bad += 1
                if len(shots) < 8 and no % 15 == 0: shots.append(tex)
        if bad or len(seen) != len(pages) or m.r32(H.VAR) != 0xFFFFFFFF:
            print('  ✗ %s 쪽 %d/%d 오류 %d cur %08X' % (nm, len(seen), len(pages), bad, m.r32(H.VAR))); bad_all += 1
    c3 = bad_all == 0
    print('③ 음성 %d개 전 쪽 그림 일치·TPL·끝나면 cur −1' % len(names), c3); ok &= c3
    # ④
    vw(names[2] + '.AIF'); frame(0x1); c4 = tpl()[0] == 0x8000; frame(); c4 &= tpl()[0] == 0x5000
    print('④ BGON 0x1(대사 화면) → END · 0x13 → 보임', c4); ok &= c4
    # ⑥ 선택 화면: CHRSELE 올려 vwrapc(KOE03_8) → 원래 0x06059A80 · BGON 0x1 에서도 보임 · 그림 = ref_render
    c0s = open(os.path.join(ROOT, 'work/unpk/CHRSELE.PPB'), 'rb').read(); cs = H.patch_chrsele(c0s, lab)
    ram[0x58000:0x58000 + len(cs)] = cs
    c6 = all(m.r32(l) == lab['vwrapc'] for l in H.CHR_LITS)
    hit = []
    nm = 'KOE03_8'; no = names.index(nm)
    for i, ch in enumerate(nm.encode() + b'.AIF\0'): m.w8(NAMEBUF + i, ch)
    S.run(m, lab['vwrapc'], regs=[0, 0, 0, 0, NAMEBUF, 1, 2, 3, 4], calls={H.CHR_VOICE: lambda r, mm: hit.append(r[4])})
    c6 &= hit == [NAMEBUF] and m.r32(H.VAR) == no
    pg = pages_all[no]
    while S.s32(m.r32(H.VAR + 4)) < pg[0][0]: frame(0x1)
    frame(0x1); c6 &= tpl() == (0x5000, H.CMDVO >> 3) and bytes(vr[H.TEXO:H.TEXO + H.BMPSZ]) == H.ref_render(pg[0], bits, advs)
    shots.insert(0, bytes(vr[H.TEXO:H.TEXO + H.BMPSZ]))
    print('⑥ 선택 화면 KOE03_8 → 원래 함수 · BGON 0x1 에서 보임 · 그림 일치', c6); ok &= c6
    # ⑤ 미리보기
    from PIL import Image
    col = {0: (90, 110, 80), 1: (0, 0, 0), 2: (255, 255, 255), 3: (0, 0, 0)}
    im = Image.new('RGB', (H.W_, (H.H_ + 4) * len(shots)), (30, 30, 30))
    for k, tex in enumerate(shots):
        for y in range(H.H_):
            for x in range(0, H.W_, 2):
                b = tex[y * H.ROWB + x // 2]
                im.putpixel((x, k * (H.H_ + 4) + y), col[b >> 4]); im.putpixel((x + 1, k * (H.H_ + 4) + y), col[b & 15])
    out = os.path.join(ROOT, 'work/check/vsub_preview.png'); im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(out); print(out)
    print('★전체', '통과' if ok else '실패')
    return ok


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
