import re
from typing import Final

TENANT_CODE_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_]{1,29}$")


def validate_tenant_code(tenant_code: str) -> str:
    if not TENANT_CODE_PATTERN.fullmatch(tenant_code):
        raise ValueError(
            f"Tenant code {tenant_code!r} is not valid. Use 2 to 30 characters: lowercase letters, digits, or underscore, "
            "starting with a letter. The code becomes part of a database name."
        )
    return tenant_code


def tenant_database_name(tenant_code: str, tenant_database_prefix: str) -> str:
    return f"{tenant_database_prefix}{validate_tenant_code(tenant_code)}"
