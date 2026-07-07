"""API entrypoint and core routing."""

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict, Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.exceptions import RequestValidationError

from app.schemas.payloads import SensorTelemetryInput, OperationalDirectiveResponse
from app.services.routing import StadiumRoutingService
from app.agents.orchestrator import OrchestratorAgent
from app.agents.crowd_manager import CrowdManagerAgent

# Basic logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Asynchronous lifespan event to pre-load static stadium graph matrices.

    Initializes AI agent components into memory to ensure zero cold-start latency.

    Args:
        app (FastAPI): The FastAPI application instance.

    Yields:
        None: Yields control back to the application.
    """
    logger.info("Initializing stadium graph matrices and AI agents...")
    
    # 1. Pre-load routing service with the in-memory graph
    routing_service = StadiumRoutingService()
    
    # 2. Initialize reasoning and streaming agents
    orchestrator = OrchestratorAgent(routing_service=routing_service)
    crowd_manager = CrowdManagerAgent(orchestrator=orchestrator)
    
    # 3. Attach services and global state to the application
    app.state.crowd_manager = crowd_manager
    app.state.gate_capacities = {}  # In-memory fast storage of all gate capacities
    
    yield
    
    # Cleanup resources on shutdown
    logger.info("Shutting down agents and releasing HTTP resources...")
    await orchestrator.close()


app = FastAPI(
    title="FIFA Smart Stadium Engine",
    version="1.0.0",
    openapi_url="/openapi.json",  # Explicitly forces the path to remain at root
    docs_url="/docs",
    lifespan=lifespan
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Exception handler intercepting structural validation errors.

    Acts as middleware to return clean, sanitized JSON error bodies.

    Args:
        request (Request): The incoming HTTP request.
        exc (RequestValidationError): The validation exception raised.

    Returns:
        JSONResponse: A structured JSON response containing the error details.
    """
    errors = exc.errors()
    clean_errors = [
        {
            "location": " -> ".join([str(loc) for loc in error.get("loc", [])]),
            "message": error.get("msg"),
            "type": error.get("type")
        }
        for error in errors
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "error": "Payload Structural Validation Failed",
            "details": clean_errors
        }
    )


@app.get("/", response_class=HTMLResponse)
async def serve_dashboard() -> HTMLResponse:
    """Serves the main Smart Stadium telemetry dashboard UI.

    Reads the HTML template from the local file system and returns it.

    Returns:
        HTMLResponse: The raw HTML content of the dashboard.
    """
    template_path = os.path.join(os.path.dirname(__file__), "templates", "index.html")
    with open(template_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content)


@app.get("/health")
async def health_check() -> Dict[str, str]:
    """Lightweight health check endpoint returning system and token status.

    Returns:
        Dict[str, str]: A dictionary containing the system status metrics.
    """
    return {
        "status": "online",
        "system_status": "nominal",
        "token_caching": "enabled"
    }


@app.post("/api/v1/telemetry", response_model=OperationalDirectiveResponse)
async def ingest_telemetry(request: Request, telemetry: SensorTelemetryInput) -> OperationalDirectiveResponse:
    """Ingests physical sensor telemetry and tracks overall gate capacities.

    Triggers AI crowd management if capacity thresholds are exceeded.

    Args:
        request (Request): The incoming HTTP request containing application state.
        telemetry (SensorTelemetryInput): The validated telemetry payload.

    Returns:
        OperationalDirectiveResponse: The resulting operational directive from the crowd manager.
    """
    # 1. Update in-memory tracking of gate capacity dynamically
    request.app.state.gate_capacities[telemetry.gate_id] = {
        "current_crowd_count": telemetry.current_crowd_count,
        "max_capacity": telemetry.max_capacity
    }
    
    # 2. Execute the CrowdManagerAgent pipeline
    crowd_manager: CrowdManagerAgent = request.app.state.crowd_manager
    
    directive = await crowd_manager.process_telemetry(
        telemetry=telemetry,
        all_gate_capacities=request.app.state.gate_capacities
    )
    
    if directive:
        return directive
        
    # If utilization is safely under 85%, return a standard nominal response
    return OperationalDirectiveResponse(
        status="NOMINAL",
        dynamic_rerouting_strategy="Crowd levels are within safe operating limits. No action required.",
        primary_action_path=[],
        target_audience="SYSTEM"
    )
