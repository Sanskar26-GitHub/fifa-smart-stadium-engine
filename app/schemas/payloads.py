"""Data contracts and input sanitization."""

from enum import Enum
from pydantic import BaseModel, Field


class SeverityLevel(str, Enum):
    """Severity levels for incidents within the stadium.

    Attributes:
        LOW: Minor issues that do not require immediate attention.
        MEDIUM: Issues that require standard operational response.
        HIGH: Serious issues requiring prompt attention.
        CRITICAL: Emergency situations requiring immediate intervention.
    """
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SensorTelemetryInput(BaseModel):
    """Input payload representing telemetry data from a gate sensor.

    Attributes:
        gate_id (str): Non-empty alphanumeric gate identifier.
        current_crowd_count (int): Current number of people at the gate.
        max_capacity (int): Maximum capacity of the gate.
        sector (str): Sector of the stadium, e.g., 'North', 'South'.
    """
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
    """Input payload representing an incident report.

    Attributes:
        location_zone (str): Zone where the incident occurred.
        severity_level (SeverityLevel): Severity level of the incident.
        description (str): Description of the incident (max 500 chars).
    """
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
    """Response payload containing operational directives.

    Attributes:
        status (str): Status of the operational directive.
        dynamic_rerouting_strategy (str): Strategy for dynamic rerouting.
        primary_action_path (list[str]): List of primary action paths.
        target_audience (str): Target audience for the directive.
    """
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
