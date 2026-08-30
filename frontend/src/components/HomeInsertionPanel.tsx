import { useState } from "react";

import { api } from "../api/client";
import type { DeviceResponse, LoadWorkflowResponse } from "../models/api";

interface Props {
  workflow: LoadWorkflowResponse;
  device: DeviceResponse | null;
  onChanged: () => Promise<void>;
}

function phaseLabel(value: string) {
  return value.replaceAll("_", " ");
}

function containerDisplay(id: string) {
  return id.replace(/^C-?/, "C");
}

export function HomeInsertionPanel({ workflow, device, onChanged }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await onChanged();
    } catch (nextError) {
      setError(
        nextError instanceof Error
          ? nextError.message
          : "Unable to update insertion workflow",
      );
    } finally {
      setBusy(false);
    }
  }

  const completed =
    workflow.phase === "COMPLETED" ||
    workflow.phase === "COMPLETED_REPOSITION_FAILED";

  const positionLReadyForCheck =
    workflow.phase === "WAITING_FOR_INSERTION" &&
    workflow.position_l_state === "FULLY_PRESENT";

  const insertionDetected =
    workflow.phase === "INSERTION_DETECTED" ||
    workflow.phase === "VERIFICATION_FAILED" ||
    completed;

  const insertionCheckLabel = completed
    ? "Insertion and verification complete"
    : insertionDetected
      ? "Insertion confirmed at Position L"
      : positionLReadyForCheck
        ? "Container present — insertion check required"
        : "Waiting for container at Position L";

  return (
    <section
      className="landing-card home-insertion-card"
      data-testid="home-insertion-card"
    >
      <div className="home-insertion-card__header">
        <div>
          <span className="home-insertion-card__eyebrow">INSERTION WORKFLOW</span>
          <strong className="home-insertion-card__title">Continue on Home</strong>
        </div>
        <span
          className={`home-insertion-card__phase ${completed ? "is-complete" : ""}`}
        >
          {phaseLabel(workflow.phase)}
        </span>
      </div>

      {error ? <div className="error-banner">{error}</div> : null}

      <div className="home-insertion-card__facts">
        <div>
          <small>Container</small>
          <strong>{containerDisplay(workflow.container_id)}</strong>
        </div>
        <div>
          <small>Insertion point</small>
          <strong>Position L</strong>
        </div>
        <div>
          <small>Target slot</small>
          <strong>{workflow.target_slot_code}</strong>
        </div>
        <div>
          <small>Device state</small>
          <strong>{phaseLabel(workflow.position_l_state)}</strong>
        </div>
      </div>

      <div className="home-insertion-card__body">
        <div
          className={`home-insertion-check ${
            insertionDetected
              ? "is-confirmed"
              : positionLReadyForCheck
                ? "is-ready"
                : "is-waiting"
          }`}
        >
          <span>BASE POSITION L INSERTION CHECK</span>
          <strong>{insertionCheckLabel}</strong>
          <small>
            {positionLReadyForCheck
              ? "Run Check Position L before verification and storage."
              : insertionDetected
                ? "The container has passed the physical-presence check at Position L."
                : "Insert the assigned container at Position L, then check its presence."}
          </small>
        </div>
        <div className="home-insertion-card__message">{workflow.message}</div>
        <div className="home-insertion-card__medicines">
          <span>Expected contents</span>
          <strong>
            {workflow.requested_contents
              .map((item) => `${item.medication_name} × ${item.quantity}`)
              .join(", ")}
          </strong>
        </div>
      </div>

      <div className="home-insertion-card__actions">
        {workflow.phase === "WAITING_FOR_INSERTION" &&
        device?.simulation_mode &&
        workflow.position_l_state !== "FULLY_PRESENT" ? (
          <button
            className="secondary-button"
            type="button"
            disabled={busy}
            onClick={() => void run(() => api.handoff("FULLY_PRESENT"))}
          >
            Simulate container at L
          </button>
        ) : null}

        {workflow.phase === "WAITING_FOR_INSERTION" ? (
          <button
            className="primary-button"
            type="button"
            disabled={busy}
            onClick={() => void run(() => api.refillObserveInsertion())}
          >
            Check Position L
          </button>
        ) : null}

        {workflow.phase === "INSERTION_DETECTED" ||
        workflow.phase === "VERIFICATION_FAILED" ? (
          <button
            className="primary-button"
            type="button"
            disabled={busy}
            onClick={() => void run(() => api.refillVerify())}
          >
            Verify & store
          </button>
        ) : null}

        {completed ? (
          <button
            className="primary-button"
            type="button"
            disabled={busy}
            onClick={() => void run(() => api.refillClear())}
          >
            Finish insertion
          </button>
        ) : null}

        {!completed ? (
          <button
            className="secondary-button"
            type="button"
            disabled={busy}
            onClick={() => void run(() => api.refillClear())}
          >
            Cancel insertion
          </button>
        ) : null}
      </div>
    </section>
  );
}
