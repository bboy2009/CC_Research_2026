import type { MedicationResponse, PrescriptionResponse, ScheduleResponse } from "../models/api";

interface Props {
  medications: MedicationResponse[];
  prescriptions: PrescriptionResponse[];
  schedules: ScheduleResponse[];
  onAddMedication: () => void;
  onSelectPrescription: (prescriptionId: number) => void;
  mode?: "manage" | "schedule";
  scheduleIntent?: "add-time" | "edit-date";
  preparationDate?: string | null;
  onBack?: () => void;
}


function formatPreparationDate(value: string | null | undefined) {
  if (!value) return null;
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}


function scheduleOccursOnDate(schedule: ScheduleResponse, dateText: string) {
  if (!schedule.active) return false;
  if (dateText < schedule.start_date) return false;
  if (schedule.end_date && dateText > schedule.end_date) return false;

  const rule = schedule.recurrence_rule.trim().toUpperCase();
  if (rule === "ONCE") return dateText === schedule.start_date;
  if (rule === "DAILY") return true;
  if (rule === "WEEKLY") {
    const start = new Date(`${schedule.start_date}T00:00:00`);
    const candidate = new Date(`${dateText}T00:00:00`);
    const differenceDays = Math.floor(
      (candidate.getTime() - start.getTime()) / 86_400_000,
    );
    return differenceDays >= 0 && differenceDays % 7 === 0;
  }

  return false;
}

function frequencyDescription(value: PrescriptionResponse["frequency"]) {
  switch (value) {
    case "ONCE_DAILY": return "once per day";
    case "TWICE_DAILY": return "twice per day";
    case "THREE_TIMES_DAILY": return "three times per day";
    case "EVERY_6_HOURS": return "every 6 hours";
    case "EVERY_4_HOURS": return "every 4 hours";
    case "AS_NEEDED": return "as needed";
  }
}

function formUnit(form: string | null | undefined, quantity: number) {
  const normalized = (form ?? "dose").toLowerCase();
  const singular = normalized === "packet" ? "packet" : normalized === "capsule" ? "capsule" : normalized === "tablet" ? "tablet" : normalized;
  return quantity === 1 ? singular : `${singular}s`;
}

export function MedicationPage({
  medications,
  prescriptions,
  schedules,
  onAddMedication,
  onSelectPrescription,
  mode = "manage",
  scheduleIntent = "add-time",
  preparationDate = null,
  onBack,
}: Props) {
  const activePrescriptions = prescriptions.filter((item) => item.active);
  const visiblePrescriptions =
    mode === "schedule" &&
    scheduleIntent === "edit-date" &&
    preparationDate
      ? activePrescriptions.filter((prescription) =>
          schedules.some(
            (schedule) =>
              schedule.prescription_id === prescription.prescription_id &&
              scheduleOccursOnDate(schedule, preparationDate),
          ),
        )
      : activePrescriptions;
  const medicationsById = new Map(medications.map((item) => [item.medication_id, item]));

  return (
    <section className={`medications-page ${mode === "schedule" ? "is-schedule-handoff" : ""}`}>
      <div className="v5-page-intro">
        <p>
          {mode === "schedule"
            ? scheduleIntent === "edit-date"
              ? `Edit the schedule defined for ${
                  formatPreparationDate(preparationDate) ?? "the selected date"
                }. Select a prescription below to change its scheduled times.`
              : `Select an existing prescription to edit its real schedule${
                  formatPreparationDate(preparationDate)
                    ? ` for ${formatPreparationDate(preparationDate)}`
                    : ""
                }, or add a new medication and prescription.`
            : "Review medications, prescriptions, schedules, and preparation impact."}
        </p>
        {mode === "schedule" ? (
          <div className="medications-page__actions">
            {onBack ? (
              <button className="secondary-button" type="button" onClick={onBack}>
                ← Back to Preparation
              </button>
            ) : null}
            <button className="primary-button" type="button" onClick={onAddMedication}>
              + Add New Medication
            </button>
          </div>
        ) : null}
      </div>

      {mode === "schedule" ? (
        <div className="schedule-handoff-banner">
          {scheduleIntent === "edit-date"
            ? "This date already has a defined schedule. Select the prescription you want to edit. Saving changes will recalculate the Schedule calendar."
            : "Preparation time slots come from real prescription schedules. Select a prescription below to edit its frequency or scheduled times; after saving, Preparation will be recalculated from the authoritative schedule."}
        </div>
      ) : null}

      {visiblePrescriptions.length === 0 ? (
        <section className="medication-empty-state landing-card">
          <div className="medication-empty-state__icon" aria-hidden="true">+</div>
          <h2>
            {mode === "schedule" && scheduleIntent === "edit-date"
              ? "No editable prescription found for this date"
              : "No prescriptions configured"}
          </h2>
          <p>
            {mode === "schedule" && scheduleIntent === "edit-date"
              ? "Return to the Schedule calendar or add a new medication and prescription."
              : "Add the first medication to define its instructions, dose, duration, and schedule."}
          </p>
          <button className="primary-button" onClick={onAddMedication}>+ Add New</button>
        </section>
      ) : (
        <section className="medication-list-card landing-card">
          <div className="medication-list-card__heading">
            <strong>Prescriptions</strong>
            <span>{visiblePrescriptions.length}</span>
          </div>
          <div className="medication-page-list">
            {visiblePrescriptions.map((prescription) => {
              const medication = medicationsById.get(prescription.medication_id);
              const prescriptionSchedules = schedules
                .filter(
                  (schedule) =>
                    schedule.active &&
                    schedule.prescription_id === prescription.prescription_id,
                )
                .sort((a, b) => a.time_of_day.localeCompare(b.time_of_day));
              const times = prescriptionSchedules.map((schedule) =>
                schedule.time_of_day.slice(0, 5),
              );
              return (
                <button
                  type="button"
                  className="medication-page-row"
                  key={prescription.prescription_id}
                  onClick={() => onSelectPrescription(prescription.prescription_id)}
                >
                  <div className="medication-page-row__copy">
                    <strong>
                      {medication?.name ?? `Medication ${prescription.medication_id}`}
                      {medication?.strength ? ` ${medication.strength}` : ""}
                    </strong>
                    <span>
                      {prescription.dose_quantity} {formUnit(
                        medication?.form,
                        prescription.dose_quantity,
                      )} · {frequencyDescription(prescription.frequency)}
                    </span>
                    <span>
                      {prescription.frequency === "AS_NEEDED"
                        ? "As needed — no scheduled time"
                        : times.length
                          ? times.join(" · ")
                          : "Schedule pending"}
                    </span>
                    <span>
                      {prescription.duration_type === "LIFETIME"
                        ? `Starts ${prescription.start_date} · lifetime / no planned end date`
                        : `${prescription.start_date} – ${
                            prescription.end_date ?? "end date pending"
                          }`}
                    </span>
                    {medication?.manufacturer ? (
                      <span>Manufacturer: {medication.manufacturer}</span>
                    ) : null}
                    {prescription.instructions ? (
                      <span>Note: {prescription.instructions}</span>
                    ) : null}
                    {mode === "schedule" ? (
                      <span className="schedule-edit-hint">Select to edit schedule</span>
                    ) : null}
                  </div>
                  <span className="medication-page-row__action" aria-hidden="true">
                    {mode === "schedule" ? "Edit schedule ›" : "Edit ›"}
                  </span>
                </button>
              );
            })}
          </div>
          <div className="medication-list-card__footer">
            <button className="primary-button" onClick={onAddMedication}>+ Add new</button>
          </div>
        </section>
      )}
    </section>
  );
}
