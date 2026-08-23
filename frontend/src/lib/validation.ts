import type { VehicleParameters } from '@/types/analysis'

export type VehicleField = keyof VehicleParameters
export type VehicleFieldErrors = Partial<Record<VehicleField, string>>

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function rangeError(
  value: unknown,
  label: string,
  minimum: number,
  maximum: number,
  minimumInclusive = true,
): string | undefined {
  if (!isFiniteNumber(value)) return `${label}必须是有效数字。`
  if (!minimumInclusive && (value <= minimum || value > maximum)) {
    return `${label}必须大于 ${minimum} 且不超过 ${maximum}。`
  }
  if (minimumInclusive && (value < minimum || value > maximum)) {
    return `${label}应处于 ${minimum}～${maximum}。`
  }
  return undefined
}

export function validateVehicleParameters(
  vehicle: VehicleParameters,
): VehicleFieldErrors {
  const errors: VehicleFieldErrors = {
    mass_kg: rangeError(vehicle.mass_kg, '整车质量', 0, 100_000, false),
    frontal_area_m2: rangeError(vehicle.frontal_area_m2, '迎风面积', 0, 20, false),
    drag_coefficient: rangeError(vehicle.drag_coefficient, '空气阻力系数', 0, 2),
    rolling_resistance_coefficient: rangeError(
      vehicle.rolling_resistance_coefficient,
      '滚动阻力系数',
      0,
      0.2,
    ),
    wheel_radius_m: rangeError(vehicle.wheel_radius_m, '轮胎滚动半径', 0, 2, false),
    gear_ratio: rangeError(vehicle.gear_ratio, '减速比', 0, 100, false),
    reducer_efficiency: rangeError(vehicle.reducer_efficiency, '减速器机械效率', 0, 1, false),
    road_grade_pct: rangeError(vehicle.road_grade_pct, '道路坡度', -50, 50),
    rotating_mass_factor: rangeError(vehicle.rotating_mass_factor, '旋转质量系数', 1, 2),
    air_density_kg_m3: rangeError(vehicle.air_density_kg_m3, '空气密度', 0, 2, false),
  }

  return Object.fromEntries(
    Object.entries(errors).filter(([, message]) => Boolean(message)),
  ) as VehicleFieldErrors
}

export function isValidReducerEfficiency(value: unknown): value is number {
  return isFiniteNumber(value) && value > 0 && value <= 1
}

export function vehicleParameterSignature(vehicle: VehicleParameters): string {
  return JSON.stringify({
    mass_kg: vehicle.mass_kg,
    frontal_area_m2: vehicle.frontal_area_m2,
    drag_coefficient: vehicle.drag_coefficient,
    rolling_resistance_coefficient: vehicle.rolling_resistance_coefficient,
    wheel_radius_m: vehicle.wheel_radius_m,
    gear_ratio: vehicle.gear_ratio,
    reducer_efficiency: vehicle.reducer_efficiency,
    road_grade_pct: vehicle.road_grade_pct,
    rotating_mass_factor: vehicle.rotating_mass_factor,
    air_density_kg_m3: vehicle.air_density_kg_m3,
  })
}
