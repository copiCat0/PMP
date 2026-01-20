# PMP (Production Music Platform) - Audio Stem Separation MCP Server

Demucs 기반 오디오 분리 + RM(Remove) 트랙 생성 MCP 서버

## 개요

| 항목 | 내용 |
|------|------|
| 목적 | 오디오 파일을 4-stem(vocals, drums, bass, other)으로 분리 및 각 stem 제거 버전 생성 |
| 핵심 기술 | Demucs, Celery, Redis, ffmpeg |
| 프로토콜 | MCP (Model Context Protocol) over stdio |

## 기능 요약

```
입력: mp3/wav/flac → [ffmpeg 표준화] → [Demucs 분리] → 출력: 8개 mp3 파일
```

### 출력 파일
| 유형 | 파일명 | 설명 |
|------|--------|------|
| Stem | `vocals.mp3` | 보컬 트랙 |
| Stem | `drums.mp3` | 드럼 트랙 |
| Stem | `bass.mp3` | 베이스 트랙 |
| Stem | `other.mp3` | 기타 악기 트랙 |
| MR | `MR_vocals.mp3` | 보컬 제거 (MR/반주) |
| MR | `MR_drums.mp3` | 드럼 제거 |
| MR | `MR_bass.mp3` | 베이스 제거 |
| MR | `MR_other.mp3` | 기타 악기 제거 |

## 사전 요구사항

- Python 3.10+
- Redis
- ffmpeg

### macOS 설치

```bash
# Redis 설치
brew install redis

# ffmpeg 설치
brew install ffmpeg
```

## 빠른 시작

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. Redis 시작 (터미널 1)

```bash
redis-server
```

### 3. Celery 워커 시작 (터미널 2)

```bash
celery -A app.tasks.celery_app worker --loglevel=info
```

### 4. MCP 서버 실행 (터미널 3)

```bash
python run.py
```

## Claude Desktop 연동

`~/Library/Application Support/Claude/claude_desktop_config.json` 파일에 추가:

```json
{
  "mcpServers": {
    "pmp": {
      "command": "python",
      "args": ["/path/to/PMP/run.py"]
    }
  }
}
```

## MCP 도구

| 도구 | 설명 |
|------|------|
| `submit_audio_job` | 오디오 파일 분리 작업 제출 |
| `get_job_status` | 작업 진행 상태 확인 |
| `download_file` | 개별 파일 다운로드 (base64) |
| `download_zip` | 전체 결과 ZIP 다운로드 (base64) |
| `list_jobs` | 최근 작업 목록 조회 |

## 사용 예시

Claude에서 다음과 같이 사용:

```
사용자: "음악 파일 /path/to/song.mp3를 분리해줘"
→ submit_audio_job 호출
→ job_id 반환

사용자: "작업 상태 확인해줘"
→ get_job_status 호출
→ { status: "processing", progress: 45 }

사용자: "완료되면 vocals.mp3 파일 줘"
→ download_file 호출
→ base64 인코딩된 파일 반환

사용자: "전체 결과 다운로드"
→ download_zip 호출
→ 모든 파일이 포함된 ZIP 반환
```

## 환경 변수 설정

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `REDIS_URL` | `redis://localhost:6379/0` | Redis 연결 URL |
| `PMP_DATA_DIR` | `./data` | 데이터 저장 경로 |
| `PMP_MAX_FILE_SIZE_MB` | `500` | 최대 파일 크기 (MB) |
| `PMP_MAX_DURATION_SECONDS` | `1800` | 최대 오디오 길이 (초, 기본 30분) |
| `DEMUCS_MODEL` | `htdemucs` | Demucs 모델 |
| `DEMUCS_DEVICE` | `cpu` | 처리 장치 (`cpu` 또는 `cuda`) |

## 지원 포맷

MP3, WAV, FLAC, OGG, M4A, AAC

## 프로젝트 구조

```
PMP/
├── config.py              # 환경 설정
├── requirements.txt       # Python 의존성
├── run.py                 # MCP 서버 진입점
└── app/
    ├── __init__.py        # Redis 연결
    ├── mcp/
    │   ├── server.py      # MCP 프로토콜 핸들러
    │   └── tools.py       # MCP 도구 정의
    ├── models/
    │   └── job.py         # Job 상태 관리 (Redis)
    ├── tasks/
    │   ├── celery_app.py  # Celery 설정
    │   └── separation.py  # Demucs 분리 태스크
    └── utils/
        ├── audio.py       # 오디오 처리 (ffmpeg)
        └── file.py        # 파일 관리
```

## 문서

- [아키텍처](.ai/아키텍쳐.md)
- [기능 명세](.ai/기능.md)
- [의사결정 로그](.ai/log/)

## 라이선스

MIT License
