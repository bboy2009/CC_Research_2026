import type { MedicationResponse, PrescriptionResponse, ScheduleResponse } from "../models/api";

interface Props {
  medication: MedicationResponse;
  prescription: PrescriptionResponse;
  schedules: ScheduleResponse[];
  onBack: () => void;
  onEdit: () => void;
}

function frequencyLabel(value: PrescriptionResponse["frequency"]) {
  switch (value) {
    case "ONCE_DAILY": return "Once per day";
    case "TWICE_DAILY": return "Twice per day";
    case "THREE_TIMES_DAILY": return "Three times per day";
    case "EVERY_6_HOURS": return "Every 6 hours";
    case "EVERY_4_HOURS": return "Every 4 hours";
    case "AS_NEEDED": return "As needed";
  }
}

function mealLabel(value: PrescriptionResponse["meal_relationship"]) {
  if (value === "BEFORE_MEAL") return "Before a meal";
  if (value === "AFTER_MEAL") return "After a meal";
  return "No preference";
}

export function MedicationDetail({ medication, prescription, schedules, onBack, onEdit }: Props) {
  const activeSchedules = schedules
    .filter((item) => item.active && item.prescription_id === prescription.prescription_id)
    .sort((a, b) => a.time_of_day.localeCompare(b.time_of_day));

  return (
    <section className="medication-detail-page">
      <div className="detail-page__heading">
        <div>
          <span className="landing-kicker">Prescription detail</span>
          <h1>{medication.name}{medication.strength ? ` ${medication.strength}` : ""}</h1>
        </div>
        <div className="medication-detail__actions">
          <button className="secondary-button" type="button" onClick={onBack}>Back</button>
          <button className="primary-button" type="button" onClick={onEdit}>Edit prescription</button>
        </div>
      </div>

      <div className="medication-detail__grid">
        <section className="landing-card detail-card medication-detail__card">
          <h2>Medication</h2>
          <dl className="medication-detail__list">
            <div><dt>Name</dt><dd>{medication.name}</dd></div>
            <div><dt>Strength</dt><dd>{medication.strength ?? "Not specified"}</dd></div>
            <div><dt>Form</dt><dd>{medication.form ?? "Not specified"}</dd></div>
            <div><dt>Manufacturer</dt><dd>{medication.manufacturer ?? "Not specified"}</dd></div>
          </dl>
        </section>

        <section className="landing-card detail-card medication-detail__card">
          <h2>Prescription</h2>
          <dl className="medication-detail__list">
            <div><dt>Quantity per dose</dt><dd>{prescription.dose_quantity}</dd></div>
            <div><dt>Frequency</dt><dd>{frequencyLabel(prescription.frequency)}</dd></div>
            <div><dt>Meal relationship</dt><dd>{mealLabel(prescription.meal_relationship)}</dd></div>
            <div><dt>Starts</dt><dd>{prescription.start_date}</dd></div>
            <div><dt>Duration</dt><dd>{prescription.duration_type === "LIFETIME" ? "Lifetime / no end date" : `Limited · ${prescription.course_quantity ?? "—"} units`}</dd></div>
            <div><dt>End</dt><dd>{prescription.end_date ?? "No planned end date"}</dd></div>
            <div><dt>Additional note</dt><dd>{prescription.instructions ?? "No additional note"}</dd></div>
          </dl>
        </section>

        <section className="landing-card detail-card medication-detail__card medication-detail__card--wide">
          <h2>Schedule</h2>
          {prescription.frequency === "AS_NEEDED" ? (
            <p>No time needs to be selected because this medication is taken as needed.</p>
          ) : activeSchedules.length ? (
            <div className="medication-detail__times">
              {activeSchedules.map((schedule) => (
                <div key={schedule.schedule_id}>
                  <strong>{schedule.time_of_day.slice(0, 5)}</strong>
                  <span>{schedule.recurrence_rule}</span>
                </div>
              ))}
            </div>
          ) : (
            <p>No active schedule is currently generated.</p>
          )}
        </section>

        <section className="landing-card detail-card medication-detail__card medication-detail__card--wide">
          <h2>Editing and preparation</h2>
          <p>
            Prescription edits are evaluated by the backend. Future schedule and preparation requirements are
            recalculated there, while past dispense and audit history remains unchanged. Any loaded Container
            whose accepted contents no longer match is marked as requiring re-preparation.
          </p>
        </section>
      </div>
    </section>
  );
}
