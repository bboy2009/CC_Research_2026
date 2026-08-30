import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import type {
  DoseEventStatusItemResponse,
  DoseWorkflowOverviewResponse,
} from "../models/api";

interface ScheduledDosePanelProps {
  onChanged: () => Promise<void>;
}

const TERMINAL_STATES = new Set([
  "COLLECTED",
  "NOT_COLLECTED",
  "AMBIGUOUS_PICKUP",
  "BLOCKED",
  "FAILED",
  "CANCELLED",
]);

function stateTone(state: string) {
  if (state === "READY_FOR_PICKUP" || state === "COLLECTED") return "success";
  if (
    state === "WAITING_FOR_ACCESS" ||
    state === "NOT_COLLECTED" ||
    state === "MIXED"
  ) {
    return "warning";
  }
  if (state === "BLOCKED" || state === "FAILED" || state === "AMBIGUOUS_PICKUP") {
    return "danger";
  }
  return "normal";
}

function eventLabel(event: DoseEventStatusItemResponse) {
  const count = event.scheduled_dose_ids.length;
  return count === 1 ? `Dose #${event.scheduled_dose_ids[0]}` : `${count} schedules`;
}

export function ScheduledDosePanel({ onChanged }: ScheduledDosePanelProps) {
  const [overview, setOverview] = useState<DoseWorkflowOverviewResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setOverview(await api.doseWorkflow());
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load dose workflow state.");
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 1500);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const currentEvent = useMemo(
    () =>
      overview?.events.find((event) =>
        event.scheduled_dose_ids.some((doseId) => {
          const dose = overview.doses.find((item) => item.scheduled_dose_id === doseId);
          return dose != null && !TERMINAL_STATES.has(dose.state);
        }),
      ) ?? null,
    [overview],
  );

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await refresh();
      await onChanged();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Dose workflow action failed.");
    } finally {
      setBusy(false);
    }
  }

  async function simulateCollected() {
    if (!currentEvent || !overview) return;
    await api.handoff("EMPTY");
    for (const doseId of currentEvent.scheduled_dose_ids) {
      const dose = overview.doses.find((item) => item.scheduled_dose_id === doseId);
      if (
        dose &&
        ["DISPENSED", "READY_FOR_PICKUP", "AMBIGUOUS_PICKUP"].includes(dose.state)
      ) {
        await api.markCollected(doseId, "caregiver-ui");
      }
    }
    await api.handoff("AUTO");
  }

  async function simulateAmbiguous() {
    await api.handoff("UNKNOWN");
    await api.advanceClock(6);
  }

  return (
    <section className="panel dose-panel">
      <div className="panel__heading dose-panel__heading">
        <div>
          <span className="eyebrow">M4 Scheduled Dose</span>
          <h2>Scheduled-dose workflow</h2>
        </div>
        <div className="dose-clock">
          <span>Simulated clock</span>
          <strong>{overview ? new Date(overview.now).toLocaleString() : "—"}</strong>
        </div>
      </div>

      {error ? <div className="error-banner">{error}</div> : null}

      <div className="dose-toolbar">
        <button disabled={busy} onClick={() => void run(() => api.doseTick())}>
          Run scheduler
        </button>
        <button disabled={busy} onClick={() => void run(() => api.advanceClock(1))}>
          +1 minute
        </button>
        <button disabled={busy} onClick={() => void run(() => api.advanceClock(15))}>
          +15 minutes
        </button>
        <button disabled={busy} onClick={() => void run(() => api.advanceClock(60))}>
          +1 hour
        </button>
      </div>

      {currentEvent ? (
        <div className={`dose-current dose-current--${stateTone(currentEvent.state)}`}>
          <div>
            <span className="eyebrow">Current dispense event</span>
            <strong>{eventLabel(currentEvent)}</strong>
            <span>Due {new Date(currentEvent.due_at).toLocaleString()}</span>
          </div>
          <div>
            <span className="eyebrow">State</span>
            <strong>{currentEvent.state.replaceAll("_", " ")}</strong>
            <span>{currentEvent.container_id ?? "Container not yet assigned"}</span>
          </div>
        </div>
      ) : (
        <div className="dose-empty">
          No active scheduled dose. Advance the simulated clock when a schedule is configured.
        </div>
      )}

      {currentEvent && ["DISPENSED", "READY_FOR_PICKUP"].includes(currentEvent.state) ? (
        <div className="dose-pickup-actions">
          <span>Pickup simulation</span>
          <button disabled={busy} onClick={() => void run(simulateCollected)}>
            Simulate collection
          </button>
          <button disabled={busy} onClick={() => void run(() => api.advanceClock(6))}>
            Simulate no collection
          </button>
          <button disabled={busy} onClick={() => void run(simulateAmbiguous)}>
            Simulate ambiguous pickup
          </button>
        </div>
      ) : null}

      <div className="dose-history">
        {(overview?.events ?? []).slice(-6).reverse().map((event) => (
          <div className="dose-history__row" key={event.event_key}>
            <span title={event.scheduled_dose_ids.map((id) => `#${id}`).join(", ")}>
              {eventLabel(event)}
            </span>
            <span>{new Date(event.due_at).toLocaleString()}</span>
            <strong>{event.state.replaceAll("_", " ")}</strong>
            <span>{event.container_id ?? "—"}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
