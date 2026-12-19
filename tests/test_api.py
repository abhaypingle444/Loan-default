"""API tests. Run from the project root: .venv/bin/python -m pytest tests -q"""
import pytest
from fastapi.testclient import TestClient

from app.main import app, bundle

client = TestClient(app)
GOOD = {"age": 41, "ed": 3, "employ": 17, "address": 12, "income": 176,
        "debtinc": 9.3, "creddebt": 11.36, "othdebt": 5.01}
needs_model = pytest.mark.skipif(bundle is None, reason="model.joblib not built yet")


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_frontend_served():
    r = client.get("/")
    assert r.status_code == 200 and "Loan Default Risk" in r.text


@needs_model
def test_predict():
    r = client.post("/api/predict", json=GOOD)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["probability"] <= 1
    assert body["high_risk"] == (body["probability"] >= body["threshold"])


@needs_model
def test_riskier_applicant_scores_higher():
    risky = {**GOOD, "employ": 0, "address": 0, "debtinc": 40, "creddebt": 30, "income": 20}
    low = client.post("/api/predict", json=GOOD).json()["probability"]
    high = client.post("/api/predict", json=risky).json()["probability"]
    assert high > low


@needs_model
def test_batch():
    r = client.post("/api/predict/batch", json={"applicants": [GOOD, GOOD]})
    assert r.status_code == 200 and len(r.json()) == 2


@pytest.mark.parametrize("change", [{"age": 10}, {"ed": 7}, {"debtinc": 150}, {"income": 0},
                                    {"employ": 30}, {"address": 50}])
def test_rejects_invalid(change):
    assert client.post("/api/predict", json={**GOOD, **change}).status_code == 422


def test_rejects_missing_field():
    data = dict(GOOD)
    del data["income"]
    assert client.post("/api/predict", json=data).status_code == 422
