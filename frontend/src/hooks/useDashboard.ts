import { useCallback, useEffect, useState } from "react";

import { api } from "../api/client";
import type {
  AlertResponse,
  CarouselResponse,
  CompartmentResponse,
  DeviceResponse,
  NextDoseResponse,
} from "../models/api";

interface DashboardData {
  device: DeviceResponse | null;
  carousel: CarouselResponse | null;
  compartments: CompartmentResponse[];
  nextDose: NextDoseResponse | null;
  alerts: AlertResponse[];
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
    loading: true,
    error: null,
  });

  const refresh = useCallback(async () => {
    try {
      const [device, carousel, compartments, nextDose, alerts] = await Promise.all([
        api.device(),
        api.carousel(),
        api.compartments(),
        api.nextDose(),
        api.alerts(),
      ]);
      setData({
        device,
        carousel,
        compartments,
        nextDose,
        alerts,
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
