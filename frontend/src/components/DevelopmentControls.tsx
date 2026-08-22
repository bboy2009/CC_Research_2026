import { useState } from "react";

import { api } from "../api/client";
import type { DeviceResponse } from "../models/api";
import { V4QaRunner } from "./V4QaRunner";

interface Props {
  device: DeviceResponse | null;
  onChanged: () => Promise<void>;
}

const faults = [
  "HOMING_FAILURE",
  "MOTION_TIMEOUT",
  "PARTIAL_REMOVAL",
  "UNKNOWN_HANDOFF",
  "MISSING_COMPARTMENT",
  "MOTOR_FAILURE",
  "EJECT_FAILURE",
];

export function DevelopmentControls({ device, onChanged }: Props) {
  const [compartmentId, setCompartmentId] = useState("C-1");
  const [showLoadDialog, setShowLoadDialog] = useState(false);
  const [showResetDialog, setShowResetDialog] = useState(false);
  const [fault, setFault] = useState("MOTOR_FAILURE");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setMessage(null);
    try {
      await action();
      await onChanged();
      return true;
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Action failed");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function loadCompartment() {
    const succeeded = await run(() => api.insert(compartmentId.trim()));
    if (succeeded) {
      setShowLoadDialog(false);
    }
  }

  async function resetSimulation() {
    const succeeded = await run(api.resetSimulation);
    if (succeeded) {
      setShowResetDialog(false);
      window.location.reload();
    }
  }

  const atHome = device?.position_at_slot_l === 1 && device?.homed;

  return (
    <section className="landing-card mechanical-controls-card">
      <div className="mechanical-pad" aria-label="Carousel controls">
        <button
          data-testid="control-eject"
          className="mechanical-action mechanical-action--eject"
          disabled={busy}
          onClick={() => void run(api.eject)}
          title="Eject the compartment currently aligned with Slot L"
        >
          <span className="mechanical-action__icon">▼</span>
          <span>EJECT</span>
        </button>

        <button
          data-testid="control-load"
          className="mechanical-action mechanical-action--load"
          disabled={busy}
          onClick={() => setShowLoadDialog(true)}
          title="Load a labeled compartment at Slot L"
        >
          <span className="mechanical-action__icon">▲</span>
          <span>LOAD</span>
        </button>

        <button
          data-testid="control-rotate-cw"
          className="mechanical-action mechanical-action--cw"
          disabled={busy}
          onClick={() => void run(api.rotateClockwise)}
          title="Rotate clockwise by 30 degrees"
        >
          <span className="mechanical-action__icon">↻</span>
          <span>ROTATE CW</span>
        </button>

        <button
          data-testid="control-home"
          className={`mechanical-action mechanical-action--home ${atHome ? "is-home" : ""}`}
          disabled={busy}
          onClick={() => void run(api.home)}
          title="Home the carrier so Position P1 is aligned with Slot L"
        >
          <span className="mechanical-action__icon">⌂</span>
          <span>HOME</span>
        </button>

        <button
          data-testid="control-rotate-ccw"
          className="mechanical-action mechanical-action--ccw"
          disabled={busy}
          onClick={() => void run(api.rotateCounterClockwise)}
          title="Rotate counter-clockwise by 30 degrees"
        >
          <span className="mechanical-action__icon">↺</span>
          <span>ROTATE CCW</span>
        </button>
      </div>

      <div className="mechanical-status">
        <span>{device?.last_action ?? "Waiting for device status"}</span>
        {device?.active_fault ? <strong>{device.active_fault}</strong> : null}
      </div>

      {showLoadDialog ? (
        <div className="inline-dialog" role="dialog" aria-modal="true" aria-label="Load compartment">
          <div className="inline-dialog__card">
            <h3>Load compartment</h3>
            <p>
              Enter the C-ID being inserted at Slot L. After loading, the carrier
              automatically rotates the compartment away from the access opening and
              presents the nearest empty rotating position at Slot L.
            </p>
            <label>
              Compartment C-ID
              <input
                autoFocus
                value={compartmentId}
                onChange={(event) => setCompartmentId(event.target.value)}
                placeholder="C-1"
              />
            </label>
            <div className="inline-dialog__actions">
              <button className="secondary" onClick={() => setShowLoadDialog(false)}>
                Cancel
              </button>
              <button
                disabled={busy || compartmentId.trim().length < 2}
                onClick={() => void loadCompartment()}
              >
                Load at Slot L
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {showResetDialog ? (
        <div
          className="inline-dialog"
          role="dialog"
          aria-modal="true"
          aria-label="Reset simulation"
        >
          <div className="inline-dialog__card">
            <h3>Reset simulation?</h3>
            <p>
              This permanently deletes all local development product data, including
              patients, medications, schedules, doses, compartments, placements,
              alerts, and event history. The schema is kept intact. The simulator is
              returned to an empty HOME state with P1 at Slot L and the simulated
              clock is reset to the current time.
            </p>
            <div className="inline-dialog__actions">
              <button className="secondary" onClick={() => setShowResetDialog(false)}>
                Cancel
              </button>
              <button
                className="danger"
                disabled={busy}
                onClick={() => void resetSimulation()}
              >
                Reset all data
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <details className="simulation-tools" data-testid="simulation-tools">
        <summary>Simulation tools</summary>
        <div className="simulation-tools__body">
          <button
            className="secondary"
            disabled={busy}
            onClick={() => void run(() => api.light(!(device?.lights_on ?? false)))}
          >
            {device?.lights_on ? "Lights off" : "Lights on"}
          </button>
          <select value={fault} onChange={(event) => setFault(event.target.value)}>
            {faults.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
          <button
            className="danger"
            disabled={busy}
            onClick={() => void run(() => api.fault(fault))}
          >
            Inject fault
          </button>
          <button disabled={busy} onClick={() => void run(api.recover)}>
            Recover
          </button>
          <button
            data-testid="control-reset"
            className="danger"
            disabled={busy}
            onClick={() => setShowResetDialog(true)}
          >
            RESET
          </button>
        </div>
      </details>

      <V4QaRunner onChanged={onChanged} />

      {message ? <p className="control-error">{message}</p> : null}
    </section>
  );
}
