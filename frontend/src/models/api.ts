export interface DeviceResponse {
  simulation_mode: boolean;
  installed_containers: number;
  carrier_slots: number;
  maximum_operational_containers: number;
  slot_at_position_l: number;
  slot_at_position_a: number;
  state: string | null;
  position_l_state: string | null;
  position_l_container_id: string | null;
  lights_on: boolean | null;
  active_fault: string | null;
  homed: boolean | null;
  last_action: string | null;
}

export interface CarouselSlot {
  slot: number;
  slot_code: string;
  base_position: string;
  container_id: string | null;
}

export interface CarouselResponse {
  slot_at_position_l: number;
  slot_at_position_a: number;
  installed_count: number;
  maximum_operational_containers: number;
  installable_headroom: number;
  slots: CarouselSlot[];
}

export interface ContainerMedication {
  medication_id: number;
  quantity: number;
}

export interface ContainerResponse {
  container_id: string;
  lifecycle: string;
  active: boolean;
  carrier_slot: number | null;
  contents: ContainerMedication[];
  content_validity?: string;
  assignment_state?: string;
  placement_trust?: string;
  storage_outcome?: string | null;
  storage_reason?: string | null;
  recovery_needed?: boolean;
  recovery_reason?: string | null;
}

export interface AlertResponse {
  alert_id: number;
  alert_type: string;
  severity: string;
  message: string;
  created_at: string;
  state: string;
}

export interface PatientResponse {
  patient_id: number;
  display_name: string;
  timezone: string;
  active: boolean;
}

export type StrengthUnit = "mg" | "mcg" | "g" | "IU";
export type MedicationForm = "CAPSULE" | "TABLET" | "PACKET";
export type FrequencyCode =
  | "ONCE_DAILY"
  | "TWICE_DAILY"
  | "THREE_TIMES_DAILY"
  | "EVERY_6_HOURS"
  | "EVERY_4_HOURS"
  | "AS_NEEDED";
export type MealRelationship = "NONE" | "BEFORE_MEAL" | "AFTER_MEAL";
export type PrescriptionDurationType = "LIMITED" | "LIFETIME";

export interface MedicationResponse {
  medication_id: number;
  name: string;
  strength: string | null;
  description: string | null;
  active: boolean;
  form?: string | null;
  manufacturer?: string | null;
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
  prescription_id?: number | null;
  frequency?: FrequencyCode | null;
  meal_relationship?: MealRelationship | null;
  instructions?: string | null;
  duration_type?: PrescriptionDurationType | null;
  course_quantity?: number | null;
}

export interface PrescriptionResponse {
  prescription_id: number;
  patient_id: number;
  medication_id: number;
  dose_quantity: number;
  frequency: FrequencyCode;
  instructions: string | null;
  start_date: string;
  timezone: string;
  end_date: string | null;
  safety_policy: string | null;
  active: boolean;
  meal_relationship: MealRelationship;
  duration_type: PrescriptionDurationType;
  course_quantity: number | null;
}

export interface MedicationPlanGroupingRequest {
  time_of_day: string;
  existing_schedule_ids: number[];
  mode: "TOGETHER" | "SEPARATE";
}

export interface MedicationPlanRequest {
  patient_id: number;
  name: string;
  strength: string | null;
  strength_value: number | null;
  strength_unit: StrengthUnit | null;
  form: MedicationForm;
  manufacturer: string | null;
  description: string | null;
  dose_quantity: number;
  frequency: FrequencyCode;
  meal_relationship: MealRelationship;
  instructions: string | null;
  duration_type: PrescriptionDurationType;
  course_quantity: number | null;
  recurrence_rule: "DAILY" | "PRN";
  times_of_day: string[];
  start_date: string;
  timezone: string;
  end_date: string | null;
  safety_policy: null;
  grouping: MedicationPlanGroupingRequest[];
}

export interface PrescriptionImpactResponse {
  affected_future_dose_count: number;
  affected_container_ids: string[];
  requires_repreparation: boolean;
  messages?: string[];
}

export interface MedicationPlanResponse {
  medication_id: number;
  prescription_id: number;
  schedule_ids: number[];
  grouping_decision_ids: number[];
  impact?: PrescriptionImpactResponse | null;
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
  container_id: string | null;
}

export interface SimulatorStatus {
  state: string;
  slot_at_position_l: number;
  slot_at_position_a: number;
  position_l_slot: number;
  position_l_state: string;
  position_l_container_id: string | null;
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
  container_id: string;
  target_slot: number;
  target_slot_code: string;
  position_l_state: string;
  requested_contents: RequestedContentResponse[];
  identity_verification: string | null;
  medication_verification: string | null;
  completed_slot: number | null;
  next_access_slot: number | null;
  message: string;
}

export interface RefillCandidateResponse {
  container_id: string;
  lifecycle: string;
}

export interface RefillOverviewResponse {
  needs_refill: RefillCandidateResponse[];
  active: LoadWorkflowResponse | null;
}

export interface PreGateConfirmationResponse {
  confirmation_id: number;
  event_key: string;
  scheduled_dose_ids: number[];
  container_id: string;
  requested_at: string;
  expires_at: string;
  state: string;
  advisory_decision: string | null;
  override_acknowledged: boolean;
  actor_id: string;
  actor_role: string;
}

export interface PreGateConfirmationDecisionRequest {
  approved: boolean;
  override_mismatch_acknowledged?: boolean;
  actor_id?: string;
  actor_role?: string;
}

export interface DoseStatusItemResponse {
  scheduled_dose_id: number;
  schedule_id: number;
  due_at: string;
  state: string;
  container_id: string | null;
}

export interface DoseEventStatusItemResponse {
  event_key: string;
  scheduled_dose_ids: number[];
  due_at: string;
  state: string;
  container_id: string | null;
}

export interface DoseWorkflowOverviewResponse {
  now: string;
  doses: DoseStatusItemResponse[];
  events: DoseEventStatusItemResponse[];
}

export interface DoseTickResponse {
  now: string;
  created_dose_ids: number[];
  resolved_pickup_ids: number[];
  processed_dose_ids: number[];
}

export interface PreparationEventResponse {
  event_key: string;
  due_at: string;
  items: ContainerMedication[];
  scheduled_dose_ids: number[];
  assigned_container_id: string | null;
  readiness: string;
}

export interface PreparationMedicationResponse {
  medication_id: number;
  medication_name: string;
  strength: string | null;
  form: string | null;
  quantity: number;
  notes: string | null;
  meal_context: string | null;
}

export interface PreparationTimeSlotResponse {
  event_key: string;
  due_at: string;
  scheduled_dose_ids: number[];
  items: PreparationMedicationResponse[];
  meal_context: string | null;
  assigned_container_id: string | null;
  readiness: string;
}

export type PreparationContainerState =
  | "UNASSIGNED"
  | "ASSIGNED"
  | "ASSIGNED_INSERTED";

export interface PreparationContainerResponse {
  container_id: string;
  state: PreparationContainerState;
  selectable: boolean;
  selected: boolean;
  linked_event_key: string | null;
  preparation_due_at: string | null;
  medication_names: string[];
  base_position: string | null;
}

export interface PreparationDetailResponse {
  event: PreparationTimeSlotResponse;
  containers: PreparationContainerResponse[];
}

export interface PreparationSaveRequest {
  event_key: string;
  items: Array<{ medication_id: number; quantity: number }>;
  container_id: string | null;
  actor_id?: string;
  actor_role?: string;
}

export interface PreparationSaveResponse {
  preparation_id: number;
  event_key: string;
  container_id: string | null;
  assigned: boolean;
}

export interface PreparationCalendarResponse {
  dates: string[];
}

export interface ContainerRecoveryResponse {
  container_id: string;
  ejected: boolean;
  carrier_slot: number;
}
