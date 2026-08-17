import { useCallback, useEffect, useState } from "react";

import { api } from "../api/client";
import type {
  DeviceResponse,
  LoadWorkflowResponse,
  MedicationResponse,
  RefillOverviewResponse,
} from "../models/api";

interface Props {
  device: DeviceResponse | null;
  onChanged: () => Promise<void>;
}

function phaseLabel(phase: string) {
  return phase.replaceAll("_", " ");
}

export function GuidedRefill({ device, onChanged }: Props) {
  const [overview, setOverview] = useState<RefillOverviewResponse | null>(null);
  const [medications, setMedications] = useState<MedicationResponse[]>([]);
  const [compartmentId, setCompartmentId] = useState("C-1");
  const [medicationId, setMedicationId] = useState(1);
  const [quantity, setQuantity] = useState(1);
  const [newMedicationName, setNewMedicationName] = useState("Demo medication");
  const [newMedicationStrength, setNewMedicationStrength] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [nextOverview, nextMedications] = await Promise.all([
        api.refill(),
        api.medications(),
      ]);
      setOverview(nextOverview);
      setMedications(nextMedications);
      if (nextMedications.length > 0 && !nextMedications.some((item) => item.medication_id === medicationId)) {
        setMedicationId(nextMedications[0].medication_id);
      }
      setError(null);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Unable to load refill workflow");
    }
  }, [medicationId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await Promise.all([refresh(), onChanged()]);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Workflow action failed");
    } finally {
      setBusy(false);
    }
  }

  const active: LoadWorkflowResponse | null = overview?.active ?? null;

  return (
    <section className="workflow-card">
      <div className="workflow-card__header">
        <div>
          <span className="eyebrow">Caregiver workflow</span>
          <h2>Load / refill compartment</h2>
        </div>
        {active ? <span className="workflow-phase">{phaseLabel(active.phase)}</span> : <span className="workflow-phase workflow-phase--idle">READY TO START</span>}
      </div>

      {error ? <div className="workflow-error">{error}</div> : null}

      {!active ? (
        <div className="workflow-start-grid">
          <div className="workflow-fields">
            <label>
              Compartment C-ID
              <input value={compartmentId} onChange={(event) => setCompartmentId(event.target.value)} />
            </label>
            <label>
              Medication
              <select value={medicationId} onChange={(event) => setMedicationId(Number(event.target.value))} disabled={medications.length === 0}>
                {medications.map((medication) => (
                  <option key={medication.medication_id} value={medication.medication_id}>
                    {medication.name}{medication.strength ? ` — ${medication.strength}` : ""}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Quantity
              <input type="number" min={1} value={quantity} onChange={(event) => setQuantity(Number(event.target.value))} />
            </label>
            <button
              className="primary-action"
              disabled={busy || medications.length === 0 || device?.state !== "READY"}
              onClick={() => run(() => api.refillStart({ compartment_id: compartmentId, contents: [{ medication_id: medicationId, quantity }] }))}
            >
              Start guided load
            </button>
          </div>

          <div className="workflow-side">
            <strong>Needs return / refill</strong>
            <div className="candidate-list">
              {(overview?.needs_refill ?? []).length === 0 ? <span>None currently recorded.</span> : overview?.needs_refill.map((item) => (
                <button key={item.compartment_id} className="candidate-chip" onClick={() => setCompartmentId(item.compartment_id)}>
                  {item.compartment_id} · {item.lifecycle}
                </button>
              ))}
            </div>

            {medications.length === 0 ? (
              <div className="medication-bootstrap">
                <strong>No medication registered</strong>
                <p>Create one small catalog entry so the M3 workflow can be exercised from the UI.</p>
                <input value={newMedicationName} onChange={(event) => setNewMedicationName(event.target.value)} placeholder="Medication name" />
                <input value={newMedicationStrength} onChange={(event) => setNewMedicationStrength(event.target.value)} placeholder="Strength (optional)" />
                <button disabled={busy || !newMedicationName.trim()} onClick={() => run(() => api.createMedication({ medication_id: 1, name: newMedicationName, strength: newMedicationStrength || null }))}>
                  Create medication #1
                </button>
              </div>
            ) : null}
          </div>
        </div>
      ) : (
        <div className="workflow-active">
          <div className="workflow-progress">
            <div><span>Compartment</span><strong>{active.compartment_id}</strong></div>
            <div><span>Station L target</span><strong>{active.target_position_code}</strong></div>
            <div><span>Station L state</span><strong>{active.station_l_state}</strong></div>
            <div><span>Expected</span><strong>{active.requested_contents.map((item) => `${item.medication_name} × ${item.quantity}`).join(", ")}</strong></div>
          </div>

          <div className="workflow-instruction">
            <strong>{active.message}</strong>
            {active.identity_verification ? <span>Identity: {active.identity_verification}</span> : null}
            {active.medication_verification ? <span>Medication: {active.medication_verification}</span> : null}
          </div>

          <div className="workflow-actions">
            {active.phase === "WAITING_FOR_INSERTION" && device?.simulation_mode ? (
              <button className="primary-action" disabled={busy} onClick={() => run(async () => { await api.handoff("FULLY_PRESENT"); await api.refillObserveInsertion(); })}>
                Simulate insertion at L
              </button>
            ) : null}
            {active.phase === "WAITING_FOR_INSERTION" ? (
              <button disabled={busy} onClick={() => run(() => api.refillObserveInsertion())}>Check insertion</button>
            ) : null}
            {(active.phase === "INSERTION_DETECTED" || active.phase === "VERIFICATION_FAILED") ? (
              <button className="primary-action" disabled={busy} onClick={() => run(() => api.refillVerify())}>
                Verify & complete
              </button>
            ) : null}
            {(active.phase === "COMPLETED" || active.phase === "COMPLETED_REPOSITION_FAILED") ? (
              <button className="primary-action" disabled={busy} onClick={() => run(() => api.refillClear())}>
                Load another compartment
              </button>
            ) : null}
            <button className="secondary-action" disabled={busy} onClick={() => run(() => api.refillClear())}>
              Clear workflow
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
