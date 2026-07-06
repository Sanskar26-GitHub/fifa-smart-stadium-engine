"""Core reasoning agent."""

import json
import logging
import httpx
from typing import Any

from app.core.config import settings
from app.services.routing import StadiumRoutingService
from app.schemas.payloads import OperationalDirectiveResponse, SensorTelemetryInput

logger = logging.getLogger(__name__)

class OrchestratorAgent:
    """
    Agent responsible for coordinating routing bypasses and generating 
    LLM-powered operational directives.
    """
    def __init__(self, routing_service: StadiumRoutingService):
        self.routing_service = routing_service
        # Use an async HTTP client with a strict 5-second timeout
        self.http_client = httpx.AsyncClient(timeout=5.0)

    async def close(self):
        """Cleanup HTTP client resources."""
        await self.http_client.aclose()

    async def handle_congestion_alert(self, telemetry: SensorTelemetryInput, all_gate_capacities: dict[str, Any]) -> OperationalDirectiveResponse:
        """
        Handles an alert state by calculating a bypass path and generating 
        an operational directive via LLM or fallback.
        """
        # 1. Compute deterministic physical bypass path via StadiumRoutingService
        try:
            alternate_path = await self.routing_service.calculate_optimal_evacuation_path(
                congested_gate=telemetry.gate_id,
                current_gate_capacities=all_gate_capacities
            )
        except Exception as e:
            logger.error(f"Routing calculation failed: {e}")
            alternate_path = [] # Fallback to no path
            
        # 2. Construct prompt for the LLM
        prompt = (
            "You are an expert stadium operations AI. Generate a crisp, structured operational directive "
            "for on-ground staff to handle crowd congestion.\n"
            f"Congested Gate: {telemetry.gate_id}\n"
            f"Current Crowd: {telemetry.current_crowd_count} / {telemetry.max_capacity} (Sector: {telemetry.sector})\n"
            f"Computed Bypass Path: {' -> '.join(alternate_path) if alternate_path else 'None available'}\n\n"
            "Respond ONLY with a JSON object matching exactly this schema:\n"
            "{\n"
            '  "status": "string (e.g., ACTIVE_REROUTING)",\n'
            '  "dynamic_rerouting_strategy": "string (broadcast announcement text)",\n'
            '  "primary_action_path": ["list", "of", "strings"],\n'
            '  "target_audience": "string (e.g., ON_GROUND_STAFF)"\n'
            "}\n"
        )

        return await self._generate_llm_directive(prompt, alternate_path)

    async def _generate_llm_directive(self, prompt: str, alternate_path: list[str]) -> OperationalDirectiveResponse:
        if not settings.GEMINI_API_KEY:
            logger.warning("No GEMINI_API_KEY configured. Using fallback directive.")
            return self._get_fallback_directive(alternate_path)

        # Using gemini-1.5-flash for speed and reliability, though other models can be specified
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
        
        # Enforce JSON output for reliable parsing
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "response_mime_type": "application/json"
            }
        }
        
        try:
            response = await self.http_client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            
            # Extract generated JSON text
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            
            # Validate and return via strict Pydantic model
            return OperationalDirectiveResponse(**parsed)
            
        except httpx.TimeoutException:
            logger.error("LLM API request timed out after 5.0 seconds.")
        except Exception as e:
            logger.error(f"LLM API request failed: {e}")
            
        # Graceful degradation on failure
        return self._get_fallback_directive(alternate_path)

    def _get_fallback_directive(self, alternate_path: list[str]) -> OperationalDirectiveResponse:
        """Safe pre-configured routing directive text if LLM connection fails."""
        if alternate_path:
            path_str = " -> ".join(alternate_path)
            strategy = f"Attention staff: Congestion detected. Redirect incoming crowd via {path_str}."
        else:
            strategy = "Attention staff: Congestion detected. Hold crowd advance and await instructions."

        return OperationalDirectiveResponse(
            status="FALLBACK_ACTIVE",
            dynamic_rerouting_strategy=strategy,
            primary_action_path=alternate_path,
            target_audience="ON_GROUND_STAFF"
        )
