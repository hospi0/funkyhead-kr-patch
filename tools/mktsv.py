# -*- coding: utf-8 -*-
"""번역 TSV 만들기 (2026-12-05) — work/tr/strings.tsv(포인터 걸린 것만) → my files/tsv/funky_NNN.tsv (18KB 단위)
  · 같은 원문(앞뒤 전각 공백 뺀 것)은 한 줄로 합치고 위치를 전부 적음(빌더가 모든 자리에 같은 번역)
  · 대사 창 = 한 줄 16칸 고정 폭: 원문 전각 공백 채움을 16칸으로 잘라 줄바꿈 {n} 으로 보여 줌(꼬리 공백 지움)
  · 빼는 것: 숫자만·ダミー(쓰이지 않는 칸)
열: 번호 · 위치(파일:오프셋,…) · JP · KO(빈칸) · 비고"""
import csv, os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = 16
SP = '　'

# 코드가 글자를 끼우는 것으로 보이는 문장(자리 미확정 — 실기·코드로 확인 예정)
NOTE = {
    '00127': '앞뒤에 숫자(년·월)가 코드로 끼워짐(추정)',
    '00141': '뒤에 기술 이름이 코드로 끼워짐(추정)',
    '00147': '빈칸에 기술 이름이 끼워짐(추정)',
    '00152': '빈칸에 기술 이름이 끼워짐(추정)',
    '00157': '빈칸에 기술 이름이 끼워짐(추정)',
    '00162': '빈칸에 훈련 종목 이름이 끼워짐(추정)',
    '00164': '빈칸에 기술 이름이 끼워짐(추정)',
    '00167': '빈칸에 훈련 종목 이름이 끼워짐(추정)',
    '00170': '뒤에 기술 이름이 코드로 끼워짐(추정)',
    '00206': '、 뒤에 기술 이름, ［］ 안에 커맨드가 끼워짐(추정)',
    '00213': '、 뒤에 선수 성이 끼워짐(추정)',
    '00217': '、 뒤에 선수 성이 끼워짐(추정)',
    '00218': '、 뒤에 선수 성이 끼워짐(추정)',
    '00219': '앞에 선수 성이 끼워짐(추정)',
    '00223': '앞에 선수 성이 끼워짐(추정)',
}


def layout(s, dialog):
    if not dialog:
        return s.strip(SP)
    rows = []
    for seg in s.split('\n'):
        for k in range(0, max(len(seg), 1), W):
            rows.append(seg[k:k + W].rstrip(SP))
    while rows and rows[-1] == '':
        rows.pop()
    return '{n}'.join(rows)


def main():
    r = list(csv.DictReader(open(os.path.join(ROOT, 'work/tr/strings.tsv'), encoding='utf-8'), delimiter='\t'))
    rows = {}; order = []
    for x in r:
        if x['nref'] == '0':
            continue
        s = x['src'].replace('\\n', '\n')
        core = s.strip(SP + '\n')
        if not core or re.fullmatch('[０-９]+', core) or core.startswith('ダミー'):
            continue
        dialog = x['file'] == 'TRANER.PPB' and (len(s) > 12 or '\n' in s)
        jp = layout(s, dialog)
        pos = '%s:%s' % (x['file'].split('.')[0], x['off'])
        if jp in rows:
            rows[jp][0].append(pos)
        else:
            rows[jp] = [[pos], NOTE.get(x['id'], '')]; order.append(jp)
    out = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(out, exist_ok=True)
    head = '번호\t위치\tJP\tKO\t비고\n'
    kp = os.path.join(ROOT, 'work/tr/ko_draft.tsv')      # 번역(있으면 KO 칸에)
    ko = dict(l.rstrip('\n').split('\t', 1) for l in open(kp, encoding='utf-8') if '\t' in l) if os.path.exists(kp) else {}
    lines = ['T%04d\t%s\t%s\t%s\t%s\n' % (k, ','.join(rows[jp][0]), jp, ko.get('T%04d' % k, ''), rows[jp][1]) for k, jp in enumerate(order)]
    files = []; cur = head
    for ln in lines:
        if len((cur + ln).encode('utf-8')) > 18 * 1024:
            files.append(cur); cur = head
        cur += ln
    files.append(cur)
    for i, body in enumerate(files, 1):
        p = os.path.join(out, 'funky_%03d.tsv' % i)
        open(p, 'w', encoding='utf-8', newline='\n').write(body)
        print(p, len(body.encode('utf-8')), 'B', body.count('\n') - 1, '줄')
    print('글자 수(공백·{n} 제외)', sum(len(jp.replace('{n}', '').replace(SP, '')) for jp in order))


if __name__ == '__main__':
    main()
