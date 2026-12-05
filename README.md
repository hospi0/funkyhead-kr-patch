# 펑키 헤드 복서즈 플러스 (세가 새턴 일본판) 한글 패치

시험 단계(v0.9) 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Funky Head Boxers Plus (Japan) 의 트랙 1 (트랙 2·cue 는 원본 그대로)
- 원본 md5: `145D00D02F7CF87EF1076C07C0946935`
- 패치 적용 결과 md5: `FDD87A69D33B771BBA5A26933EF19818`

## 폴더

- `tools/` — 추출·빌더(`build.py`)·그림 글자(`plates*.py`, `gfx_build.py`)·음성 자막 훅(`voicesub.py`)·동영상 자막(`moviesub.py`)·배포(`make_dist.py`)
- `data/` — 동영상 자막 표
- `work/tr/` — 번역(대사 `ko_draft.tsv`, 음성 `voice_ko.tsv`)
- `docs/` — 조사·작업 기록

원본 게임 데이터(ROM·그림·음성)는 들어 있지 않습니다.
