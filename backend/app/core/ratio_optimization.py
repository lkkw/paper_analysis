from __future__ import annotations

from decimal import Decimal

from app.core.demand import analyze_demand
from app.core.motor_map import evaluate_motor_map
from app.models import (
    RatioOptimizationCandidate,
    RatioOptimizationRequest,
    RatioOptimizationResponse,
)


def _candidate_ratios(
    min_ratio: float,
    max_ratio: float,
    ratio_step: float,
) -> list[float]:
    start = Decimal(str(min_ratio))
    stop = Decimal(str(max_ratio))
    step = Decimal(str(ratio_step))
    count = int((stop - start) // step) + 1
    return [float(start + step * index) for index in range(count)]


def _evaluate_candidate(
    payload: RatioOptimizationRequest,
    gear_ratio: float,
    max_motor_speed_rpm: float,
    max_motor_torque_nm: float,
) -> RatioOptimizationCandidate:
    vehicle = payload.vehicle.model_copy(update={"gear_ratio": gear_ratio})
    demand = analyze_demand(payload.cycle_points, vehicle)
    evaluation = evaluate_motor_map(demand.points, payload.motor_map)
    summary = evaluation.summary

    violations: list[str] = []
    if summary.energy_coverage_pct < payload.min_energy_coverage_pct:
        violations.append(
            "MAP 能量覆盖率"
            f" {summary.energy_coverage_pct:.3f}%"
            f" 低于约束 {payload.min_energy_coverage_pct:.3f}%"
        )
    if demand.summary.peak_motor_speed_rpm > max_motor_speed_rpm:
        violations.append(
            "峰值转速"
            f" {demand.summary.peak_motor_speed_rpm:.1f} rpm"
            f" 超过约束 {max_motor_speed_rpm:.1f} rpm"
        )
    if demand.summary.peak_motor_torque_nm > max_motor_torque_nm:
        violations.append(
            "峰值转矩"
            f" {demand.summary.peak_motor_torque_nm:.1f} N·m"
            f" 超过约束 {max_motor_torque_nm:.1f} N·m"
        )
    if summary.average_efficiency is None:
        violations.append("当前工况没有可用于效率评价的已覆盖牵引能量")

    return RatioOptimizationCandidate(
        rank=None,
        gear_ratio=round(gear_ratio, 6),
        feasible=not violations,
        violations=violations,
        energy_coverage_pct=summary.energy_coverage_pct,
        sample_coverage_pct=summary.sample_coverage_pct,
        average_efficiency=summary.average_efficiency,
        covered_input_energy_kwh=summary.covered_input_energy_kwh,
        high_efficiency_energy_share_pct=summary.high_efficiency_energy_share_pct,
        peak_motor_speed_rpm=demand.summary.peak_motor_speed_rpm,
        peak_motor_torque_nm=demand.summary.peak_motor_torque_nm,
        peak_motor_power_kw=demand.summary.peak_motor_power_kw,
    )


def optimize_gear_ratio(
    payload: RatioOptimizationRequest,
) -> RatioOptimizationResponse:
    max_motor_speed_rpm = (
        payload.max_motor_speed_rpm
        if payload.max_motor_speed_rpm is not None
        else payload.motor_map.speed_axis_rpm[-1]
    )
    max_motor_torque_nm = (
        payload.max_motor_torque_nm
        if payload.max_motor_torque_nm is not None
        else payload.motor_map.torque_axis_nm[-1]
    )
    candidates = [
        _evaluate_candidate(
            payload,
            gear_ratio,
            max_motor_speed_rpm,
            max_motor_torque_nm,
        )
        for gear_ratio in _candidate_ratios(
            payload.min_ratio,
            payload.max_ratio,
            payload.ratio_step,
        )
    ]

    feasible = sorted(
        (candidate for candidate in candidates if candidate.feasible),
        key=lambda candidate: (
            -candidate.energy_coverage_pct,
            candidate.covered_input_energy_kwh,
            -(candidate.average_efficiency or 0),
            candidate.gear_ratio,
        ),
    )
    ranked = [
        candidate.model_copy(update={"rank": index})
        for index, candidate in enumerate(feasible, start=1)
    ]
    rank_by_ratio = {candidate.gear_ratio: candidate for candidate in ranked}
    ordered_candidates = sorted(
        (
            rank_by_ratio.get(candidate.gear_ratio, candidate)
            for candidate in candidates
        ),
        key=lambda candidate: (
            not candidate.feasible,
            candidate.rank if candidate.rank is not None else 0,
            -candidate.energy_coverage_pct,
            len(candidate.violations),
            candidate.gear_ratio,
        ),
    )
    baseline = _evaluate_candidate(
        payload,
        payload.vehicle.gear_ratio,
        max_motor_speed_rpm,
        max_motor_torque_nm,
    )

    return RatioOptimizationResponse(
        scope=(
            "固定当前工况、整车参数和用户上传的电机 MAP，仅扫描减速比。"
            "排名先剔除未满足 MAP 能量覆盖率、峰值转速或峰值转矩约束的候选，"
            "再优先按 MAP 能量覆盖率从高到低、已覆盖牵引输入能量从低到高排序。"
        ),
        baseline_ratio=payload.vehicle.gear_ratio,
        recommended_ratio=ranked[0].gear_ratio if ranked else None,
        candidate_count=len(candidates),
        feasible_candidate_count=len(ranked),
        max_motor_speed_rpm=round(max_motor_speed_rpm, 6),
        max_motor_torque_nm=round(max_motor_torque_nm, 6),
        baseline=baseline,
        candidates=ordered_candidates,
    )
