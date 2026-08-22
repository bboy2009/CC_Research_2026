import type {
  AlertResponse,
  CarouselResponse,
  CompartmentResponse,
  DeviceResponse,
  DoseTickResponse,
  DoseWorkflowOverviewResponse,
  LoadWorkflowResponse,
  MedicationResponse,
  NextDoseResponse,
  RefillOverviewResponse,
  ScheduleResponse,
  SimulatorStatus,
} from "../models/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      detail = payload.detail ?? detail;
    } catch {
      // Keep the fallback message when the response is not JSON.
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export const api = {
  device: () => request<DeviceResponse>("/api/device"),
  carousel: () => request<CarouselResponse>("/api/carousel"),
  compartments: () => request<CompartmentResponse[]>("/api/compartments"),
  compartment: (id: string) =>
    request<CompartmentResponse>(`/api/compartments/${encodeURIComponent(id)}`),
  nextDose: () => request<NextDoseResponse | null>("/api/next-dose"),
  alerts: () => request<AlertResponse[]>("/api/alerts"),

  doseWorkflow: () => request<DoseWorkflowOverviewResponse>("/api/dose-workflow"),
  doseTick: () =>
    request<DoseTickResponse>("/api/dose-workflow/tick", { method: "POST" }),
  advanceClock: (minutes: number) =>
    request<DoseTickResponse>("/api/development/clock/advance", {
      method: "POST",
      body: JSON.stringify({ minutes }),
    }),

  medications: () => request<MedicationResponse[]>("/api/medications"),
  schedules: () => request<ScheduleResponse[]>("/api/schedules"),
  createMedication: (payload: {
    medication_id: number;
    name: string;
    strength?: string | null;
    description?: string | null;
    active?: boolean;
  }) =>
    request<MedicationResponse>("/api/medications", {
      method: "POST",
      body: JSON.stringify({ active: true, ...payload }),
    }),
  refill: () => request<RefillOverviewResponse>("/api/refill"),
  refillStart: (payload: {
    compartment_id: string;
    contents: Array<{ medication_id: number; quantity: number }>;
  }) =>
    request<LoadWorkflowResponse>("/api/refill/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  refillObserveInsertion: () =>
    request<LoadWorkflowResponse>("/api/refill/observe-insertion", { method: "POST" }),
  refillVerify: () =>
    request<LoadWorkflowResponse>("/api/refill/verify", { method: "POST" }),
  refillClear: () =>
    request<RefillOverviewResponse>("/api/refill/clear", { method: "POST" }),
  simulatorStatus: () => request<SimulatorStatus>("/api/development/status"),
  home: () => request<SimulatorStatus>("/api/development/home", { method: "POST" }),
  rotateClockwise: () =>
    request<SimulatorStatus>("/api/development/rotate/cw", { method: "POST" }),
  rotateCounterClockwise: () =>
    request<SimulatorStatus>("/api/development/rotate/ccw", { method: "POST" }),
  move: (position: number, station: string) =>
    request<SimulatorStatus>("/api/development/move", {
      method: "POST",
      body: JSON.stringify({ position, station }),
    }),
  light: (on: boolean) =>
    request<SimulatorStatus>("/api/development/light", {
      method: "POST",
      body: JSON.stringify({ on }),
    }),
  insert: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/insert", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
  eject: () => request<SimulatorStatus>("/api/development/eject", { method: "POST" }),
  remove: () => request<SimulatorStatus>("/api/development/remove", { method: "POST" }),
  fault: (fault: string) =>
    request<SimulatorStatus>("/api/development/fault", {
      method: "POST",
      body: JSON.stringify({ fault }),
    }),
  handoff: (state: string) =>
    request<SimulatorStatus>("/api/development/handoff", {
      method: "POST",
      body: JSON.stringify({ state }),
    }),
  recover: () => request<SimulatorStatus>("/api/development/recover", { method: "POST" }),
  resetSimulation: () =>
    request<SimulatorStatus>("/api/development/reset", { method: "POST" }),
  qaInsertOnly: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/qa/insert", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
  qaStore: () => request<SimulatorStatus>("/api/development/qa/store", { method: "POST" }),
  qaCheck: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/qa/check", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
  qaDispense: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/qa/dispense", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
  qaFail: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/qa/fail", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
  qaConsume: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/qa/consume", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
  qaRemove: (compartmentId: string) =>
    request<SimulatorStatus>("/api/development/qa/remove", {
      method: "POST",
      body: JSON.stringify({ compartment_id: compartmentId }),
    }),
};
