import { useCallback, useEffect, useState } from "react";

import { api } from "../api/client";
import type {
  AlertResponse,
  CarouselResponse,
  ContainerResponse,
  DeviceResponse,
  DoseWorkflowOverviewResponse,
  MedicationResponse,
  NextDoseResponse,
  PrescriptionResponse,
  ScheduleResponse,
} from "../models/api";

interface DashboardData {
  device: DeviceResponse | null;
  carousel: CarouselResponse | null;
  containers: ContainerResponse[];
  nextDose: NextDoseResponse | null;
  alerts: AlertResponse[];
  medications: MedicationResponse[];
  schedules: ScheduleResponse[];
  prescriptions: PrescriptionResponse[];
  doseWorkflow: DoseWorkflowOverviewResponse | null;
  loading: boolean;
  error: string | null;
}

export function useDashboard() {
  const [data, setData] = useState<DashboardData>({
    device: null,
    carousel: null,
    containers: [],
    nextDose: null,
    alerts: [],
    medications: [],
    schedules: [],
    prescriptions: [],
    doseWorkflow: null,
    loading: true,
    error: null,
  });

  const refresh = useCallback(async () => {
    try {
      const [
        device,
        carousel,
        containers,
        nextDose,
        alerts,
        medications,
        schedules,
        prescriptions,
        doseWorkflow,
      ] = await Promise.all([
        api.device(),
        api.carousel(),
        api.containers(),
        api.nextDose(),
        api.alerts(),
        api.medications(),
        api.schedules(),
        api.prescriptions(),
        api.doseWorkflow(),
      ]);
      setData({
        device,
        carousel,
        containers,
        nextDose,
        alerts,
        medications,
        schedules,
        prescriptions,
        doseWorkflow,
        loading: false,
        error: null,
      });
    } catch (error) {
      setData((current) => ({
        ...current,
        loading: false,
        error: error instanceof Error ? error.message : "Unable to load dashboard",
      }));
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 1500);
    return () => window.clearInterval(timer);
  }, [refresh]);

  return { ...data, refresh };
}
