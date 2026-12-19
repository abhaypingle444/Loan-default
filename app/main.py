"""FastAPI service for the loan default model.

Loads model_output/model.joblib (written by the model-comparison skill), or the
file named by MODEL_PATH, and serves:
  GET  /                    web form (app/static/index.html)
  GET  /health              liveness and model status
  GET  /api/model-info      model name, threshold, input fields
  POST /api/predict         one applicant
  POST /api/predict/batch   up to 1000 applicants
"""

import os
from pathlib import Path
from typing import List

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get("MODEL_PATH")
    or next(
        (p for p in (ROOT / "model" / "model.joblib", ROOT.parent / "model_output" / "model.joblib") if p.is_file()),
        ROOT / "model" / "model.joblib",
    )
)

EDUCATION = {
    1: "Did not complete high school",
    2: "High school",
    3: "Some college",
    4: "College degree",
    5: "Postgraduate",
}


class Applicant(BaseModel):
    age: int = Field(..., ge=18, le=100, description="Age in years")
    ed: int = Field(..., ge=1, le=5, description="Education level, 1-5")
    employ: int = Field(..., ge=0, le=70, description="Years with current employer")
    address: int = Field(..., ge=0, le=80, description="Years at current address")
    income: float = Field(..., gt=0, le=10000, description="Household income, thousands")
    debtinc: float = Field(..., ge=0, le=100, description="Debt to income ratio, percent")
    creddebt: float = Field(..., ge=0, le=1000, description="Credit card debt, thousands")
    othdebt: float = Field(..., ge=0, le=1000, description="Other debt, thousands")

    @model_validator(mode="after")
    def consistent(self):
        if self.age - self.employ < 16:
            raise ValueError("employ is too long for this age (age - employ must be at least 16)")
        if self.address > self.age:
            raise ValueError("address cannot be more years than age")
        return self

    model_config = {
        "json_schema_extra": {
            "example": {
                "age": 41,
                "ed": 3,
                "employ": 17,
                "address": 12,
                "income": 176,
                "debtinc": 9.3,
                "creddebt": 11.36,
                "othdebt": 5.01,
            }
        }
    }


class Prediction(BaseModel):
    probability: float
    threshold: float
    high_risk: bool
    label: str


class Batch(BaseModel):
    applicants: List[Applicant] = Field(..., min_length=1, max_length=1000)


def load_model():
    if not MODEL_PATH.is_file():
        return None
    bundle = joblib.load(MODEL_PATH)
    return bundle


bundle = load_model()

app = FastAPI(
    title="Loan Default Risk API",
    version="1.0.0",
    description="Estimates the probability that a loan applicant defaults. "
    "For demonstration only, not for individual credit decisions.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def require_model():
    if bundle is None:
        raise HTTPException(503, f"Model not loaded: {MODEL_PATH} not found")
    return bundle


def score(rows: List[Applicant]) -> List[Prediction]:
    b = require_model()
    frame = pd.DataFrame([r.model_dump() for r in rows])[b["features"]]
    probs = b["model"].predict_proba(frame)[:, 1]
    t = float(b["threshold"])
    return [
        Prediction(
            probability=round(float(p), 4),
            threshold=round(t, 4),
            high_risk=bool(p >= t),
            label="High risk of default" if p >= t else "Low risk of default",
        )
        for p in probs
    ]


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": bundle is not None}


@app.get("/api/model-info")
def model_info():
    b = require_model()
    model = b["model"]
    name = type(model.steps[-1][1]).__name__ if hasattr(model, "steps") else type(model).__name__
    return {"model": name, "threshold": float(b["threshold"]), "features": b["features"], "education_levels": EDUCATION}


@app.post("/api/predict", response_model=Prediction)
def predict(applicant: Applicant):
    return score([applicant])[0]


@app.post("/api/predict/batch", response_model=List[Prediction])
def predict_batch(batch: Batch):
    return score(batch.applicants)


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "static" / "index.html")
