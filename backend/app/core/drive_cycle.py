from __future__ import annotations

import csv
import io
import math
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from typing import Iterable, Protocol, Sequence
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException


REQUIRED_COLUMNS = {"time_s", "speed_kmh"}
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_SOURCE_ROWS = 20_000
MAX_DURATION_S = 7_200


class CycleValidationError(ValueError):
    """Raised when an uploaded drive cycle is not usable."""


@dataclass(frozen=True)
class ParsedCyclePoint:
    time_s: float
    speed_kmh: float


@dataclass(frozen=True)
class ParsedCycle:
    points: list[ParsedCyclePoint]
    warnings: list[str]


class CyclePointLike(Protocol):
    time_s: float
    speed_kmh: float


def _normalize_header(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).strip().lower()
    text = (
        text.replace("公里/小时", "km/h")
        .replace("千米/小时", "km/h")
        .replace("公里每小时", "km/h")
        .replace("千米每小时", "km/h")
        .replace("米/秒", "m/s")
        .replace("米每秒", "m/s")
        .replace("秒", "s")
    )
    ignored = {" ", "\t", "\r", "\n", "_", "-", "(", ")", "[", "]", "{", "}", "/"}
    return "".join(character for character in text if character not in ignored)


TIME_COLUMN_ALIASES = {
    _normalize_header(alias): scale
    for alias, scale in {
        "time_s": 1.0,
        "time(s)": 1.0,
        "time": 1.0,
        "t(s)": 1.0,
        "时间(s)": 1.0,
        "时间/秒": 1.0,
        "时间": 1.0,
        "时刻(s)": 1.0,
        "时刻": 1.0,
        "time_ms": 0.001,
        "time(ms)": 0.001,
        "时间(ms)": 0.001,
        "时间/毫秒": 0.001,
    }.items()
}

SPEED_COLUMN_ALIASES = {
    _normalize_header(alias): scale
    for alias, scale in {
        "speed_kmh": 1.0,
        "speed(km/h)": 1.0,
        "vehicle_speed_kmh": 1.0,
        "vehicle speed(km/h)": 1.0,
        "velocity(km/h)": 1.0,
        "车速(km/h)": 1.0,
        "车速/公里每小时": 1.0,
        "车速/千米每小时": 1.0,
        "车速": 1.0,
        "速度(km/h)": 1.0,
        "speed_mps": 3.6,
        "speed(m/s)": 3.6,
        "vehicle speed(m/s)": 3.6,
        "velocity(m/s)": 3.6,
        "车速(m/s)": 3.6,
        "车速/米每秒": 3.6,
        "速度(m/s)": 3.6,
    }.items()
}


def _find_column(
    headers: Sequence[object],
    canonical_name: str,
    aliases: dict[str, float],
) -> tuple[int, str, float] | None:
    canonical_header = _normalize_header(canonical_name)
    for index, value in enumerate(headers):
        if value is None or not str(value).strip():
            continue
        fieldname = str(value).strip()
        if _normalize_header(fieldname) == canonical_header:
            return index, fieldname, aliases[canonical_header]
    for index, value in enumerate(headers):
        if value is None or not str(value).strip():
            continue
        fieldname = str(value).strip()
        normalized = _normalize_header(fieldname)
        if normalized in aliases:
            return index, fieldname, aliases[normalized]
    return None


def _decode_csv(content: bytes) -> str:
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise CycleValidationError("文件编码无法识别，请将 CSV 保存为 UTF-8 编码。")


def _validate_file(content: bytes) -> None:
    if not content:
        raise CycleValidationError("工况文件为空。")
    if len(content) > MAX_FILE_BYTES:
        raise CycleValidationError("工况文件不能超过 5 MB。")


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _parse_cycle_table(
    headers: Sequence[object],
    rows: Iterable[Sequence[object]],
    source_name: str,
    initial_warnings: list[str] | None = None,
) -> ParsedCycle:
    fieldnames = [
        str(value).strip()
        for value in headers
        if value is not None and str(value).strip()
    ]
    if not fieldnames:
        raise CycleValidationError(f"{source_name} 缺少表头。")

    time_column = _find_column(headers, "time_s", TIME_COLUMN_ALIASES)
    speed_column = _find_column(headers, "speed_kmh", SPEED_COLUMN_ALIASES)
    missing = {
        canonical
        for canonical, column in (
            ("time_s", time_column),
            ("speed_kmh", speed_column),
        )
        if column is None
    }
    if missing:
        names = "、".join(sorted(missing))
        actual_fields = "、".join(fieldnames) or "无"
        raise CycleValidationError(
            f"{source_name} 缺少必需字段：{names}。当前表头：{actual_fields}。"
            "支持 time_s/speed_kmh 或 时间(s)/车速(km/h)。"
        )

    assert time_column is not None and speed_column is not None
    time_index, time_field, time_scale = time_column
    speed_index, speed_field, speed_scale = speed_column

    warnings = list(initial_warnings or [])
    recognized_fields: list[str] = []
    if time_field.strip().lower() != "time_s":
        recognized_fields.append(f"{time_field} → time_s")
    if speed_field.strip().lower() != "speed_kmh":
        recognized_fields.append(f"{speed_field} → speed_kmh")
    if recognized_fields:
        warnings.append(f"已自动识别字段：{'，'.join(recognized_fields)}。")
    if time_scale != 1:
        warnings.append("检测到毫秒时间，系统已自动转换为秒。")
    if speed_scale != 1:
        warnings.append("检测到 m/s 车速，系统已自动转换为 km/h。")

    source_points: list[ParsedCyclePoint] = []
    for line_number, row in enumerate(rows, start=2):
        if not any(_cell_text(value) for value in row):
            continue
        if len(source_points) >= MAX_SOURCE_ROWS:
            raise CycleValidationError(f"工况数据不能超过 {MAX_SOURCE_ROWS} 行。")
        try:
            time_value = row[time_index] if time_index < len(row) else None
            speed_value = row[speed_index] if speed_index < len(row) else None
            time_s = float(_cell_text(time_value)) * time_scale
            speed_kmh = float(_cell_text(speed_value)) * speed_scale
        except (TypeError, ValueError) as exc:
            raise CycleValidationError(f"第 {line_number} 行包含非数字数据。") from exc

        if not math.isfinite(time_s) or not math.isfinite(speed_kmh):
            raise CycleValidationError(f"第 {line_number} 行包含无效数值。")
        if time_s < 0:
            raise CycleValidationError(f"第 {line_number} 行时间不能小于 0。")
        if speed_kmh < 0:
            raise CycleValidationError(f"第 {line_number} 行车速不能小于 0。")
        if speed_kmh > 400:
            raise CycleValidationError(f"第 {line_number} 行车速超过 400 km/h，请检查单位。")
        if source_points and time_s <= source_points[-1].time_s:
            raise CycleValidationError(f"第 {line_number} 行时间必须严格递增且不能重复。")

        source_points.append(ParsedCyclePoint(time_s=time_s, speed_kmh=speed_kmh))

    if len(source_points) < 2:
        raise CycleValidationError("工况文件至少需要两个有效数据点。")

    first_time = source_points[0].time_s
    if first_time != 0:
        source_points = [
            ParsedCyclePoint(time_s=point.time_s - first_time, speed_kmh=point.speed_kmh)
            for point in source_points
        ]
        warnings.append("起始时间不是 0 s，系统已自动归零。")

    duration_s = source_points[-1].time_s
    if duration_s <= 0:
        raise CycleValidationError("工况持续时间必须大于 0 s。")
    if duration_s > MAX_DURATION_S:
        raise CycleValidationError(f"第一版仅支持不超过 {MAX_DURATION_S} s 的工况。")

    interpolated = interpolate_to_one_second(source_points)
    if len(interpolated) != len(source_points):
        warnings.append("工况已按 1 s 时间步长进行线性插值。")
    return ParsedCycle(points=interpolated, warnings=warnings)


def parse_cycle_csv(content: bytes) -> ParsedCycle:
    _validate_file(content)
    reader = csv.reader(io.StringIO(_decode_csv(content)))
    headers = next(reader, None)
    if headers is None:
        raise CycleValidationError("CSV 缺少表头。")
    return _parse_cycle_table(headers, reader, "CSV")


def parse_cycle_xlsx(content: bytes) -> ParsedCycle:
    _validate_file(content)
    try:
        workbook = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=True,
        )
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise CycleValidationError("XLSX 文件损坏或格式无法识别。") from exc

    try:
        worksheet = workbook.worksheets[0]
        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if headers is None:
            raise CycleValidationError("XLSX 首个工作表缺少表头。")
        return _parse_cycle_table(
            headers,
            rows,
            "XLSX",
            [f"已读取 XLSX 首个工作表：{worksheet.title}。"],
        )
    finally:
        workbook.close()


def parse_cycle_file(content: bytes, file_name: str) -> ParsedCycle:
    lower_name = file_name.lower()
    if lower_name.endswith(".csv"):
        return parse_cycle_csv(content)
    if lower_name.endswith(".xlsx"):
        return parse_cycle_xlsx(content)
    raise CycleValidationError("请上传 CSV 或 XLSX 格式的工况文件。")


def interpolate_to_one_second(points: list[ParsedCyclePoint]) -> list[ParsedCyclePoint]:
    end_time = points[-1].time_s
    sample_times = [float(second) for second in range(0, math.floor(end_time) + 1)]
    if not math.isclose(sample_times[-1], end_time):
        sample_times.append(end_time)

    source_times = [point.time_s for point in points]
    result: list[ParsedCyclePoint] = []
    for sample_time in sample_times:
        right = bisect_right(source_times, sample_time)
        if right == 0:
            speed = points[0].speed_kmh
        elif right >= len(points):
            speed = points[-1].speed_kmh
        else:
            left_point = points[right - 1]
            right_point = points[right]
            ratio = (sample_time - left_point.time_s) / (
                right_point.time_s - left_point.time_s
            )
            speed = left_point.speed_kmh + ratio * (
                right_point.speed_kmh - left_point.speed_kmh
            )
        result.append(ParsedCyclePoint(time_s=sample_time, speed_kmh=speed))
    return result


def cycle_distance_km(points: Sequence[CyclePointLike]) -> float:
    distance_km = 0.0
    for previous, current in zip(points, points[1:]):
        dt_s = current.time_s - previous.time_s
        average_speed_kmh = (previous.speed_kmh + current.speed_kmh) / 2
        distance_km += average_speed_kmh * dt_s / 3_600
    return distance_km
