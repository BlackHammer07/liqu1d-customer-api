from app.config import Settings


def test_cors_origin_list_trims_and_discards_empty_values() -> None:
    settings = Settings(cors_origins=" http://a.com , ,http://b.com")

    assert settings.cors_origin_list == ["http://a.com", "http://b.com"]
