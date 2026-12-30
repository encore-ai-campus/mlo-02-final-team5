# DB 스키마

[통합 데이터 명세서](../../docs/specs/2026-12-29_통합_데이터_명세서.md)를 기준으로 작성한 PostgreSQL 스키마 초안(테이블 28개)입니다. 컬럼 설명은 명세서를 참고합니다.

| 스키마 | 사용 | 테이블 |
|---|---|---|
| `common` | 공통 | `customers`, `sessions`, `events`, `products` |
| `orders` | order-service | `orders`, `order_items`, `order_status_history`, `payments`, `payment_methods`, `shipping_addresses`, `chargebacks` |
| `risk` | risk-api | `devices`, `account_changes`, `decisions`, `identity_checks`, `blocklist`, `labels`, `peer_benchmarks` |
| `reco` | 추천 | `supplemental_records`, `reco_exclusions`, `reco_holds`, `consents`, `reco_candidates`, `product_popularity`, `reco_impressions`, `monthly_reports` |
| `truth` | 평가 코드 | `truth_payments`, `truth_customers` |

## 테이블 관계도

![DB 테이블 관계도](../../docs/architecture/2026-12-30_DB_테이블_관계도.png)

## 실행 (PowerShell, 저장소 루트)

빈 DB에 파일 번호 순서로 적용됩니다.

```powershell
docker run --rm --name team5-db -e POSTGRES_PASSWORD=local -p 127.0.0.1:55432:5432 -v "${PWD}/platform/db/schema:/docker-entrypoint-initdb.d:ro" postgres:17
```

## ID 시작 번호

원본, 생성, 앱 데이터의 ID가 겹치지 않도록 앱에서 발급하는 ID는 20억부터 시작합니다(명세서 1.3절). 생성기는 ID를 직접 지정하여 적재합니다.

## 중복 방지

- 앱 데이터(ID 20억 이상)는 `idempotency_key`, `source_event_id` 필수. 원본, 생성 데이터는 빈 값
- 동일 값 재수신 시 `INSERT ... ON CONFLICT DO NOTHING`으로 처리

## 외래 키 기준

- 동일 스키마의 테이블과 `common.customers`, `common.products`에 적용
- Kafka로 전달받는 ID에는 미적용. 저장 순서가 바뀌면 정상 데이터도 거부되기 때문

## 추가 예정

- 역할, 권한(GRANT): WBS 11.3
- 주문 이벤트 발행 대기(아웃박스), 감사 로그
- 판매자, 정산 계좌, 지급, 환불
