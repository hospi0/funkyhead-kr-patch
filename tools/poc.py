# -*- coding: utf-8 -*-
"""PoC 1 — 트레이너 대사 «うむ、岡村！／よくぞ日本ランキング入りするまでに成長したな！» 한글 (2026-12-04)
  · K.BIN(SJIS 코드표 + 12×12 2bpp) 코드표는 그대로, 드문 한자 칸 그림만 한글(갈무리11 BDF, 단계 3)로 덮음
  · TRANER.PPB 해제 → 대사 0x1564 제자리(102 B 안) + 선수 이름 «岡村» 포인터(0x41B50)를 대사 꼬리 «오카무라»로
  · 재압축 → 원래 섹터 수 안에서 제자리 + ECC
python tools/poc.py            → 글자판 미리보기 work/check/poc_glyphs.png
python tools/poc.py --build    → work/build/fhb_poc_track1.bin"""
import os, sys, struct, shutil
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdf, fhlz
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = 0x06058000

LINE = '음、！\n용케도　일본　랭킹에　들　만큼　성장했구나！'
NAME = '오카무라'
KEEP = set('、！\n　')


def glyph(ch):
    """갈무리11 → 12×12 단계 값(0/3). 큰 캔버스에 먼저 그려 칸 밖 잉크 0 검사."""
    big = bdf.bitmap('Galmuri11', ch, 16, 16, top=2)
    small = bdf.bitmap('Galmuri11', ch, 12, 12, top=0)
    assert big and small, ch
    nb = sum(bin(r).count('1') for r in big); ns = sum(bin(r).count('1') for r in small)
    assert nb == ns, '칸 밖 잉크 %s %d≠%d' % (ch, nb, ns)
    return [[3 if (small[y] >> (11 - x)) & 1 else 0 for x in range(12)] for y in range(12)]


def pack(px):
    v = 0
    for y in range(12):
        for x in range(12):
            v = v << 2 | px[y][x]
    return v.to_bytes(36, 'big')


def unpack(b):
    v = int.from_bytes(b, 'big')
    return [[(v >> (286 - 2 * (y * 12 + x))) & 3 for x in range(12)] for y in range(12)]


def main(build):
    K = bytearray(open(os.path.join(ROOT, 'work/disc1/K.BIN'), 'rb').read())
    n = struct.unpack_from('>H', K)[0]; codes = list(struct.unpack_from('>%dH' % n, K, 2)); G = 2 + 2 * n
    U = bytearray(open(os.path.join(ROOT, 'work/unpk/TRANER.PPB'), 'rb').read())
    # 원래 쓰는 한자 중 이 대사·이름에 없는 것 — 코드표 맨 끝(드문 한자)부터
    syl = []
    for ch in LINE + NAME:
        if ch not in KEEP and ch not in syl:
            syl.append(ch)
    SOLID = {0xE0F8, 0xE3A9}   # 璧·罠 = 통째 칠한 칸(쓰임 미확인 — 비워 둠)
    slots = [i for i in range(n - 1, -1, -1) if codes[i] >= 0x889F and codes[i] not in SOLID][:len(syl)]
    cmap = {}; old = {}
    for ch, i in zip(syl, slots):
        old[ch] = bytes(K[G + i * 36:G + i * 36 + 36])
        K[G + i * 36:G + i * 36 + 36] = pack(glyph(ch)); cmap[ch] = codes[i]

    def enc(s):
        out = b''
        for ch in s:
            out += b'\n' if ch == '\n' else struct.pack('>H', cmap[ch]) if ch in cmap else ch.encode('cp932')
        return out

    # 대사: 원래 0x1564..0x15CA(종료 0 포함 104 B, 다음 문자열 0x15CC) — 대사 + 0 + 이름 + 0, 남는 자리는 0
    A, E = 0x1564, 0x15CC
    assert U[E - 1] == 0 and U[E - 2] == 0x40 and U[E] == 0x83
    nm = enc(NAME) + b'\0'
    pad = (E - A - len(nm) - 2 - len(enc(LINE))) // 2      # 원문처럼 꼬리 전각 공백(창 지우기용일 수 있음)
    body = enc(LINE) + '　'.encode('cp932') * pad + b'\0'
    name_at = A + len(body) + (len(body) & 1)
    blob = body + b'\0' * (name_at - A - len(body)) + enc(NAME) + b'\0'
    assert len(blob) <= E - A, len(blob)
    U[A:E] = blob + b'\0' * (E - A - len(blob))
    assert struct.unpack_from('>I', U, 0x41B50)[0] == B + 0x18D0
    struct.pack_into('>I', U, 0x41B50, B + name_at)
    print('글자 %d개 → 칸 %s' % (len(syl), ' '.join('%s=%04X' % (c, cmap[c]) for c in syl)))
    print('대사 %d B / %d · 이름 @%X' % (len(blob), E - A, name_at))

    # 미리보기(원본 | 새 칸)
    pal = [(40, 60, 160), (130, 140, 200), (200, 205, 235), (255, 255, 255)]
    Z = 4; im = Image.new('RGB', (len(syl) * 16 * Z, 32 * Z), (20, 20, 60))
    for k, ch in enumerate(syl):
        for row, b in ((0, old[ch]), (1, pack(glyph(ch)))):
            px = unpack(b)
            g = Image.new('RGB', (12, 12))
            g.putdata([pal[v] for r in px for v in r])
            im.paste(g.resize((12 * Z, 12 * Z), Image.NEAREST), ((k * 16 + 2) * Z, (row * 16 + 2) * Z))
    os.makedirs(os.path.join(ROOT, 'work/check'), exist_ok=True)
    im.save(os.path.join(ROOT, 'work/check/poc_glyphs.png'))

    if build:
        import iso, cdrom_ecc
        C = fhlz.compress(bytes(U))
        assert fhlz.decompress(C)[0] == bytes(U)
        disc = iso.Disc(1)
        files = {p.lstrip('/').upper(): (l, s) for p, l, s in disc.files}
        out = os.path.join(ROOT, 'work/build/fhb_poc_track1.bin')
        os.makedirs(os.path.dirname(out), exist_ok=True); shutil.copyfile(iso.ROMS[1], out)
        with open(out, 'r+b') as f:
            for name, data in (('K.BIN', bytes(K)), ('TRANER.PPB', C)):
                lba, size = files[name]
                assert -(-len(data) // 2048) <= -(-size // 2048), name
                if len(data) != size:
                    # 디렉터리 레코드 크기 갱신
                    rl, ro = disc.record(name)
                    f.seek(rl * 2352); sec = bytearray(f.read(2352))
                    struct.pack_into('<I', sec, 16 + ro + 10, len(data)); struct.pack_into('>I', sec, 16 + ro + 14, len(data))
                    f.seek(rl * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec)))
                pad = data + b'\0' * (-len(data) % 2048)
                for k2 in range(0, len(pad), 2048):
                    f.seek((lba + k2 // 2048) * 2352); sec = bytearray(f.read(2352))
                    sec[16:2064] = pad[k2:k2 + 2048]
                    f.seek((lba + k2 // 2048) * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec)))
                print(name, size, '→', len(data))
        print(out)


if __name__ == '__main__':
    main('--build' in sys.argv)
