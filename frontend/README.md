# 의도-엔티티 분류기 PoC — Web

생성형 AI 활용 사용자 의도-엔티티 분류기 구축 PoC의 프론트엔드입니다.
AI 상담원이 구청 민원 접수 질문을 순서대로 하고, 민원인 답변을 **턴마다 분류해 접수 상태를 채우는** 상담 화면 하나로 이루어져 있습니다.

## 실행

```bash
npm install
npm run dev        # http://localhost:5173
```

| 명령어            | 설명                    |
| ----------------- | ----------------------- |
| `npm run dev`     | 개발 서버               |
| `npm run build`   | 타입 검사 + 배포용 빌드 |
| `npm run preview` | 빌드 결과 미리보기      |
| `npm run lint`    | 코드 검사 (oxlint)      |

## 백엔드 연결

1. `.env.example` 을 `.env.local` 로 복사
2. 아래처럼 수정 후 `npm run dev` 재시작

```env
VITE_USE_MOCK=false
VITE_API_PROXY_TARGET=http://localhost:8000   # 백엔드 주소
```

개발 서버가 `/api/*` 요청을 백엔드로 넘겨주므로(프록시) CORS 설정 없이 붙일 수 있습니다.
분류기·STT 설정은 `backend/.env` 에서 합니다 (`CLASSIFIER_MODE`, `VLLM_BASE_URL`, `STT_ENGINE`).

| 모드 | 설정 | 동작 |
| --- | --- | --- |
| Mock | `VITE_USE_MOCK=true` (기본값) | 백엔드 없이 정해진 시연 대화 |
| API | `VITE_USE_MOCK=false` | 실제 백엔드 호출 |

두 모드 모두 음성(녹음·파일)과 텍스트 입력을 받습니다.
음성은 백엔드 `STT_ENGINE` 에 따라 다르게 전사됩니다.

| `STT_ENGINE` | 전사 결과 |
| --- | --- |
| `stub` (기본값) | 무엇을 말하든 정해진 문장. GPU 없이 연결 확인용 |
| `whisper_local` | faster-whisper 로 실제 전사. GPU 서버에서 실행 |

음성 파일은 10MB·60초 이하만 받습니다 (녹음은 30초에서 자동으로 멈춤).

## 사용하는 API

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/sessions` | 대화 시작, 첫 질문 받기 |
| GET | `/api/sessions/{sessionId}` | 대화 상태 조회 (새로고침 시 복원) |
| POST | `/api/sessions/{sessionId}/turns/text` | 텍스트 턴 |
| POST | `/api/sessions/{sessionId}/turns` | 음성 턴 (multipart, 필드명 `audio`) |

응답 규격은 `src/types/api.ts` 에 있습니다.

## 상담 화면 동작

1. 서버가 아직 받지 못한 항목을 순서대로 묻는다
2. 민원인이 답하면 서버가 분류해 `frames` 를 돌려준다 (한 발화에 여러 개 가능)
3. `frames` 를 접수 상태에 반영한다 (`utils/dialogState.ts`)
   - `inform` → 값 저장. 이미 다른 값이 있으면 최신 값으로 정정하고 이전 값은 기록에 남김
   - `uncertain` → 값을 저장하지 않음
4. 턴마다 판단 배지를 붙인다
   - **접수**: 물은 항목에 값을 받음
   - **미접수**: 물은 항목이 `uncertain` 이거나 결과에 없음. 같은 항목을 다시 묻지 않고 다음 질문으로 넘어간다 (팀 결정 10/16)
5. 모든 항목을 한 번씩 물으면 요약을 보여주고 끝낸다

말풍선 아래에서 응답 시간(STT · 모델 · 전체)과 서버 형식의 JSON(`slot` / `action` / `value`)을 볼 수 있습니다.

## 폴더 구조

```
src/
├── api/
│   ├── client.ts           # fetch 공통 래퍼 (에러 처리)
│   ├── session.ts          # 세션·턴 API 호출 (Mock / 실제 전환)
│   └── mockSession.ts      # 가짜 서버 (시연 대화 + 온톨로지 예시 매칭)
├── components/
│   ├── common/             # Card, PageHeader
│   ├── dialog/             # 말풍선, frame 표시, 접수 상태, 입력창(텍스트·녹음)
│   └── layout/             # 상단바
├── constants/
│   ├── ontology.ts         # ontology.yaml 사본 (항목 · 질문 · 형식 · 예시)
│   └── pipeline.ts         # 처리 단계 표시 문구
├── hooks/
│   ├── useDialog.ts        # 대화 상태 (세션 시작 → 턴 보내기 → 상태 갱신)
│   └── useRecorder.ts      # 마이크 녹음
├── pages/
│   └── ConsultPage.tsx     # 상담 화면
├── types/
│   ├── api.ts              # 백엔드 API 규격
│   └── dialog.ts           # 화면 상태 타입
├── utils/                  # 접수 상태 반영 · 날짜 · 포맷 · 파일 검사
└── config.ts               # 환경 변수
```

> `constants/ontology.ts` 는 `ontology/ontology.yaml` 을 손으로 옮긴 사본입니다. **yaml 이 바뀌면 이 파일도 같이 고쳐주세요.**

> 마이크 녹음은 브라우저 보안 정책상 **HTTPS 또는 localhost** 에서만 됩니다.

## 기술 스택

- **Vite + React 19 + TypeScript**
- **Tailwind CSS v4** (`src/index.css` 에 브랜드 색 정의)
- **react-router-dom v7**
- **lucide-react** (아이콘)
- 녹음은 브라우저 내장 `MediaRecorder`
