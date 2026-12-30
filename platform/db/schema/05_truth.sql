-- 정답: 평가 코드만 조회 (NFR-SEC-01)

CREATE SCHEMA truth;

CREATE TABLE truth.truth_payments (
    payment_id     bigint PRIMARY KEY,
    fraud_type     text NOT NULL
        CHECK (fraud_type IN ('none', 'stolen_card', 'account_takeover', 'card_testing')),
    attack_id      bigint,
    disguise_level smallint CHECK (disguise_level IN (0, 50, 100)),
    CHECK ((fraud_type = 'none') = (attack_id IS NULL)),
    CHECK (disguise_level IS NULL OR fraud_type = 'account_takeover')
);
COMMENT ON TABLE truth.truth_payments IS '결제 정답';

CREATE TABLE truth.truth_customers (
    customer_id  bigint PRIMARY KEY,
    account_type text NOT NULL CHECK (account_type IN ('normal', 'family_shared', 'attacker'))
);
COMMENT ON TABLE truth.truth_customers IS '고객 정답';
