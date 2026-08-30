import { useMemo, useState } from "react";

import { AppSidebar, type PrimaryView } from "./components/AppSidebar";
import { CarouselView } from "./components/CarouselView";
import { ContainerDetail } from "./components/ContainerDetail";
import { DevelopmentControls } from "./components/DevelopmentControls";
import { HomeDosePickup } from "./components/HomeDosePickup";
import { HomeInsertionPanel } from "./components/HomeInsertionPanel";
import { HomeMedicationVerification } from "./components/HomeMedicationVerification";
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
import { PreparationProgress } from "./components/PreparationProgress";
import { ScheduledDosePanel } from "./components/ScheduledDosePanel";
import { ThemeToggle } from "./components/ThemeToggle";
import { useDashboard } from "./hooks/useDashboard";

type View =
  | PrimaryView
  | "add-medication"
  | "edit-medication"
  | "medication-detail"
  | "preparation"
  | "schedule-medication"
  | "schedule-add-medication"
  | "schedule-edit-medication";

type PreparationViewStage = "slots" | "define" | "review";
type ScheduleMedicationIntent = "add-time" | "edit-date";

function pageTitle(view: View, preparationStage: PreparationViewStage) {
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
      if (preparationStage === "define") return "Confirm Preparation";
      if (preparationStage === "review") return "Container Definition";
      return "Preparation for Selected Date";
    case "schedule-medication":
      return "Add Preparation Time";
    case "schedule-add-medication":
      return "Add Medication Schedule";
    case "schedule-edit-medication":
      return "Edit Medication Schedule";
    case "device-settings":
      return "Device & Settings";
    case "activity":
      return "Activity";
    default:
      return "Home";
  }
}

function pageKicker(view: View, preparationStage: PreparationViewStage) {
  if (view === "medications" || view === "add-medication" || view === "edit-medication" || view === "medication-detail") {
    return "Medication management";
  }
  if (
    view === "schedule" ||
    view === "schedule-medication" ||
    view === "schedule-add-medication" ||
    view === "schedule-edit-medication"
  ) {
    return "Medication schedule";
  }
  if (view === "preparation") {
    return preparationStage === "review"
      ? "Confirm before inserting"
      : "Medication schedule";
  }
  if (view === "activity") return "Medication activity";
  if (view === "device-settings") return "Device configuration";
  return "Medicine dispensing device";
}

function primaryFor(view: View): PrimaryView {
  if (view === "add-medication" || view === "edit-medication" || view === "medication-detail") {
    return "medications";
  }
  if (
    view === "preparation" ||
    view === "schedule-medication" ||
    view === "schedule-add-medication" ||
    view === "schedule-edit-medication"
  ) {
    return "schedule";
  }
  return view;
}

function persistedManufacturers(medications: Array<{ manufacturer?: string | null }>) {
  const seen = new Set<string>();
  const values: string[] = [];

  medications.forEach((medication) => {
    const manufacturer = medication.manufacturer?.trim();
    if (!manufacturer) return;
    const key = manufacturer.toLocaleLowerCase();
    if (seen.has(key)) return;
    seen.add(key);
    values.push(manufacturer);
  });

  return values.sort((a, b) => a.localeCompare(b));
}

export default function App() {
  const dashboard = useDashboard();
  const knownManufacturers = useMemo(
    () => persistedManufacturers(dashboard.medications),
    [dashboard.medications],
  );
  const [selectedContainer, setSelectedContainer] = useState<string | null>(null);
  const [selectedPrescriptionId, setSelectedPrescriptionId] = useState<number | null>(null);
  const [selectedPreparationDate, setSelectedPreparationDate] = useState<string | null>(null);
  const [preparationStage, setPreparationStage] = useState<PreparationViewStage>("slots");
  const [scheduleMedicationIntent, setScheduleMedicationIntent] =
    useState<ScheduleMedicationIntent>("add-time");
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
    if (view === "schedule-medication") {
      return (
        <MedicationPage
          medications={dashboard.medications}
          prescriptions={dashboard.prescriptions}
          schedules={dashboard.schedules}
          mode="schedule"
          scheduleIntent={scheduleMedicationIntent}
          preparationDate={selectedPreparationDate}
          onBack={() =>
            setView(scheduleMedicationIntent === "edit-date" ? "schedule" : "preparation")
          }
          onAddMedication={() => setView("schedule-add-medication")}
          onSelectPrescription={(prescriptionId) => {
            setSelectedPrescriptionId(prescriptionId);
            setView("schedule-edit-medication");
          }}
        />
      );
    }

    if (view === "schedule-add-medication") {
      return (
        <NewMedicationFlow
          knownManufacturers={knownManufacturers}
          schedules={dashboard.schedules}
          preferredStartDate={selectedPreparationDate}
          onCancel={() => setView("schedule-medication")}
          onSaved={async () => {
            await dashboard.refresh();
            setView(scheduleMedicationIntent === "edit-date" ? "schedule" : "preparation");
          }}
        />
      );
    }

    if (view === "schedule-edit-medication") {
      const prescription =
        dashboard.prescriptions.find(
          (item) => item.prescription_id === selectedPrescriptionId,
        ) ?? null;
      const medication = prescription
        ? dashboard.medications.find(
            (item) => item.medication_id === prescription.medication_id,
          ) ?? null
        : null;

      if (!prescription || !medication) {
        return (
          <section className="detail-page">
            <div className="error-banner">
              The selected prescription is no longer available.
            </div>
            <button
              className="secondary-button"
              type="button"
              onClick={() => setView("schedule-medication")}
            >
              Back to schedule selection
            </button>
          </section>
        );
      }

      const medicationSchedules = dashboard.schedules.filter(
        (item) =>
          item.prescription_id === prescription.prescription_id && item.active,
      );

      return (
        <NewMedicationFlow
          knownManufacturers={knownManufacturers}
          medication={medication}
          prescription={prescription}
          medicationSchedules={medicationSchedules}
          prescriptionId={prescription.prescription_id}
          schedules={dashboard.schedules}
          initialStep={3}
          onCancel={() =>
            setView(scheduleMedicationIntent === "edit-date" ? "schedule" : "schedule-medication")
          }
          onSaved={async () => {
            await dashboard.refresh();
            setView(scheduleMedicationIntent === "edit-date" ? "schedule" : "preparation");
          }}
        />
      );
    }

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
          knownManufacturers={knownManufacturers}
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
            knownManufacturers={knownManufacturers}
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
      if (!selectedPreparationDate) {
        return (
          <section className="detail-page">
            <div className="error-banner">Select a date on the Schedule calendar first.</div>
            <button className="secondary-button" type="button" onClick={() => setView("schedule")}>Back to Schedule</button>
          </section>
        );
      }
      return (
        <PreparationPage
          selectedDate={selectedPreparationDate}
          device={dashboard.device}
          onBackToCalendar={() => setView("schedule")}
          onManageSchedule={() => {
            setScheduleMedicationIntent("add-time");
            setView("schedule-medication");
          }}
          onAddMedication={() => setView("schedule-add-medication")}
          onStageChange={setPreparationStage}
          onFinished={async () => {
            await dashboard.refresh();
            setView("schedule");
          }}
          onStartInsertionOnHome={(containerId) => {
            setSelectedContainer(containerId);
            setView("home");
            void dashboard.refresh();
          }}
          onResolvePositionL={() => {
            setView("home");
            void dashboard.refresh();
          }}
        />
      );
    }

    if (view === "schedule") {
      return (
        <section className="detail-page v5-schedule-page">
          <PreparationProgress activeStep={1} />
          <ScheduleCalendar
            schedules={dashboard.schedules}
            medications={dashboard.medications}
            containers={dashboard.containers}
            doseWorkflow={dashboard.doseWorkflow}
            variant="schedule"
            selectedDate={selectedPreparationDate}
            onViewWorkflows={() => setView("activity")}
            onSelectDate={(date) => {
              /*
               * Calendar selection is intentionally idempotent. A date can have
               * multiple dispense events, so clicking the already-selected date
               * must not leave the preparation flow and jump into prescription
               * editing. The caregiver can keep the date selected and continue to
               * Step 2 to define the next time slot on that same date.
               */
              setSelectedPreparationDate(date);
            }}
          />
          <div className="v5-flow-footer v5-flow-footer--end">
            <button
              className="secondary-button"
              type="button"
              disabled={!selectedPreparationDate}
              onClick={() => {
                setScheduleMedicationIntent("edit-date");
                setView("schedule-medication");
              }}
            >
              Edit schedule
            </button>
            <button
              className="primary-button"
              type="button"
              disabled={!selectedPreparationDate}
              onClick={() => {
                setPreparationStage("slots");
                setView("preparation");
              }}
            >
              Continue
            </button>
          </div>
        </section>
      );
    }

    if (view === "activity") {
      return (
        <section className="detail-page">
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
                activeInsertion={dashboard.refillOverview?.active ?? null}
                onSelectContainer={setSelectedContainer}
              />
            ) : null}
            <DevelopmentControls device={dashboard.device} onChanged={dashboard.refresh} />
          </div>
          <div className="landing-column landing-column--summary">
            <NextDoseSummary
              nextDose={dashboard.nextDose}
              onViewWorkflows={() => setView("schedule")}
            />
            <LatestAlertSummary alerts={dashboard.alerts} onViewWorkflows={() => setView("activity")} />
            {dashboard.preGateConfirmations.length ? (
              <HomeMedicationVerification
                confirmations={dashboard.preGateConfirmations}
                doseWorkflow={dashboard.doseWorkflow}
                schedules={dashboard.schedules}
                medications={dashboard.medications}
                onChanged={dashboard.refresh}
              />
            ) : null}
            <HomeDosePickup
              doseWorkflow={dashboard.doseWorkflow}
              device={dashboard.device}
              onChanged={dashboard.refresh}
            />
            <PrescriptionSummary
              medications={dashboard.medications}
              schedules={dashboard.schedules}
              onViewAll={() => setView("medications")}
              onAddNew={() => setView("add-medication")}
            />
            {dashboard.refillOverview?.active ? (
              <HomeInsertionPanel
                workflow={dashboard.refillOverview.active}
                device={dashboard.device}
                onChanged={dashboard.refresh}
              />
            ) : null}
          </div>
          <div className="landing-column landing-column--schedule">
            <ScheduleCalendar
              schedules={dashboard.schedules}
              medications={dashboard.medications}
              containers={dashboard.containers}
              doseWorkflow={dashboard.doseWorkflow}
              variant="home"
              selectedDate={selectedPreparationDate}
              onViewWorkflows={() => setView("schedule")}
              onSelectDate={(date) => {
                setSelectedPreparationDate(date);
                setView("schedule");
              }}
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
      <AppSidebar
        current={primaryFor(view)}
        onNavigate={navigate}
        systemState={dashboard.device?.state}
        activeFault={dashboard.device?.active_fault}
      />
      <div className="app-frame__main">
        <header className="app-page-header">
          <div className="app-page-header__title">
            <div className="app-mobile-brand" aria-label="MediCare-taker">
              <span aria-hidden="true">+</span>
              <strong>MediCare<em>-taker</em></strong>
            </div>
            <span className="landing-kicker">{pageKicker(view, preparationStage)}</span>
            <h1>{pageTitle(view, preparationStage)}</h1>
          </div>
          <div className="landing-header-actions">
            <ThemeToggle />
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
