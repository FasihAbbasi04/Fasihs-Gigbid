"""Request and response models for the API (the OpenAPI schema the TS client is generated from)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from agent.handoffs import ApprovalDecision

__all__ = [
    "ApprovalDecision",
    "JobRequest",
    "LoginRequest",
    "MarketplaceToggle",
    "MessageRequest",
    "PipelineStatusUpdate",
    "PortfolioItemIn",
    "RegisterRequest",
    "RunSnapshot",
    "SettingsUpdate",
    "StartBidRequest",
    "TokenResponse",
]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class RegisterRequest(LoginRequest):
    display_name: str | None = Field(default=None, max_length=80)


class TokenResponse(BaseModel):
    token: str
    user: dict[str, Any]


class JobRequest(BaseModel):
    job: dict[str, Any]
    freelancer_profile: dict[str, Any] | None = None
    evidence: list[dict[str, Any]] | None = None
    client_history: dict[str, Any] = Field(default_factory=dict)


class StartBidRequest(BaseModel):
    job_id: str | None = None
    job: dict[str, Any] | None = None


class MessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    job_id: str | None = None


class SettingsUpdate(BaseModel):
    persona_id: str | None = None
    autonomy: Literal["suggest", "auto_skip_low_fit"] | None = None
    weekly_connects_budget: int | None = Field(default=None, ge=0, le=1000)
    hourly_rate_floor: float | None = Field(default=None, ge=0)
    minimum_project_budget: float | None = Field(default=None, ge=0)
    saved_searches: list[dict[str, Any]] | None = None
    marketplace: Literal["gigsim", "upwork_live"] | None = None
    onboarded: bool | None = None


class PortfolioItemIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    summary: str = Field(min_length=10, max_length=4000)
    skills: list[str] = Field(default_factory=list, max_length=30)
    type: Literal["case_study", "repo", "review", "proposal", "cv"] = "case_study"
    outcome: str | None = None


class PipelineStatusUpdate(BaseModel):
    status: Literal["viewed", "replied", "interview", "hired", "lost", "ignored"]


class MarketplaceToggle(BaseModel):
    available: bool


class RunSnapshot(BaseModel):
    thread_id: str
    kind: str
    status: str
    values: dict[str, Any]
    next: list[str]
    interrupt: dict[str, Any] | None = None
