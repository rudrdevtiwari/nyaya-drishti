import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.inference import NyayaDrishtiEngine

app = FastAPI(
    title="Nyaya Drishti API",
    description="Backend API for Multi-Task Indian Legal Judgment Prediction & Precedent Retrieval",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = NyayaDrishtiEngine()


class CasePredictionRequest(BaseModel):
    facts: str
    top_k_retrieval: Optional[int] = 3


class SentenceRationale(BaseModel):
    rank: int
    sentence: str
    importance_score: float


class PrecedentCase(BaseModel):
    id: str
    title: str
    court: str
    score: float
    sections: List[str]
    facts_snippet: str
    year: Optional[int] = None
    outcome: Optional[int] = None


class SectionPrediction(BaseModel):
    code: str
    title: str
    confidence: float


class CasePredictionResponse(BaseModel):
    outcome: str
    outcome_code: int
    outcome_confidence: float
    conclusion_rationale: Optional[str] = None
    cleaned_facts: str
    sections: List[SectionPrediction]
    punishment_bucket_id: int
    punishment_label: str
    severity_level: int
    rationales: List[SentenceRationale]
    similar_cases: List[PrecedentCase]
    inferred_matter_type: Optional[str] = "Criminal Appeal (Cr.A.)"
    inference_mode: Optional[str] = "semantic_fallback"


@app.get("/api/health")
def health_check():
    return engine.get_health()


@app.get("/api/samples")
def get_sample_cases(limit: int = 20):
    return engine.precedent_corpus[:max(1, min(limit, 100))]


@app.post("/api/predict", response_model=CasePredictionResponse)
def predict_case(request: CasePredictionRequest):
    case_text = request.facts.strip()
    if len(case_text) < 20:
        raise HTTPException(status_code=400, detail="Case text must be at least 20 characters long.")

    result = engine.predict(case_text, top_k_retrieval=request.top_k_retrieval or 3)
    return CasePredictionResponse(**result)


# Mount built frontend static files if dist exists
frontend_dist = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
