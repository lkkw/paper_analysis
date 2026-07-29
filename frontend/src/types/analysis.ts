export interface CyclePoint {
  time_s: number
  speed_kmh: number
}

export interface CycleSummary {
  file_name: string
  duration_s: number
  distance_km: number
  max_speed_kmh: number
  average_speed_kmh: number
  sample_count: number
  warnings: string[]
  points: CyclePoint[]
}

export interface VehicleParameters {
  mass_kg: number
  frontal_area_m2: number
  drag_coefficient: number
  rolling_resistance_coefficient: number
  wheel_radius_m: number
  gear_ratio: number
  reducer_efficiency: number
  road_grade_pct: number
  rotating_mass_factor: number
  air_density_kg_m3: number
}

export interface DemandPoint {
  time_s: number
  speed_kmh: number
  acceleration_mps2: number
  drive_force_n: number
  wheel_torque_nm: number
  wheel_power_kw: number
  motor_speed_rpm: number
  motor_torque_nm: number
  motor_power_kw: number
  interval_energy_kwh: number
}

export interface DemandSummary {
  duration_s: number
  distance_km: number
  max_speed_kmh: number
  max_acceleration_mps2: number
  max_deceleration_mps2: number
  peak_wheel_torque_nm: number
  peak_motor_speed_rpm: number
  peak_motor_torque_nm: number
  peak_motor_power_kw: number
  traction_mechanical_energy_kwh: number
  braking_mechanical_energy_kwh: number
}

export interface EnergyBucket {
  label: string
  energy_kwh: number
  share_pct: number
}

export interface EnergyPoint {
  time_s: number
  speed_kmh: number
  motor_speed_rpm: number
  motor_torque_nm: number
  energy_kwh: number
  share_pct: number
}

export interface DemandAnalysisResponse {
  scope: string
  summary: DemandSummary
  points: DemandPoint[]
  speed_energy_distribution: EnergyBucket[]
  top_energy_points: EnergyPoint[]
}

export interface MotorMapData {
  speed_axis_rpm: number[]
  torque_axis_nm: number[]
  efficiency_grid: (number | null)[][]
}

export interface MotorMapSummary extends MotorMapData {
  file_name: string
  point_count: number
  min_efficiency: number
  max_efficiency: number
  warnings: string[]
}

export interface MotorEvaluationPoint {
  time_s: number
  speed_kmh: number
  motor_speed_rpm: number
  motor_torque_nm: number
  mechanical_power_kw: number
  mechanical_energy_kwh: number
  efficiency: number | null
  input_power_kw: number | null
  input_energy_kwh: number | null
  covered: boolean
}

export interface OutOfMapPoint {
  time_s: number
  speed_kmh: number
  motor_speed_rpm: number
  motor_torque_nm: number
  mechanical_power_kw: number
  mechanical_energy_kwh: number
  reason: string
}

export interface MotorEvaluationSummary {
  traction_sample_count: number
  covered_sample_count: number
  uncovered_sample_count: number
  sample_coverage_pct: number
  traction_mechanical_energy_kwh: number
  covered_mechanical_energy_kwh: number
  energy_coverage_pct: number
  average_efficiency: number | null
  covered_input_energy_kwh: number
  high_efficiency_energy_share_pct: number
  min_interpolated_efficiency: number | null
  max_interpolated_efficiency: number | null
}

export interface MotorEvaluationResponse {
  scope: string
  summary: MotorEvaluationSummary
  points: MotorEvaluationPoint[]
  out_of_map_points: OutOfMapPoint[]
}

export interface RatioOptimizationSettings {
  min_ratio: number
  max_ratio: number
  ratio_step: number
  min_energy_coverage_pct: number
  max_motor_speed_rpm: number
  max_motor_torque_nm: number
}

export interface RatioOptimizationCandidate {
  rank: number | null
  gear_ratio: number
  feasible: boolean
  violations: string[]
  energy_coverage_pct: number
  sample_coverage_pct: number
  average_efficiency: number | null
  covered_input_energy_kwh: number
  high_efficiency_energy_share_pct: number
  peak_motor_speed_rpm: number
  peak_motor_torque_nm: number
  peak_motor_power_kw: number
}

export interface RatioOptimizationResponse {
  scope: string
  baseline_ratio: number
  recommended_ratio: number | null
  candidate_count: number
  feasible_candidate_count: number
  max_motor_speed_rpm: number
  max_motor_torque_nm: number
  baseline: RatioOptimizationCandidate
  candidates: RatioOptimizationCandidate[]
}

export interface ComponentCoverage {
  component: string
  source: string
  covered_sample_count: number
  sample_coverage_pct: number
  energy_coverage_pct: number
}

export interface PowertrainEvaluationPoint {
  time_s: number
  speed_kmh: number
  motor_speed_rpm: number
  motor_torque_nm: number
  wheel_power_kw: number
  wheel_energy_kwh: number
  reducer_efficiency: number | null
  motor_efficiency: number | null
  controller_efficiency: number | null
  combined_efficiency: number | null
  dc_input_power_kw: number | null
  dc_input_energy_kwh: number | null
  covered: boolean
  missing_components: string[]
}

export interface PowertrainOutOfMapPoint {
  time_s: number
  speed_kmh: number
  motor_speed_rpm: number
  motor_torque_nm: number
  wheel_power_kw: number
  wheel_energy_kwh: number
  missing_components: string[]
  reason: string
}

export interface PowertrainEvaluationSummary {
  traction_sample_count: number
  covered_sample_count: number
  sample_coverage_pct: number
  wheel_mechanical_energy_kwh: number
  covered_wheel_mechanical_energy_kwh: number
  energy_coverage_pct: number
  dc_input_energy_kwh: number
  overall_efficiency: number | null
  reducer_loss_kwh: number
  motor_loss_kwh: number
  controller_loss_kwh: number
  total_loss_kwh: number
}

export interface PowertrainEvaluationResponse {
  scope: string
  summary: PowertrainEvaluationSummary
  component_coverage: ComponentCoverage[]
  points: PowertrainEvaluationPoint[]
  out_of_map_points: PowertrainOutOfMapPoint[]
}
