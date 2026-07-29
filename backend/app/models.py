from __future__ import annotations

import math

from pydantic import BaseModel, Field, model_validator


class CyclePoint(BaseModel):
    time_s: float = Field(ge=0)
    speed_kmh: float = Field(ge=0, le=400)


class CycleSummary(BaseModel):
    file_name: str
    duration_s: float
    distance_km: float
    max_speed_kmh: float
    average_speed_kmh: float
    sample_count: int
    warnings: list[str]
    points: list[CyclePoint]


class VehicleParameters(BaseModel):
    mass_kg: float = Field(default=930, gt=0, le=100_000)
    frontal_area_m2: float = Field(default=2.162, gt=0, le=20)
    drag_coefficient: float = Field(default=0.385, ge=0, le=2)
    rolling_resistance_coefficient: float = Field(default=0.0075, ge=0, le=0.2)
    wheel_radius_m: float = Field(default=0.247, gt=0, le=2)
    gear_ratio: float = Field(default=6.736, gt=0, le=100)
    reducer_efficiency: float = Field(default=0.97, gt=0, le=1)
    road_grade_pct: float = Field(default=0, ge=-50, le=50)
    rotating_mass_factor: float = Field(default=1.05, ge=1, le=2)
    air_density_kg_m3: float = Field(default=1.225, gt=0, le=2)


class DemandAnalysisRequest(BaseModel):
    cycle_points: list[CyclePoint] = Field(min_length=2, max_length=10_000)
    vehicle: VehicleParameters

    @model_validator(mode="after")
    def validate_time_order(self) -> "DemandAnalysisRequest":
        previous_time = -1.0
        for point in self.cycle_points:
            if point.time_s <= previous_time:
                raise ValueError("工况时间必须严格递增。")
            previous_time = point.time_s
        return self


class DemandPoint(BaseModel):
    time_s: float
    speed_kmh: float
    acceleration_mps2: float
    drive_force_n: float
    wheel_torque_nm: float
    wheel_power_kw: float
    motor_speed_rpm: float
    motor_torque_nm: float
    motor_power_kw: float
    interval_energy_kwh: float


class DemandSummary(BaseModel):
    duration_s: float
    distance_km: float
    max_speed_kmh: float
    max_acceleration_mps2: float
    max_deceleration_mps2: float
    peak_wheel_torque_nm: float
    peak_motor_speed_rpm: float
    peak_motor_torque_nm: float
    peak_motor_power_kw: float
    traction_mechanical_energy_kwh: float
    braking_mechanical_energy_kwh: float


class EnergyBucket(BaseModel):
    label: str
    energy_kwh: float
    share_pct: float


class EnergyPoint(BaseModel):
    time_s: float
    speed_kmh: float
    motor_speed_rpm: float
    motor_torque_nm: float
    energy_kwh: float
    share_pct: float


class DemandAnalysisResponse(BaseModel):
    scope: str
    summary: DemandSummary
    points: list[DemandPoint]
    speed_energy_distribution: list[EnergyBucket]
    top_energy_points: list[EnergyPoint]


class MotorMapData(BaseModel):
    speed_axis_rpm: list[float] = Field(min_length=2, max_length=500)
    torque_axis_nm: list[float] = Field(min_length=2, max_length=500)
    efficiency_grid: list[list[float | None]]

    @model_validator(mode="after")
    def validate_grid(self) -> "MotorMapData":
        if any(
            current <= previous
            for previous, current in zip(self.speed_axis_rpm, self.speed_axis_rpm[1:])
        ):
            raise ValueError("电机 MAP 转速轴必须严格递增。")
        if any(
            current <= previous
            for previous, current in zip(self.torque_axis_nm, self.torque_axis_nm[1:])
        ):
            raise ValueError("电机 MAP 转矩轴必须严格递增。")
        if len(self.efficiency_grid) != len(self.torque_axis_nm):
            raise ValueError("效率矩阵行数必须与转矩轴长度一致。")
        for row in self.efficiency_grid:
            if len(row) != len(self.speed_axis_rpm):
                raise ValueError("效率矩阵列数必须与转速轴长度一致。")
            if any(
                value <= 0 or value > 1
                for value in row
                if value is not None
            ):
                raise ValueError("效率值必须处于 0～1。")
        if sum(
            value is not None
            for row in self.efficiency_grid
            for value in row
        ) < 4:
            raise ValueError("效率矩阵至少需要 4 个有效网格点。")
        return self


class MotorMapSummary(MotorMapData):
    file_name: str
    point_count: int
    min_efficiency: float
    max_efficiency: float
    warnings: list[str]


class MotorEvaluationRequest(BaseModel):
    demand_points: list[DemandPoint] = Field(min_length=2, max_length=10_000)
    motor_map: MotorMapData


class MotorEvaluationPoint(BaseModel):
    time_s: float
    speed_kmh: float
    motor_speed_rpm: float
    motor_torque_nm: float
    mechanical_power_kw: float
    mechanical_energy_kwh: float
    efficiency: float | None
    input_power_kw: float | None
    input_energy_kwh: float | None
    covered: bool


class OutOfMapPoint(BaseModel):
    time_s: float
    speed_kmh: float
    motor_speed_rpm: float
    motor_torque_nm: float
    mechanical_power_kw: float
    mechanical_energy_kwh: float
    reason: str


class MotorEvaluationSummary(BaseModel):
    traction_sample_count: int
    covered_sample_count: int
    uncovered_sample_count: int
    sample_coverage_pct: float
    traction_mechanical_energy_kwh: float
    covered_mechanical_energy_kwh: float
    energy_coverage_pct: float
    average_efficiency: float | None
    covered_input_energy_kwh: float
    high_efficiency_energy_share_pct: float
    min_interpolated_efficiency: float | None
    max_interpolated_efficiency: float | None


class MotorEvaluationResponse(BaseModel):
    scope: str
    summary: MotorEvaluationSummary
    points: list[MotorEvaluationPoint]
    out_of_map_points: list[OutOfMapPoint]


class RatioOptimizationRequest(BaseModel):
    cycle_points: list[CyclePoint] = Field(min_length=2, max_length=10_000)
    vehicle: VehicleParameters
    motor_map: MotorMapData
    min_ratio: float = Field(default=5, gt=0, le=100)
    max_ratio: float = Field(default=12, gt=0, le=100)
    ratio_step: float = Field(default=0.1, gt=0, le=10)
    min_energy_coverage_pct: float = Field(default=100, ge=0, le=100)
    max_motor_speed_rpm: float | None = Field(default=None, gt=0, le=200_000)
    max_motor_torque_nm: float | None = Field(default=None, gt=0, le=100_000)

    @model_validator(mode="after")
    def validate_scan(self) -> "RatioOptimizationRequest":
        previous_time = -1.0
        for point in self.cycle_points:
            if point.time_s <= previous_time:
                raise ValueError("工况时间必须严格递增。")
            previous_time = point.time_s

        if self.max_ratio < self.min_ratio:
            raise ValueError("最大减速比不能小于最小减速比。")
        candidate_count = (
            math.floor((self.max_ratio - self.min_ratio) / self.ratio_step + 1e-9)
            + 1
        )
        if candidate_count > 201:
            raise ValueError("减速比候选数量不能超过 201 个，请增大步长或缩小范围。")
        return self


class RatioOptimizationCandidate(BaseModel):
    rank: int | None
    gear_ratio: float
    feasible: bool
    violations: list[str]
    energy_coverage_pct: float
    sample_coverage_pct: float
    average_efficiency: float | None
    covered_input_energy_kwh: float
    high_efficiency_energy_share_pct: float
    peak_motor_speed_rpm: float
    peak_motor_torque_nm: float
    peak_motor_power_kw: float


class RatioOptimizationResponse(BaseModel):
    scope: str
    baseline_ratio: float
    recommended_ratio: float | None
    candidate_count: int
    feasible_candidate_count: int
    max_motor_speed_rpm: float
    max_motor_torque_nm: float
    baseline: RatioOptimizationCandidate
    candidates: list[RatioOptimizationCandidate]


class PowertrainEvaluationRequest(BaseModel):
    demand_points: list[DemandPoint] = Field(min_length=2, max_length=10_000)
    motor_map: MotorMapData
    controller_map: MotorMapData
    gear_ratio: float = Field(gt=0, le=100)
    baseline_reducer_efficiency: float = Field(gt=0, le=1)
    reducer_efficiency: float = Field(gt=0, le=1)
    reducer_map: MotorMapData | None = None


class ComponentCoverage(BaseModel):
    component: str
    source: str
    covered_sample_count: int
    sample_coverage_pct: float
    energy_coverage_pct: float


class PowertrainEvaluationPoint(BaseModel):
    time_s: float
    speed_kmh: float
    motor_speed_rpm: float
    motor_torque_nm: float
    wheel_power_kw: float
    wheel_energy_kwh: float
    reducer_efficiency: float | None
    motor_efficiency: float | None
    controller_efficiency: float | None
    combined_efficiency: float | None
    dc_input_power_kw: float | None
    dc_input_energy_kwh: float | None
    covered: bool
    missing_components: list[str]


class PowertrainOutOfMapPoint(BaseModel):
    time_s: float
    speed_kmh: float
    motor_speed_rpm: float
    motor_torque_nm: float
    wheel_power_kw: float
    wheel_energy_kwh: float
    missing_components: list[str]
    reason: str


class PowertrainEvaluationSummary(BaseModel):
    traction_sample_count: int
    covered_sample_count: int
    sample_coverage_pct: float
    wheel_mechanical_energy_kwh: float
    covered_wheel_mechanical_energy_kwh: float
    energy_coverage_pct: float
    dc_input_energy_kwh: float
    overall_efficiency: float | None
    reducer_loss_kwh: float
    motor_loss_kwh: float
    controller_loss_kwh: float
    total_loss_kwh: float


class PowertrainEvaluationResponse(BaseModel):
    scope: str
    summary: PowertrainEvaluationSummary
    component_coverage: list[ComponentCoverage]
    points: list[PowertrainEvaluationPoint]
    out_of_map_points: list[PowertrainOutOfMapPoint]
