import { useCallback, useEffect, useState } from "react";

import { api } from "../api/client";
import type {
  AlertResponse,
  CarouselResponse,
  CompartmentResponse,
  DeviceResponse,
  DoseWorkflowOverviewResponse,
  MedicationResponse,
  NextDoseResponse,
  ScheduleResponse,
} from "../models/api";

interface DashboardData {
  device: DeviceResponse | null;
  carousel: CarouselResponse | null;
  compartments: CompartmentResponse[];
  nextDose: NextDoseResponse | null;
  alerts: AlertResponse[];
  medications: MedicationResponse[];
  schedules: ScheduleResponse[];
  doseWorkflow: DoseWorkflowOverviewResponse | null;
  loading: boolean;
  error: string | null;
}

export function useDashboard() {
  const [data, setData] = useState<DashboardData>({
    device: null,
    carousel: null,
    compartments: [],
    nextDose: null,
    alerts: [],
    medications: [],
    schedules: [],
    doseWorkflow: null,
    loading: true,
    error: null,
  });

  const refresh = useCallback(async () => {
    try {
      const [
        device,
        carousel,
        compartments,
        nextDose,
        alerts,
        medications,
        schedules,
        doseWorkflow,
      ] = await Promise.all([
        api.device(),
        api.carousel(),
        api.compartments(),
        api.nextDose(),
        api.alerts(),
        api.medications(),
        api.schedules(),
        api.doseWorkflow(),
      ]);
      setData({
        device,
        carousel,
        compartments,
        nextDose,
        alerts,
        medications,
        schedules,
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
