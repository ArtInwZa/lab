import pytest

from humanica_pipeline.tenants import tenant_database_name, validate_tenant_code


@pytest.mark.parametrize("tenant_code", ["acme", "globex_th", "t1"])
def test_valid_codes_pass(tenant_code: str) -> None:
    assert validate_tenant_code(tenant_code) == tenant_code


@pytest.mark.parametrize("tenant_code", ["", "a", "Acme", "1acme", "acme-th", "acme; DROP DATABASE platform"])
def test_invalid_codes_fail(tenant_code: str) -> None:
    with pytest.raises(ValueError, match="not valid"):
        validate_tenant_code(tenant_code)


def test_database_name_uses_the_prefix() -> None:
    assert tenant_database_name("acme", "tenant_") == "tenant_acme"
