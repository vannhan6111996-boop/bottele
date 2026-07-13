from app.services.gmpay import sign_params, verify_signature


def test_gmpay_sign_and_verify():
    secret = "test_secret"
    params = {
        "pid": "1001",
        "order_id": "DH123",
        "amount": 9.99,
        "currency": "usd",
        "token": "usdt",
        "network": "tron",
        "notify_url": "https://example.com/gmpay/webhook",
    }
    params["signature"] = sign_params(params, secret)
    assert verify_signature(params, secret)
    params["amount"] = 10.0
    assert not verify_signature(params, secret)
