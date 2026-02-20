# PMP (Production Music Platform)

Demucs 기반 오디오 4-stem 분리 + MR(Minus/Remove) 트랙 생성 CLI

## 개요

| 항목 | 내용 |
|------|------|
| 목적 | 오디오 파일을 4-stem으로 분리하고, 각 stem을 제거한 MR 트랙 생성 |
| 핵심 기술 | Demucs (Meta), ffmpeg |
| 인터페이스 | CLI (`python pmp.py`) |

## 출력 구조

```
outputs/Rewrite/
  stems/
    vocals.wav          ← 보컬 트랙
    drums.wav           ← 드럼 트랙
    bass.wav            ← 베이스 트랙
    other.wav           ← 기타 악기 (피아노, 기타, 신스 등)
  no-vocals.wav         ← 반주/MR (가장 자주 쓰는 파일)
  no-drums.wav          ← 드럼 제거
  no-bass.wav           ← 베이스 제거
  no-other.wav          ← 기타 악기 제거
```

### Stem 설명

| Stem | 포함되는 소리 |
|------|-------------|
| `vocals` | 메인 보컬, 백보컬, 코러스 |
| `drums` | 킥, 스네어, 하이햇, 심벌, 탐탐, 퍼커션 |
| `bass` | 베이스 기타, 신스 베이스 |
| `other` | 일렉/어쿠스틱 기타, 피아노, 키보드, 신시사이저, 현악기, 관악기 등 나머지 전부 |

## 사전 요구사항

- Python 3.10+
- ffmpeg

```bash
# macOS
brew install ffmpeg
```

## 빠른 시작

```bash
# 1. 의존성 설치
pip install -r requirements.txt

# 2. source/ 폴더에 음악 파일 넣기
cp ~/Music/song.mp3 source/

# 3. 처리 실행
python pmp.py
```

## CLI 사용법

```bash
# 모든 미처리 곡 처리
python pmp.py

# 특정 파일 처리
python pmp.py process "02. Rewrite.mp3"

# 처리 상태 확인 (파일 크기, 디스크 사용량 포함)
python pmp.py status

# 이미 처리된 곡도 재처리
python pmp.py --force

# ZIP 아카이브 생성
python pmp.py export Rewrite           # 특정 곡
python pmp.py export                   # 전체
python pmp.py export Rewrite -o ~/out  # 출력 경로 지정

# 출력 폴더 삭제
python pmp.py clean Rewrite            # 특정 곡
python pmp.py clean                    # 전체 (확인 프롬프트)
python pmp.py clean Rewrite --zip      # ZIP 파일도 함께 삭제
```

## 파일명 정제

소스 파일명에서 출력 폴더명을 자동 생성할 때 다음 규칙을 적용합니다:

| 소스 파일명 | 출력 폴더명 |
|------------|-----------|
| `02. Rewrite.mp3` | `Rewrite` |
| `Ado _「시끄러워(うっせぇわ)」.mp3` | `Ado-시끄러워-うっせぇわ` |
| `plug in baby.mp3` | `plug-in-baby` |
| `唱- Ado.mp3` | `唱-Ado` |
| `song_(mp3.pm).mp3` | `song` |

- 확장자, 트랙 번호(`02. `), 다운로드 사이트 태그(`_(mp3.pm)`) 자동 제거
- 공백 → 하이픈 변환
- 한국어/일본어/중국어 문자 유지
- Unicode NFC 정규화

## 환경 변수

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `PMP_MAX_FILE_SIZE_MB` | `500` | 최대 파일 크기 (MB) |
| `PMP_MAX_DURATION_SECONDS` | `1800` | 최대 오디오 길이 (초, 기본 30분) |
| `DEMUCS_MODEL` | `htdemucs` | Demucs 모델 |
| `DEMUCS_DEVICE` | `cpu` | 처리 장치 (`cpu` 또는 `cuda`) |

## 지원 포맷

MP3, WAV, FLAC, OGG, M4A, AAC

## 프로젝트 구조

```
PMP/
├── pmp.py             # CLI 진입점 (process, status, clean, export)
├── config.py          # 환경 설정
├── requirements.txt   # Python 의존성
├── lib/
│   ├── audio.py       # 오디오 처리 유틸 (ffmpeg, soundfile)
│   ├── naming.py      # 파일명 정제 유틸
│   └── separator.py   # Demucs 분리 파이프라인
├── source/            # 입력 폴더 (여기에 음악 파일)
└── outputs/           # 출력 폴더 (곡별 디렉토리)
```

## 향후 계획

### TAB 악보 생성

분리된 stem에서 악보/타브를 생성하는 기능을 연구 중입니다.

**접근 방식**: 기존 채보 데이터 우선, AI 변환 폴백
1. **방법 1 (우선)**: 기존 MIDI/Guitar Pro 파일 활용 — Ultimate Guitar, MuseScore 커뮤니티 등에서 사람이 채보한 데이터를 가져와 정확도 100% 확보
2. **방법 2 (폴백)**: 기존 채보 데이터가 없는 곡은 AI 자동 변환 (Basic Pitch → MIDI → tuttut → Tab) + 사람 보정의 반자동 워크플로우

출력 시 어떤 방법으로 생성되었는지 표시하여 정확도 수준을 사용자에게 알립니다.

| 단계 | 도구 |
|------|------|
| Audio → MIDI | Basic Pitch (Spotify) |
| MIDI → Tab | tuttut (핑거링 최적화) |
| GP 파일 생성 | PyGuitarPro |
| 웹 렌더링 | alphaTab |

### 보컬 + MR 믹싱

외부 보컬 트랙과 MR을 합성하여 커버 버전을 생성하는 기능을 연구 중입니다.

## 라이선스

MIT License
