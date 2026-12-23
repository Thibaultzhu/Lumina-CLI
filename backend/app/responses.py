"""Output allowlists shared by OpenAPI and the response serializer."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Problem(BaseModel):
    code: str
    message: str
    retryable: bool


class ErrorResponse(BaseModel):
    error: Problem
    request_id: str


errors = {
    code: {"model": ErrorResponse, "description": desc}
    for code, desc in {
        401: "Invalid or expired credentials",
        403: "Approval or permission required",
        404: "Resource unavailable in this workspace",
        409: "Idempotency key or schema version conflict",
        413: "Request too large",
        422: "Invalid or unsupported inputs",
        429: "Rate limit or queue capacity exceeded. Observe Retry-After.",
        503: "Dependency unavailable",
    }.items()
}


class ModelInfo(BaseModel):
    id: str
    name: str
    version: str
    synced_at: datetime
    enabled: bool
    provider: str
    parameters: dict = Field(alias="schema")


class Uploaded(BaseModel):
    id: str
    width: int
    height: int
    mode: str


class AssetInfo(BaseModel):
    id: str
    width: int
    height: int
    bytes: int
    mime: str
    created_at: datetime


class Output(BaseModel):
    urls: list[str]
    url: str = Field(
        description="Signed capability URL. Treat as private until expiry."
    )
    expires: int = Field(description="Unix UTC seconds")


class PublicInput(BaseModel):
    mode: str
    model: str
    resolution: str | None
    aspect_ratio: str | None
    duration: int | None = None
    frames: int | None = None
    reference_assets: list[str]
    scenario: str
    schema_version: str | None = None
    model_parameters: dict


class Video(BaseModel):
    media: str
    id: str
    model: str
    mode: Literal["mock", "lumina"]
    model_schema_version: str
    status: Literal[
        "queued",
        "preparing",
        "submitting",
        "running",
        "downloading",
        "succeeded",
        "failed",
        "submission_unknown",
        "review",
        "download_retry",
        "download_failed",
    ]
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    retry_count: int
    request_id: str
    output: Output | None
    error: Problem | None
    request_payload: PublicInput


class Event(BaseModel):
    status: str
    reason: str | None
    created_at: datetime


class Detail(Video):
    events: list[Event]


class Listings(BaseModel):
    items: list[Video]
    page: int
    more: bool


class Usage(BaseModel):
    mode: str
    total: int
    active: int
    attention: int
    queued: int
    succeeded: int
    failed: int
    seconds: float | None
    requests: int
    series: list[dict]
    by_key: list[dict]
