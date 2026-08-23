from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import Workbook

from main import app


client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "powertrain-analysis-backend"


def test_parse_cycle_and_run_demand_analysis() -> None:
    csv_content = b"time_s,speed_kmh\n0,0\n1,10\n2,20\n3,20\n"
    parse_response = client.post(
        "/api/cycles/parse",
        files={"file": ("cycle.csv", csv_content, "text/csv")},
    )
    assert parse_response.status_code == 200
    cycle = parse_response.json()
    assert cycle["sample_count"] == 4
    assert cycle["max_speed_kmh"] == 20

    analysis_response = client.post(
        "/api/demand-analysis",
        json={
            "cycle_points": cycle["points"],
            "vehicle": {
                "mass_kg": 930,
                "frontal_area_m2": 2.162,
                "drag_coefficient": 0.385,
                "rolling_resistance_coefficient": 0.0075,
                "wheel_radius_m": 0.247,
                "gear_ratio": 6.736,
                "reducer_efficiency": 0.97,
                "road_grade_pct": 0,
                "rotating_mass_factor": 1.05,
                "air_density_kg_m3": 1.225,
            },
        },
    )
    assert analysis_response.status_code == 200
    result = analysis_response.json()
    assert len(result["points"]) == 4
    assert result["summary"]["peak_motor_speed_rpm"] > 0
    assert result["summary"]["peak_motor_torque_nm"] > 0
    assert result["summary"]["traction_mechanical_energy_kwh"] > 0
    assert "不使用" in result["scope"]


def test_demand_energy_crossing_zero_stays_on_traction_point() -> None:
    response = client.post(
        "/api/demand-analysis",
        json={
            "cycle_points": [
                {"time_s": 0, "speed_kmh": 0},
                {"time_s": 1, "speed_kmh": 10},
                {"time_s": 2, "speed_kmh": 9},
            ],
            "vehicle": {},
        },
    )

    assert response.status_code == 200
    result = response.json()
    energy_points = [
        point for point in result["points"] if point["interval_energy_kwh"] > 0
    ]
    assert energy_points
    assert all(point["motor_power_kw"] > 0 for point in energy_points)
    assert all(point["motor_torque_nm"] > 0 for point in energy_points)
    assert abs(
        sum(point["interval_energy_kwh"] for point in energy_points)
        - result["summary"]["traction_mechanical_energy_kwh"]
    ) < 1e-6
    assert result["summary"]["braking_mechanical_energy_kwh"] > 0


def test_upload_rejects_files_larger_than_five_megabytes() -> None:
    response = client.post(
        "/api/cycles/parse",
        files={"file": ("large.csv", b"x" * (5 * 1024 * 1024 + 1), "text/csv")},
    )

    assert response.status_code == 413
    assert "不能超过 5 MB" in response.json()["detail"]


def test_parse_cycle_with_chinese_headers() -> None:
    csv_content = (
        "\ufeff时间(s),车速(km/h)\n"
        "0,0.0\n"
        "1,3.2\n"
        "2,5.4\n"
    ).encode("utf-8")
    response = client.post(
        "/api/cycles/parse",
        files={"file": ("cltc-p.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    cycle = response.json()
    assert cycle["sample_count"] == 3
    assert cycle["duration_s"] == 2
    assert cycle["max_speed_kmh"] == 5.4
    assert any("时间(s) → time_s" in warning for warning in cycle["warnings"])
    assert any("车速(km/h) → speed_kmh" in warning for warning in cycle["warnings"])


def test_parse_cycle_xlsx_with_chinese_headers_and_unit_conversion() -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "CLTC-P"
    worksheet.append(["时间(ms)", "车速(m/s)"])
    worksheet.append([0, 0])
    worksheet.append([1_000, 10])
    worksheet.append([2_000, 5])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    response = client.post(
        "/api/cycles/parse",
        files={
            "file": (
                "cltc-p.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 200
    cycle = response.json()
    assert cycle["file_name"] == "cltc-p.xlsx"
    assert cycle["sample_count"] == 3
    assert cycle["duration_s"] == 2
    assert cycle["max_speed_kmh"] == 36
    assert any("CLTC-P" in warning for warning in cycle["warnings"])
    assert any("毫秒" in warning for warning in cycle["warnings"])
    assert any("m/s" in warning for warning in cycle["warnings"])


def test_rejects_invalid_cycle_xlsx() -> None:
    response = client.post(
        "/api/cycles/parse",
        files={
            "file": (
                "broken.xlsx",
                b"not-an-xlsx-file",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 422
    assert "XLSX 文件损坏" in response.json()["detail"]


def test_parse_cycle_converts_mps_header_to_kmh() -> None:
    response = client.post(
        "/api/cycles/parse",
        files={
            "file": (
                "cycle-mps.csv",
                "time(s),speed(m/s)\n0,0\n1,10\n".encode(),
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    cycle = response.json()
    assert cycle["max_speed_kmh"] == 36
    assert any("m/s" in warning for warning in cycle["warnings"])


def test_rejects_cycle_without_required_columns() -> None:
    response = client.post(
        "/api/cycles/parse",
        files={"file": ("bad.csv", b"time,velocity\n0,0\n1,10\n", "text/csv")},
    )
    assert response.status_code == 422
    assert "缺少必需字段" in response.json()["detail"]


def test_constant_speed_distance() -> None:
    response = client.post(
        "/api/demand-analysis",
        json={
            "cycle_points": [
                {"time_s": 0, "speed_kmh": 60},
                {"time_s": 60, "speed_kmh": 60},
            ],
            "vehicle": {},
        },
    )
    assert response.status_code == 200
    summary = response.json()["summary"]
    assert abs(summary["distance_km"] - 1.0) < 1e-6
    assert summary["max_acceleration_mps2"] == 0


def test_parse_motor_map_and_evaluate_motor_efficiency() -> None:
    map_csv = (
        b"motor_speed_rpm,motor_torque_nm,efficiency\n"
        b"0,0,90\n"
        b"6000,0,90\n"
        b"0,500,90\n"
        b"6000,500,90\n"
    )
    map_response = client.post(
        "/api/motor-maps/parse",
        files={"file": ("motor-map.csv", map_csv, "text/csv")},
    )
    assert map_response.status_code == 200
    motor_map = map_response.json()
    assert motor_map["max_efficiency"] == 0.9
    assert motor_map["warnings"]

    demand_response = client.post(
        "/api/demand-analysis",
        json={
            "cycle_points": [
                {"time_s": 0, "speed_kmh": 0},
                {"time_s": 1, "speed_kmh": 10},
                {"time_s": 2, "speed_kmh": 20},
                {"time_s": 3, "speed_kmh": 20},
            ],
            "vehicle": {},
        },
    )
    assert demand_response.status_code == 200
    demand = demand_response.json()

    evaluation_response = client.post(
        "/api/motor-evaluations",
        json={
            "demand_points": demand["points"],
            "motor_map": {
                "speed_axis_rpm": motor_map["speed_axis_rpm"],
                "torque_axis_nm": motor_map["torque_axis_nm"],
                "efficiency_grid": motor_map["efficiency_grid"],
            },
        },
    )
    assert evaluation_response.status_code == 200
    evaluation = evaluation_response.json()
    assert evaluation["summary"]["sample_coverage_pct"] == 100
    assert evaluation["summary"]["energy_coverage_pct"] == 100
    assert evaluation["summary"]["average_efficiency"] == 0.9
    assert evaluation["summary"]["covered_input_energy_kwh"] > 0
    assert evaluation["summary"]["uncovered_sample_count"] == 0


def test_parse_motor_map_xlsx() -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "牵引效率MAP"
    worksheet.append(["motor_speed_rpm", "motor_torque_nm", "efficiency"])
    worksheet.append([0, 0, 80])
    worksheet.append([6000, 0, 85])
    worksheet.append([0, 500, 90])
    worksheet.append([6000, 500, 95])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    response = client.post(
        "/api/motor-maps/parse",
        files={
            "file": (
                "motor-map.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 200
    motor_map = response.json()
    assert motor_map["file_name"] == "motor-map.xlsx"
    assert motor_map["point_count"] == 4
    assert motor_map["min_efficiency"] == 0.8
    assert motor_map["max_efficiency"] == 0.95
    assert "牵引效率MAP" in motor_map["warnings"][0]


def test_parse_sparse_matrix_motor_map_xlsx() -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "矩阵效率MAP"
    worksheet.append([None, 0, 500, 1000])
    worksheet.append([0, 0.91, 0.87, 0.82])
    worksheet.append([5, 0.91, 0.89, 0.87])
    worksheet.append([10, 0.91, 0.91, None])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    response = client.post(
        "/api/motor-maps/parse",
        files={
            "file": (
                "matrix-map.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 200
    motor_map = response.json()
    assert motor_map["speed_axis_rpm"] == [0, 500, 1000]
    assert motor_map["torque_axis_nm"] == [0, 5, 10]
    assert motor_map["point_count"] == 8
    assert motor_map["efficiency_grid"][2][2] is None
    assert motor_map["min_efficiency"] == 0.82
    assert motor_map["max_efficiency"] == 0.91
    assert any("二维矩阵格式" in warning for warning in motor_map["warnings"])
    assert any("有效运行包络外" in warning for warning in motor_map["warnings"])


def test_motor_evaluation_reports_out_of_map_points() -> None:
    demand_response = client.post(
        "/api/demand-analysis",
        json={
            "cycle_points": [
                {"time_s": 0, "speed_kmh": 0},
                {"time_s": 1, "speed_kmh": 50},
                {"time_s": 2, "speed_kmh": 100},
            ],
            "vehicle": {},
        },
    )
    demand = demand_response.json()
    response = client.post(
        "/api/motor-evaluations",
        json={
            "demand_points": demand["points"],
            "motor_map": {
                "speed_axis_rpm": [0, 1000],
                "torque_axis_nm": [0, 20],
                "efficiency_grid": [[0.8, 0.85], [0.82, 0.87]],
            },
        },
    )
    assert response.status_code == 200
    result = response.json()
    assert result["summary"]["uncovered_sample_count"] > 0
    assert result["summary"]["sample_coverage_pct"] < 100
    assert result["out_of_map_points"]


def test_sparse_map_blank_cell_is_outside_operating_envelope() -> None:
    response = client.post(
        "/api/motor-evaluations",
        json={
            "demand_points": [
                {
                    "time_s": 0,
                    "speed_kmh": 10,
                    "acceleration_mps2": 0,
                    "drive_force_n": 100,
                    "wheel_torque_nm": 20,
                    "wheel_power_kw": 1,
                    "motor_speed_rpm": 750,
                    "motor_torque_nm": 7.5,
                    "motor_power_kw": 1,
                    "interval_energy_kwh": 0.001,
                },
                {
                    "time_s": 1,
                    "speed_kmh": 10,
                    "acceleration_mps2": 0,
                    "drive_force_n": 100,
                    "wheel_torque_nm": 20,
                    "wheel_power_kw": 1,
                    "motor_speed_rpm": 500,
                    "motor_torque_nm": 5,
                    "motor_power_kw": 1,
                    "interval_energy_kwh": 0.001,
                },
            ],
            "motor_map": {
                "speed_axis_rpm": [0, 500, 1000],
                "torque_axis_nm": [0, 5, 10],
                "efficiency_grid": [
                    [0.91, 0.87, 0.82],
                    [0.91, 0.89, 0.87],
                    [0.91, 0.91, None],
                ],
            },
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["summary"]["covered_sample_count"] == 1
    assert result["summary"]["uncovered_sample_count"] == 1
    assert "有效运行包络外" in result["out_of_map_points"][0]["reason"]


def _constant_efficiency_map(efficiency: float) -> dict[str, object]:
    return {
        "speed_axis_rpm": [0, 10_000],
        "torque_axis_nm": [0, 500],
        "efficiency_grid": [
            [efficiency, efficiency],
            [efficiency, efficiency],
        ],
    }


def _sample_demand_points() -> list[dict[str, object]]:
    response = client.post(
        "/api/demand-analysis",
        json={
            "cycle_points": [
                {"time_s": 0, "speed_kmh": 0},
                {"time_s": 1, "speed_kmh": 10},
                {"time_s": 2, "speed_kmh": 20},
                {"time_s": 3, "speed_kmh": 20},
            ],
            "vehicle": {},
        },
    )
    assert response.status_code == 200
    return response.json()["points"]


def test_parse_controller_and_reducer_maps() -> None:
    map_csv = (
        b"motor_speed_rpm,motor_torque_nm,efficiency\n"
        b"0,0,95\n"
        b"10000,0,95\n"
        b"0,500,95\n"
        b"10000,500,95\n"
    )

    for endpoint, file_name in (
        ("/api/controller-maps/parse", "controller-map.csv"),
        ("/api/reducer-maps/parse", "reducer-map.csv"),
    ):
        response = client.post(
            endpoint,
            files={"file": (file_name, map_csv, "text/csv")},
        )
        assert response.status_code == 200
        parsed_map = response.json()
        assert parsed_map["file_name"] == file_name
        assert parsed_map["point_count"] == 4
        assert parsed_map["min_efficiency"] == 0.95
        assert all(
            "电机有效运行包络" not in warning
            for warning in parsed_map["warnings"]
        )


def test_parse_reducer_output_shaft_matrix_with_similar_axis_ranges() -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "减速器效率MAP"
    worksheet.append(["输出轴", 0, 65, 130])
    worksheet.append([0, 0.966, 0.961, 0.955])
    worksheet.append([100, 0.968, 0.965, 0.962])
    worksheet.append([200, 0.970, 0.969, 0.968])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    response = client.post(
        "/api/reducer-maps/parse",
        files={
            "file": (
                "ReducerMap.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 200
    reducer_map = response.json()
    assert reducer_map["speed_axis_rpm"] == [0, 100, 200]
    assert reducer_map["torque_axis_nm"] == [0, 65, 130]
    assert reducer_map["efficiency_grid"][1][1] == 0.965
    assert reducer_map["point_count"] == 9
    assert any(
        "首行为输出轴转矩、首列为输出轴转速" in warning
        for warning in reducer_map["warnings"]
    )


def test_powertrain_evaluation_with_constant_reducer_efficiency() -> None:
    demand_points = _sample_demand_points()
    response = client.post(
        "/api/powertrain-evaluations",
        json={
            "demand_points": demand_points,
            "motor_map": _constant_efficiency_map(0.9),
            "controller_map": _constant_efficiency_map(0.95),
            "gear_ratio": 6.736,
            "baseline_reducer_efficiency": 0.97,
            "reducer_efficiency": 0.96,
            "reducer_map": None,
        },
    )

    assert response.status_code == 200
    result = response.json()
    summary = result["summary"]
    assert summary["sample_coverage_pct"] == 100
    assert summary["energy_coverage_pct"] == 100
    assert abs(summary["overall_efficiency"] - 0.96 * 0.9 * 0.95) < 1e-6
    assert summary["dc_input_energy_kwh"] > summary["wheel_mechanical_energy_kwh"]
    assert summary["reducer_loss_kwh"] > 0
    assert summary["motor_loss_kwh"] > 0
    assert summary["controller_loss_kwh"] > 0
    expected_wheel_energy = sum(
        max(point["interval_energy_kwh"] * 0.97, 0)
        for point in demand_points
        if point["motor_power_kw"] > 0 and point["motor_torque_nm"] > 0
    )
    assert abs(
        summary["wheel_mechanical_energy_kwh"] - expected_wheel_energy
    ) < 1e-6
    assert abs(
        summary["total_loss_kwh"]
        - (
            summary["dc_input_energy_kwh"]
            - summary["covered_wheel_mechanical_energy_kwh"]
        )
    ) < 2e-6
    assert result["component_coverage"][0]["source"] == "常数效率"
    assert all(
        item["energy_coverage_pct"] == 100
        for item in result["component_coverage"]
    )


def test_powertrain_reducer_map_uses_output_shaft_coordinates() -> None:
    demand_points = [
        {
            "time_s": time_s,
            "speed_kmh": 20,
            "acceleration_mps2": 0,
            "drive_force_n": 200,
            "wheel_torque_nm": 60,
            "wheel_power_kw": 4,
            "motor_speed_rpm": 600,
            "motor_torque_nm": 10,
            "motor_power_kw": 4,
            "interval_energy_kwh": 0.001,
        }
        for time_s in (0, 1)
    ]
    response = client.post(
        "/api/powertrain-evaluations",
        json={
            "demand_points": demand_points,
            "motor_map": _constant_efficiency_map(0.9),
            "controller_map": _constant_efficiency_map(0.95),
            "gear_ratio": 6,
            "baseline_reducer_efficiency": 0.97,
            "reducer_efficiency": 0.97,
            "reducer_map": {
                "speed_axis_rpm": [0, 100],
                "torque_axis_nm": [0, 60],
                "efficiency_grid": [[0.98, 0.98], [0.98, 0.98]],
            },
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["summary"]["energy_coverage_pct"] == 100
    assert result["points"][0]["reducer_efficiency"] == 0.98
    assert abs(result["points"][0]["motor_torque_nm"] - 60 / (6 * 0.98)) < 1e-6


def test_powertrain_reducer_map_reports_output_shaft_range_gap() -> None:
    demand_points = [
        {
            "time_s": time_s,
            "speed_kmh": 20,
            "acceleration_mps2": 0,
            "drive_force_n": 200,
            "wheel_torque_nm": 60,
            "wheel_power_kw": 4,
            "motor_speed_rpm": 600,
            "motor_torque_nm": 10,
            "motor_power_kw": 4,
            "interval_energy_kwh": 0.001,
        }
        for time_s in (0, 1)
    ]
    response = client.post(
        "/api/powertrain-evaluations",
        json={
            "demand_points": demand_points,
            "motor_map": _constant_efficiency_map(0.9),
            "controller_map": _constant_efficiency_map(0.95),
            "gear_ratio": 6,
            "baseline_reducer_efficiency": 0.97,
            "reducer_efficiency": 0.97,
            "reducer_map": {
                "speed_axis_rpm": [0, 50],
                "torque_axis_nm": [0, 100],
                "efficiency_grid": [[0.98, 0.98], [0.98, 0.98]],
            },
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["summary"]["energy_coverage_pct"] == 0
    assert (
        "减速器：输出轴转速 100.0 rpm 超过 MAP 上限 50.0 rpm"
        in result["out_of_map_points"][0]["reason"]
    )


def test_powertrain_reports_component_specific_map_gap() -> None:
    response = client.post(
        "/api/powertrain-evaluations",
        json={
            "demand_points": _sample_demand_points(),
            "motor_map": _constant_efficiency_map(0.9),
            "controller_map": {
                "speed_axis_rpm": [0, 100],
                "torque_axis_nm": [0, 5],
                "efficiency_grid": [[0.95, 0.95], [0.95, 0.95]],
            },
            "gear_ratio": 6.736,
            "baseline_reducer_efficiency": 0.97,
            "reducer_efficiency": 0.97,
            "reducer_map": {
                "speed_axis_rpm": [0, 10_000],
                "torque_axis_nm": [0, 5_000],
                "efficiency_grid": [[0.98, 0.98], [0.98, 0.98]],
            },
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["summary"]["sample_coverage_pct"] < 100
    assert result["out_of_map_points"]
    assert any(
        "控制器" in point["missing_components"]
        for point in result["out_of_map_points"]
    )
    reducer_coverage = result["component_coverage"][0]
    assert reducer_coverage["source"] == "效率 MAP"
    assert reducer_coverage["energy_coverage_pct"] == 100


def _ratio_optimization_payload() -> dict[str, object]:
    return {
        "cycle_points": [
            {"time_s": 0, "speed_kmh": 20},
            {"time_s": 1, "speed_kmh": 20},
            {"time_s": 2, "speed_kmh": 20},
        ],
        "vehicle": {
            "mass_kg": 930,
            "frontal_area_m2": 2.162,
            "drag_coefficient": 0.385,
            "rolling_resistance_coefficient": 0.0075,
            "wheel_radius_m": 0.247,
            "gear_ratio": 4,
            "reducer_efficiency": 0.97,
            "road_grade_pct": 0,
            "rotating_mass_factor": 1.05,
            "air_density_kg_m3": 1.225,
        },
        "motor_map": {
            "speed_axis_rpm": [0, 800, 1100, 1600],
            "torque_axis_nm": [0, 10],
            "efficiency_grid": [
                [0.7, 0.85, 0.95, 0.75],
                [0.7, 0.85, 0.95, 0.75],
            ],
        },
        "min_ratio": 4,
        "max_ratio": 6,
        "ratio_step": 1,
        "min_energy_coverage_pct": 100,
        "max_motor_speed_rpm": 1600,
        "max_motor_torque_nm": 10,
    }


def test_optimize_ratio_ranks_feasible_candidates_by_input_energy() -> None:
    response = client.post(
        "/api/ratio-optimizations",
        json=_ratio_optimization_payload(),
    )

    assert response.status_code == 200
    result = response.json()
    assert result["candidate_count"] == 3
    assert result["feasible_candidate_count"] == 3
    assert result["recommended_ratio"] == 5
    assert result["candidates"][0]["rank"] == 1
    assert result["candidates"][0]["gear_ratio"] == 5
    assert result["candidates"][0]["energy_coverage_pct"] == 100
    assert (
        result["candidates"][0]["covered_input_energy_kwh"]
        < result["baseline"]["covered_input_energy_kwh"]
    )


def test_optimize_ratio_filters_motor_speed_constraint() -> None:
    payload = _ratio_optimization_payload()
    payload["max_motor_speed_rpm"] = 900
    response = client.post("/api/ratio-optimizations", json=payload)

    assert response.status_code == 200
    result = response.json()
    assert result["recommended_ratio"] == 4
    assert result["feasible_candidate_count"] == 1
    rejected = [
        candidate
        for candidate in result["candidates"]
        if candidate["gear_ratio"] == 5
    ][0]
    assert not rejected["feasible"]
    assert any("峰值转速" in violation for violation in rejected["violations"])


def test_optimize_ratio_prioritizes_coverage_before_partial_input_energy() -> None:
    payload = _ratio_optimization_payload()
    payload.update(
        {
            "cycle_points": [
                {"time_s": 0, "speed_kmh": 10},
                {"time_s": 1, "speed_kmh": 10},
                {"time_s": 11, "speed_kmh": 20},
                {"time_s": 12, "speed_kmh": 20},
            ],
            "motor_map": {
                "speed_axis_rpm": [0, 800, 1100],
                "torque_axis_nm": [0, 100],
                "efficiency_grid": [
                    [0.7, 0.85, 0.95],
                    [0.7, 0.85, 0.95],
                ],
            },
            "min_energy_coverage_pct": 0,
            "max_motor_speed_rpm": 2000,
            "max_motor_torque_nm": 100,
        }
    )
    response = client.post("/api/ratio-optimizations", json=payload)

    assert response.status_code == 200
    result = response.json()
    assert result["recommended_ratio"] == 5
    partial_candidate = [
        candidate
        for candidate in result["candidates"]
        if candidate["gear_ratio"] == 6
    ][0]
    assert partial_candidate["feasible"]
    assert partial_candidate["energy_coverage_pct"] < 100
    assert partial_candidate["rank"] == 3


def test_optimize_ratio_rejects_more_than_201_candidates() -> None:
    payload = _ratio_optimization_payload()
    payload.update(
        {
            "min_ratio": 1,
            "max_ratio": 5,
            "ratio_step": 0.01,
        }
    )
    response = client.post("/api/ratio-optimizations", json=payload)

    assert response.status_code == 422
    assert "不能超过 201 个" in response.text
