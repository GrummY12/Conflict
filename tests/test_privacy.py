from conflict_bot.privacy import anonymize, find_sensitive


def test_finds_and_anonymizes_phone() -> None:
    text = "Позвоните мне по телефону +7 (999) 123-45-67"
    assert any(item.category == "phone" for item in find_sensitive(text))
    assert "[ТЕЛЕФОН]" in anonymize(text)


def test_finds_secret() -> None:
    assert find_sensitive("api_key=super-secret")[0].category == "secret"
