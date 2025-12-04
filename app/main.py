import logging
import time
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from transformers import pipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="ML Inference API", version="1.0.0")

# Global variable to store the model
sentiment_analyzer = None
model_loaded = False


class PredictRequest(BaseModel):
    text: str

    class Config:
        json_schema_extra = {
            "example": {
                "text": "This product is amazing!"
            }
        }


class PredictResponse(BaseModel):
    label: str
    score: float
    processing_time_ms: float


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    timestamp: str


@app.on_event("startup")
async def startup_event():
    """Load the ML model on application startup."""
    global sentiment_analyzer, model_loaded
    try:
        logger.info("Loading sentiment analysis model...")
        sentiment_analyzer = pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english"
        )
        model_loaded = True
        logger.info("Model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        model_loaded = False
        raise


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    logger.info("Health check requested")
    return HealthResponse(
        status="healthy" if model_loaded else "unhealthy",
        model_loaded=model_loaded,
        timestamp=datetime.utcnow().isoformat() + "Z"
    )


@app.post("/predict", response_model=PredictResponse)
async def predict(request: PredictRequest):
    """Sentiment analysis prediction endpoint."""
    start_time = time.time()

    logger.info(f"Prediction request received: text='{request.text[:50]}...'")

    if not model_loaded:
        logger.error("Model not loaded")
        raise HTTPException(status_code=503, detail="Model not loaded")

    try:
        # Perform inference
        result = sentiment_analyzer(request.text)[0]

        processing_time_ms = (time.time() - start_time) * 1000

        response = PredictResponse(
            label=result["label"],
            score=result["score"],
            processing_time_ms=processing_time_ms
        )

        logger.info(f"Prediction completed: label={response.label}, score={response.score:.4f}, time={processing_time_ms:.2f}ms")

        return response

    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Inference error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
