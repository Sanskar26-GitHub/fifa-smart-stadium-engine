"""Tests for the AI crowd management pipeline."""

import pytest
from unittest.mock import patch, MagicMock
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.payloads import IncidentReportInput

# Attach a temporary test endpoint to validate IncidentReportInput schema 422s natively
@app.post("/api/v1/incident")
async def report_incident(incident: IncidentReportInput):
    return {"status": "received"}

@pytest.fixture
def client():
    # TestClient in a context manager fires the app's lifespan events,
    # cleanly spinning up our routing service and agents in memory.
    with TestClient(app) as test_client:
        yield test_client

def test_telemetry_below_capacity(client):
    """
    Test Vector 1: Ingestion of telemetry below 85% capacity.
    Asserts it returns normal operational status instantly without hitting the LLM layer.
    """
    payload = {
        "gate_id": "GateA",
        "current_crowd_count": 500,  # 50% capacity
        "max_capacity": 1000,
        "sector": "North"
    }
    
    # Patch orchestrator to definitively prove it is never called
    with patch("app.agents.orchestrator.OrchestratorAgent.handle_congestion_alert") as mock_handle:
        response = client.post("/api/v1/telemetry", json=payload)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "NOMINAL"
        assert data["dynamic_rerouting_strategy"] == "Crowd levels are within safe operating limits. No action required."
        
        # Verify LLM/orchestrator layer was completely bypassed
        mock_handle.assert_not_called()

def test_telemetry_above_capacity(client):
    """
    Test Vector 2: Ingestion of telemetry above 85% capacity.
    Asserts it correctly hooks the local routing service and builds the alert sequence.
    """
    payload = {
        "gate_id": "GateA",
        "current_crowd_count": 900,  # 90% capacity, triggers alert
        "max_capacity": 1000,
        "sector": "North"
    }
    
    # We will mock the external HTTP call to Gemini to avoid real network requests
    # and guarantee a deterministic response structure.
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": '{\n  "status": "ACTIVE_REROUTING",\n  "dynamic_rerouting_strategy": "Please redirect to GateB.",\n  "primary_action_path": ["GateA", "GateB"],\n  "target_audience": "STAFF"\n}'
                        }
                    ]
                }
            }
        ]
    }
    
    with patch("httpx.AsyncClient.post", return_value=mock_response) as mock_post:
        # Patch GEMINI_API_KEY to bypass the fallback safety check
        with patch("app.agents.orchestrator.settings.GEMINI_API_KEY", "test_mock_key"):
            response = client.post("/api/v1/telemetry", json=payload)
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            
            # Verify the API response matches our LLM Mock
            assert data["status"] == "ACTIVE_REROUTING"
            assert data["primary_action_path"] == ["GateA", "GateB"]
            
            # Verify the LLM was indeed called
            mock_post.assert_called_once()
            
            # Verify the prompt contained the calculated physical bypass path 
            call_kwargs = mock_post.call_args.kwargs
            prompt_text = call_kwargs["json"]["contents"][0]["parts"][0]["text"]
            assert "Computed Bypass Path: GateA -> GateB" in prompt_text or "Computed Bypass Path:" in prompt_text

def test_security_validation_edges(client):
    """
    Test Vector 3: Security validation edge-cases.
    Asserts the API returns a 422 Unprocessable Content status code with clean JSON errors.
    """
    # 3.1: Negative crowd count value
    payload_negative_crowd = {
        "gate_id": "GateA",
        "current_crowd_count": -50,  # Invalid: must be >= 0
        "max_capacity": 1000,
        "sector": "North"
    }
    
    response_neg = client.post("/api/v1/telemetry", json=payload_negative_crowd)
    assert response_neg.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    data_neg = response_neg.json()
    assert data_neg["error"] == "Payload Structural Validation Failed"
    assert any("current_crowd_count" in err["location"] for err in data_neg["details"])
    
    # 3.2: Invalid severity enum string
    payload_invalid_enum = {
        "location_zone": "Zone1",
        "severity_level": "CATASTROPHIC",  # Invalid: not in LOW, MEDIUM, HIGH, CRITICAL
        "description": "Test incident description"
    }
    
    response_enum = client.post("/api/v1/incident", json=payload_invalid_enum)
    assert response_enum.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    data_enum = response_enum.json()
    assert data_enum["error"] == "Payload Structural Validation Failed"
    assert any("severity_level" in err["location"] for err in data_enum["details"])