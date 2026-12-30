def test_live_and_ready_without_database(make_client):
    client = make_client()
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ok"}


def test_ready_returns_503_without_leaking_connection_info(make_client, read_logs, closed_port):
    url = f"postgresql+psycopg://dbuser:s3cretpw@127.0.0.1:{closed_port}/appdb"
    client = make_client(database_url=url, db_connect_timeout=2)

    assert client.get("/health/live").status_code == 200
    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "not_ready"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    out, logs = read_logs()
    for text in (response.text, out):
        for secret in ("s3cretpw", "dbuser", "appdb", str(closed_port), "OperationalError("):
            assert secret not in text
    assert any(log.get("extra", {}).get("error_type") == "OperationalError" for log in logs)
