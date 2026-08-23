from __future__ import annotations

import math

from app.core.drive_cycle import cycle_distance_km
from app.models import (
    CyclePoint,
    DemandAnalysisResponse,
    DemandPoint,
    DemandSummary,
    EnergyBucket,
    EnergyPoint,
    VehicleParameters,
)


GRAVITY_MPS2 = 9.80665


def _acceleration(points: list[CyclePoint], index: int) -> float:
    if index == 0:
        return 0.0
    dt_s = points[index].time_s - points[index - 1].time_s
    if dt_s == 0:
        return 0.0
    speed_delta_mps = (points[index].speed_kmh - points[index - 1].speed_kmh) / 3.6
    return speed_delta_mps / dt_s


def _speed_bucket(speed_kmh: float) -> int:
    if speed_kmh >= 120:
        return 6
    return min(int(speed_kmh // 20), 5)


def analyze_demand(
    cycle_points: list[CyclePoint],
    vehicle: VehicleParameters,
) -> DemandAnalysisResponse:
    grade_angle_rad = math.atan(vehicle.road_grade_pct / 100)
    result_points: list[DemandPoint] = []
    bucket_labels = ["0–20", "20–40", "40–60", "60–80", "80–100", "100–120", "≥120"]
    bucket_energy = [0.0 for _ in bucket_labels]

    raw_motor_powers_kw: list[float] = []
    traction_energy_kwh = 0.0
    braking_energy_kwh = 0.0

    for index, point in enumerate(cycle_points):
        speed_mps = point.speed_kmh / 3.6
        acceleration_mps2 = _acceleration(cycle_points, index)

        rolling_force_n = (
            vehicle.mass_kg
            * GRAVITY_MPS2
            * vehicle.rolling_resistance_coefficient
            * math.cos(grade_angle_rad)
        )
        if speed_mps == 0 and abs(acceleration_mps2) < 1e-9:
            rolling_force_n = 0.0

        aerodynamic_force_n = (
            0.5
            * vehicle.air_density_kg_m3
            * vehicle.drag_coefficient
            * vehicle.frontal_area_m2
            * speed_mps**2
        )
        grade_force_n = vehicle.mass_kg * GRAVITY_MPS2 * math.sin(grade_angle_rad)
        inertia_force_n = (
            vehicle.rotating_mass_factor * vehicle.mass_kg * acceleration_mps2
        )
        drive_force_n = (
            rolling_force_n + aerodynamic_force_n + grade_force_n + inertia_force_n
        )

        wheel_torque_nm = drive_force_n * vehicle.wheel_radius_m
        wheel_rpm = speed_mps / (2 * math.pi * vehicle.wheel_radius_m) * 60
        motor_speed_rpm = wheel_rpm * vehicle.gear_ratio
        if wheel_torque_nm >= 0:
            motor_torque_nm = wheel_torque_nm / (
                vehicle.gear_ratio * vehicle.reducer_efficiency
            )
        else:
            motor_torque_nm = (
                wheel_torque_nm * vehicle.reducer_efficiency / vehicle.gear_ratio
            )

        wheel_power_kw = drive_force_n * speed_mps / 1_000
        motor_power_kw = (
            2 * math.pi * motor_speed_rpm * motor_torque_nm / 60 / 1_000
        )

        raw_motor_powers_kw.append(motor_power_kw)
        result_points.append(
            DemandPoint(
                time_s=round(point.time_s, 6),
                speed_kmh=round(point.speed_kmh, 6),
                acceleration_mps2=round(acceleration_mps2, 6),
                drive_force_n=round(drive_force_n, 6),
                wheel_torque_nm=round(wheel_torque_nm, 6),
                wheel_power_kw=round(wheel_power_kw, 6),
                motor_speed_rpm=round(motor_speed_rpm, 6),
                motor_torque_nm=round(motor_torque_nm, 6),
                motor_power_kw=round(motor_power_kw, 6),
                interval_energy_kwh=0.0,
            )
        )

    # Integrate positive and negative power separately. When an interval crosses
    # zero, assuming linear power avoids cancelling traction and braking energy.
    # Traction energy is attached to the positive-power endpoint so downstream
    # MAP evaluation always uses a physically consistent operating point.
    for index in range(1, len(result_points)):
        dt_s = cycle_points[index].time_s - cycle_points[index - 1].time_s
        previous_power_kw = raw_motor_powers_kw[index - 1]
        current_power_kw = raw_motor_powers_kw[index]
        traction_interval_kwh = 0.0
        braking_interval_kwh = 0.0
        traction_point_index: int | None = None

        if previous_power_kw >= 0 and current_power_kw >= 0:
            traction_interval_kwh = (
                (previous_power_kw + current_power_kw) / 2 * dt_s / 3_600
            )
            traction_point_index = index if current_power_kw > 0 else index - 1
        elif previous_power_kw <= 0 and current_power_kw <= 0:
            braking_interval_kwh = (
                abs(previous_power_kw + current_power_kw) / 2 * dt_s / 3_600
            )
        else:
            zero_fraction = abs(previous_power_kw) / (
                abs(previous_power_kw) + abs(current_power_kw)
            )
            previous_side_dt_s = dt_s * zero_fraction
            current_side_dt_s = dt_s - previous_side_dt_s
            if previous_power_kw > 0:
                traction_interval_kwh = (
                    previous_power_kw * previous_side_dt_s / 2 / 3_600
                )
                braking_interval_kwh = (
                    abs(current_power_kw) * current_side_dt_s / 2 / 3_600
                )
                traction_point_index = index - 1
            else:
                braking_interval_kwh = (
                    abs(previous_power_kw) * previous_side_dt_s / 2 / 3_600
                )
                traction_interval_kwh = (
                    current_power_kw * current_side_dt_s / 2 / 3_600
                )
                traction_point_index = index

        traction_energy_kwh += traction_interval_kwh
        braking_energy_kwh += braking_interval_kwh
        if traction_point_index is not None and traction_interval_kwh > 0:
            traction_point = result_points[traction_point_index]
            traction_point.interval_energy_kwh = round(
                traction_point.interval_energy_kwh + traction_interval_kwh,
                9,
            )
            bucket_energy[_speed_bucket(traction_point.speed_kmh)] += (
                traction_interval_kwh
            )

    total_bucket_energy = sum(bucket_energy)
    speed_distribution = [
        EnergyBucket(
            label=label,
            energy_kwh=round(energy, 6),
            share_pct=round(energy / total_bucket_energy * 100, 3)
            if total_bucket_energy
            else 0.0,
        )
        for label, energy in zip(bucket_labels, bucket_energy)
    ]

    top_points = sorted(
        (point for point in result_points if point.interval_energy_kwh > 0),
        key=lambda point: point.interval_energy_kwh,
        reverse=True,
    )[:8]
    top_energy_points = [
        EnergyPoint(
            time_s=point.time_s,
            speed_kmh=point.speed_kmh,
            motor_speed_rpm=point.motor_speed_rpm,
            motor_torque_nm=point.motor_torque_nm,
            energy_kwh=point.interval_energy_kwh,
            share_pct=round(point.interval_energy_kwh / traction_energy_kwh * 100, 3)
            if traction_energy_kwh
            else 0.0,
        )
        for point in top_points
    ]

    summary = DemandSummary(
        duration_s=round(cycle_points[-1].time_s - cycle_points[0].time_s, 3),
        distance_km=round(cycle_distance_km(cycle_points), 6),
        max_speed_kmh=round(max(point.speed_kmh for point in result_points), 3),
        max_acceleration_mps2=round(
            max(point.acceleration_mps2 for point in result_points), 6
        ),
        max_deceleration_mps2=round(
            min(point.acceleration_mps2 for point in result_points), 6
        ),
        peak_wheel_torque_nm=round(
            max(point.wheel_torque_nm for point in result_points), 3
        ),
        peak_motor_speed_rpm=round(
            max(point.motor_speed_rpm for point in result_points), 3
        ),
        peak_motor_torque_nm=round(
            max(point.motor_torque_nm for point in result_points), 3
        ),
        peak_motor_power_kw=round(
            max(point.motor_power_kw for point in result_points), 3
        ),
        traction_mechanical_energy_kwh=round(traction_energy_kwh, 6),
        braking_mechanical_energy_kwh=round(braking_energy_kwh, 6),
    )

    return DemandAnalysisResponse(
        scope="仅计算机械需求，不使用电机、控制器或减速器效率 MAP。",
        summary=summary,
        points=result_points,
        speed_energy_distribution=speed_distribution,
        top_energy_points=top_energy_points,
    )
