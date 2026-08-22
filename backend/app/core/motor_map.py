from __future__ import annotations

import csv
import io
import logging
import math

logger = logging.getLogger(__name__)
from bisect import bisect_left
from dataclasses import dataclass
from typing import Literal
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from app.models import (
    DemandPoint,
    MotorEvaluationPoint,
    MotorEvaluationResponse,
    MotorEvaluationSummary,
    MotorMapData,
    MotorMapSummary,
    OutOfMapPoint,
)


REQUIRED_COLUMNS = {"motor_speed_rpm", "motor_torque_nm", "efficiency"}
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_MAP_ROWS = 20_000
MatrixOrientation = Literal["speed_horizontal", "speed_vertical"]


class MotorMapValidationError(ValueError):
    """Raised when an uploaded motor efficiency map is not usable."""


@dataclass(frozen=True)
class RawMapPoint:
    speed_rpm: float
    torque_nm: float
    efficiency: float


def _decode_csv(content: bytes) -> str:
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise MotorMapValidationError("文件编码无法识别，请将 CSV 保存为 UTF-8 编码。")


def _validate_file(content: bytes) -> None:
    if not content:
        raise MotorMapValidationError("电机 MAP 文件为空。")
    if len(content) > MAX_FILE_BYTES:
        raise MotorMapValidationError("电机 MAP 文件不能超过 5 MB。")


def _build_motor_map(
    points: list[RawMapPoint],
    file_name: str,
    warnings: list[str] | None = None,
    *,
    allow_sparse: bool = False,
) -> MotorMapSummary:
    if len(points) < 4:
        raise MotorMapValidationError("电机 MAP 至少需要 4 个有效网格点。")

    output_warnings = list(warnings or [])
    efficiencies = [point.efficiency for point in points]
    percent_scale = max(efficiencies) > 1
    if percent_scale and min(efficiencies) <= 1:
        raise MotorMapValidationError(
            "效率列混用了 0～1 和百分数两种格式，请统一后重新上传。"
        )
    if percent_scale:
        points = [
            RawMapPoint(
                speed_rpm=point.speed_rpm,
                torque_nm=point.torque_nm,
                efficiency=point.efficiency / 100,
            )
            for point in points
        ]
        output_warnings.append("检测到百分数效率，系统已自动转换为 0～1。")

    if any(point.efficiency > 1 for point in points):
        raise MotorMapValidationError("效率不能超过 1（或 100%）。")

    speeds = sorted({point.speed_rpm for point in points})
    torques = sorted({point.torque_nm for point in points})
    if len(speeds) < 2 or len(torques) < 2:
        raise MotorMapValidationError("MAP 至少需要 2 个转速轴点和 2 个转矩轴点。")

    point_lookup: dict[tuple[float, float], float] = {}
    for point in points:
        key = (point.speed_rpm, point.torque_nm)
        if key in point_lookup:
            raise MotorMapValidationError(
                f"存在重复网格点：{point.speed_rpm:g} rpm，{point.torque_nm:g} N·m。"
            )
        point_lookup[key] = point.efficiency

    expected_count = len(speeds) * len(torques)
    if not allow_sparse and len(point_lookup) != expected_count:
        raise MotorMapValidationError(
            "MAP 不是完整矩形网格；每个转速与转矩组合都必须有一个效率值。"
        )

    efficiency_grid = [
        [
            round(point_lookup[(speed, torque)], 6)
            if (speed, torque) in point_lookup
            else None
            for speed in speeds
        ]
        for torque in torques
    ]
    return MotorMapSummary(
        file_name=file_name,
        speed_axis_rpm=speeds,
        torque_axis_nm=torques,
        efficiency_grid=efficiency_grid,
        point_count=len(point_lookup),
        min_efficiency=round(min(point.efficiency for point in points), 6),
        max_efficiency=round(max(point.efficiency for point in points), 6),
        warnings=output_warnings,
    )


def _raw_map_point(
    speed_value: object,
    torque_value: object,
    efficiency_value: object,
    row_number: int,
) -> RawMapPoint:
    try:
        speed_rpm = float(speed_value)
        torque_nm = float(torque_value)
        efficiency = float(efficiency_value)
    except (TypeError, ValueError) as exc:
        raise MotorMapValidationError(f"第 {row_number} 行包含非数字数据。") from exc

    if not all(math.isfinite(value) for value in (speed_rpm, torque_nm, efficiency)):
        raise MotorMapValidationError(f"第 {row_number} 行包含无效数值。")
    if speed_rpm < 0:
        raise MotorMapValidationError(f"第 {row_number} 行电机转速不能小于 0。")
    if efficiency <= 0:
        raise MotorMapValidationError(f"第 {row_number} 行效率必须大于 0。")
    return RawMapPoint(
        speed_rpm=speed_rpm,
        torque_nm=torque_nm,
        efficiency=efficiency,
    )


def parse_motor_map_csv(content: bytes, file_name: str) -> MotorMapSummary:
    _validate_file(content)
    reader = csv.DictReader(io.StringIO(_decode_csv(content)))
    if not reader.fieldnames:
        raise MotorMapValidationError("CSV 缺少表头。")

    normalized_fields = {name.strip().lower() for name in reader.fieldnames if name}
    missing = REQUIRED_COLUMNS - normalized_fields
    if missing:
        names = "、".join(sorted(missing))
        raise MotorMapValidationError(f"CSV 缺少必需字段：{names}。")

    field_lookup = {name.strip().lower(): name for name in reader.fieldnames if name}
    points: list[RawMapPoint] = []
    for line_number, row in enumerate(reader, start=2):
        if not any((value or "").strip() for value in row.values()):
            continue
        if len(points) >= MAX_MAP_ROWS:
            raise MotorMapValidationError(f"MAP 数据不能超过 {MAX_MAP_ROWS} 行。")
        points.append(
            _raw_map_point(
                (row.get(field_lookup["motor_speed_rpm"]) or "").strip(),
                (row.get(field_lookup["motor_torque_nm"]) or "").strip(),
                (row.get(field_lookup["efficiency"]) or "").strip(),
                line_number,
            )
        )

    return _build_motor_map(points, file_name)


def _number(value: object) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _matrix_orientation(
    horizontal_axis: list[float],
    vertical_axis: list[float],
    corner_value: object,
    fallback: MatrixOrientation | None = None,
) -> MatrixOrientation:
    corner_text = str(corner_value or "").strip().lower()
    speed_words = ("speed", "rpm", "转速")
    torque_words = ("torque", "n·m", "nm", "转矩", "扭矩")
    if any(word in corner_text for word in speed_words) and any(
        word in corner_text for word in torque_words
    ):
        speed_position = min(
            (corner_text.find(word) for word in speed_words if word in corner_text),
            default=-1,
        )
        torque_position = min(
            (corner_text.find(word) for word in torque_words if word in corner_text),
            default=-1,
        )
        return "speed_horizontal" if torque_position < speed_position else "speed_vertical"

    horizontal_max = max(abs(value) for value in horizontal_axis)
    vertical_max = max(abs(value) for value in vertical_axis)
    if horizontal_max >= 500 and horizontal_max >= vertical_max * 3:
        return "speed_horizontal"
    if vertical_max >= 500 and vertical_max >= horizontal_max * 3:
        return "speed_vertical"
    if fallback is not None:
        return fallback
    raise MotorMapValidationError(
        "已检测到 XLSX 矩阵表，但无法判断转速轴方向。"
        "请在左上角注明“转矩/转速”，或改用三列长表格式。"
    )


def _parse_motor_map_matrix(
    rows: list[tuple[object, ...]],
    file_name: str,
    worksheet_title: str,
    orientation_hint: MatrixOrientation | None = None,
) -> MotorMapSummary:
    if len(rows) < 3 or len(rows[0]) < 3:
        names = "、".join(sorted(REQUIRED_COLUMNS))
        raise MotorMapValidationError(
            f"XLSX 既不是矩阵 MAP，也缺少三列长表必需字段：{names}。"
        )

    last_column = max(
        (
            index
            for index, value in enumerate(rows[0])
            if value is not None and str(value).strip()
        ),
        default=0,
    )
    horizontal_axis = [_number(value) for value in rows[0][1 : last_column + 1]]
    if len(horizontal_axis) < 2 or any(value is None for value in horizontal_axis):
        raise MotorMapValidationError(
            "XLSX 无法识别：矩阵 MAP 的首行应从 B1 起连续填写数字轴。"
        )

    matrix_rows: list[tuple[int, float, tuple[object, ...]]] = []
    for row_number, row in enumerate(rows[1:], start=2):
        if not any(value is not None and str(value).strip() for value in row):
            continue
        axis_value = _number(row[0] if row else None)
        if axis_value is None:
            raise MotorMapValidationError(
                f"XLSX 无法识别：矩阵 MAP 的 A{row_number} 应为数字轴。"
            )
        matrix_rows.append((row_number, axis_value, row))

    if len(matrix_rows) < 2:
        raise MotorMapValidationError(
            "XLSX 无法识别：矩阵 MAP 的首列至少需要 2 个数字轴点。"
        )

    horizontal_values = [value for value in horizontal_axis if value is not None]
    vertical_values = [axis_value for _, axis_value, _ in matrix_rows]
    orientation = _matrix_orientation(
        horizontal_values,
        vertical_values,
        rows[0][0],
        orientation_hint,
    )

    if len(horizontal_values) > 500 or len(vertical_values) > 500:
        raise MotorMapValidationError("MAP 的单个坐标轴不能超过 500 个点。")
    if len(horizontal_values) * len(vertical_values) > MAX_MAP_ROWS:
        raise MotorMapValidationError(f"MAP 网格不能超过 {MAX_MAP_ROWS} 个单元格。")

    points: list[RawMapPoint] = []
    blank_count = 0
    for row_number, vertical_value, row in matrix_rows:
        for column_offset, horizontal_value in enumerate(horizontal_values, start=1):
            cell_value = row[column_offset] if column_offset < len(row) else None
            if cell_value is None or (
                isinstance(cell_value, str) and not cell_value.strip()
            ):
                blank_count += 1
                continue
            if orientation == "speed_horizontal":
                speed_value, torque_value = horizontal_value, vertical_value
            else:
                speed_value, torque_value = vertical_value, horizontal_value
            try:
                points.append(
                    _raw_map_point(
                        speed_value,
                        torque_value,
                        cell_value,
                        row_number,
                    )
                )
            except MotorMapValidationError as exc:
                raise MotorMapValidationError(
                    f"矩阵 MAP 第 {row_number} 行第 {column_offset + 1} 列无效：{exc}"
                ) from exc

    orientation_text = (
        "首行为电机转速、首列为电机转矩"
        if orientation == "speed_horizontal"
        else "首行为电机转矩、首列为电机转速"
    )
    warnings = [
        f"已读取 XLSX 首个工作表：{worksheet_title}。",
        f"已识别二维矩阵格式：{orientation_text}。",
    ]
    if blank_count:
        warnings.append(
            f"检测到 {blank_count} 个空白网格；已作为电机有效运行包络外区域处理。"
        )
    return _build_motor_map(
        points,
        file_name,
        warnings,
        allow_sparse=True,
    )


def parse_motor_map_xlsx(
    content: bytes,
    file_name: str,
    matrix_orientation_hint: MatrixOrientation | None = None,
) -> MotorMapSummary:
    _validate_file(content)
    try:
        workbook = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=True,
        )
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise MotorMapValidationError("XLSX 文件损坏或格式无法识别。") from exc

    try:
        worksheet = workbook.worksheets[0]
        all_rows = list(worksheet.iter_rows(values_only=True))
        headers = all_rows[0] if all_rows else None
        if not headers:
            raise MotorMapValidationError("XLSX 首个工作表缺少表头。")

        field_lookup = {
            str(value).strip().lower(): index
            for index, value in enumerate(headers)
            if value is not None and str(value).strip()
        }
        if REQUIRED_COLUMNS.issubset(field_lookup):
            points: list[RawMapPoint] = []
            for row_number, row in enumerate(all_rows[1:], start=2):
                if not any(value is not None and str(value).strip() for value in row):
                    continue
                if len(points) >= MAX_MAP_ROWS:
                    raise MotorMapValidationError(
                        f"MAP 数据不能超过 {MAX_MAP_ROWS} 行。"
                    )

                def cell(field: str) -> object:
                    column_index = field_lookup[field]
                    return row[column_index] if column_index < len(row) else None

                points.append(
                    _raw_map_point(
                        cell("motor_speed_rpm"),
                        cell("motor_torque_nm"),
                        cell("efficiency"),
                        row_number,
                    )
                )

            return _build_motor_map(
                points,
                file_name,
                [
                    f"已读取 XLSX 首个工作表：{worksheet.title}。",
                    "已识别三列长表格式。",
                ],
            )

        return _parse_motor_map_matrix(
            all_rows,
            file_name,
            worksheet.title,
            matrix_orientation_hint,
        )
    finally:
        workbook.close()


def parse_motor_map_file(
    content: bytes,
    file_name: str,
    matrix_orientation_hint: MatrixOrientation | None = None,
) -> MotorMapSummary:
    lower_name = file_name.lower()
    if lower_name.endswith(".csv"):
        return parse_motor_map_csv(content, file_name)
    if lower_name.endswith(".xlsx"):
        return parse_motor_map_xlsx(
            content,
            file_name,
            matrix_orientation_hint,
        )
    raise MotorMapValidationError("请上传 CSV 或 XLSX 格式的电机效率 MAP。")


def _axis_interval(axis: list[float], value: float) -> tuple[int, int] | None:
    if value < axis[0] or value > axis[-1]:
        return None
    position = bisect_left(axis, value)
    if position < len(axis) and math.isclose(axis[position], value):
        return position, position
    return position - 1, position


def interpolate_efficiency(
    motor_map: MotorMapData,
    speed_rpm: float,
    torque_nm: float,
) -> float | None:
    speed_interval = _axis_interval(motor_map.speed_axis_rpm, speed_rpm)
    torque_interval = _axis_interval(motor_map.torque_axis_nm, torque_nm)
    if speed_interval is None or torque_interval is None:
        return None

    speed_left, speed_right = speed_interval
    torque_lower, torque_upper = torque_interval
    speed_0 = motor_map.speed_axis_rpm[speed_left]
    speed_1 = motor_map.speed_axis_rpm[speed_right]
    torque_0 = motor_map.torque_axis_nm[torque_lower]
    torque_1 = motor_map.torque_axis_nm[torque_upper]

    q00 = motor_map.efficiency_grid[torque_lower][speed_left]
    q10 = motor_map.efficiency_grid[torque_lower][speed_right]
    q01 = motor_map.efficiency_grid[torque_upper][speed_left]
    q11 = motor_map.efficiency_grid[torque_upper][speed_right]

    required_values = [q00]
    if speed_left != speed_right:
        required_values.append(q10)
    if torque_lower != torque_upper:
        required_values.append(q01)
    if speed_left != speed_right and torque_lower != torque_upper:
        required_values.append(q11)
    if any(value is None for value in required_values):
        return None

    assert q00 is not None
    if speed_left == speed_right:
        lower_value = q00
        upper_value = q01 if q01 is not None else q00
    else:
        assert q10 is not None
        speed_ratio = (speed_rpm - speed_0) / (speed_1 - speed_0)
        lower_value = q00 + (q10 - q00) * speed_ratio
        if torque_lower == torque_upper:
            upper_value = lower_value
        else:
            assert q01 is not None and q11 is not None
            upper_value = q01 + (q11 - q01) * speed_ratio

    if torque_lower == torque_upper:
        return lower_value
    assert q01 is not None
    torque_ratio = (torque_nm - torque_0) / (torque_1 - torque_0)
    return lower_value + (upper_value - lower_value) * torque_ratio


def efficiency_map_miss_reason(
    efficiency_map: MotorMapData,
    speed_rpm: float,
    torque_nm: float,
    *,
    speed_label: str = "电机转速",
    torque_label: str = "电机转矩",
) -> str | None:
    if interpolate_efficiency(efficiency_map, speed_rpm, torque_nm) is not None:
        return None

    reasons: list[str] = []
    min_speed = efficiency_map.speed_axis_rpm[0]
    max_speed = efficiency_map.speed_axis_rpm[-1]
    min_torque = efficiency_map.torque_axis_nm[0]
    max_torque = efficiency_map.torque_axis_nm[-1]

    if speed_rpm < min_speed:
        reasons.append(
            f"{speed_label} {speed_rpm:.1f} rpm 低于 MAP 下限 {min_speed:.1f} rpm"
        )
    elif speed_rpm > max_speed:
        reasons.append(
            f"{speed_label} {speed_rpm:.1f} rpm 超过 MAP 上限 {max_speed:.1f} rpm"
        )

    if torque_nm < min_torque:
        reasons.append(
            f"{torque_label} {torque_nm:.2f} N·m 低于 MAP 下限 {min_torque:.2f} N·m"
        )
    elif torque_nm > max_torque:
        reasons.append(
            f"{torque_label} {torque_nm:.2f} N·m 超过 MAP 上限 {max_torque:.2f} N·m"
        )

    if reasons:
        return "；".join(reasons)
    return (
        f"{speed_label} {speed_rpm:.1f} rpm、{torque_label} {torque_nm:.2f} N·m"
        " 位于 MAP 有效包络外，或插值所需网格含空白单元格"
    )


def _out_of_map_reason(
    motor_map: MotorMapData,
    speed_rpm: float,
    torque_nm: float,
) -> str:
    reasons: list[str] = []
    if speed_rpm < motor_map.speed_axis_rpm[0]:
        reasons.append("转速低于 MAP 下限")
    elif speed_rpm > motor_map.speed_axis_rpm[-1]:
        reasons.append("转速超过 MAP 上限")
    if torque_nm < motor_map.torque_axis_nm[0]:
        reasons.append("转矩低于 MAP 下限")
    elif torque_nm > motor_map.torque_axis_nm[-1]:
        reasons.append("转矩超过 MAP 上限")
    return "；".join(reasons) or "位于 MAP 有效运行包络外（对应网格为空）"


def evaluate_motor_map(
    demand_points: list[DemandPoint],
    motor_map: MotorMapData,
) -> MotorEvaluationResponse:
    traction_points = [
        point
        for point in demand_points
        if point.motor_power_kw > 0 and point.motor_torque_nm > 0
    ]
    total_mechanical_energy = sum(
        point.interval_energy_kwh
        for point in traction_points
        if point.interval_energy_kwh > 0
    )

    evaluated_points: list[MotorEvaluationPoint] = []
    out_of_map_points: list[OutOfMapPoint] = []
    covered_mechanical_energy = 0.0
    covered_input_energy = 0.0
    high_efficiency_energy = 0.0
    efficiency_values: list[float] = []
    clamped_count = 0

    for point in traction_points:
        efficiency = interpolate_efficiency(
            motor_map,
            point.motor_speed_rpm,
            point.motor_torque_nm,
        )
        if efficiency is None:
            reason = _out_of_map_reason(
                motor_map,
                point.motor_speed_rpm,
                point.motor_torque_nm,
            )
            out_of_map_points.append(
                OutOfMapPoint(
                    time_s=point.time_s,
                    speed_kmh=point.speed_kmh,
                    motor_speed_rpm=point.motor_speed_rpm,
                    motor_torque_nm=point.motor_torque_nm,
                    mechanical_power_kw=point.motor_power_kw,
                    mechanical_energy_kwh=point.interval_energy_kwh,
                    reason=reason,
                )
            )
            evaluated_points.append(
                MotorEvaluationPoint(
                    time_s=point.time_s,
                    speed_kmh=point.speed_kmh,
                    motor_speed_rpm=point.motor_speed_rpm,
                    motor_torque_nm=point.motor_torque_nm,
                    mechanical_power_kw=point.motor_power_kw,
                    mechanical_energy_kwh=point.interval_energy_kwh,
                    efficiency=None,
                    input_power_kw=None,
                    input_energy_kwh=None,
                    covered=False,
                )
            )
            continue

        if efficiency > 1 or efficiency < 0.01:
            clamped_count += 1
        efficiency = max(min(efficiency, 1), 0.01)
        mechanical_energy = max(point.interval_energy_kwh, 0)
        input_energy = mechanical_energy / efficiency
        covered_mechanical_energy += mechanical_energy
        covered_input_energy += input_energy
        efficiency_values.append(efficiency)
        if efficiency >= 0.9:
            high_efficiency_energy += mechanical_energy

        evaluated_points.append(
            MotorEvaluationPoint(
                time_s=point.time_s,
                speed_kmh=point.speed_kmh,
                motor_speed_rpm=point.motor_speed_rpm,
                motor_torque_nm=point.motor_torque_nm,
                mechanical_power_kw=point.motor_power_kw,
                mechanical_energy_kwh=point.interval_energy_kwh,
                efficiency=round(efficiency, 6),
                input_power_kw=round(point.motor_power_kw / efficiency, 6),
                input_energy_kwh=round(input_energy, 9),
                covered=True,
            )
        )

    if clamped_count > 0:
        logger.warning(
            "效率插值结果超出 [0.01, 1] 范围的采样点有 %d 个，已钳位处理。",
            clamped_count,
        )

    covered_count = len(traction_points) - len(out_of_map_points)
    average_efficiency = (
        covered_mechanical_energy / covered_input_energy
        if covered_input_energy > 0
        else None
    )
    summary = MotorEvaluationSummary(
        traction_sample_count=len(traction_points),
        covered_sample_count=covered_count,
        uncovered_sample_count=len(out_of_map_points),
        sample_coverage_pct=round(
            covered_count / len(traction_points) * 100, 3
        )
        if traction_points
        else 0,
        traction_mechanical_energy_kwh=round(total_mechanical_energy, 6),
        covered_mechanical_energy_kwh=round(covered_mechanical_energy, 6),
        energy_coverage_pct=round(
            covered_mechanical_energy / total_mechanical_energy * 100, 3
        )
        if total_mechanical_energy > 0
        else 0,
        average_efficiency=round(average_efficiency, 6)
        if average_efficiency is not None
        else None,
        covered_input_energy_kwh=round(covered_input_energy, 6),
        high_efficiency_energy_share_pct=round(
            high_efficiency_energy / covered_mechanical_energy * 100, 3
        )
        if covered_mechanical_energy > 0
        else 0,
        min_interpolated_efficiency=round(min(efficiency_values), 6)
        if efficiency_values
        else None,
        max_interpolated_efficiency=round(max(efficiency_values), 6)
        if efficiency_values
        else None,
    )

    return MotorEvaluationResponse(
        scope="仅评价牵引工况的电机效率；制动能量回收不套用牵引效率 MAP。",
        summary=summary,
        points=evaluated_points,
        out_of_map_points=sorted(
            out_of_map_points,
            key=lambda item: item.mechanical_energy_kwh,
            reverse=True,
        )[:20],
    )
