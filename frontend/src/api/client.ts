import type {
  AlertResponse, CarouselResponse, ContainerResponse, DeviceResponse, DoseTickResponse,
  DoseWorkflowOverviewResponse, LoadWorkflowResponse, MedicationResponse, NextDoseResponse,
  RefillOverviewResponse, ScheduleResponse, SimulatorStatus, MedicationPlanResponse, MedicationPlanRequest, PrescriptionImpactResponse, PrescriptionResponse, PreparationEventResponse, ContainerRecoveryResponse, PatientResponse, PreparationTimeSlotResponse, PreparationDetailResponse, PreparationSaveRequest, PreparationSaveResponse, PreparationCalendarResponse, PreGateConfirmationResponse, PreGateConfirmationDecisionRequest,
} from "../models/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) }, ...init });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try { const payload = (await response.json()) as { detail?: string }; detail = payload.detail ?? detail; } catch { /* non-JSON */ }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const api = {
  device: () => request<DeviceResponse>("/api/device"),
  carousel: () => request<CarouselResponse>("/api/carousel"),
  containers: () => request<ContainerResponse[]>("/api/containers"),
  container: (id:string) => request<ContainerResponse>(`/api/containers/${encodeURIComponent(id)}`),
  ejectForReprepare:(id:string, actorId="caregiver-ui", actorRole="CAREGIVER")=>request<ContainerRecoveryResponse>(`/api/containers/${encodeURIComponent(id)}/eject-for-reprepare`,{method:"POST",body:JSON.stringify({actor_id:actorId,actor_role:actorRole})}),
  nextDose: () => request<NextDoseResponse|null>("/api/next-dose"),
  alerts: () => request<AlertResponse[]>("/api/alerts"),
  doseWorkflow: () => request<DoseWorkflowOverviewResponse>("/api/dose-workflow"),
  doseTick: () => request<DoseTickResponse>("/api/dose-workflow/tick", {method:"POST"}),
  advanceClock:(minutes:number)=>request<DoseTickResponse>("/api/development/clock/advance",{method:"POST",body:JSON.stringify({minutes})}),
  patients:()=>request<PatientResponse[]>("/api/patients"),
  createPatient:(payload:{patient_id:number;display_name:string;timezone:string;active?:boolean})=>request<PatientResponse>("/api/patients",{method:"POST",body:JSON.stringify({active:true,...payload})}),
  medications:()=>request<MedicationResponse[]>("/api/medications"),
  schedules:()=>request<ScheduleResponse[]>("/api/schedules"),
  prescriptions:()=>request<PrescriptionResponse[]>("/api/prescriptions"),

  createMedicationPlan:(payload:MedicationPlanRequest)=>request<MedicationPlanResponse>("/api/medication-plans",{method:"POST",body:JSON.stringify(payload)}),
  previewMedicationPlanUpdate:(prescriptionId:number,payload:MedicationPlanRequest)=>request<PrescriptionImpactResponse>(`/api/medication-plans/${prescriptionId}/impact`,{method:"POST",body:JSON.stringify(payload)}),
  updateMedicationPlan:(prescriptionId:number,payload:MedicationPlanRequest)=>request<MedicationPlanResponse>(`/api/medication-plans/${prescriptionId}`,{method:"PUT",body:JSON.stringify(payload)}),
  preparationEvents:()=>request<PreparationEventResponse[]>("/api/preparation/events"),
  preparationCalendar:(year:number,month:number)=>request<PreparationCalendarResponse>(`/api/preparation/calendar/${year}/${month}`),
  preparationTimeSlots:(date:string)=>request<PreparationTimeSlotResponse[]>(`/api/preparation/dates/${encodeURIComponent(date)}/time-slots`),
  preparationDetail:(eventKey:string)=>request<PreparationDetailResponse>(`/api/preparation/detail?event_key=${encodeURIComponent(eventKey)}`),
  savePreparation:(payload:PreparationSaveRequest)=>request<PreparationSaveResponse>("/api/preparation/plan",{method:"PUT",body:JSON.stringify(payload)}),
  markCollected:(doseId:number,actorId="caregiver")=>request<{pickup_event_id:number}>(`/api/doses/${doseId}/collected`,{method:"POST",body:JSON.stringify({actor_id:actorId,actor_role:"CAREGIVER"})}),
  createMedication:(payload:any)=>request<MedicationResponse>("/api/medications",{method:"POST",body:JSON.stringify({active:true,...payload})}),
  refill:()=>request<RefillOverviewResponse>("/api/refill"),
  refillStart:(payload:{container_id:string;contents:Array<{medication_id:number;quantity:number}>})=>request<LoadWorkflowResponse>("/api/refill/start",{method:"POST",body:JSON.stringify(payload)}),
  refillObserveInsertion:()=>request<LoadWorkflowResponse>("/api/refill/observe-insertion",{method:"POST"}),
  refillVerify:()=>request<LoadWorkflowResponse>("/api/refill/verify",{method:"POST"}),
  refillClear:()=>request<RefillOverviewResponse>("/api/refill/clear",{method:"POST"}),
  preGateConfirmations:()=>request<PreGateConfirmationResponse[]>("/api/pre-gate-confirmations"),
  decidePreGateConfirmation:(confirmationId:number,payload:PreGateConfirmationDecisionRequest)=>request<PreGateConfirmationResponse>(`/api/pre-gate-confirmations/${confirmationId}/decision`,{method:"POST",body:JSON.stringify({actor_id:"caregiver-ui",actor_role:"CAREGIVER",override_mismatch_acknowledged:false,...payload})}),
  simulatorStatus:()=>request<SimulatorStatus>("/api/development/status"),
  home:()=>request<SimulatorStatus>("/api/development/home",{method:"POST"}),
  rotateClockwise:()=>request<SimulatorStatus>("/api/development/rotate/cw",{method:"POST"}),
  rotateCounterClockwise:()=>request<SimulatorStatus>("/api/development/rotate/ccw",{method:"POST"}),
  move:(slot:number,basePosition:string)=>request<SimulatorStatus>("/api/development/move",{method:"POST",body:JSON.stringify({slot,base_position:basePosition})}),
  light:(on:boolean)=>request<SimulatorStatus>("/api/development/light",{method:"POST",body:JSON.stringify({on})}),
  insert:(containerId:string)=>request<SimulatorStatus>("/api/development/insert",{method:"POST",body:JSON.stringify({container_id:containerId})}),
  eject:()=>request<SimulatorStatus>("/api/development/eject",{method:"POST"}),
  remove:()=>request<SimulatorStatus>("/api/development/remove",{method:"POST"}),
  fault:(fault:string)=>request<SimulatorStatus>("/api/development/fault",{method:"POST",body:JSON.stringify({fault})}),
  handoff:(state:string)=>request<SimulatorStatus>("/api/development/handoff",{method:"POST",body:JSON.stringify({state})}),
  recover:()=>request<SimulatorStatus>("/api/development/recover",{method:"POST"}),
  resetSimulation:()=>request<SimulatorStatus>("/api/development/reset",{method:"POST"}),
  qaInsertOnly:(id:string)=>request<SimulatorStatus>("/api/development/qa/insert",{method:"POST",body:JSON.stringify({container_id:id})}),
  qaStore:()=>request<SimulatorStatus>("/api/development/qa/store",{method:"POST"}),
  qaCheck:(id:string)=>request<SimulatorStatus>("/api/development/qa/check",{method:"POST",body:JSON.stringify({container_id:id})}),
  qaDispense:(id:string)=>request<SimulatorStatus>("/api/development/qa/dispense",{method:"POST",body:JSON.stringify({container_id:id})}),
  qaFail:(id:string)=>request<SimulatorStatus>("/api/development/qa/fail",{method:"POST",body:JSON.stringify({container_id:id})}),
  qaConsume:(id:string)=>request<SimulatorStatus>("/api/development/qa/consume",{method:"POST",body:JSON.stringify({container_id:id})}),
  qaRemove:(id:string)=>request<SimulatorStatus>("/api/development/qa/remove",{method:"POST",body:JSON.stringify({container_id:id})}),
};
