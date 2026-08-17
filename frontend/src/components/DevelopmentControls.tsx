import { useState } from "react";

import { api } from "../api/client";
import type { DeviceResponse } from "../models/api";

interface Props {
  device: DeviceResponse | null;
  onChanged: () => Promise<void>;
}

const stations = "ABCDEFGHIJKL".split("");
const faults = [
  "HOMING_FAILURE",
  "MOTION_TIMEOUT",
  "PARTIAL_REMOVAL",
  "UNKNOWN_HANDOFF",
  "MISSING_COMPARTMENT",
  "MOTOR_FAILURE",
];

export function DevelopmentControls({ device, onChanged }: Props) {
  const [expanded, setExpanded] = useState(false);
  const [position, setPosition] = useState(1);
  const [station, setStation] = useState("A");
  const [compartmentId, setCompartmentId] = useState("C-1");
  const [fault, setFault] = useState("MOTOR_FAILURE");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setMessage(null);
    try {
      await action();
      await onChanged();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Action failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={`panel controls-panel ${expanded ? "is-expanded" : "is-collapsed"}`}>
      <div className="panel__heading controls-panel__heading">
        <div>
          <span className="eyebrow">Development mode</span>
          <h2>Simulator controls</h2>
        </div>
        <div className="controls-panel__actions">
          <span className="simulation-chip">SIMULATED</span>
          <button
            type="button"
            className="secondary compact"
            aria-expanded={expanded}
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? "Hide controls" : "Show controls"}
          </button>
        </div>
      </div>

      {!expanded ? (
        <div className="controls-summary">
          <span className="controls-summary__label">Last simulator action</span>
          <strong>{device?.last_action ?? "Waiting for simulator status"}</strong>
        </div>
      ) : (
        <div className="control-groups-grid">
          <div className="control-group">
            <h3>Reference & motion</h3>
            <button disabled={busy} onClick={() => void run(api.home)}>Home device</button>
            <div className="control-row">
              <label>
                Position
                <select value={position} onChange={(e) => setPosition(Number(e.target.value))}>
                  {Array.from({ length: 12 }, (_, index) => (
                    <option key={index + 1} value={index + 1}>
                      P{String(index + 1).padStart(2, "0")}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Station
                <select value={station} onChange={(e) => setStation(e.target.value)}>
                  {stations.map((value) => <option key={value}>{value}</option>)}
                </select>
              </label>
              <button disabled={busy} onClick={() => void run(() => api.move(position, station))}>
                Move
              </button>
            </div>
          </div>

          <div className="control-group">
            <h3>Station L</h3>
            <div className="control-row">
              <input
                value={compartmentId}
                onChange={(e) => setCompartmentId(e.target.value)}
                aria-label="Compartment ID"
              />
              <button disabled={busy} onClick={() => void run(() => api.insert(compartmentId))}>
                Insert at L
              </button>
              <button className="secondary" disabled={busy} onClick={() => void run(api.remove)}>
                Remove at L
              </button>
            </div>
            <div className="control-row">
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void run(() => api.handoff("UNSAFE_PARTIAL"))}
              >
                Partial removal
              </button>
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void run(() => api.handoff("UNKNOWN"))}
              >
                Unknown L state
              </button>
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void run(() => api.handoff("AUTO"))}
              >
                Auto L state
              </button>
            </div>
          </div>

          <div className="control-group">
            <h3>Lighting & faults</h3>
            <div className="control-row">
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void run(() => api.light(!(device?.lights_on ?? false)))}
              >
                {device?.lights_on ? "Lights off" : "Lights on"}
              </button>
              <select value={fault} onChange={(e) => setFault(e.target.value)} aria-label="Fault type">
                {faults.map((value) => <option key={value}>{value}</option>)}
              </select>
              <button className="danger" disabled={busy} onClick={() => void run(() => api.fault(fault))}>
                Inject fault
              </button>
              <button disabled={busy} onClick={() => void run(api.recover)}>Recover</button>
            </div>
          </div>
        </div>
      )}

      {message ? <p className="control-error">{message}</p> : null}
      {expanded ? <p className="last-action">{device?.last_action ?? "Waiting for simulator status"}</p> : null}
    </section>
  );
}
