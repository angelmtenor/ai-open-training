"""prediction: one endpoint, `POST /predict`. Stateless: everything it needs comes in the request.

The model is loaded once, at startup. Without a model the service is alive but not ready: it
answers 503, and crm-api falls back to the rule-based health score.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from servicekit import RequestIdMiddleware

from prediction_service import __version__
from prediction_service.config import Settings, get_settings
from prediction_service.drift import THRESHOLD, DriftMonitor, activate
from prediction_service.model import ChurnModel, CustomerFeatures, Prediction

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app; the model is loaded when the app starts."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        app.state.model = None
        if settings.model_path.exists():
            app.state.model = ChurnModel(settings.model_path)
            logger.info("model %s loaded from %s", app.state.model.version, settings.model_path)
        else:
            logger.warning("no model at %s: run the training job (make train)", settings.model_path)
        app.state.drift = DriftMonitor.load(settings.reference_path)
        activate(app.state.drift)
        yield

    app = FastAPI(title="prediction", version=__version__, summary="Churn risk with SHAP reasons.", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/healthz", tags=["probes"])
    def healthz() -> dict[str, str]:
        """Liveness: the process answers."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["probes"], responses={503: {"description": "No model loaded"}})
    def readyz() -> JSONResponse:
        """Readiness: a model is loaded."""
        model = app.state.model
        if model is None:
            body = {"status": "not ready", "reason": "no model: run the training job"}
            return JSONResponse(body, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        return JSONResponse({"status": "ready", "model_version": model.version})

    @app.post("/predict", tags=["model"], responses={503: {"description": "No model loaded"}})
    def predict(customer: CustomerFeatures) -> Prediction:
        """Churn risk for one customer, with the features that raised it the most."""
        if app.state.model is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "no model loaded")
        result = app.state.model.predict(customer)
        if app.state.drift:
            app.state.drift.observe(customer.model_dump())
        logger.info("%s: %.0f%% (%s)", customer.customer_id, 100 * result.churn_probability, result.level)
        return result

    @app.get("/drift", tags=["model"])
    def drift() -> dict:
        """Population Stability Index of key features: recent requests vs the training data (module 14)."""
        monitor = app.state.drift
        if monitor is None:
            return {"status": "no reference: retrain the model to enable drift monitoring"}
        values = monitor.psi()
        return {
            "window": max(len(v) for v in monitor.values.values()),
            "threshold": THRESHOLD,
            "psi": values,
            "drifting": [f for f, v in values.items() if v is not None and v > THRESHOLD],
        }

    return app
