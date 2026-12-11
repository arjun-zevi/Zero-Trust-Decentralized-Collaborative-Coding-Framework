import os
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter
from app.schemas.anomaly import AnomalyRequest, AnomalyResponse
from app.schemas.logic import (
    LogicAbstractionRequest,
    LogicAbstractionResponse,
    LogicReconstructionRequest,
    LogicReconstructionResponse,
)
from app.services.anomaly_detection.engine import fit_and_detect
from app.services.anomaly_detection.engine import CodeAnomalyDetector
from app.services.logic_abstraction.engine import abstract_python_code, reconstruct_python_code

router = APIRouter()


@lru_cache(maxsize=1)
def load_production_detector() -> CodeAnomalyDetector | None:
    default_path = Path(__file__).resolve().parents[1] / "models" / "code_flow_detector.pkl"
    model_path = os.getenv("ANOMALY_MODEL_PATH", str(default_path))
    return CodeAnomalyDetector.load(model_path) if os.path.exists(model_path) else None


@router.post("/anomaly-detect", response_model=AnomalyResponse)
def anomaly_detect(payload: AnomalyRequest) -> AnomalyResponse:
    if payload.language.lower() != "python":
        return AnomalyResponse(
            label="normal",
            anomaly_score=0.0,
            is_suspicious=False,
            features={"num_loops": 0.0, "num_branches": 0.0, "num_nodes": 0.0},
        )

    trained_detector = load_production_detector()
    if trained_detector is not None:
        result = trained_detector.predict(payload.code)
    else:
        normal_samples = payload.normal_samples if payload.normal_samples else [payload.code]
        if len(normal_samples) < 5:
            normal_samples = normal_samples + [normal_samples[-1] if normal_samples else payload.code] * (
                5 - len(normal_samples)
            )
        normal_samples = normal_samples[:5]
        result = fit_and_detect(normal_samples, payload.code)
    return AnomalyResponse(
        label=result.label,
        anomaly_score=result.anomaly_score,
        is_suspicious=result.is_suspicious,
        features=result.features,
        scores=result.scores,
        thresholds=result.thresholds,
        reasons=result.reasons,
    )


@router.post("/logic-abstract", response_model=LogicAbstractionResponse)
def logic_abstract(payload: LogicAbstractionRequest) -> LogicAbstractionResponse:
    if payload.language.lower() != "python":
        return LogicAbstractionResponse(
            abstracted_code=payload.code,
            mapping={"functions": {}, "variables": {}, "original_to_abstract": {"functions": {}, "variables": {}}},
            functions=[],
            variables=[],
        )

    result = abstract_python_code(payload.code)
    return LogicAbstractionResponse(
        abstracted_code=result.abstracted_code,
        mapping=result.mapping,
        functions=result.functions,
        variables=result.variables,
    )


@router.post("/logic-reconstruct", response_model=LogicReconstructionResponse)
def logic_reconstruct(payload: LogicReconstructionRequest) -> LogicReconstructionResponse:
    if payload.language.lower() != "python":
        return LogicReconstructionResponse(reconstructed_code=payload.code)

    reconstructed = reconstruct_python_code(payload.code, payload.mapping)
    return LogicReconstructionResponse(reconstructed_code=reconstructed)
