import { useMemo, useState } from "react";

import { api } from "../api/client";
import type { DeviceResponse, DoseStatusItemResponse, DoseWorkflowOverviewResponse } from "../models/api";

interface Props {
  doseWorkflow: DoseWorkflowOverviewResponse | null;
  device: DeviceResponse | null;
  onChanged: () => Promise<void>;
}

const PICKUP_STATES = new Set(["DISPENSED", "READY_FOR_PICKUP"]);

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

function nextPickup(doses: DoseStatusItemResponse[]): DoseStatusItemResponse | null {
  return (
    doses
      .filter((dose) => PICKUP_STATES.has(dose.state) && dose.container_id)
      .sort((a, b) => a.due_at.localeCompare(b.due_at))[0] ?? null
  );
}

export function HomeDosePickup({ doseWorkflow, device, onChanged }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const dose = useMemo(
    () => nextPickup(doseWorkflow?.doses ?? []),
    [doseWorkflow],
  );

  if (!dose) return null;

  const scheduledDoseId = dose.scheduled_dose_id;
  const atPositionL = device?.position_l_state === "FULLY_PRESENT";
  const physicallyRemoved = device?.position_l_state === "EMPTY";

  async function finishCollection() {
    setBusy(true);
    setError(null);
    try {
      if (device?.simulation_mode) {
        // Simulation explicitly models the caregiver physically taking the
        // presented Container away from Base Position L before the pickup
        // assertion is persisted.
        await api.handoff("EMPTY");
      }

      await api.markCollected(scheduledDoseId, "caregiver-ui");

      if (device?.simulation_mode) {
        // Return to automatic handoff sensing only after the collection event
        // has been persisted. With the ejected Container removed from the
        // handoff, Position L remains available for the next insertion.
        await api.handoff("AUTO");
      }

      await onChanged();
    } catch (nextError) {
      setError(
        nextError instanceof Error
          ? nextError.message
          : "Unable to confirm dose collection",
      );
      if (device?.simulation_mode) {
        try {
          await api.handoff("AUTO");
        } catch {
          // Preserve the original collection failure.
        }
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="landing-card home-pickup-card" data-testid="home-dose-pickup">
      <div className="home-pickup-card__heading">
        <div>
          <span className="home-pickup-card__eyebrow">DOSE READY FOR PICKUP</span>
          <strong>Collect the dispensed Container</strong>
        </div>
        <span className={`home-pickup-card__state ${atPositionL ? "is-present" : ""}`}>
          {atPositionL ? "AT POSITION L" : physicallyRemoved ? "REMOVED" : "CHECK POSITION L"}
        </span>
      </div>

      {error ? <div className="error-banner">{error}</div> : null}

      <div className="home-pickup-card__facts">
        <div>
          <small>Scheduled dose</small>
          <strong>{formatDateTime(dose.due_at)}</strong>
        </div>
        <div>
          <small>Container</small>
          <strong>{dose.container_id}</strong>
        </div>
        <div>
          <small>Pickup point</small>
          <strong>Base Position L</strong>
        </div>
      </div>

      <p className="home-pickup-card__guidance">
        Medication verification is complete. Remove the presented Container from
        Base Position L, then confirm collection. Position L must be clear before
        another Container can be inserted.
      </p>

      <div className="home-pickup-card__actions">
        <button
          className="primary-button"
          type="button"
          disabled={busy || (!device?.simulation_mode && !physicallyRemoved)}
          onClick={() => void finishCollection()}
        >
          {device?.simulation_mode ? "Simulate collection" : "Confirm collected"}
        </button>
      </div>
    </section>
  );
}
