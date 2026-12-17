"""Client for the Cube REST API: read the view metadata and run queries."""
import asyncio
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import httpx
import jwt
from dynaconf import Dynaconf
from loguru import logger
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

settings = Dynaconf(
    envvar_prefix="CUBE_MCP",
    settings_files=["settings.yaml"],
    load_dotenv=True,
)

CONTINUE_WAIT = "Continue wait"

type CellValue = str | int | float | bool | None


class CubeQueryError(Exception):
    """Cube rejected a query or did not answer in time."""


class CubeModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Member(CubeModel):
    name: str
    type: str
    title: str | None = None
    description: str | None = None


class View(CubeModel):
    name: str
    type: str = "cube"
    description: str | None = None
    measures: list[Member] = []
    dimensions: list[Member] = []


class Metadata(CubeModel):
    cubes: list[View]


class Granularity(StrEnum):
    day = "day"
    week = "week"
    month = "month"
    quarter = "quarter"
    year = "year"


class FilterOperator(StrEnum):
    equals = "equals"
    not_equals = "notEquals"
    contains = "contains"
    gt = "gt"
    gte = "gte"
    lt = "lt"
    lte = "lte"
    set = "set"
    not_set = "notSet"


class SortDirection(StrEnum):
    asc = "asc"
    desc = "desc"


class TimeDimension(CubeModel):
    dimension: str = Field(description="A time dimension, for example sales.order_date.")
    granularity: Granularity | None = Field(
        default=None, description="Group by this period. Leave empty to only filter by date_range."
    )
    date_range: str | list[str] | None = Field(
        default=None,
        description='"last 30 days", "this year", or ["2026-01-01", "2026-03-31"].',
    )


class Filter(CubeModel):
    member: str = Field(description="A dimension or measure name, for example sales.customers_country.")
    operator: FilterOperator
    values: list[str] = Field(default=[], description="Leave empty for set and notSet.")


class Order(CubeModel):
    member: str
    direction: SortDirection = SortDirection.desc


class Query(CubeModel):
    measures: list[str] = Field(default=[], description="Full names, for example sales.net_revenue.")
    dimensions: list[str] = Field(default=[], description="Full names, for example sales.products_category.")
    time_dimensions: list[TimeDimension] = []
    filters: list[Filter] = []
    order: list[Order] = []
    limit: int | None = Field(default=None, ge=1, description="Maximum rows. The server sets a default.")


class LoadResponse(BaseModel):
    error: str | None = None
    data: list[dict[str, CellValue]] = []


class QueryResult(BaseModel):
    row_count: int
    rows: list[dict[str, CellValue]]


def create_api_token() -> str:
    expires_at = datetime.now(UTC) + timedelta(seconds=settings.token_lifetime_seconds)
    return jwt.encode({"exp": expires_at}, settings.cube_api_secret, algorithm="HS256")


def build_load_payload(query: Query) -> dict[str, object]:
    payload = query.model_dump(by_alias=True, exclude_none=True, exclude={"order"})
    payload["order"] = [[sort.member, sort.direction.value] for sort in query.order]
    payload["limit"] = query.limit or settings.default_row_limit
    return {"query": payload}


async def send_to_cube(
    client: httpx.AsyncClient, method: str, path: str, payload: dict[str, object] | None = None
) -> dict[str, object]:
    try:
        response = await client.request(
            method, path, json=payload, headers={"Authorization": create_api_token()}
        )
    except httpx.HTTPError as error:
        logger.error("Cannot reach Cube at {}: {}", settings.cube_api_url, error)
        raise CubeQueryError(
            f"Cannot reach Cube at {settings.cube_api_url}. Make sure that Cube runs: {error!r}"
        ) from error
    raise_for_cube_error(response)
    return response.json()


async def fetch_views() -> list[View]:
    async with httpx.AsyncClient(
        base_url=settings.cube_api_url, timeout=settings.request_timeout_seconds
    ) as client:
        body = await send_to_cube(client, "GET", "/meta")
    metadata = Metadata.model_validate(body)
    return [entry for entry in metadata.cubes if entry.type == "view"]


async def run_query(query: Query) -> QueryResult:
    payload = build_load_payload(query)
    async with httpx.AsyncClient(
        base_url=settings.cube_api_url, timeout=settings.request_timeout_seconds
    ) as client:
        for attempt_number in range(1, settings.continue_wait_attempts + 1):
            logger.debug("Cube load attempt {}", attempt_number)
            load_response = LoadResponse.model_validate(await send_to_cube(client, "POST", "/load", payload))
            # Cube answers 200 with this error while a long query still runs. Ask again.
            if load_response.error != CONTINUE_WAIT:
                return QueryResult(row_count=len(load_response.data), rows=load_response.data)
            await asyncio.sleep(settings.continue_wait_seconds)
    logger.error("Cube did not finish the query after {} attempts", settings.continue_wait_attempts)
    raise CubeQueryError(
        f"Cube did not finish the query after {settings.continue_wait_attempts} attempts."
    )


def raise_for_cube_error(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        cube_message = response.json().get("error", response.text)
    except ValueError:
        cube_message = response.text
    logger.error("Cube {} {} failed with {}: {}", response.request.method, response.request.url, response.status_code, cube_message)
    raise CubeQueryError(f"Cube returned {response.status_code}: {cube_message}")
