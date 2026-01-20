# 아키텍처 문서

## 컴포넌트 다이어그램

```
┌─────────────────────────────────────────────────────────────────────┐
│                         MCP Client (Claude 등)                       │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │ MCP Protocol (JSON-RPC)
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         MCP Server (Flask)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │
│  │ Tool:       │  │ Tool:       │  │ Tool:       │                 │
│  │ submit_job  │  │ get_status  │  │ download    │                 │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘                 │
└─────────┼────────────────┼────────────────┼─────────────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                            Redis Queue                              │
│                    (Job Queue + Status Storage)                     │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Celery Worker(s)                            │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ Task Pipeline:                                                │  │
│  │  1. ffmpeg 표준화 (44.1kHz, stereo, 16-bit PCM)              │  │
│  │  2. Demucs 분리 (4-stem)                                      │  │
│  │  3. RM 생성 (mix - stem_X)                                    │  │
│  │  4. manifest.json 생성                                        │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Storage (File System)                       │
│  /storage/{job_id}/                                                 │
│    ├── original/      # 원본 파일                                   │
│    ├── work/          # 표준화된 wav                                │
│    └── output/        # stem, rm, manifest.json                    │
└─────────────────────────────────────────────────────────────────────┘
```

## 디렉터리 구조

```
PMP/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── mcp/
│   │   ├── __init__.py
│   │   ├── server.py        # MCP 서버 핸들러
│   │   └── tools.py         # MCP 도구 정의
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py        # REST API (선택적)
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── celery.py        # Celery 설정
│   │   ├── separation.py    # Demucs 분리 태스크
│   │   └── processing.py    # ffmpeg, RM 생성
│   ├── models/
│   │   └── job.py           # Job 상태 모델
│   └── utils/
│       ├── audio.py         # 오디오 유틸리티
│       └── file.py          # 파일 관리
├── storage/                  # 작업 파일 저장소
├── config.py                 # 설정
├── requirements.txt
└── README.md
```

## 데이터/파일 흐름

```
[1] 업로드          [2] 표준화           [3] 분리              [4] RM 생성
    │                   │                   │                     │
    ▼                   ▼                   ▼                     ▼
┌────────┐        ┌──────────┐        ┌──────────┐          ┌──────────┐
│original│───────▶│  work/   │───────▶│ output/  │─────────▶│ output/  │
│.mp3    │ ffmpeg │input.wav │ demucs │*_vocals  │ mixing   │*_rm_*    │
│.wav    │        │44.1k/16b │        │*_drums   │          │          │
│.flac   │        │stereo    │        │*_bass    │          │          │
└────────┘        └──────────┘        │*_other   │          └──────────┘
                                      └──────────┘
                                            │
                                            ▼
                                      ┌──────────┐
                                      │manifest  │
                                      │.json     │
                                      └──────────┘
```

### RM 생성 로직
```python
mix_recon = vocals + drums + bass + other
rm_vocals = mix_recon - vocals  # = drums + bass + other
rm_drums  = mix_recon - drums   # = vocals + bass + other
rm_bass   = mix_recon - bass    # = vocals + drums + other
rm_other  = mix_recon - other   # = vocals + drums + bass
```

## MCP 도구 정의

| Tool | 설명 | 파라미터 | 반환 |
|------|------|----------|------|
| `submit_audio_job` | 오디오 분리 작업 제출 | `file_path`: string | `job_id`: string |
| `get_job_status` | 작업 상태 조회 | `job_id`: string | status, progress, files |
| `download_file` | 개별 파일 다운로드 | `job_id`, `filename` | file content (base64) |
| `download_zip` | 전체 결과 ZIP | `job_id` | zip content (base64) |
| `list_jobs` | 작업 목록 조회 | (없음) | jobs[] |

## 동시성/큐 설계

```
┌─────────────────────────────────────────────────────┐
│                    Redis                            │
│  ┌───────────────┐  ┌───────────────────────────┐  │
│  │ celery queue  │  │ job:{id} (Hash)           │  │
│  │ (FIFO)        │  │  - status: pending/...    │  │
│  │               │  │  - progress: 0-100        │  │
│  │ [job1]        │  │  - created_at             │  │
│  │ [job2]        │  │  - files: []              │  │
│  │ [job3]        │  └───────────────────────────┘  │
│  └───────────────┘                                  │
└─────────────────────────────────────────────────────┘
```

| 설정 | 값 | 설명 |
|------|-----|------|
| 동시 워커 | 1~N (GPU 수 기준) | GPU 메모리 고려 |
| Task timeout | 600s | 긴 파일 처리 대비 |
| Retry | 3회 | 일시적 오류 대응 |
| Rate limit | 10/min per IP | 남용 방지 |

## 운영 고려사항

### 용량 제한
| 항목 | 제한 | 비고 |
|------|------|------|
| 파일 크기 | 100MB | 약 10분 곡 |
| 파일 형식 | mp3, wav, flac, m4a, ogg | |
| 동시 작업 | 3개/IP | |

### 작업 만료/정리
| 정책 | 값 |
|------|-----|
| 결과 보관 | 24시간 |
| 미완료 작업 정리 | 1시간 |
| Cron 정리 주기 | 매 시간 |

### 보안
- 파일 업로드 검증 (magic bytes)
- job_id UUID 사용 (예측 불가)
- 경로 탐색 공격 방지 (path traversal)
- 입력 파일 샌드박싱

### GPU/CPU 설정
| 환경 | 권장 설정 |
|------|----------|
| GPU (CUDA) | `DEMUCS_DEVICE=cuda`, worker 1~2개 |
| CPU only | `DEMUCS_DEVICE=cpu`, worker 1개, 처리시간 5~10x |

## manifest.json 스키마

```json
{
  "job_id": "uuid",
  "created_at": "ISO8601",
  "completed_at": "ISO8601",
  "original": {
    "filename": "song.mp3",
    "duration_sec": 180.5,
    "sample_rate": 44100
  },
  "stems": [
    "song_vocals.wav",
    "song_drums.wav",
    "song_bass.wav",
    "song_other.wav"
  ],
  "rm": [
    "song_rm_vocals.wav",
    "song_rm_drums.wav",
    "song_rm_bass.wav",
    "song_rm_other.wav"
  ]
}
```
