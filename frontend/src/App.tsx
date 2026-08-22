import { useMemo, useRef, useState } from "react";

import { CarouselView } from "./components/CarouselView";
import { CompartmentDetail } from "./components/CompartmentDetail";
import { DevelopmentControls } from "./components/DevelopmentControls";
import { GuidedRefill } from "./components/GuidedRefill";
import {
  LatestAlertSummary,
  NextDoseSummary,
  PrescriptionSummary,
  ScheduleCalendar,
} from "./components/LandingSummary";
import { ScheduledDosePanel } from "./components/ScheduledDosePanel";
import { ThemeToggle } from "./components/ThemeToggle";
import { useDashboard } from "./hooks/useDashboard";

export default function App() {
  const dashboard = useDashboard();
  const [selectedCompartment, setSelectedCompartment] = useState<string | null>(null);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const detailsRef = useRef<HTMLDivElement | null>(null);

  const compartment = useMemo(
    () => dashboard.compartments.find((item) => item.compartment_id === selectedCompartment) ?? null,
    [dashboard.compartments, selectedCompartment],
  );

  function showDetailedWorkflows() {
    setDetailsOpen(true);
    window.setTimeout(() => {
      detailsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 0);
  }

  if (dashboard.loading && !dashboard.carousel) {
    return <main className="loading-screen">Connecting to Medicine Dispenser backend…</main>;
  }

  return (
    <div className="app-shell landing-shell">
      <main className="landing-workspace">
        <div className="landing-title-row">
          <div>
            <span className="landing-kicker">Medicine Dispensing Device</span>
            <h1>Home</h1>
          </div>
          <div className="landing-header-actions">
            <ThemeToggle />
            <div className="landing-system-state">
              <span className={`system-dot ${dashboard.device?.active_fault ? "has-fault" : ""}`} />
              {dashboard.device?.active_fault ?? dashboard.device?.state ?? "Connecting"}
            </div>
          </div>
        </div>

        {dashboard.error ? <div className="error-banner">{dashboard.error}</div> : null}

        <section className="landing-grid">
          <div className="landing-column landing-column--device">
            {dashboard.carousel ? (
              <CarouselView
                carousel={dashboard.carousel}
                compartments={dashboard.compartments}
                selectedCompartment={selectedCompartment}
                onSelectCompartment={setSelectedCompartment}
              />
            ) : null}
            <DevelopmentControls device={dashboard.device} onChanged={dashboard.refresh} />
          </div>

          <div className="landing-column landing-column--summary">
            <NextDoseSummary
              nextDose={dashboard.nextDose}
              onViewWorkflows={showDetailedWorkflows}
            />
            <LatestAlertSummary
              alerts={dashboard.alerts}
              onViewWorkflows={showDetailedWorkflows}
            />
            <PrescriptionSummary
              medications={dashboard.medications}
              schedules={dashboard.schedules}
              onViewWorkflows={showDetailedWorkflows}
            />
          </div>

          <div className="landing-column landing-column--schedule">
            <ScheduleCalendar
              schedules={dashboard.schedules}
              medications={dashboard.medications}
              compartments={dashboard.compartments}
              doseWorkflow={dashboard.doseWorkflow}
              onViewWorkflows={showDetailedWorkflows}
            />
          </div>
        </section>

        <div ref={detailsRef} className="details-anchor">
          <details
            className="workflow-details"
            open={detailsOpen}
            onToggle={(event) => setDetailsOpen(event.currentTarget.open)}
          >
            <summary>Detailed workflows and simulation</summary>
            <div className="workflow-details__body">
              <ScheduledDosePanel onChanged={dashboard.refresh} />
              <GuidedRefill device={dashboard.device} onChanged={dashboard.refresh} />
              <section className="detail-strip">
                <CompartmentDetail compartment={compartment} carousel={dashboard.carousel} />
              </section>
            </div>
          </details>
        </div>
      </main>
    </div>
  );
}
