# 데이터 모델 / ERD

> 프로젝트: 사과 과수원 협회 공동작업 관리 플랫폼 (AppleCoop)
> 문서 버전: v1.0 · 작성일: 2026-06-01

---

## 1. 개요

MVP에 필요한 도메인 엔터티와 관계를 정의한다. 기존 SNS용 Prisma 스키마
(Post/Like/Friendship)는 본 도메인으로 **교체**한다. 단, 인증 관련 모델
(Account/Session/User/VerificationToken)은 NextAuth 표준이므로 **유지·확장**한다.

## 2. 엔터티 관계 다이어그램 (텍스트 ERD)

```
 Member (조합원=User 확장)
   │ 1
   │
   ├──< TaskParticipant >── Task (공동작업)
   │        (참여신청)            │ 1
   │                            │
   ├──< Attendance >────────────┘   (출역: 참석+시간+단가스냅샷)
   │
   ├──< Notice (작성자)              공지
   │
   └──< SettlementLine >── Settlement (정산: 기간 단위 마감)

범례:  1 ──< N  (1:N)     >──<  (N:M, 중간 테이블 경유)
```

관계 요약
- Member 1 : N Task (등록자/관리자)
- Member N : M Task → `TaskParticipant` (참여 신청)
- Member N : M Task → `Attendance` (실제 출역; 단가 스냅샷 포함)
- Settlement 1 : N SettlementLine (조합원별 합산 라인)

## 3. 엔터티 정의

### 3.1 Member (조합원)
NextAuth `User`를 확장하여 사용. 핵심 추가 필드:

| 필드 | 타입 | 설명 |
|------|------|------|
| id | string (cuid) | PK |
| name | string | 이름 |
| email | string | 로그인 식별 |
| phone | string? | 연락처(최소수집, 동의) |
| orchardName | string? | 과수원 이름 |
| role | enum(ADMIN, MEMBER) | 권한 |
| status | enum(PENDING, ACTIVE, INACTIVE) | 가입 승인 상태 |
| createdAt / updatedAt | datetime | 생성/수정 |

### 3.2 Task (공동작업)
| 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| title | string | 작업명 |
| type | enum(PRUNING적과전정, THINNING적과, SPRAYING방제, HARVEST수확, ETC기타) | 작업 유형 |
| date | date | 작업 일자 |
| location | string? | 장소(과수원/지번) |
| neededWorkers | int? | 필요 인원 |
| rateType | enum(HOURLY, DAILY) | 단가 기준 |
| rateAmount | int | 단가(원) |
| status | enum(OPEN모집중, CLOSED마감, DONE완료, CANCELED취소) | 상태 |
| createdById | FK→Member | 등록 관리자 |
| createdAt / updatedAt | datetime | |

### 3.3 TaskParticipant (참여 신청)
| 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| taskId | FK→Task | |
| memberId | FK→Member | |
| createdAt | datetime | 신청 시각 |
| | | **유니크: (taskId, memberId)** — 중복 신청 방지 |

### 3.4 Attendance (출역)
실제 참석과 노동시간을 기록. **단가 스냅샷**을 저장해 과거 정산을 보호.

| 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| taskId | FK→Task | |
| memberId | FK→Member | |
| present | boolean | 참석 여부 |
| hours | decimal | 노동시간(일당이면 일수로 환산 가능) |
| rateTypeSnapshot | enum | 확정 시점 단가 기준 |
| rateAmountSnapshot | int | 확정 시점 단가 |
| confirmedById | FK→Member | 출역 확정 관리자 |
| confirmedAt | datetime | |
| | | **유니크: (taskId, memberId)** |

### 3.5 Settlement (정산) / SettlementLine (정산 라인)
| Settlement 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| periodFrom / periodTo | date | 정산 기간 |
| status | enum(DRAFT, CLOSED) | 마감 여부 |
| totalAmount | int | 합계 |
| closedById / closedAt | FK/datetime | 마감 정보 |

| SettlementLine 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| settlementId | FK→Settlement | |
| memberId | FK→Member | |
| totalHours | decimal | 기간 내 합산 시간 |
| amount | int | 금액 |

### 3.6 Notice (공지)
| 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| title / content | string | 제목/본문 |
| authorId | FK→Member | 작성자(관리자) |
| pinned | boolean | 상단 고정 |
| createdAt / updatedAt | datetime | |

### 3.7 AuditLog (감사 로그, P1)
민감 작업(정산 마감, 역할 변경, 출역 수정) 추적.

| 필드 | 타입 | 설명 |
|------|------|------|
| id | string | PK |
| actorId | FK→Member | 행위자 |
| action | string | 예: SETTLEMENT_CLOSE |
| target | string | 대상 식별자 |
| meta | json | 변경 전/후 |
| createdAt | datetime | |

## 4. Prisma 스키마 초안 (발췌)

```prisma
enum Role { ADMIN MEMBER }
enum MemberStatus { PENDING ACTIVE INACTIVE }
enum TaskType { PRUNING THINNING SPRAYING HARVEST ETC }
enum RateType { HOURLY DAILY }
enum TaskStatus { OPEN CLOSED DONE CANCELED }
enum SettlementStatus { DRAFT CLOSED }

model Member {
  id           String        @id @default(cuid())
  name         String?
  email        String?       @unique
  phone        String?
  orchardName  String?
  role         Role          @default(MEMBER)
  status       MemberStatus  @default(PENDING)
  createdAt    DateTime      @default(now())
  updatedAt    DateTime      @updatedAt

  createdTasks Task[]            @relation("TaskCreator")
  participations TaskParticipant[]
  attendances  Attendance[]
  notices      Notice[]
  @@map("members")
}

model Task {
  id            String   @id @default(cuid())
  title         String
  type          TaskType
  date          DateTime
  location      String?
  neededWorkers Int?
  rateType      RateType @default(HOURLY)
  rateAmount    Int      @default(0)
  status        TaskStatus @default(OPEN)
  createdById   String
  createdBy     Member   @relation("TaskCreator", fields: [createdById], references: [id])
  participants  TaskParticipant[]
  attendances   Attendance[]
  createdAt     DateTime @default(now())
  updatedAt     DateTime @updatedAt
  @@map("tasks")
}

model TaskParticipant {
  id        String   @id @default(cuid())
  taskId    String
  memberId  String
  task      Task     @relation(fields: [taskId], references: [id], onDelete: Cascade)
  member    Member   @relation(fields: [memberId], references: [id], onDelete: Cascade)
  createdAt DateTime @default(now())
  @@unique([taskId, memberId])
  @@map("task_participants")
}

model Attendance {
  id                 String   @id @default(cuid())
  taskId             String
  memberId           String
  present            Boolean  @default(true)
  hours              Decimal  @default(0)
  rateTypeSnapshot   RateType
  rateAmountSnapshot Int
  confirmedById      String?
  confirmedAt        DateTime @default(now())
  task               Task     @relation(fields: [taskId], references: [id], onDelete: Cascade)
  member             Member   @relation(fields: [memberId], references: [id], onDelete: Cascade)
  @@unique([taskId, memberId])
  @@map("attendances")
}

model Settlement {
  id          String   @id @default(cuid())
  periodFrom  DateTime
  periodTo    DateTime
  status      SettlementStatus @default(DRAFT)
  totalAmount Int      @default(0)
  closedAt    DateTime?
  lines       SettlementLine[]
  createdAt   DateTime @default(now())
  @@map("settlements")
}

model SettlementLine {
  id           String  @id @default(cuid())
  settlementId String
  memberId     String
  totalHours   Decimal @default(0)
  amount       Int     @default(0)
  settlement   Settlement @relation(fields: [settlementId], references: [id], onDelete: Cascade)
  @@map("settlement_lines")
}

model Notice {
  id        String   @id @default(cuid())
  title     String
  content   String
  authorId  String
  pinned    Boolean  @default(false)
  author    Member   @relation(fields: [authorId], references: [id])
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt
  @@map("notices")
}
```

## 5. 마이그레이션 메모

- 기존 `Post / Comment / Like / Friendship / Notification` 모델은 제거 또는 보관 후 신규 모델로 대체.
- NextAuth용 `Account / Session / VerificationToken`은 유지하고 `User`를 `Member`로 정렬.
- 개발은 SQLite, 운영은 PostgreSQL. `Decimal`/`enum` 호환을 위해 운영 DB 기준으로 마이그레이션 검증.
- 멀티 협회(Phase 2) 대비: 향후 `orgId`를 Member/Task/Settlement에 추가할 수 있도록 설계 여지를 둔다.
