from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.demand import analyze_demand
from app.core.drive_cycle import CycleValidationError, cycle_distance_km, parse_cycle_file
from app.core.motor_map import (
    MatrixOrientation,
    MotorMapValidationError,
    evaluate_motor_map,
    parse_motor_map_file,
)
from app.core.powertrain import evaluate_powertrain
from app.core.ratio_optimization import optimize_gear_ratio
from app.models import (
    CyclePoint,
    CycleSummary,
    DemandAnalysisRequest,
    DemandAnalysisResponse,
    MotorEvaluationRequest,
    MotorEvaluationResponse,
    MotorMapSummary,
    PowertrainEvaluationRequest,
    PowertrainEvaluationResponse,
    RatioOptimizationRequest,
    RatioOptimizationResponse,
)


router = APIRouter(prefix="/api")
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _replace_terms(text: str, replacements: dict[str, str]) -> str:
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text


async def _read_upload_limited(file: UploadFile) -> bytes:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="上传文件不能超过 5 MB。")
    return content


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "powertrain-analysis-backend"}


@router.post("/cycles/parse", response_model=CycleSummary)
async def parse_cycle(file: UploadFile = File(...)) -> CycleSummary:
    if not file.filename or not file.filename.lower().endswith((".csv", ".xlsx")):
        raise HTTPException(
            status_code=400,
            detail="请上传 CSV 或 XLSX 格式的工况文件。",
        )

    content = await _read_upload_limited(file)
    try:
        parsed = parse_cycle_file(content, file.filename)
    except CycleValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    points = [
        CyclePoint(time_s=point.time_s, speed_kmh=point.speed_kmh)
        for point in parsed.points
    ]
    duration_s = points[-1].time_s - points[0].time_s
    distance_km = cycle_distance_km(parsed.points)
    return CycleSummary(
        file_name=file.filename,
        duration_s=round(duration_s, 3),
        distance_km=round(distance_km, 6),
        max_speed_kmh=round(max(point.speed_kmh for point in points), 3),
        average_speed_kmh=round(distance_km / duration_s * 3_600, 3),
        sample_count=len(points),
        warnings=parsed.warnings,
        points=points,
    )


@router.post("/demand-analysis", response_model=DemandAnalysisResponse)
def run_demand_analysis(payload: DemandAnalysisRequest) -> DemandAnalysisResponse:
    return analyze_demand(payload.cycle_points, payload.vehicle)


@router.post("/motor-maps/parse", response_model=MotorMapSummary)
async def parse_motor_map(file: UploadFile = File(...)) -> MotorMapSummary:
    if not file.filename or not file.filename.lower().endswith((".csv", ".xlsx")):
        raise HTTPException(
            status_code=400,
            detail="请上传 CSV 或 XLSX 格式的电机效率 MAP。",
        )

    content = await _read_upload_limited(file)
    try:
        return parse_motor_map_file(content, file.filename)
    except MotorMapValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _parse_component_map(
    file: UploadFile,
    component_name: str,
    matrix_orientation_hint: MatrixOrientation | None = None,
) -> MotorMapSummary:
    if not file.filename or not file.filename.lower().endswith((".csv", ".xlsx")):
        raise HTTPException(
            status_code=400,
            detail=f"请上传 CSV 或 XLSX 格式的{component_name}效率 MAP。",
        )
    content = await _read_upload_limited(file)
    try:
        summary = parse_motor_map_file(
            content,
            file.filename,
            matrix_orientation_hint,
        )
        component_replacements = {
            "电机有效运行包络": f"{component_name}有效运行包络",
        }
        if component_name == "减速器":
            component_replacements.update(
                {
                    "电机转速": "输出轴转速",
                    "电机转矩": "输出轴转矩",
                }
            )
        return summary.model_copy(
            update={
                "warnings": [
                    _replace_terms(warning, component_replacements)
                    for warning in summary.warnings
                ]
            }
        )
    except MotorMapValidationError as exc:
        detail = str(exc).replace("电机 MAP", f"{component_name}效率 MAP")
        raise HTTPException(status_code=422, detail=detail) from exc


@router.post("/controller-maps/parse", response_model=MotorMapSummary)
async def parse_controller_map(file: UploadFile = File(...)) -> MotorMapSummary:
    return await _parse_component_map(file, "控制器")


@router.post("/reducer-maps/parse", response_model=MotorMapSummary)
async def parse_reducer_map(file: UploadFile = File(...)) -> MotorMapSummary:
    return await _parse_component_map(
        file,
        "减速器",
        matrix_orientation_hint="speed_vertical",
    )


@router.post("/motor-evaluations", response_model=MotorEvaluationResponse)
def run_motor_evaluation(
    payload: MotorEvaluationRequest,
) -> MotorEvaluationResponse:
    return evaluate_motor_map(payload.demand_points, payload.motor_map)


@router.post(
    "/ratio-optimizations",
    response_model=RatioOptimizationResponse,
)
def run_ratio_optimization(
    payload: RatioOptimizationRequest,
) -> RatioOptimizationResponse:
    return optimize_gear_ratio(payload)


@router.post(
    "/powertrain-evaluations",
    response_model=PowertrainEvaluationResponse,
)
def run_powertrain_evaluation(
    payload: PowertrainEvaluationRequest,
) -> PowertrainEvaluationResponse:
    return evaluate_powertrain(
        demand_points=payload.demand_points,
        motor_map=payload.motor_map,
        controller_map=payload.controller_map,
        gear_ratio=payload.gear_ratio,
        baseline_reducer_efficiency=payload.baseline_reducer_efficiency,
        reducer_efficiency=payload.reducer_efficiency,
        reducer_map=payload.reducer_map,
    )
