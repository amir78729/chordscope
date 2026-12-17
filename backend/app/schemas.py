"""Typed separation boundary schemas and validation helpers."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.separation.protocol import METHOD_IDS, STAGES, is_valid_stem_id

StemStatus = Literal["unavailable", "idle", "processing", "ready", "failed"]


class ErrorDetail(BaseModel):
    code: str
    message: str


class SeparationMethod(BaseModel):
    id: Literal["dsp", "htdemucs"]
    label: str
    availability: Literal["available", "unavailable"]
    reason: ErrorDetail | None = None
    separator_version: str
    sample_rate: int
    max_duration_seconds: int = 600
    settings: dict[str, Any] = Field(default_factory=dict)


class StemFile(BaseModel):
    id: str
    label: str
    file: str
    url: str

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not is_valid_stem_id(value):
            raise ValueError("Invalid stem id")
        return value

    @field_validator("file")
    @classmethod
    def validate_file(cls, value: str) -> str:
        if value != f"{value.removesuffix('.wav')}.wav" or "/" in value or "\\" in value:
            raise ValueError("Invalid stem filename")
        return value


class StemSetSummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    set_id: str
    method_id: Literal["dsp", "htdemucs"]
    label: str
    separator_version: str
    created_at: str | None
    sample_rate: int | None
    channels: int | None
    frames: int | None
    provenance_verified: bool
    stems: list[StemFile]
    metrics: dict[str, Any] | None = None


class StemState(BaseModel):
    status: StemStatus
    progress: float | None = None
    stage: Literal["validating", "decoding", "separating", "writing", "verifying"] | None = None
    stems: list[StemFile] = Field(default_factory=list)
    error: str | None = None
    error_code: str | None = None
    separator_version: str | None = None
    sample_rate: int | None = None
    created_at: str | None = None
    method_id: Literal["dsp", "htdemucs"] = "dsp"
    run_id: str | None = None
    set_id: str | None = None
    provenance_verified: bool = False
    available_sets: list[StemSetSummary] = Field(default_factory=list)


def validate_method(method_id: str) -> str:
    if method_id not in METHOD_IDS:
        raise ValueError("Unknown separation method")
    return method_id


def validate_stage(stage: str | None) -> str | None:
    if stage is not None and stage not in STAGES:
        raise ValueError("Invalid separation stage")
    return stage
