# -*- coding: utf-8 -*-
"""그림 글자 빌드 연결 (2026-12-05) — tools/plates.py ~ plates9.py 의 OUT(대상, 장, 원본, 새것)을 파일에 써 넣음
  · 대상 = «PPB이름_오프셋»(PPB 해제본 안 2중 압축 덩어리, tools/nested.py) 또는 맨 위 파일(CF.PHS·RN.PHS·BELTNAME.PHS·VSBLOW.PCG = 4bpp 장 머리 반복,
    TITLE.PCG·ERROR1.PCG·MEM.PCG = [u16 320][u16 240] + 8bpp)
  · ★사본 자동: 모든 덩어리·파일의 장 중 «원본과 바이트까지 같은 장»은 같이 바꿈(지정 대상이 아니면 새것이 하나로 정해질 때만, 여럿이면 오류)
  · 덩어리 다시 압축이 원래 압축 길이를 넘으면 오류(제자리 — 뒤 자료 안 밀림), 남는 바이트는 0
python tools/gfx_build.py → 바뀐 장·사본 보고 (빌드는 tools/build.py 가 apply() 부름)"""
import os, struct, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import fhlz, nested

PPBS = ['TRANER.PPB', 'LOAD.PPB', 'BOXING.PPB', 'CHRSELE.PPB', 'SAVE.PPB', 'VSSEL.PPB', 'RANK.PPB', 'TITLE.PPB',
        'ENDING.PPB', 'GAMEOVER.PPB', 'STAFF.PPB']
TOP4 = ['CF.PHS', 'RN.PHS', 'BELTNAME.PHS', 'VSBLOW.PCG']
TOP8 = ['TITLE.PCG', 'ERROR1.PCG', 'MEM.PCG']


def collect():
    import importlib
    out = []
    for n in ['plates'] + ['plates%d' % k for k in range(2, 10)]:
        m = importlib.import_module(n); m.OUT.clear(); m.main(); out += [(t, k, np.asarray(a), np.asarray(b), n) for t, k, a, b in m.OUT]
    return out


def pack4(frames):
    b = b''
    for a in frames:
        h, w = a.shape; assert a.max() < 16 and w % 2 == 0
        b += struct.pack('>HH', w, h) + bytes((a[:, 0::2] << 4 | a[:, 1::2]).astype(np.uint8).ravel())
    return b


def apply(files, verbose=True):
    """files = {파일 이름: 해제본 bytes}(PPB 는 해제본, TOP4/TOP8 은 해제본) — 바뀐 해제본 dict 돌려줌"""
    res = collect()
    # 덩어리 목록: (이름, 장 목록, 자리 정보)
    blobs = {}
    for fn in PPBS:
        if fn not in files:
            continue
        for off, used, u in nested.scan(files[fn]):
            blobs['%s_%05X' % (fn[:-4], off)] = {'kind': 'nest', 'file': fn, 'off': off, 'used': used, 'raw': u, 'frames': nested.frames(u)}
    for fn in TOP4:
        u = files[fn]; blobs[fn] = {'kind': 'top4', 'file': fn, 'raw': u, 'frames': nested.frames(u)}
    for fn in TOP8:
        u = files[fn]; w, h = struct.unpack_from('>HH', u)
        blobs[fn] = {'kind': 'top8', 'file': fn, 'raw': u, 'frames': [np.frombuffer(u[4:].ljust(w * h, b'\0')[:w * h], np.uint8).reshape(h, w)]}
    # 지정 대상
    new = {}                                           # (덩어리, 장) → 새것
    for t, k, a, b, src in res:
        assert t in blobs, ('대상 없음', t, src)
        f = blobs[t]['frames']; assert k < len(f) and f[k].shape == a.shape and (f[k] == a).all(), ('원본 장 다름', t, k, src)
        assert b.shape == a.shape, (t, k)
        if (t, k) in new: assert (new[(t, k)] == b).all(), ('같은 장 두 번 다르게', t, k)
        new[(t, k)] = b
    # 사본 자동
    copies = []
    for nm, bl in blobs.items():
        for k, f in enumerate(bl['frames']):
            if (nm, k) in new:
                continue
            cand = [b for t, kk, a, b, _ in res if a.shape == f.shape and (a == f).all()]
            if not cand:
                continue
            same = all((c == cand[0]).all() for c in cand)
            if not same:
                # 원본이 같은데 새것이 여럿(예: 화면마다 팔레트가 달라 색 번호가 다름) — 같은 파일 안 지정이 있으면 그 파일 것을 씀
                own = [b for t, kk, a, b, _ in res if blobs[t]['file'] == bl['file'] and a.shape == f.shape and (a == f).all()]
                assert own and all((c == own[0]).all() for c in own), ('사본인데 새것이 여럿 — 지정 필요', nm, k)
                cand = own
            new[(nm, k)] = cand[0]; copies.append((nm, k))
    # 써 넣기
    out = {fn: bytearray(d) for fn, d in files.items()}
    touched = sorted({t for t, _ in new}); over = []; packed = {}; placed = set()
    for nm in touched:
        bl = blobs[nm]; fr = [new.get((nm, k), f) for k, f in enumerate(bl['frames'])]
        if bl['kind'] == 'top8':
            u = bl['raw'][:4] + bytes(fr[0].astype(np.uint8).ravel()); u = u[:len(bl['raw'])]
            out[bl['file']] = bytearray(u); continue
        body = pack4(fr); u = body + bl['raw'][len(body):]
        if len(u) > len(bl['raw']):                    # 원본 해제본이 마지막 장 끝 2 B 모자람(워드 수) — 잘리는 바이트가 0 일 때만 같은 길이로
            cut = u[len(bl['raw']):]
            if any(cut):                               # 게임이 안 읽는 마지막 화소(오른쪽 아래 끝) — 0 으로 보고 알림
                print('  %s 마지막 장 오른쪽 아래 %d화소는 게임이 안 읽음(원본도 없음) → 0' % (nm, 2 * len(cut)))
                lf = fr[-1].copy(); lf.ravel()[-2 * len(cut):] = 0; new[(nm, len(fr) - 1)] = lf
            u = u[:len(bl['raw'])]
        assert len(u) == len(bl['raw']), (nm, len(u), len(bl['raw']))
        if bl['kind'] == 'top4':
            out[bl['file']] = bytearray(u); continue
        C = fhlz.compress(u)
        if len(C) > bl['used']:
            C = fhlz.compress_opt(u)                   # 넘치면 최적 파싱
        assert fhlz.decompress(C)[0] == u
        packed[nm] = C
    # 넘친 덩어리: 바로 뒤에 붙은 덩어리와 «합친 자리»에 차례로 다시 깔고, 뒤 덩어리 주소 리터럴(파일 안 정확히 1곳)만 고침
    for nm in touched:
        bl = blobs[nm]
        if bl['kind'] != 'nest' or nm in placed:
            continue
        C = packed[nm]; d = out[bl['file']]
        if len(C) <= bl['used']:
            d[bl['off']:bl['off'] + bl['used']] = C + bytes(bl['used'] - len(C)); placed.add(nm); continue
        nx = [n2 for n2, b2 in blobs.items() if b2['kind'] == 'nest' and b2['file'] == bl['file'] and (bl['off'] + bl['used'] + 3) & ~3 == b2['off']]
        if not nx:
            over.append((nm, len(C), bl['used'])); continue
        b2 = blobs[nx[0]]; C2 = packed[nx[0]] if nx[0] in packed else bytes(files[bl['file']][b2['off']:b2['off'] + b2['used']])
        new_off = (bl['off'] + len(C) + 3) & ~3; end = b2['off'] + b2['used']
        old_a = 0x06058000 + b2['off']; refs = [o for o in range(0, len(d) - 3, 4) if struct.unpack_from('>I', d, o)[0] == old_a]
        if new_off + len(C2) > end or len(refs) != 1:
            over.append((nm, len(C), bl['used'], nx[0], len(refs))); continue
        d[bl['off']:end] = (C + bytes(new_off - bl['off'] - len(C)) + C2).ljust(end - bl['off'], b'\0')
        struct.pack_into('>I', d, refs[0], 0x06058000 + new_off)
        b2['off'] = new_off; b2['used'] = end - new_off; placed |= {nm, nx[0]}
        print('  %s 넘침 %d B → 뒤 %s 를 0x%X 로 옮김(리터럴 0x%08X 1곳 고침)' % (nm, len(C) - bl['used'], nx[0], new_off, 0x06058000 + refs[0]))
    assert not over, ('다시 압축이 원래 자리 넘침', over)
    if verbose:
        n_own = len(new) - len(copies)
        print('그림 글자: 지정 %d장 + 사본 %d장 → 덩어리 %d개' % (n_own, len(copies), len(touched)))
        if copies:
            print('  사본:', ', '.join('%s#%d' % c for c in copies))
    # 되읽기: 바뀐 덩어리를 다시 풀어 새 장과 같은지
    for nm in touched:
        bl = blobs[nm]
        if bl['kind'] == 'nest':
            u = fhlz.decompress(bytes(out[bl['file']][bl['off']:]))[0]
        elif bl['kind'] == 'top4':
            u = bytes(out[bl['file']])
        else:
            continue
        for k, f in enumerate(nested.frames(u)):
            if (nm, k) in new: assert (f == new[(nm, k)]).all(), (nm, k)
    return {fn: bytes(d) for fn, d in out.items() if bytes(d) != files[fn]}


def originals():
    return {fn: open(os.path.join(ROOT, 'work/unpk', fn), 'rb').read() for fn in PPBS + TOP4 + TOP8
            if os.path.exists(os.path.join(ROOT, 'work/unpk', fn))}


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ch = apply(originals())
    print('바뀐 파일:', ' '.join(sorted(ch)))
