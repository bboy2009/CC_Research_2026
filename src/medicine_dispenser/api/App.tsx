import { useMemo, useState } from "react";

import { AppSidebar, type PrimaryView } from "./components/AppSidebar";
import { CarouselView } from "./components/CarouselView";
import { ContainerDetail } from "./components/ContainerDetail";
import { DevelopmentControls } from "./components/DevelopmentControls";
import {
  LatestAlertSummary,
  NextDoseSummary,
  PrescriptionSummary,
  ScheduleCalendar,
} from "./components/LandingSummary";
import { MedicationPage } from "./components/MedicationPage";
import { MedicationDetail } from "./components/MedicationDetail";
import { NewMedicationFlow } from "./components/NewMedicationFlow";
import { PreparationPage } from "./components/PreparationPage";
import { ScheduledDosePanel } from "./components/ScheduledDosePanel";
import { ThemeToggle } from "./components/ThemeToggle";
import { useDashboard } from "./hooks/useDashboard";

type View = PrimaryView | "add-medication" | "edit-medication" | "medication-detail" | "preparation";

function pageTitle(view: View) {
  switch (view) {
    case "schedule":
      return "Schedule";
    case "medications":
      return "Medications";
    case "add-medication":
      return "Add medication";
    case "edit-medication":
      return "Edit prescription";
    case "medication-detail":
      return "Prescription";
    case "preparation":
      return "Preparation";
    case "device-settings":
      return "Device & Settings";
    case "activity":
      return "Activity";
    default:
      return "Home";
  }
}

function primaryFor(view: View): PrimaryView {
  if (view === "add-medication" || view === "edit-medication" || view === "medication-detail") return "medications";
  if (view === "preparation") return "schedule";
  return view;
}

export default function App() {
  const dashboard = useDashboard();
  const [selectedContainer, setSelectedContainer] = useState<string | null>(null);
  const [selectedPrescriptionId, setSelectedPrescriptionId] = useState<number | null>(null);
  const [view, setView] = useState<View>("home");
  const container = useMemo(
    () => dashboard.containers.find((item) => item.container_id === selectedContainer) ?? null,
    [dashboard.containers, selectedContainer],
  );

  if (dashboard.loading && !dashboard.carousel) {
    return <main className="loading-screen">Connecting to Medicine Dispenser backend…</main>;
  }

  function navigate(next: PrimaryView) {
    setView(next);
  }

  const content = (() => {
    if (view === "medications") {
      return (
        <MedicationPage
          medications={dashboard.medications}
          prescriptions={dashboard.prescriptions}
          schedules={dashboard.schedules}
          onAddMedication={() => setView("add-medication")}
          onSelectPrescription={(prescriptionId) => {
            setSelectedPrescriptionId(prescriptionId);
            setView("medication-detail");
          }}
        />
      );
    }

    if (view === "add-medication") {
      return (
        <NewMedicationFlow
          schedules={dashboard.schedules}
          onCancel={() => setView("medications")}
          onSaved={async () => {
            await dashboard.refresh();
            setView("medications");
          }}
        />
      );
    }


    if (view === "medication-detail" || view === "edit-medication") {
      const prescription = dashboard.prescriptions.find((item) => item.prescription_id === selectedPrescriptionId) ?? null;
      const medication = prescription
        ? dashboard.medications.find((item) => item.medication_id === prescription.medication_id) ?? null
        : null;
      if (!prescription || !medication) {
        return (
          <section className="detail-page">
            <div className="error-banner">The selected prescription is no longer available.</div>
            <button className="secondary-button" type="button" onClick={() => setView("medications")}>Back to medications</button>
          </section>
        );
      }
      const medicationSchedules = dashboard.schedules.filter(
        (item) => item.prescription_id === prescription.prescription_id && item.active,
      );
      if (view === "edit-medication") {
        return (
          <NewMedicationFlow
            medication={medication}
            prescription={prescription}
            medicationSchedules={medicationSchedules}
            prescriptionId={prescription.prescription_id}
            schedules={dashboard.schedules}
            onCancel={() => setView("medication-detail")}
            onSaved={async () => {
              await dashboard.refresh();
              setView("medication-detail");
            }}
          />
        );
      }
      return (
        <MedicationDetail
          medication={medication}
          prescription={prescription}
          schedules={dashboard.schedules}
          onBack={() => setView("medications")}
          onEdit={() => setView("edit-medication")}
        />
      );
    }

    if (view === "preparation") {
      return <PreparationPage onBack={() => setView("schedule")} />;
    }

    if (view === "schedule") {
      return (
        <section className="detail-page">
          <div className="detail-page__heading">
            <div>
              <span className="landing-kicker">Medication schedule</span>
              <h1>Schedule</h1>
            </div>
            <button className="primary-button" onClick={() => setView("preparation")}>Preparation</button>
          </div>
          <ScheduleCalendar
            schedules={dashboard.schedules}
            medications={dashboard.medications}
            containers={dashboard.containers}
            doseWorkflow={dashboard.doseWorkflow}
            onViewWorkflows={() => setView("preparation")}
          />
        </section>
      );
    }

    if (view === "activity") {
      return (
        <section className="detail-page">
          <div className="detail-page__heading">
            <div>
              <span className="landing-kicker">History and exceptions</span>
              <h1>Activity</h1>
            </div>
          </div>
          <LatestAlertSummary
            alerts={dashboard.alerts}
            onViewWorkflows={() => setView("device-settings")}
          />
          <details className="workflow-details" open>
            <summary>Dispense activity</summary>
            <div className="workflow-details__body">
              <ScheduledDosePanel onChanged={dashboard.refresh} />
            </div>
          </details>
        </section>
      );
    }

    if (view === "device-settings") {
      return (
        <section className="device-detail-page">
          <div className="detail-page__heading">
            <div><span className="landing-kicker">Device and preferences</span><h1>Device & Settings</h1></div>
          </div>
          <div className="device-settings-grid">
            <div className="landing-card detail-card">
              <h2>Device status</h2>
              <p>Slot {dashboard.device?.slot_at_position_l ?? "–"} @ Position L</p>
              <p>{dashboard.device?.installed_containers ?? 0} / {dashboard.device?.maximum_operational_containers ?? 11} Containers installed</p>
            </div>
            <div className="landing-card detail-card settings-card">
              <h2>Appearance</h2>
              <p>Choose the interface appearance for this browser.</p>
              <ThemeToggle />
            </div>
          </div>
          <DevelopmentControls device={dashboard.device} onChanged={dashboard.refresh} />
          <ContainerDetail container={container} carousel={dashboard.carousel} />
        </section>
      );
    }

    return (
      <>
        <section className="landing-grid">
          <div className="landing-column landing-column--device">
            {dashboard.carousel ? (
              <CarouselView
                carousel={dashboard.carousel}
                containers={dashboard.containers}
                selectedContainer={selectedContainer}
                onSelectContainer={setSelectedContainer}
              />
            ) : null}
            <details className="developer-disclosure">
              <summary>Device controls</summary>
              <DevelopmentControls device={dashboard.device} onChanged={dashboard.refresh} />
            </details>
          </div>
          <div className="landing-column landing-column--summary">
            <NextDoseSummary
              nextDose={dashboard.nextDose}
              onViewWorkflows={() => setView("preparation")}
            />
            <LatestAlertSummary alerts={dashboard.alerts} onViewWorkflows={() => setView("activity")} />
            <PrescriptionSummary
              medications={dashboard.medications}
              schedules={dashboard.schedules}
              onViewAll={() => setView("medications")}
              onAddNew={() => setView("add-medication")}
            />
          </div>
          <div className="landing-column landing-column--schedule">
            <ScheduleCalendar
              schedules={dashboard.schedules}
              medications={dashboard.medications}
              containers={dashboard.containers}
              doseWorkflow={dashboard.doseWorkflow}
              onViewWorkflows={() => setView("schedule")}
            />
          </div>
        </section>
        <details className="workflow-details">
          <summary>Simulation & QA</summary>
          <div className="workflow-details__body">
            <ScheduledDosePanel onChanged={dashboard.refresh} />
            <section className="detail-strip">
              <ContainerDetail container={container} carousel={dashboard.carousel} />
            </section>
          </div>
        </details>
      </>
    );
  })();

  return (
    <div className="app-shell app-frame">
      <AppSidebar current={primaryFor(view)} onNavigate={navigate} />
      <div className="app-frame__main">
        <header className="app-page-header">
          <div>
            <span className="landing-kicker">Medicine Dispensing Device</span>
            <h1>{pageTitle(view)}</h1>
          </div>
          <div className="landing-header-actions">
            <ThemeToggle />
            <div className="landing-system-state">
              <span className={`system-dot ${dashboard.device?.active_fault ? "has-fault" : ""}`} />
              {dashboard.device?.active_fault ?? dashboard.device?.state ?? "Connecting"}
            </div>
          </div>
        </header>
        <main className="landing-workspace app-frame__workspace">
          {dashboard.error ? <div className="error-banner">{dashboard.error}</div> : null}
          {content}
        </main>
      </div>
    </div>
  );
}
