export interface DeviceResponse {
  simulation_mode: boolean;
  installed_compartments: number;
  carrier_positions: number;
  maximum_operational_compartments: number;
  position_at_slot_l: number;
  position_at_station_a: number;
  state: string | null;
  station_l_state: string | null;
  station_l_compartment_id: string | null;
  lights_on: boolean | null;
  active_fault: string | null;
  homed: boolean | null;
  last_action: string | null;
}

export interface CarouselPosition {
  position: number;
  position_code: string;
  station: string;
  compartment_id: string | null;
}

export interface CarouselResponse {
  position_at_slot_l: number;
  position_at_station_a: number;
  installed_count: number;
  maximum_operational_compartments: number;
  positions: CarouselPosition[];
}

export interface CompartmentMedication {
  medication_id: number;
  quantity: number;
}

export interface CompartmentResponse {
  compartment_id: string;
  lifecycle: string;
  active: boolean;
  carrier_position: number | null;
  contents: CompartmentMedication[];
}

export interface AlertResponse {
  alert_id: number;
  alert_type: string;
  severity: string;
  message: string;
  created_at: string;
  state: string;
}

export interface MedicationResponse {
  medication_id: number;
  name: string;
  strength: string | null;
  description: string | null;
  active: boolean;
}

export interface ScheduleResponse {
  schedule_id: number;
  patient_id: number;
  medication_id: number;
  quantity: number;
  time_of_day: string;
  recurrence_rule: string;
  start_date: string;
  timezone: string;
  end_date: string | null;
  active: boolean;
}

export interface NextDoseResponse {
  dose: {
    scheduled_dose_id: number;
    schedule_id: number;
    due_at: string;
    state: string;
  };
  schedule: ScheduleResponse;
  medication: MedicationResponse;
  compartment_id: string | null;
}

export interface SimulatorStatus {
  state: string;
  position_at_slot_l: number;
  position_at_station_a: number;
  station_l_position: number;
  station_l_state: string;
  station_l_compartment_id: string | null;
  lights_on: boolean;
  active_fault: string | null;
  homed: boolean;
  last_action: string;
}

export interface RequestedContentResponse {
  medication_id: number;
  medication_name: string;
  quantity: number;
}

export interface LoadWorkflowResponse {
  phase: string;
  compartment_id: string;
  target_position: number;
  target_position_code: string;
  station_l_state: string;
  requested_contents: RequestedContentResponse[];
  identity_verification: string | null;
  medication_verification: string | null;
  completed_position: number | null;
  next_access_position: number | null;
  message: string;
}

export interface RefillCandidateResponse {
  compartment_id: string;
  lifecycle: string;
}

export interface RefillOverviewResponse {
  needs_refill: RefillCandidateResponse[];
  active: LoadWorkflowResponse | null;
}

export interface DoseStatusItemResponse {
  scheduled_dose_id: number;
  schedule_id: number;
  due_at: string;
  state: string;
  compartment_id: string | null;
}

export interface DoseWorkflowOverviewResponse {
  now: string;
  doses: DoseStatusItemResponse[];
}

export interface DoseTickResponse {
  now: string;
  created_dose_ids: number[];
  resolved_pickup_ids: number[];
  processed_dose_ids: number[];
}
