"""Data contracts and input sanitization."""

from enum import Enum
from pydantic import BaseModel, Field


class SeverityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SensorTelemetryInput(BaseModel):
    gate_id: str = Field(
        ..., 
        min_length=1, 
        pattern=r'^[a-zA-Z0-9]+$',
        description="Non-empty alphanumeric gate identifier"
    )
    current_crowd_count: int = Field(
        ..., 
        ge=0,
        description="Current number of people at the gate"
    )
    max_capacity: int = Field(
        ..., 
        gt=0,
        description="Maximum capacity of the gate"
    )
    sector: str = Field(
        ...,
        description="Sector of the stadium, e.g., 'North', 'South'"
    )


class IncidentReportInput(BaseModel):
    location_zone: str = Field(
        ...,
        description="Zone where the incident occurred"
    )
    severity_level: SeverityLevel = Field(
        ...,
        description="Severity level of the incident"
    )
    description: str = Field(
        ..., 
        max_length=500,
        description="Description of the incident (max 500 chars)"
    )


class OperationalDirectiveResponse(BaseModel):
    status: str = Field(
        ...,
        description="Status of the operational directive"
    )
    dynamic_rerouting_strategy: str = Field(
        ...,
        description="Strategy for dynamic rerouting"
    )
    primary_action_path: list[str] = Field(
        ...,
        description="List of primary action paths"
    )
    target_audience: str = Field(
        ...,
        description="Target audience for the directive"
    )
