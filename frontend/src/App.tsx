import { useMemo, useState } from "react";

import { CarouselView } from "./components/CarouselView";
import { CompartmentDetail } from "./components/CompartmentDetail";
import { DevelopmentControls } from "./components/DevelopmentControls";
import { GuidedRefill } from "./components/GuidedRefill";
import { ScheduledDosePanel } from "./components/ScheduledDosePanel";
import { StatusCard } from "./components/StatusCard";
import { useDashboard } from "./hooks/useDashboard";

function toneForState(state: string | null | undefined) {
  if (state === "FAULT" || state === "UNKNOWN") return "danger" as const;
  if (state === "ACCESS_WAIT" || state === "UNSAFE_PARTIAL") return "warning" as const;
  if (state === "READY" || state === "EMPTY" || state === "FULLY_PRESENT") return "success" as const;
  return "normal" as const;
}

export default function App() {
  const dashboard = useDashboard();
  const [selectedCompartment, setSelectedCompartment] = useState<string | null>(null);

  const compartment = useMemo(
    () => dashboard.compartments.find((item) => item.compartment_id === selectedCompartment) ?? null,
    [dashboard.compartments, selectedCompartment],
  );

  if (dashboard.loading && !dashboard.carousel) {
    return <main className="loading-screen">Connecting to Medicine Dispenser backend…</main>;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <span className="eyebrow">Medicine Dispensing Device</span>
          <h1>Medicine Dispenser Dashboard</h1>
        </div>
        <div className="topbar__meta">
          <span className="backend-dot" /> Real FastAPI backend
        </div>
      </header>

      <main className="workspace">
        {dashboard.error ? <div className="error-banner">{dashboard.error}</div> : null}

        <section className="status-grid">
          <StatusCard label="Device" value={dashboard.device?.state ?? "—"} detail={dashboard.device?.homed ? "Homed" : "Reference required"} tone={toneForState(dashboard.device?.state)} />
          <StatusCard label="Station L" value={dashboard.device?.station_l_state ?? "—"} detail={dashboard.device?.station_l_compartment_id ?? "No compartment at access"} tone={toneForState(dashboard.device?.station_l_state)} />
          <StatusCard label="Installed" value={`${dashboard.device?.installed_compartments ?? 0}/${dashboard.device?.maximum_operational_compartments ?? 11}`} detail="Operational compartments" />
          <StatusCard label="Next dose" value={dashboard.nextDose?.medication.name ?? "None scheduled"} detail={dashboard.nextDose ? new Date(dashboard.nextDose.dose.due_at).toLocaleString() : "M4 scheduling activates this flow"} />
          <StatusCard label="Active alerts" value={String(dashboard.alerts.filter((item) => item.state === "ACTIVE").length)} detail={dashboard.device?.active_fault ?? "No injected fault"} tone={dashboard.device?.active_fault ? "danger" : "normal"} />
        </section>

        <ScheduledDosePanel onChanged={dashboard.refresh} />

        <GuidedRefill device={dashboard.device} onChanged={dashboard.refresh} />

        <section className="primary-grid">
          {dashboard.carousel ? <CarouselView carousel={dashboard.carousel} selectedCompartment={selectedCompartment} onSelectCompartment={setSelectedCompartment} /> : null}
          <CompartmentDetail compartment={compartment} carousel={dashboard.carousel} />
        </section>

        <DevelopmentControls device={dashboard.device} onChanged={dashboard.refresh} />
      </main>
    </div>
  );
}
