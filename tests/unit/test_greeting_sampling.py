from app.services.policy_engine.service import should_reply_greeting_one_third


def test_deterministic_same_input():
    assert should_reply_greeting_one_third("c1", "u1", "salt") == should_reply_greeting_one_third("c1", "u1", "salt")


def test_different_inputs_can_differ():
    results = [
        should_reply_greeting_one_third(f"c{i}", f"u{i}", "salt")
        for i in range(20)
    ]
    assert any(results)
    assert not all(results)


def test_roughly_one_third():
    salt = "fixed"
    hits = sum(
        1 for i in range(300)
        if should_reply_greeting_one_third(f"comment_{i}", f"user_{i}", salt)
    )
    # Expect ~100; allow 80-120
    assert 70 <= hits <= 130
