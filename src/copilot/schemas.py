"""Output contract shared by all copilot routes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

RouteType = Literal[
    "PROCESS_CHANGE", "DETERMINISTIC_RULE", "POLICY_GUIDANCE", "HITL_ESCALATION"
]


class PolicyCitation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    doc_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    section: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class PolicyCopilotDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    route: RouteType
    answer: str = Field(min_length=10)
    citations: list[PolicyCitation] = Field(default_factory=list)
    missing_policy_coverage: str | None = Field(default=None, min_length=1)
    process_improvement_note: str | None = Field(default=None, min_length=1)
    requires_hitl: bool = False
    model_used: str = Field(default="deterministic-router", min_length=1)

    @model_validator(mode="after")
    def validate_route(self) -> "PolicyCopilotDecision":
        if self.route == "POLICY_GUIDANCE" and not self.citations:
            raise ValueError("POLICY_GUIDANCE requires at least one citation")
        if self.route == "HITL_ESCALATION":
            self.requires_hitl = True
            if not self.missing_policy_coverage and not self.citations:
                raise ValueError("HITL_ESCALATION requires a citation or coverage note")
        elif self.requires_hitl or self.missing_policy_coverage:
            raise ValueError("Cases requiring review must use HITL_ESCALATION")
        if self.route == "PROCESS_CHANGE" and not self.process_improvement_note:
            raise ValueError("PROCESS_CHANGE requires a process improvement note")
        return self
