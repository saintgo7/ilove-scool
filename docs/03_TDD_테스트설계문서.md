# TDD — 테스트 설계 문서 (Test Design / Test-Driven Development Plan)

> 프로젝트: 사과 과수원 협회 공동작업 관리 플랫폼 (AppleCoop)
> 문서 버전: v1.0 · 작성일: 2026-06-01

---

## 1. 문서 목적

PRD/TRD에서 정의한 기능이 **올바르게 동작하는지 어떻게 검증할지**를 정의한다.
또한 핵심 로직(특히 정산)은 **TDD(테스트 우선 개발)** 방식으로 구현한다.

## 2. 테스트 전략 개요

테스트 피라미드를 따른다. (아래로 갈수록 많고 빠름)

```
        ▲  E2E (소수, 핵심 흐름)         ← Playwright
       ╱ ╲
      ╱   ╲  통합/API 테스트 (중간)       ← Jest + Supertest (API Route)
     ╱─────╲
    ╱       ╲ 단위 테스트 (다수, 빠름)     ← Jest (정산/권한 등 순수 로직)
   ─────────
```

| 레벨 | 도구 | 대상 | 비중 |
|------|------|------|------|
| 단위 (Unit) | Jest | 정산 계산, 권한 헬퍼, 유효성 검증 | 60% |
| 통합 (Integration) | Jest + 테스트 DB | API Route + Prisma | 30% |
| E2E | Playwright | 로그인→작업→출역→정산 핵심 흐름 | 10% |

## 3. TDD 적용 원칙 (Red → Green → Refactor)

핵심 비즈니스 로직(`lib/settlement.js`, 권한 검증)은 다음 사이클로 개발한다.

1. **Red**: 실패하는 테스트를 먼저 작성한다 (요구사항을 테스트로 표현).
2. **Green**: 테스트를 통과하는 최소 코드를 작성한다.
3. **Refactor**: 테스트가 통과하는 상태를 유지하며 코드를 정리한다.

> UI/화면 등 변동이 잦은 부분은 TDD를 강제하지 않고, 핵심 로직과 계약(API)에 집중한다.

### 3.1 예시: 정산 계산 함수 TDD

**1) Red — 테스트 먼저 작성** (`lib/__tests__/settlement.test.js`)
```js
import { calcSettlement } from '../settlement';

describe('calcSettlement', () => {
  it('시간당 단가로 조합원별 금액을 합산한다', () => {
    const attendances = [
      { memberId: 'm1', hours: 8, rate: 15000 },
      { memberId: 'm1', hours: 4, rate: 15000 },
      { memberId: 'm2', hours: 5, rate: 15000 },
    ];
    const result = calcSettlement(attendances);
    expect(result.rows).toEqual([
      { memberId: 'm1', totalHours: 12, amount: 180000 },
      { memberId: 'm2', totalHours: 5,  amount: 75000  },
    ]);
    expect(result.totalAmount).toBe(255000);
  });

  it('출역 기록이 없으면 빈 결과와 0원을 반환한다', () => {
    expect(calcSettlement([])).toEqual({ rows: [], totalAmount: 0 });
  });
});
```

**2) Green — 최소 구현**
```js
export function calcSettlement(attendances) {
  const map = new Map();
  for (const a of attendances) {
    const cur = map.get(a.memberId) ?? { memberId: a.memberId, totalHours: 0, amount: 0 };
    cur.totalHours += a.hours;
    cur.amount += a.hours * a.rate;
    map.set(a.memberId, cur);
  }
  const rows = [...map.values()];
  return { rows, totalAmount: rows.reduce((s, r) => s + r.amount, 0) };
}
```

**3) Refactor** — 단가 스냅샷/일당 모드 추가 시 테스트를 먼저 늘리고 구현을 확장한다.

## 4. 테스트 케이스 매트릭스 (요구사항 → 테스트)

PRD의 기능 요구사항(FR)을 테스트로 추적한다.

| FR ID | 테스트 ID | 시나리오 | 레벨 | 기대 결과 |
|-------|-----------|----------|------|-----------|
| FR-AUTH-02 | TC-AUTH-01 | 신규 가입자는 PENDING 상태 | 통합 | 승인 전 활동 차단 |
| FR-AUTH-02 | TC-AUTH-02 | 관리자가 승인하면 ACTIVE | 통합 | 작업 참여 가능 |
| FR-AUTH-03 | TC-AUTH-03 | 일반 조합원이 작업 등록 시도 | 통합 | 403 거부 |
| FR-TASK-01 | TC-TASK-01 | 관리자가 작업 등록 | 통합 | 201, 목록에 노출 |
| FR-TASK-03 | TC-TASK-02 | 조합원 참여 신청 | 통합 | 참여자 명단에 추가 |
| FR-TASK-03 | TC-TASK-03 | 같은 작업에 중복 신청 | 통합 | 멱등/중복 방지 |
| FR-TASK-03 | TC-TASK-04 | 참여 취소 후 명단에서 제거 | 통합 | 명단에서 사라짐 |
| FR-ATT-01 | TC-ATT-01 | 출역 확정(시간 입력) | 통합 | 출역 레코드 생성, 단가 스냅샷 저장 |
| FR-ATT-02 | TC-ATT-02 | 내 출역 내역 조회 | 통합 | 본인 것만 반환 |
| FR-SET-01 | TC-SET-01 | 기간 정산 집계 | 단위 | 조합원별 합산 정확 |
| FR-SET-01 | TC-SET-02 | 빈 기간 정산 | 단위 | 0원 반환 |
| FR-SET-04 | TC-SET-03 | 마감된 정산 수정 시도 | 통합 | 거부, 이력 보존 |
| FR-NOTI-01 | TC-NOTI-01 | 관리자 공지 작성→노출 | 통합 | 목록 최상단 노출 |
| 핵심흐름 | TC-E2E-01 | 로그인→작업등록→참여→출역→정산 | E2E | 정산 금액 화면 표시 |

## 5. 단위 테스트 상세 대상

| 모듈 | 함수/책임 | 경계 케이스 |
|------|-----------|-------------|
| `lib/settlement.js` | 정산 합산, 일당/시급 모드 | 0건, 음수 차단, 반올림 |
| `lib/auth.js` | `requireRole`, 상태 검증 | PENDING, 비로그인, 잘못된 역할 |
| 입력 유효성 | 작업 날짜/필요인원 검증 | 과거 날짜, 음수 인원 |

## 6. 통합(API) 테스트 방침

- **테스트 DB**: SQLite 인메모리 또는 별도 테스트 PostgreSQL. 각 테스트 전 초기화.
- **시드 데이터**: 관리자 1, 조합원 2, 작업 1을 기본 픽스처로 준비.
- **인증 모킹**: NextAuth 세션을 모킹하여 역할별로 요청.
- **검증 포인트**: 상태코드, 응답 스키마, DB 부수효과(레코드 생성/변경).

## 7. E2E 테스트 (핵심 흐름)

도구: **Playwright**. 실제 브라우저에서 핵심 1~2개 흐름만 자동화한다.

- TC-E2E-01: 관리자가 작업을 등록하고 → 조합원이 참여하고 → 관리자가 출역을 확정하고
  → 정산 화면에서 금액이 맞게 표시되는지 확인.
- 모바일 뷰포트(예: iPhone)에서도 핵심 화면이 깨지지 않는지 스냅샷 확인.

## 8. 테스트 데이터 & 픽스처

```
fixtures/
  members.json     # 관리자/조합원 샘플
  tasks.json       # 작업 샘플(적과/방제/수확)
  attendances.json # 출역 샘플(시간 다양)
```
- 시간/단가는 정산 계산이 검증 가능하도록 **딱 떨어지지 않는 값**도 포함(반올림 검증).

## 9. 커버리지 목표 & 게이트

| 항목 | 목표 |
|------|------|
| 핵심 로직(`lib/settlement`, `lib/auth`) 라인 커버리지 | ≥ 90% |
| 전체 라인 커버리지 | ≥ 70% |
| P0 기능 요구사항당 테스트 | 최소 1개 (위 매트릭스로 추적) |

- **CI 게이트**: PR에서 lint + type-check + 단위/통합 테스트가 모두 통과해야 머지 가능.
- E2E는 main 머지 시 또는 야간(nightly) 실행.

## 10. CI 파이프라인 (GitHub Actions)

```yaml
# .github/workflows/test.yml (개요)
on: [pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 20 }
      - run: npm ci
      - run: npx prisma generate
      - run: npm run lint
      - run: npm run typecheck   # (TS 전환 후)
      - run: npm test -- --coverage
```

## 11. 수동 테스트 / UAT 체크리스트

배포 전 협회 총무·조합원 대표가 직접 확인:

- [ ] 카카오 로그인 → 가입 → 관리자 승인 → 활동 가능
- [ ] 작업 등록 후 달력/목록에 보임
- [ ] 참여 신청/취소가 명단에 즉시 반영
- [ ] 출역 확정 후 내 출역 내역에 노출
- [ ] 월 정산 금액이 손계산과 일치
- [ ] 정산 마감 후 수정 불가
- [ ] 모바일에서 글씨/버튼이 충분히 큼

## 12. 결함 관리

- 버그는 GitHub Issues로 관리하고, 재현 절차·기대/실제 결과·심각도(P0~P3)를 기록한다.
- 회귀 방지를 위해 수정한 버그는 **재현 테스트를 추가**한 뒤 닫는다.
