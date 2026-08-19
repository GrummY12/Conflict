from conflict_bot.safety import check_danger, check_response


def test_danger_stops_normal_negotiation() -> None:
    result = check_danger("Он угрожает меня убить")
    assert result.dangerous
    assert result.categories


def test_response_risks() -> None:
    assert "угрозы" in check_response("Пожалеешь, если не ответишь")
