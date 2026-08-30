import { useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import type {
  DeviceResponse,
  MedicationResponse,
  PreparationContainerResponse,
  PreparationDetailResponse,
  PreparationMedicationResponse,
  PreparationTimeSlotResponse,
} from "../models/api";
import { PreparationProgress } from "./PreparationProgress";
import "./PreparationPage.m66.css";

export type PreparationStage = "slots" | "define" | "review";

interface Props {
  selectedDate: string;
  device: DeviceResponse | null;
  onBackToCalendar: () => void;
  onManageSchedule: () => void;
  onAddMedication: () => void;
  onFinished: () => void;
  onStartInsertionOnHome?: (containerId: string | null) => void;
  onResolvePositionL?: () => void;
  onStageChange?: (stage: PreparationStage) => void;
}

function displayContainerId(value: string) {
  return value.replace(/^C-/, "C");
}

function formatSelectedDate(value: string) {
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function formatShortDateTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    day: "2-digit",
    month: "short",
    year: "2-digit",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function formatTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function dateKey(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 10);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(
    date.getDate(),
  ).padStart(2, "0")}`;
}

function statusLabel(value: PreparationContainerResponse["state"]) {
  if (value === "ASSIGNED_INSERTED") return "Assigned and Inserted";
  if (value === "ASSIGNED") return "Assigned";
  return "Unassigned";
}

function timeSlotStatus(slot: PreparationTimeSlotResponse) {
  if (slot.readiness === "READY") return "Ready";
  if (slot.readiness === "INSERTED_NOT_READY") return "Inserted · check required";
  if (slot.readiness === "ASSIGNED") {
    return slot.assigned_container_id
      ? `Assigned · ${displayContainerId(slot.assigned_container_id)}`
      : "Assigned";
  }
  return "Not prepared";
}

function unitLabel(item: PreparationMedicationResponse) {
  const form = item.form?.trim().toLowerCase();
  if (!form) return "unit";
  return item.quantity === 1 ? form : `${form}s`;
}

export function PreparationPage({
  selectedDate,
  device,
  onBackToCalendar,
  onManageSchedule,
  onAddMedication,
  onFinished,
  onStartInsertionOnHome,
  onResolvePositionL,
  onStageChange,
}: Props) {
  const [stage, setStage] = useState<PreparationStage>("slots");
  const [activeDate, setActiveDate] = useState(selectedDate);
  const [slots, setSlots] = useState<PreparationTimeSlotResponse[]>([]);
  const [detail, setDetail] = useState<PreparationDetailResponse | null>(null);
  const [items, setItems] = useState<PreparationMedicationResponse[]>([]);
  const [selectedContainer, setSelectedContainer] = useState<string | null>(null);
  const [medications, setMedications] = useState<MedicationResponse[]>([]);
  const [addMedicationId, setAddMedicationId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function changeStage(next: PreparationStage) {
    setStage(next);
    onStageChange?.(next);
  }

  async function loadSlots(date: string) {
    setBusy(true);
    setError(null);
    try {
      const data = await api.preparationTimeSlots(date);
      setSlots(data);
      setActiveDate(date);
      changeStage("slots");
      setDetail(null);
      setNotice(null);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Unable to load time slots");
    } finally {
      setBusy(false);
    }
  }

  async function loadDetail(eventKey: string) {
    setBusy(true);
    setError(null);
    try {
      const [nextDetail, medicationData] = await Promise.all([
        api.preparationDetail(eventKey),
        api.medications(),
      ]);
      setDetail(nextDetail);
      setItems(nextDetail.event.items);
      setSelectedContainer(nextDetail.event.assigned_container_id);
      setMedications(medicationData);
      setActiveDate(dateKey(nextDetail.event.due_at));
      const firstAvailable = medicationData.find(
        (medication) =>
          !nextDetail.event.items.some(
            (item) => item.medication_id === medication.medication_id,
          ),
      );
      setAddMedicationId(firstAvailable?.medication_id ?? null);
      changeStage("define");
      setNotice(null);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Unable to load preparation");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void loadSlots(selectedDate);
  }, [selectedDate]);

  const availableMedications = useMemo(
    () =>
      medications.filter(
        (medication) =>
          !items.some((item) => item.medication_id === medication.medication_id),
      ),
    [items, medications],
  );

  const selectedContainerDetail = detail?.containers.find(
    (container) => container.container_id === selectedContainer,
  );
  const preparationIsInserted = selectedContainerDetail?.state === "ASSIGNED_INSERTED";

  function changeQuantity(medicationId: number, delta: number) {
    setItems((current) =>
      current.map((item) =>
        item.medication_id === medicationId
          ? { ...item, quantity: Math.max(1, item.quantity + delta) }
          : item,
      ),
    );
  }

  function removeMedication(medicationId: number) {
    setItems((current) => current.filter((item) => item.medication_id !== medicationId));
  }

  function addMedication() {
    if (addMedicationId === null) return;
    const medication = medications.find((item) => item.medication_id === addMedicationId);
    if (!medication) return;
    setItems((current) => [
      ...current,
      {
        medication_id: medication.medication_id,
        medication_name: medication.name,
        strength: medication.strength,
        form: medication.form ?? null,
        quantity: 1,
        notes: null,
        meal_context: null,
      },
    ]);
  }

  function goToReview() {
    setError(null);
    if (items.length === 0) {
      setError("At least one medicine is required for this preparation.");
      return;
    }
    if (!selectedContainer) {
      setError("Select an unassigned Container before continuing to Review.");
      return;
    }
    changeStage("review");
  }

  async function savePreparation(startInsertion: boolean) {
    if (!detail || items.length === 0) return;
    if (!selectedContainer) {
      setError("Select an unassigned Container before saving this preparation.");
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.savePreparation({
        event_key: detail.event.event_key,
        items: items.map((item) => ({
          medication_id: item.medication_id,
          quantity: item.quantity,
        })),
        container_id: selectedContainer,
        actor_id: "caregiver-ui",
        actor_role: "CAREGIVER",
      });

      if (!startInsertion) {
        /*
         * A date can contain multiple dispense events. After saving one
         * Container definition, return to Step 2 for the same date so the
         * caregiver can immediately define the second, third, or later time
         * slot without having to re-select the calendar date.
         */
        const refreshedSlots = await api.preparationTimeSlots(activeDate);
        setSlots(refreshedSlots);
        setDetail(null);
        setSelectedContainer(null);
        setItems([]);
        changeStage("slots");
        setNotice(
          "Container definition saved. Select another time slot on this date, or return to the Calendar.",
        );
        return;
      }

      /*
       * A successful dispense intentionally leaves its Container presented at
       * Base Position L until the caregiver collects it. Do not start a new
       * loading interaction over that physical handoff. The preparation has
       * already been saved, so return Home to complete pickup first.
       */
      if (device?.position_l_state === "FULLY_PRESENT") {
        setNotice(
          "A dispensed Container is waiting at Base Position L. Collect it on Home before starting this insertion.",
        );
        onResolvePositionL?.();
        return;
      }

      await api.refillStart({
        container_id: selectedContainer,
        contents: items.map((item) => ({
          medication_id: item.medication_id,
          quantity: item.quantity,
        })),
      });
      onStartInsertionOnHome?.(selectedContainer);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Unable to save preparation");
    } finally {
      setBusy(false);
    }
  }

  async function cancelContainerAssignment() {
    if (!detail) return;

    const assignedContainer = detail.containers.find(
      (container) =>
        container.selected &&
        container.state === "ASSIGNED" &&
        container.linked_event_key === detail.event.event_key,
    );

    if (!assignedContainer) {
      setError("Only an assigned Container that has not been inserted can be unassigned.");
      return;
    }

    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      /*
       * Preserve the last persisted preparation contents while clearing only
       * the Container assignment. Unsaved quantity/medicine edits in the UI
       * are intentionally not committed by this action.
       */
      await api.savePreparation({
        event_key: detail.event.event_key,
        items: detail.event.items.map((item) => ({
          medication_id: item.medication_id,
          quantity: item.quantity,
        })),
        container_id: null,
        actor_id: "caregiver-ui",
        actor_role: "CAREGIVER",
      });

      const refreshed = await api.preparationDetail(detail.event.event_key);
      setDetail(refreshed);
      setItems(refreshed.event.items);
      setSelectedContainer(refreshed.event.assigned_container_id);
      setNotice(
        `${displayContainerId(assignedContainer.container_id)} assignment cancelled.`,
      );
    } catch (nextError) {
      setError(
        nextError instanceof Error
          ? nextError.message
          : "Unable to cancel Container assignment",
      );
    } finally {
      setBusy(false);
    }
  }


  if (stage === "slots") {
    return (
      <section className="flow-page preparation-flow v5-preparation-page">
        <PreparationProgress activeStep={2} />
        {error ? <div className="error-banner">{error}</div> : null}
        {notice ? <div className="success-banner">{notice}</div> : null}
        <article className="selected-date-banner v5-selected-context">
          <span className="selected-date-banner__icon" aria-hidden="true">▣</span>
          <div>
            <strong>{formatSelectedDate(activeDate)}</strong>
            <span>Selected date for preparation</span>
          </div>
        </article>

        <h2 className="preparation-section-title">Available preparation time slots</h2>
        <div className="preparation-slot-list">
          {slots.length ? slots.map((slot) => (
            <button
              className="preparation-slot-row"
              key={slot.event_key}
              type="button"
              onClick={() => void loadDetail(slot.event_key)}
            >
              <div className="preparation-slot-row__time">
                <strong>{formatTime(slot.due_at)}</strong>
                <span>{slot.items.length} medicine{slot.items.length === 1 ? "" : "s"}</span>
              </div>
              <div className="preparation-slot-row__medicines">
                <span>{slot.items.map((item) => item.medication_name).join(", ")}</span>
                {slot.meal_context ? <em>{slot.meal_context}</em> : null}
                <small
                  className={`preparation-slot-row__status is-${slot.readiness.toLowerCase().replaceAll("_", "-")}`}
                >
                  {timeSlotStatus(slot)}
                </small>
              </div>
              <span className="preparation-slot-row__arrow" aria-hidden="true">
                <span className="preparation-slot-row__arrow-glyph">›</span>
              </span>
            </button>
          )) : (
            <div className="landing-card v5-empty-card">
              {busy ? "Loading time slots…" : "No scheduled preparation on this date."}
            </div>
          )}
        </div>

        <button className="preparation-add-slot" type="button" onClick={onManageSchedule}>
          + Add another time slot
        </button>
        <p className="preparation-help">
          Add or edit a real prescription schedule. Preparation time slots are always derived
          from scheduled medication occurrences.
        </p>
        <div className="v5-flow-footer">
          <button
            className="primary-button v5-back-calendar-button"
            type="button"
            onClick={onBackToCalendar}
          >
            Back to Calendar
          </button>
        </div>
      </section>
    );
  }

  if (!detail) return null;

  if (stage === "review") {
    return (
      <section className="flow-page preparation-flow v5-preparation-page">
        <PreparationProgress activeStep={4} />
        {error ? <div className="error-banner">{error}</div> : null}
        {notice ? <div className="success-banner">{notice}</div> : null}
        <article className="landing-card v5-review-card">
          <div className="v5-review-card__topline">
            <div>
              <small>Container</small>
              <strong>{selectedContainer ? displayContainerId(selectedContainer) : "—"}</strong>
            </div>
            <span className="v5-status-chip">Ready to define</span>
          </div>
          <div className="v5-review-facts">
            <div>
              <small>Insertion point</small>
              <strong>Position L</strong>
            </div>
            <div>
              <small>Preparation date</small>
              <strong>{formatShortDateTime(detail.event.due_at)}</strong>
            </div>
            <div>
              <small>No. of Medicines</small>
              <strong>{items.length}</strong>
            </div>
          </div>
          <div className="v5-review-table">
            <div className="v5-review-table__header">
              <span>Medicine</span><span>Strength</span><span>Quantity</span>
            </div>
            {items.map((item) => (
              <div className="v5-review-table__row" key={item.medication_id}>
                <strong>{item.medication_name}</strong>
                <span>{item.strength ?? "—"}</span>
                <span>{item.quantity}</span>
              </div>
            ))}
          </div>
          <p className="v5-review-note">
            This Container will be labeled with the above contents. Confirm the definition is
            correct before inserting it into the device.
          </p>
        </article>
        <div className="v5-flow-footer v5-flow-footer--review">
          <button
            className="primary-button v5-back-container-button"
            type="button"
            onClick={() => changeStage("define")}
          >
            Back to Container
          </button>
          <div>
            <button
              className="secondary-button"
              type="button"
              disabled={busy || preparationIsInserted}
              onClick={() => void savePreparation(false)}
            >
              Save for later
            </button>
            <button
              className="primary-button"
              type="button"
              disabled={busy || preparationIsInserted}
              onClick={() => void savePreparation(true)}
            >
              ✓ Insert into device
            </button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="flow-page preparation-flow v5-preparation-page">
      <PreparationProgress activeStep={3} />
      {error ? <div className="error-banner">{error}</div> : null}
      {preparationIsInserted ? (
        <div className="preparation-guidance">
          This Container is already inserted in the device. Its contents cannot be edited in place;
          use the Device recovery flow to eject and reprepare it.
        </div>
      ) : null}
      <article className="selected-date-banner selected-date-banner--time v5-selected-context">
        <span className="selected-date-banner__icon" aria-hidden="true">◷</span>
        <div>
          <strong>{formatSelectedDate(activeDate)}</strong>
          <span>
            Selected time slot: <b>{formatTime(detail.event.due_at)}</b>
            {detail.event.meal_context ? ` · ${detail.event.meal_context}` : ""}
          </span>
          <span>{items.length} medicine{items.length === 1 ? "" : "s"} scheduled</span>
        </div>
      </article>

      <div className="preparation-confirm-grid v5-define-grid">
        <article className="landing-card preparation-medicines-card">
          <h2>Medicines to prepare</h2>
          <p>The scheduled medicines are preselected. Adjust this one preparation if needed.</p>
          <div className="preparation-medicine-table">
            <div className="preparation-medicine-table__header">
              <span>Medicine</span><span>Strength</span><span>Quantity</span><span>Notes</span><span />
            </div>
            {items.map((item) => (
              <div className="preparation-medicine-row" key={item.medication_id}>
                <strong>{item.medication_name}</strong>
                <span>{item.strength ?? "—"}</span>
                <div className="quantity-stepper">
                  <button
                    type="button"
                    disabled={preparationIsInserted}
                    aria-label={`Decrease ${item.medication_name}`}
                    onClick={() => changeQuantity(item.medication_id, -1)}
                  >
                    −
                  </button>
                  <strong>{item.quantity}</strong>
                  <button
                    type="button"
                    disabled={preparationIsInserted}
                    aria-label={`Increase ${item.medication_name}`}
                    onClick={() => changeQuantity(item.medication_id, 1)}
                  >
                    +
                  </button>
                </div>
                <span>{item.notes ?? item.meal_context ?? unitLabel(item)}</span>
                <button
                  className="icon-action"
                  type="button"
                  disabled={preparationIsInserted}
                  aria-label={`Remove ${item.medication_name}`}
                  onClick={() => removeMedication(item.medication_id)}
                >
                  ×
                </button>
              </div>
            ))}
          </div>
          <div className="preparation-add-medicine-row">
            <select
              value={addMedicationId ?? ""}
              onChange={(event) =>
                setAddMedicationId(event.target.value ? Number(event.target.value) : null)
              }
              disabled={preparationIsInserted || availableMedications.length === 0}
            >
              <option value="">Select medication</option>
              {availableMedications.map((medication) => (
                <option value={medication.medication_id} key={medication.medication_id}>
                  {medication.name}{medication.strength ? ` — ${medication.strength}` : ""}
                </option>
              ))}
            </select>
            <button
              className="secondary-button"
              type="button"
              disabled={preparationIsInserted || addMedicationId === null}
              onClick={addMedication}
            >
              + Add medicine
            </button>
          </div>
          <button
            className="text-action preparation-new-medication"
            type="button"
            disabled={preparationIsInserted}
            onClick={onAddMedication}
          >
            Medication not found? Go to Add Medication
          </button>
        </article>

        <article className="landing-card preparation-container-card">
          <h2>Select container</h2>
          <p>Choose an unassigned Container. Assigned Containers link to their existing preparation.</p>
          <div className="v5-container-choice-list" role="list">
            {detail.containers.map((container) => {
              const canSelect =
                container.selectable ||
                (container.selected && container.state === "ASSIGNED");
              const linkedElsewhere =
                container.linked_event_key &&
                container.linked_event_key !== detail.event.event_key;
              const canCancelAssignment =
                container.selected &&
                container.state === "ASSIGNED" &&
                container.linked_event_key === detail.event.event_key;
              return (
                <div
                  className={`v5-container-choice state-${container.state.toLowerCase()} ${
                    selectedContainer === container.container_id ? "is-selected" : ""
                  } ${canSelect && !preparationIsInserted ? "is-selectable" : "is-unavailable"}`}
                  key={container.container_id}
                  role="radio"
                  aria-checked={selectedContainer === container.container_id}
                  aria-disabled={!canSelect || preparationIsInserted}
                  tabIndex={canSelect && !preparationIsInserted ? 0 : -1}
                  onClick={() => {
                    if (canSelect && !preparationIsInserted) {
                      setSelectedContainer(container.container_id);
                    }
                  }}
                  onKeyDown={(event) => {
                    if (
                      canSelect &&
                      !preparationIsInserted &&
                      (event.key === "Enter" || event.key === " ")
                    ) {
                      event.preventDefault();
                      setSelectedContainer(container.container_id);
                    }
                  }}
                >
                  <label>
                    <input
                      type="radio"
                      name="preparation-container"
                      value={container.container_id}
                      checked={selectedContainer === container.container_id}
                      disabled={!canSelect || preparationIsInserted}
                      onChange={() => setSelectedContainer(container.container_id)}
                      onClick={(event) => event.stopPropagation()}
                    />
                    <span className="v5-container-choice__copy">
                      <span className="v5-container-choice__title">
                        <strong>{displayContainerId(container.container_id)}</strong>
                        <em>{statusLabel(container.state)}</em>
                      </span>
                      {container.state === "UNASSIGNED" ? (
                        <small>Available for this preparation</small>
                      ) : (
                        <small>
                          {container.preparation_due_at
                            ? formatShortDateTime(container.preparation_due_at)
                            : "Assigned preparation"}
                          {container.medication_names.length
                            ? ` · ${container.medication_names.join(", ")}`
                            : ""}
                          {container.base_position
                            ? ` · Base Position ${container.base_position}`
                            : ""}
                        </small>
                      )}
                    </span>
                  </label>
                  {canCancelAssignment ? (
                    <button
                      className="text-action v5-container-choice__cancel"
                      type="button"
                      disabled={busy}
                      onClick={(event) => {
                        event.stopPropagation();
                        void cancelContainerAssignment();
                      }}
                    >
                      Cancel assignment
                    </button>
                  ) : linkedElsewhere ? (
                    <button
                      className="text-action"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        void loadDetail(container.linked_event_key as string);
                      }}
                    >
                      View
                    </button>
                  ) : null}
                </div>
              );
            })}
          </div>
          <div className="container-state-legend v5-container-legend">
            <span><i className="state-dot state-dot--unassigned" />Unassigned</span>
            <span><i className="state-dot state-dot--assigned" />Assigned</span>
            <span><i className="state-dot state-dot--inserted" />Assigned and Inserted</span>
          </div>
        </article>
      </div>

      <div className="v5-flow-footer">
        <button
          className="primary-button v5-back-time-slots-button"
          type="button"
          onClick={() => void loadSlots(activeDate)}
        >
          Back to Time Slots
        </button>
        <button
          className="primary-button"
          type="button"
          disabled={busy || items.length === 0 || !selectedContainer}
          onClick={goToReview}
        >
          Continue
        </button>
      </div>
    </section>
  );
}
