"""Threshold checking and streaming agent."""

from typing import Any
from app.schemas.payloads import SensorTelemetryInput, OperationalDirectiveResponse
from app.agents.orchestrator import OrchestratorAgent

class CrowdManagerAgent:
    """
    Agent responsible for ingesting crowd telemetry and determining 
    if an operational threshold has been breached.
    """
    def __init__(self, orchestrator: OrchestratorAgent):
        self.orchestrator = orchestrator

    async def process_telemetry(self, telemetry: SensorTelemetryInput, all_gate_capacities: dict[str, Any]) -> OperationalDirectiveResponse | None:
        """
        Parses SensorTelemetryInput.
        If utilization > 85%, flags an alert state and triggers the OrchestratorAgent.
        Returns the generated directive if an alert was triggered, otherwise None.
        """
        # Calculate utilization ratio. 
        # max_capacity > 0 is already strictly enforced by the Pydantic schema, 
        # so division by zero is safely avoided.
        utilization = telemetry.current_crowd_count / telemetry.max_capacity

        if utilization > 0.85:
            # Threshold exceeded (85% utilization): flag alert and trigger orchestrator
            return await self.orchestrator.handle_congestion_alert(
                telemetry=telemetry, 
                all_gate_capacities=all_gate_capacities
            )
            
        # No alert triggered
        return None
