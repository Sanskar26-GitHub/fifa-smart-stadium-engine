"""Threshold checking and streaming agent."""

from typing import Any, Dict, Optional
from app.schemas.payloads import SensorTelemetryInput, OperationalDirectiveResponse
from app.agents.orchestrator import OrchestratorAgent


class CrowdManagerAgent:
    """Agent responsible for ingesting crowd telemetry and monitoring thresholds.

    This agent receives telemetry data and determines whether an operational
    threshold (such as high capacity utilization) has been breached, triggering
    an alert state if necessary.

    Attributes:
        orchestrator (OrchestratorAgent): The orchestrator agent to trigger on alerts.
    """

    def __init__(self, orchestrator: OrchestratorAgent) -> None:
        """Initializes the CrowdManagerAgent.

        Args:
            orchestrator (OrchestratorAgent): The orchestrator instance for handling alerts.
        """
        self.orchestrator = orchestrator

    async def process_telemetry(self, telemetry: SensorTelemetryInput, all_gate_capacities: Dict[str, Any]) -> Optional[OperationalDirectiveResponse]:
        """Parses telemetry input and evaluates against operational thresholds.

        If utilization > 85%, it flags an alert state and triggers the OrchestratorAgent.

        Args:
            telemetry (SensorTelemetryInput): The current telemetry data for a gate.
            all_gate_capacities (Dict[str, Any]): Dictionary of all current gate capacities.

        Returns:
            Optional[OperationalDirectiveResponse]: The generated directive if an alert 
                was triggered, otherwise None.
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
