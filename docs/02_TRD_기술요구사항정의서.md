# TRD — 기술 요구사항 정의서 (Technical Requirements Document)

> 프로젝트: 사과 과수원 협회 공동작업 관리 플랫폼 (AppleCoop)
> 문서 버전: v1.0 · 작성일: 2026-06-01
> 참고: 본 저장소에는 이미 Next.js + Prisma + NextAuth 기반 코드가 존재하므로 이를 재활용한다.

---

## 1. 문서 목적

PRD에서 정의한 요구사항을 **어떤 기술 스택과 구조로 구현할지** 정의한다.

## 2. 아키텍처 개요

단순한 **모놀리식 풀스택(Next.js)** 구조로 시작한다. MVP 규모(100명 이하)에서는
마이크로서비스가 과하므로, 하나의 Next.js 앱이 프론트엔드와 API를 모두 담당한다.

```
┌─────────────────────────────────────────────┐
│              사용자 (모바일/PC 웹 브라우저)        │
└───────────────────────┬─────────────────────┘
                        │ HTTPS
                        ▼
┌─────────────────────────────────────────────┐
│            Next.js 애플리케이션 (Vercel)          │
│  ┌─────────────┐      ┌────────────────────┐ │
│  │ React 페이지   │ ───▶ │ API Routes (/api)   │ │
│  │ (pages/)     │      │  - 인증              │ │
│  │              │      │  - 작업/출역/정산      │ │
│  └─────────────┘      └─────────┬──────────┘ │
│         ▲  NextAuth 세션          │ Prisma ORM   │
└─────────┼───────────────────────┼────────────┘
          │                       ▼
  ┌───────┴────────┐    ┌──────────────────────┐
  │ OAuth 공급자      │    │ PostgreSQL (운영)       │
  │ (카카오/구글)      │    │ SQLite (로컬 개발)       │
  └────────────────┘    └──────────────────────┘
```

## 3. 기술 스택 (Tech Stack)

| 영역 | 선택 | 비고 |
|------|------|------|
| 언어 | TypeScript | 안정성. (현 코드는 JS → 점진적 TS 전환 권장) |
| 프레임워크 | Next.js 13+ (Pages Router) | 기존 코드 호환 |
| UI | React 18 + Tailwind CSS | 기존 설정 활용 |
| 인증 | NextAuth.js | 카카오/구글 OAuth, 관리자 승인 플래그 |
| ORM | Prisma | 기존 schema 확장 |
| DB (개발) | SQLite | 로컬 빠른 시작 |
| DB (운영) | PostgreSQL (예: Supabase/Neon) | 동시성·백업 |
| 호스팅 | Vercel | Next.js 최적, 무료 티어로 MVP 가능 |
| 파일 저장 | (P1) S3 호환 스토리지 | 작업 사진 첨부 시 |
| 내보내기 | CSV 생성 (서버) / 엑셀은 라이브러리 | 정산 export |

> **마이그레이션 노트**: 기존 Prisma 스키마는 SNS(Post/Like/Friendship) 모델이다.
> 본 프로젝트에서는 이를 도메인(Task/Attendance/Settlement)으로 **교체**한다. (04 ERD 문서 참조)

## 4. 모듈 / 디렉터리 설계

```
/pages
  /api
    /auth/[...nextauth].js     # 인증
    /members/...               # 회원 승인·역할
    /tasks/...                 # 공동작업 CRUD, 참여
    /attendances/...           # 출역 확정·조회
    /settlements/...           # 정산 집계·내보내기
    /notices/...               # 공지
  index.js                     # 홈/대시보드
  tasks/                       # 작업 달력·상세·등록
  attendance/                  # 내 출역
  settlements/                 # 정산 관리
  notices/                     # 공지
  members/                     # 회원 관리(관리자)
/components                    # 재사용 UI (TaskCard, AttendanceTable 등)
/lib
  prisma.js                    # Prisma 클라이언트
  auth.js                      # 권한 체크 헬퍼
  settlement.js                # 정산 계산 로직 (순수 함수, 테스트 대상)
/prisma
  schema.prisma                # 데이터 모델
```

## 5. 핵심 API 명세 (요약)

REST 스타일. 모든 응답은 JSON. 인증은 NextAuth 세션 쿠키.

| Method | 경로 | 설명 | 권한 |
|--------|------|------|------|
| GET | `/api/tasks?from=&to=` | 기간 내 작업 목록 | 조합원 |
| POST | `/api/tasks` | 작업 등록 | 관리자 |
| GET | `/api/tasks/:id` | 작업 상세 + 참여자 | 조합원 |
| POST | `/api/tasks/:id/join` | 참여 신청 | 조합원 |
| DELETE | `/api/tasks/:id/join` | 참여 취소 | 본인 |
| POST | `/api/tasks/:id/attendances` | 출역 확정(일괄: 참석여부+시간) | 관리자 |
| GET | `/api/attendances/me?from=&to=` | 내 출역 내역 | 조합원 |
| GET | `/api/settlements?from=&to=` | 기간 정산 집계 | 관리자 |
| GET | `/api/settlements/me?from=&to=` | 내 정산 | 조합원 |
| GET | `/api/settlements/export?from=&to=` | CSV 내보내기 | 관리자 |
| POST | `/api/notices` / GET `/api/notices` | 공지 작성/목록 | 작성:관리자 |
| POST | `/api/members/:id/approve` | 가입 승인 | 관리자 |
| PATCH | `/api/members/:id/role` | 역할 변경 | 관리자 |

### 5.1 예시: 출역 확정 요청 (POST /api/tasks/:id/attendances)
```json
{
  "records": [
    { "memberId": "m_01", "present": true,  "hours": 8 },
    { "memberId": "m_02", "present": true,  "hours": 4 },
    { "memberId": "m_03", "present": false, "hours": 0 }
  ]
}
```

### 5.2 예시: 정산 집계 응답 (GET /api/settlements)
```json
{
  "period": { "from": "2026-06-01", "to": "2026-06-30" },
  "rate": { "type": "hourly", "amount": 15000 },
  "rows": [
    { "memberId": "m_01", "name": "박조합", "totalHours": 32, "amount": 480000 },
    { "memberId": "m_02", "name": "이농부", "totalHours": 20, "amount": 300000 }
  ],
  "totalAmount": 780000
}
```

## 6. 정산 계산 규칙 (Business Logic)

정산 로직은 `lib/settlement.js`의 **순수 함수**로 분리하여 단위 테스트 대상으로 삼는다.

- 기본 모델(MVP): `금액 = Σ(출역시간 × 시간당단가)` 또는 `Σ(출역일수 × 일당)`.
- 단가는 작업별로 다를 수 있으므로 **출역 레코드에 단가 스냅샷**을 저장한다
  (나중에 단가가 바뀌어도 과거 정산이 흔들리지 않게).
- 합산은 기간(from~to) × 조합원 단위로 그룹핑한다.
- 마감(P1)된 정산은 읽기 전용, 변경 시 새 버전으로 기록.

## 7. 인증·인가 (AuthN/AuthZ)

- **인증**: NextAuth OAuth(카카오/구글). 첫 로그인 시 `status=PENDING`.
- **승인**: 관리자가 승인하면 `status=ACTIVE`. PENDING은 열람만 제한/차단.
- **역할(Role)**: `ADMIN`, `MEMBER`. API마다 `requireRole()` 헬퍼로 검증.
- 세션은 서버 사이드에서 검증(API Route에서 `getServerSession`).

## 8. 비기능 요구사항 (Non-Functional Requirements)

| 분류 | 요구사항 |
|------|----------|
| 성능 | 주요 목록 API p95 < 500ms, 페이지 로딩 < 2s (100명 규모) |
| 보안 | HTTPS 강제, 비밀값은 환경변수, OAuth 토큰 서버 보관, SQL은 Prisma로 파라미터화 |
| 개인정보 | 연락처 등 최소 수집, 수집 동의, 탈퇴 시 비식별화 |
| 가용성 | Vercel + 매니지드 DB, DB 일 1회 백업 |
| 데이터 무결성 | 출역·정산은 트랜잭션 처리, 마감 후 변경 이력 보존 |
| 접근성/반응형 | 모바일 우선, 큰 글씨, 한글 라벨 |
| 로깅 | 정산 마감·역할 변경 등 민감 작업은 감사 로그(audit) |

## 9. 환경 / 배포 (Environments & DevOps)

| 환경 | 용도 | DB |
|------|------|-----|
| local | 개발 | SQLite |
| preview | PR 미리보기 | PostgreSQL(테스트) |
| production | 운영 | PostgreSQL |

- **CI**: GitHub Actions — lint, type-check, 테스트 실행.
- **CD**: main 머지 시 Vercel 자동 배포.
- **DB 마이그레이션**: `prisma migrate`로 버전 관리.
- **환경변수**: `DATABASE_URL`, `NEXTAUTH_SECRET`, `KAKAO_CLIENT_ID/SECRET`,
  `GOOGLE_CLIENT_ID/SECRET`.

## 10. 위험 요소와 대응 (Technical Risks)

| 위험 | 영향 | 대응 |
|------|------|------|
| 기존 SNS 스키마와 도메인 불일치 | 혼란 | 스키마 교체 + 마이그레이션 문서화(04) |
| 정산 분쟁(데이터 신뢰) | 핵심가치 훼손 | 단가 스냅샷 + 감사로그 + 마감 잠금 |
| 현장 통신 불량 | 입력 실패 | MVP는 사후 입력, P2에서 오프라인 캐시 |
| 50대 사용자 진입장벽 | 미사용 | UI 단순화, 소셜 로그인, 큰 버튼 |

## 11. 향후 확장 (Future Considerations)

- 멀티 협회(조직) 지원을 위해 데이터에 `orgId` 컬럼을 처음부터 둘지 검토.
- 카카오 알림톡 연동(작업 공지/리마인드).
- 모바일 앱(React Native) 또는 PWA 전환.
