# PMP (Production Music Platform) — Audio Stem Separation

Demucs 기반 오디오 4-stem 분리 + MR(Remove) 트랙 생성 CLI

## 개요

| 항목 | 내용 |
|------|------|
| 목적 | 오디오 파일을 4-stem(vocals, drums, bass, other)으로 분리 및 각 stem 제거 버전 생성 |
| 핵심 기술 | Demucs, ffmpeg |
| 인터페이스 | CLI (`python pmp.py`) |

## 기능 요약

```
입력: source/*.mp3 → [ffmpeg 표준화] → [Demucs 분리] → 출력: outputs/{song}/8개 WAV 파일
```

### 출력 파일 (곡당 8개)
| 유형 | 파일명 | 설명 |
|------|--------|------|
| Stem | `vocals.wav` | 보컬 트랙 |
| Stem | `drums.wav` | 드럼 트랙 |
| Stem | `bass.wav` | 베이스 트랙 |
| Stem | `other.wav` | 기타 악기 트랙 |
| MR | `MR_vocals.wav` | 보컬 제거 (MR/반주) |
| MR | `MR_drums.wav` | 드럼 제거 |
| MR | `MR_bass.wav` | 베이스 제거 |
| MR | `MR_other.wav` | 기타 악기 제거 |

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
python pmp.py process song.mp3

# 처리 상태 확인
python pmp.py status

# 이미 처리된 곡도 재처리
python pmp.py --force
```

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
├── pmp.py             # CLI 진입점
├── config.py          # 환경 설정
├── requirements.txt   # Python 의존성
├── lib/
│   ├── audio.py       # 오디오 처리 유틸 (ffmpeg, soundfile)
│   └── separator.py   # Demucs 분리 파이프라인
├── source/            # 입력 폴더 (여기에 음악 파일)
└── outputs/           # 출력 폴더 (곡별 디렉토리)
```

## 라이선스

MIT License
