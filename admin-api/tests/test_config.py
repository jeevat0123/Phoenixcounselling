import base64

import pytest
from pydantic import ValidationError

from app.core.config import Settings, load_settings
from tests.conftest import TEST_KEY, SettingsFactory


def test_startup_fails_without_required_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pytest.TempPathFactory
) -> None:
    monkeypatch.chdir(str(tmp_path))  # no .env file here
    with pytest.raises(ValidationError) as error:
        load_settings()
    assert "data_keys" in str(error.value)
    assert "active_key_id" in str(error.value)


def test_defaults_are_the_safe_ones() -> None:
    settings = Settings(_env_file=None, data_keys={"k1": TEST_KEY}, active_key_id="k1")
    assert settings.environment == "production"
    assert settings.cookie_secure is True
    assert (settings.session_idle_minutes, settings.session_max_hours) == (15, 12)


def test_reads_keys_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_DATA_KEYS", f'{{"k1": "{TEST_KEY}"}}')
    monkeypatch.setenv("ADMIN_ACTIVE_KEY_ID", "k1")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.data_keys["k1"].get_secret_value() == TEST_KEY
    assert TEST_KEY not in repr(settings)


@pytest.mark.parametrize(
    "overrides",
    [
        {"data_keys": {"k1": "not base64 !!"}},
        {"data_keys": {"k1": base64.b64encode(b"too short").decode()}},
        {"data_keys": {"bad:id": TEST_KEY}, "active_key_id": "bad:id"},
        {"active_key_id": "missing"},
        {"environment": "production", "cookie_secure": False},
    ],
)
def test_rejects_unsafe_settings(
    make_settings: SettingsFactory, overrides: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        make_settings(**overrides)


def test_errors_do_not_echo_key_values(make_settings: SettingsFactory) -> None:
    secret = base64.b64encode(b"short-secret").decode()
    with pytest.raises(ValidationError) as error:
        make_settings(data_keys={"k1": secret})
    assert secret not in str(error.value)
