import type { MedicationResponse, PrescriptionResponse, ScheduleResponse } from "../models/api";

interface Props {
  medications: MedicationResponse[];
  prescriptions: PrescriptionResponse[];
  schedules: ScheduleResponse[];
  onAddMedication: () => void;
  onSelectPrescription: (prescriptionId: number) => void;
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
}: Props) {
  const activePrescriptions = prescriptions.filter((item) => item.active);
  const medicationsById = new Map(medications.map((item) => [item.medication_id, item]));

  return (
    <section className="medications-page">
      <div className="medications-page__header">
        <div>
          <span className="landing-kicker">Medication management</span>
          <h1>Medications</h1>
          <p>Review medications, prescriptions, schedules, and preparation impact.</p>
        </div>
        <button className="primary-button" onClick={onAddMedication}>+ Add New</button>
      </div>

      {activePrescriptions.length === 0 ? (
        <section className="medication-empty-state landing-card">
          <div className="medication-empty-state__icon" aria-hidden="true">+</div>
          <h2>No prescriptions configured</h2>
          <p>Add the first medication to define its instructions, dose, duration, and schedule.</p>
          <button className="primary-button" onClick={onAddMedication}>+ Add New</button>
        </section>
      ) : (
        <section className="medication-list-card landing-card">
          <div className="medication-list-card__heading">
            <strong>Prescriptions</strong>
            <span>{activePrescriptions.length}</span>
          </div>
          <div className="medication-page-list">
            {activePrescriptions.map((prescription) => {
              const medication = medicationsById.get(prescription.medication_id);
              const prescriptionSchedules = schedules
                .filter((schedule) => schedule.active && schedule.prescription_id === prescription.prescription_id)
                .sort((a, b) => a.time_of_day.localeCompare(b.time_of_day));
              const times = prescriptionSchedules.map((schedule) => schedule.time_of_day.slice(0, 5));
              return (
                <button
                  type="button"
                  className="medication-page-row"
                  key={prescription.prescription_id}
                  onClick={() => onSelectPrescription(prescription.prescription_id)}
                >
                  <div>
                    <strong>
                      {medication?.name ?? `Medication ${prescription.medication_id}`}
                      {medication?.strength ? ` ${medication.strength}` : ""}
                    </strong>
                    <span>
                      {prescription.dose_quantity} {formUnit(medication?.form, prescription.dose_quantity)} · {frequencyDescription(prescription.frequency)}
                    </span>
                    <span>
                      {prescription.frequency === "AS_NEEDED"
                        ? "As needed — no scheduled time"
                        : times.length ? times.join(" · ") : "Schedule pending"}
                    </span>
                    <span>
                      {prescription.duration_type === "LIFETIME"
                        ? `Starts ${prescription.start_date} · lifetime / no planned end date`
                        : `${prescription.start_date} – ${prescription.end_date ?? "end date pending"}`}
                    </span>
                    {medication?.manufacturer ? <span>Manufacturer: {medication.manufacturer}</span> : null}
                    {prescription.instructions ? <span>Note: {prescription.instructions}</span> : null}
                  </div>
                  <span className="medication-page-row__chevron" aria-hidden="true">›</span>
                </button>
              );
            })}
          </div>
          <div className="medication-list-card__footer">
            <button className="primary-button" onClick={onAddMedication}>+ Add New</button>
          </div>
        </section>
      )}
    </section>
  );
}
