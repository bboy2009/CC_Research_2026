import { useMemo, useState } from "react";

import { api } from "../api/client";
import type {
  DoseWorkflowOverviewResponse,
  MedicationResponse,
  PreGateConfirmationResponse,
  ScheduleResponse,
} from "../models/api";

interface Props {
  confirmations: PreGateConfirmationResponse[];
  doseWorkflow: DoseWorkflowOverviewResponse | null;
  schedules: ScheduleResponse[];
  medications: MedicationResponse[];
  onChanged: () => Promise<void>;
}

function displayContainerId(value: string) {
  return value.replace(/^C-?/, "C");
}

function formatDateTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function eventKeyTimestamp(value: string) {
  /*
   * event_key is an internal identity and can contain a suffix such as
   * "::legacy:exact-time". Extract only the leading ISO timestamp when a
   * ScheduledDose is unavailable.
   */
  const match = value.match(
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?/,
  );
  return match?.[0] ?? value;
}

export function HomeMedicationVerification({
  confirmations,
  doseWorkflow,
  schedules,
  medications,
  onChanged,
}: Props) {
  const confirmation = confirmations[0] ?? null;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [overrideAcknowledged, setOverrideAcknowledged] = useState(false);

  const expectedContents = useMemo(() => {
    if (!confirmation) return [];

    const doseById = new Map(
      (doseWorkflow?.doses ?? []).map((dose) => [dose.scheduled_dose_id, dose]),
    );
    const scheduleById = new Map(schedules.map((schedule) => [schedule.schedule_id, schedule]));
    const medicationById = new Map(
      medications.map((medication) => [medication.medication_id, medication]),
    );
    const quantities = new Map<number, number>();

    confirmation.scheduled_dose_ids.forEach((doseId) => {
      const dose = doseById.get(doseId);
      if (!dose) return;
      const schedule = scheduleById.get(dose.schedule_id);
      if (!schedule) return;
      quantities.set(
        schedule.medication_id,
        (quantities.get(schedule.medication_id) ?? 0) + schedule.quantity,
      );
    });

    return [...quantities.entries()].map(([medicationId, quantity]) => {
      const medication = medicationById.get(medicationId);
      return {
        medicationId,
        quantity,
        label: medication
          ? `${medication.name}${medication.strength ? ` ${medication.strength}` : ""}`
          : `Medication #${medicationId}`,
      };
    });
  }, [confirmation, doseWorkflow, medications, schedules]);

  if (!confirmation) return null;

  const mismatch = confirmation.advisory_decision === "MISMATCH";
  const match = confirmation.advisory_decision === "MATCH";

  const scheduledDoseTime =
    confirmation.scheduled_dose_ids
      .map((doseId) =>
        (doseWorkflow?.doses ?? []).find(
          (dose) => dose.scheduled_dose_id === doseId,
        ),
      )
      .find((dose) => dose != null)?.due_at ??
    eventKeyTimestamp(confirmation.event_key);

  async function decide(approved: boolean, override = false) {
    setBusy(true);
    setError(null);
    try {
      await api.decidePreGateConfirmation(confirmation.confirmation_id, {
        approved,
        override_mismatch_acknowledged: override,
      });
      setOverrideAcknowledged(false);
      await onChanged();
    } catch (nextError) {
      setError(
        nextError instanceof Error
          ? nextError.message
          : "Unable to record caregiver confirmation",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={`landing-card medication-verification-card ${mismatch ? "has-mismatch" : ""}`}>
      <div className="medication-verification-card__header">
        <div>
          <span>MEDICATION VERIFICATION</span>
          <strong>Caregiver confirmation required</strong>
        </div>
        <span className={`medication-verification-card__decision ${match ? "is-match" : mismatch ? "is-mismatch" : "is-pending"}`}>
          {confirmation.advisory_decision ?? "PENDING"}
        </span>
      </div>

      {confirmations.length > 1 ? (
        <div className="medication-verification-card__pending-count">
          {confirmations.length} confirmations are waiting. Complete this one first.
        </div>
      ) : null}

      {error ? <div className="error-banner">{error}</div> : null}

      <div className="medication-verification-card__facts">
        <div>
          <small>Scheduled dose</small>
          <strong>{formatDateTime(scheduledDoseTime)}</strong>
        </div>
        <div>
          <small>Container</small>
          <strong>{displayContainerId(confirmation.container_id)}</strong>
        </div>
        <div>
          <small>Inspection position</small>
          <strong>Base Position A</strong>
        </div>
      </div>

      <div className="medication-verification-card__expected">
        <span>Expected medication</span>
        {expectedContents.length ? (
          expectedContents.map((item) => (
            <strong key={item.medicationId}>
              {item.label} × {item.quantity}
            </strong>
          ))
        ) : (
          <strong>Scheduled medication details unavailable</strong>
        )}
      </div>

      {mismatch ? (
        <div className="medication-verification-card__warning">
          <strong>Medication mismatch reported.</strong>
          <span>Reject the dose, or explicitly acknowledge the mismatch before overriding it.</span>
          <label>
            <input
              type="checkbox"
              checked={overrideAcknowledged}
              onChange={(event) => setOverrideAcknowledged(event.target.checked)}
            />
            I acknowledge the mismatch and want to continue.
          </label>
        </div>
      ) : (
        <div className="medication-verification-card__guidance">
          Confirm only after checking that the medication at Base Position A matches the scheduled dose.
        </div>
      )}

      <div className="medication-verification-card__actions">
        <button
          className="secondary-button medication-verification-card__reject"
          type="button"
          disabled={busy}
          onClick={() => void decide(false)}
        >
          Reject
        </button>

        {mismatch ? (
          <button
            className="primary-button"
            type="button"
            disabled={busy || !overrideAcknowledged}
            onClick={() => void decide(true, true)}
          >
            Override and confirm
          </button>
        ) : (
          <button
            className="primary-button"
            type="button"
            disabled={busy}
            onClick={() => void decide(true)}
          >
            Confirm medication
          </button>
        )}
      </div>
    </section>
  );
}
