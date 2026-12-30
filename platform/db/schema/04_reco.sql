-- 상품 추천 (reco-api, 추천 배치)
-- 주문, 방문, 판매자 ID는 Kafka로 전달받으므로 외래 키 미적용

CREATE SCHEMA reco;

CREATE TABLE reco.supplemental_records (
    target_type text CHECK (target_type IN ('order', 'event')),
    target_id   bigint,
    PRIMARY KEY (target_type, target_id)
);
COMMENT ON TABLE reco.supplemental_records IS '보충 기록 목록. 추천 학습, 평가에서 제외';

CREATE TABLE reco.reco_exclusions (
    source_event_id text,
    target_type     text CHECK (target_type IN ('order', 'session', 'seller')),
    scope           text CHECK (scope IN ('training', 'exposure', 'aggregation')),
    target_id       text,
    action          text NOT NULL CHECK (action IN ('exclude', 'downweight', 'restore')),
    is_correction   boolean NOT NULL,
    effective_at    timestamptz NOT NULL,
    PRIMARY KEY (source_event_id, target_type, target_id, scope)
);
CREATE INDEX ON reco.reco_exclusions (target_type, target_id, effective_at);
COMMENT ON TABLE reco.reco_exclusions IS '추천 제외, 정정. 위험 점수, 판정 사유는 저장 금지';

CREATE TABLE reco.reco_holds (
    target_type     text CHECK (target_type IN ('order', 'session')),
    target_id       text,
    source_event_id text NOT NULL,
    held_at         timestamptz NOT NULL,
    PRIMARY KEY (target_type, target_id)
);
COMMENT ON TABLE reco.reco_holds IS '추천 보류. 보류 해제 시 행 삭제';

CREATE TABLE reco.consents (
    customer_id   bigint REFERENCES common.customers,
    changed_at    timestamptz,
    consent_state text NOT NULL CHECK (consent_state IN ('granted', 'withdrawn')),
    PRIMARY KEY (customer_id, changed_at)
);
COMMENT ON TABLE reco.consents IS '맞춤 추천 동의 기록. 최신 행이 현재 상태';

CREATE TABLE reco.reco_candidates (
    model_version     text,
    relation_type     text CHECK (relation_type IN ('co_view', 'co_purchase')),
    seed_product_id   bigint REFERENCES common.products,
    target_product_id bigint REFERENCES common.products,
    score             double precision NOT NULL,
    as_of             timestamptz NOT NULL,
    PRIMARY KEY (model_version, relation_type, seed_product_id, target_product_id),
    CHECK (seed_product_id <> target_product_id)
);
COMMENT ON TABLE reco.reco_candidates IS '함께 본 상품, 함께 산 상품';

CREATE TABLE reco.product_popularity (
    product_id            bigint REFERENCES common.products,
    window_start          timestamptz,
    window_end            timestamptz,
    confirmed_order_count bigint NOT NULL CHECK (confirmed_order_count >= 0),
    computed_at           timestamptz NOT NULL,
    PRIMARY KEY (product_id, window_start, window_end),
    CHECK (window_end > window_start)
);
CREATE INDEX ON reco.product_popularity (window_end, confirmed_order_count DESC);
COMMENT ON TABLE reco.product_popularity IS '인기 상품';

CREATE TABLE reco.reco_impressions (
    request_id    uuid,
    position      smallint,
    session_id    text NOT NULL,
    product_id    bigint NOT NULL REFERENCES common.products,
    surface       text NOT NULL CHECK (surface IN ('home', 'product', 'cart')),
    reco_type     text NOT NULL CHECK (reco_type IN ('popularity', 'co_view', 'co_purchase')),
    model_version text NOT NULL,
    shown_at      timestamptz NOT NULL,
    clicked_at    timestamptz,
    PRIMARY KEY (request_id, position)
);
CREATE INDEX ON reco.reco_impressions (session_id);
CREATE INDEX ON reco.reco_impressions (shown_at);
COMMENT ON TABLE reco.reco_impressions IS '추천 노출, 클릭';

CREATE TABLE reco.monthly_reports (
    customer_id        bigint REFERENCES common.customers,
    report_month       date CHECK (extract(day FROM report_month) = 1),
    version            integer CHECK (version >= 1),
    report_category    text CHECK (report_category IN ('clothing', 'shoes', 'bags', 'accessories')),
    confirmed_amount   numeric(12, 2) NOT NULL CHECK (confirmed_amount >= 0),
    unconfirmed_count  integer NOT NULL CHECK (unconfirmed_count >= 0),
    unconfirmed_amount numeric(12, 2) NOT NULL CHECK (unconfirmed_amount >= 0),
    created_at         timestamptz NOT NULL,
    PRIMARY KEY (customer_id, report_month, version, report_category)
);
COMMENT ON TABLE reco.monthly_reports IS '월간 소비 리포트. 금액 변경 시 새 버전으로 발행';
