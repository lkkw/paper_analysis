import { describe, expect, it } from 'vitest'

import {
  isValidReducerEfficiency,
  validateVehicleParameters,
  vehicleParameterSignature,
} from '@/lib/validation'
import type { VehicleParameters } from '@/types/analysis'

const validVehicle: VehicleParameters = {
  mass_kg: 930,
  frontal_area_m2: 2.162,
  drag_coefficient: 0.385,
  rolling_resistance_coefficient: 0.0075,
  wheel_radius_m: 0.247,
  gear_ratio: 6.736,
  reducer_efficiency: 0.97,
  road_grade_pct: 0,
  rotating_mass_factor: 1.05,
  air_density_kg_m3: 1.225,
}

describe('validateVehicleParameters', () => {
  it('accepts the default vehicle parameters', () => {
    expect(validateVehicleParameters(validVehicle)).toEqual({})
  })

  it('returns Chinese field errors before an invalid request is submitted', () => {
    const errors = validateVehicleParameters({
      ...validVehicle,
      mass_kg: 0,
      reducer_efficiency: 1.1,
      road_grade_pct: 51,
    })

    expect(errors.mass_kg).toContain('整车质量')
    expect(errors.reducer_efficiency).toContain('减速器机械效率')
    expect(errors.road_grade_pct).toContain('道路坡度')
  })
})

describe('request snapshot helpers', () => {
  it('changes the signature when a calculation input changes', () => {
    expect(vehicleParameterSignature(validVehicle)).not.toBe(
      vehicleParameterSignature({ ...validVehicle, gear_ratio: 7 }),
    )
  })

  it('validates reducer constant efficiency with backend-compatible bounds', () => {
    expect(isValidReducerEfficiency(0.97)).toBe(true)
    expect(isValidReducerEfficiency(1)).toBe(true)
    expect(isValidReducerEfficiency(0)).toBe(false)
    expect(isValidReducerEfficiency(1.01)).toBe(false)
  })
})
