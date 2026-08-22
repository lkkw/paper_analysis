from __future__ import annotations

from dataclasses import dataclass

from app.core.motor_map import efficiency_map_miss_reason, interpolate_efficiency
from app.models import (
    ComponentCoverage,
    DemandPoint,
    MotorMapData,
    PowertrainEvaluationPoint,
    PowertrainEvaluationResponse,
    PowertrainEvaluationSummary,
    PowertrainOutOfMapPoint,
)


@dataclass
class _CoverageAccumulator:
    component: str
    source: str
    covered_samples: int = 0
    covered_energy_kwh: float = 0.0


def _reducer_operating_point(
    point: DemandPoint,
    gear_ratio: float,
    constant_efficiency: float,
    reducer_map: MotorMapData | None,
) -> tuple[float | None, float, float, float]:
    output_speed_rpm = point.motor_speed_rpm / gear_ratio
    output_torque_nm = max(point.wheel_torque_nm, 0.0)

    if reducer_map is None:
        torque_nm = point.wheel_torque_nm / (gear_ratio * constant_efficiency)
        return constant_efficiency, torque_nm, output_speed_rpm, output_torque_nm

    efficiency = interpolate_efficiency(
        reducer_map,
        output_speed_rpm,
        output_torque_nm,
    )
    if efficiency is None:
        return None, point.motor_torque_nm, output_speed_rpm, output_torque_nm

    torque_nm = point.wheel_torque_nm / (gear_ratio * efficiency)
    return efficiency, torque_nm, output_speed_rpm, output_torque_nm


def _coverage_result(
    accumulator: _CoverageAccumulator,
    traction_sample_count: int,
    total_wheel_energy_kwh: float,
) -> ComponentCoverage:
    return ComponentCoverage(
        component=accumulator.component,
        source=accumulator.source,
        covered_sample_count=accumulator.covered_samples,
        sample_coverage_pct=round(
            accumulator.covered_samples / traction_sample_count * 100,
            3,
        )
        if traction_sample_count
        else 0.0,
        energy_coverage_pct=round(
            accumulator.covered_energy_kwh / total_wheel_energy_kwh * 100,
            3,
        )
        if total_wheel_energy_kwh > 0
        else 0.0,
    )


def evaluate_powertrain(
    demand_points: list[DemandPoint],
    motor_map: MotorMapData,
    controller_map: MotorMapData,
    gear_ratio: float,
    baseline_reducer_efficiency: float,
    reducer_efficiency: float,
    reducer_map: MotorMapData | None = None,
) -> PowertrainEvaluationResponse:
    traction_points = [
        point
        for point in demand_points
        if point.motor_power_kw > 0 and point.motor_torque_nm > 0
    ]

    reducer_coverage = _CoverageAccumulator(
        component="减速器",
        source="效率 MAP" if reducer_map is not None else "常数效率",
    )
    motor_coverage = _CoverageAccumulator(component="电机", source="效率 MAP")
    controller_coverage = _CoverageAccumulator(
        component="控制器",
        source="效率 MAP",
    )

    total_wheel_energy_kwh = 0.0
    covered_wheel_energy_kwh = 0.0
    dc_input_energy_kwh = 0.0
    reducer_loss_kwh = 0.0
    motor_loss_kwh = 0.0
    controller_loss_kwh = 0.0
    covered_sample_count = 0
    evaluated_points: list[PowertrainEvaluationPoint] = []
    out_of_map_points: list[PowertrainOutOfMapPoint] = []

    for point in traction_points:
        wheel_energy_kwh = max(
            point.interval_energy_kwh * baseline_reducer_efficiency,
            0.0,
        )
        total_wheel_energy_kwh += wheel_energy_kwh

        (
            reducer_eta,
            resolved_motor_torque_nm,
            reducer_output_speed_rpm,
            reducer_output_torque_nm,
        ) = _reducer_operating_point(
            point,
            gear_ratio,
            reducer_efficiency,
            reducer_map,
        )
        evaluation_torque_nm = (
            resolved_motor_torque_nm
            if reducer_eta is not None
            else point.motor_torque_nm
        )
        motor_eta = interpolate_efficiency(
            motor_map,
            point.motor_speed_rpm,
            evaluation_torque_nm,
        )
        controller_eta = interpolate_efficiency(
            controller_map,
            point.motor_speed_rpm,
            evaluation_torque_nm,
        )

        if reducer_eta is not None:
            reducer_coverage.covered_samples += 1
            reducer_coverage.covered_energy_kwh += wheel_energy_kwh
        if motor_eta is not None:
            motor_coverage.covered_samples += 1
            motor_coverage.covered_energy_kwh += wheel_energy_kwh
        if controller_eta is not None:
            controller_coverage.covered_samples += 1
            controller_coverage.covered_energy_kwh += wheel_energy_kwh

        missing_components: list[str] = []
        missing_reasons: list[str] = []
        if reducer_eta is None:
            missing_components.append("减速器")
            assert reducer_map is not None
            reason = efficiency_map_miss_reason(
                reducer_map,
                reducer_output_speed_rpm,
                reducer_output_torque_nm,
                speed_label="输出轴转速",
                torque_label="输出轴转矩",
            )
            missing_reasons.append(f"减速器：{reason}")
        if motor_eta is None:
            missing_components.append("电机")
            reason = efficiency_map_miss_reason(
                motor_map,
                point.motor_speed_rpm,
                evaluation_torque_nm,
            )
            missing_reasons.append(f"电机：{reason}")
        if controller_eta is None:
            missing_components.append("控制器")
            reason = efficiency_map_miss_reason(
                controller_map,
                point.motor_speed_rpm,
                evaluation_torque_nm,
            )
            missing_reasons.append(f"控制器：{reason}")

        combined_efficiency: float | None = None
        dc_input_power_kw: float | None = None
        point_dc_input_energy_kwh: float | None = None
        if not missing_components:
            assert reducer_eta is not None
            assert motor_eta is not None
            assert controller_eta is not None
            reducer_eta = max(min(reducer_eta, 1.0), 0.01)
            motor_eta = max(min(motor_eta, 1.0), 0.01)
            controller_eta = max(min(controller_eta, 1.0), 0.01)
            combined_efficiency = reducer_eta * motor_eta * controller_eta
            motor_mechanical_power_kw = point.wheel_power_kw / reducer_eta
            motor_electrical_power_kw = motor_mechanical_power_kw / motor_eta
            dc_input_power_kw = motor_electrical_power_kw / controller_eta

            motor_mechanical_energy_kwh = wheel_energy_kwh / reducer_eta
            motor_electrical_energy_kwh = motor_mechanical_energy_kwh / motor_eta
            point_dc_input_energy_kwh = (
                motor_electrical_energy_kwh / controller_eta
            )

            covered_sample_count += 1
            covered_wheel_energy_kwh += wheel_energy_kwh
            dc_input_energy_kwh += point_dc_input_energy_kwh
            reducer_loss_kwh += motor_mechanical_energy_kwh - wheel_energy_kwh
            motor_loss_kwh += (
                motor_electrical_energy_kwh - motor_mechanical_energy_kwh
            )
            controller_loss_kwh += (
                point_dc_input_energy_kwh - motor_electrical_energy_kwh
            )
        else:
            reason = "；".join(missing_reasons)
            out_of_map_points.append(
                PowertrainOutOfMapPoint(
                    time_s=point.time_s,
                    speed_kmh=point.speed_kmh,
                    motor_speed_rpm=point.motor_speed_rpm,
                    motor_torque_nm=evaluation_torque_nm,
                    wheel_power_kw=point.wheel_power_kw,
                    wheel_energy_kwh=wheel_energy_kwh,
                    missing_components=missing_components,
                    reason=reason,
                )
            )

        evaluated_points.append(
            PowertrainEvaluationPoint(
                time_s=point.time_s,
                speed_kmh=point.speed_kmh,
                motor_speed_rpm=point.motor_speed_rpm,
                motor_torque_nm=evaluation_torque_nm,
                wheel_power_kw=point.wheel_power_kw,
                wheel_energy_kwh=wheel_energy_kwh,
                reducer_efficiency=round(reducer_eta, 6)
                if reducer_eta is not None
                else None,
                motor_efficiency=round(motor_eta, 6)
                if motor_eta is not None
                else None,
                controller_efficiency=round(controller_eta, 6)
                if controller_eta is not None
                else None,
                combined_efficiency=round(combined_efficiency, 6)
                if combined_efficiency is not None
                else None,
                dc_input_power_kw=round(dc_input_power_kw, 6)
                if dc_input_power_kw is not None
                else None,
                dc_input_energy_kwh=round(point_dc_input_energy_kwh, 9)
                if point_dc_input_energy_kwh is not None
                else None,
                covered=not missing_components,
                missing_components=missing_components,
            )
        )

    traction_sample_count = len(traction_points)
    total_loss_kwh = (
        reducer_loss_kwh + motor_loss_kwh + controller_loss_kwh
    )
    summary = PowertrainEvaluationSummary(
        traction_sample_count=traction_sample_count,
        covered_sample_count=covered_sample_count,
        sample_coverage_pct=round(
            covered_sample_count / traction_sample_count * 100,
            3,
        )
        if traction_sample_count
        else 0.0,
        wheel_mechanical_energy_kwh=round(total_wheel_energy_kwh, 6),
        covered_wheel_mechanical_energy_kwh=round(
            covered_wheel_energy_kwh,
            6,
        ),
        energy_coverage_pct=round(
            covered_wheel_energy_kwh / total_wheel_energy_kwh * 100,
            3,
        )
        if total_wheel_energy_kwh > 0
        else 0.0,
        dc_input_energy_kwh=round(dc_input_energy_kwh, 6),
        overall_efficiency=round(
            covered_wheel_energy_kwh / dc_input_energy_kwh,
            6,
        )
        if dc_input_energy_kwh > 0
        else None,
        reducer_loss_kwh=round(reducer_loss_kwh, 6),
        motor_loss_kwh=round(motor_loss_kwh, 6),
        controller_loss_kwh=round(controller_loss_kwh, 6),
        total_loss_kwh=round(total_loss_kwh, 6),
    )

    return PowertrainEvaluationResponse(
        scope=(
            "仅评价牵引工况下减速器、电机和控制器的综合效率与直流侧输入能量；"
            "不包含电池充放电损失、附件耗电、制动回收和续航。"
        ),
        summary=summary,
        component_coverage=[
            _coverage_result(
                reducer_coverage,
                traction_sample_count,
                total_wheel_energy_kwh,
            ),
            _coverage_result(
                motor_coverage,
                traction_sample_count,
                total_wheel_energy_kwh,
            ),
            _coverage_result(
                controller_coverage,
                traction_sample_count,
                total_wheel_energy_kwh,
            ),
        ],
        points=evaluated_points,
        out_of_map_points=sorted(
            out_of_map_points,
            key=lambda item: item.wheel_energy_kwh,
            reverse=True,
        )[:20],
    )
