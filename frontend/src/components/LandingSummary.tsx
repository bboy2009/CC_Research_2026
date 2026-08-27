import { useMemo, useState } from "react";

import type {
  AlertResponse,
  ContainerResponse,
  DoseStatusItemResponse,
  DoseWorkflowOverviewResponse,
  MedicationResponse,
  NextDoseResponse,
  ScheduleResponse,
} from "../models/api";

interface SummaryProps {
  nextDose: NextDoseResponse | null;
  alerts: AlertResponse[];
  medications: MedicationResponse[];
  schedules: ScheduleResponse[];
  containers: ContainerResponse[];
  doseWorkflow: DoseWorkflowOverviewResponse | null;
  onViewWorkflows: () => void;
  onViewAll: () => void;
  onAddNew: () => void;
}

interface ProjectedDoseItem {
  medication_id: number;
  quantity: number;
  label: string;
}

interface ProjectedDispenseEvent {
  key: string;
  date: Date;
  dateText: string;
  items: ProjectedDoseItem[];
}

const successfullyDispensedStates = new Set([
  "DISPENSED",
  "COLLECTED",
  "NOT_COLLECTED",
  "AMBIGUOUS_PICKUP",
]);

const failedDispenseStates = new Set(["BLOCKED"]);

function formatDateTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function formatRecurrence(schedule: ScheduleResponse) {
  const rule = schedule.recurrence_rule.trim().toUpperCase();
  if (rule === "DAILY") {
    return schedule.end_date ? `daily, ends ${schedule.end_date}` : "daily, no end date";
  }
  if (rule === "WEEKLY") {
    return schedule.end_date ? `weekly, ends ${schedule.end_date}` : "weekly, no end date";
  }
  if (rule === "ONCE") return `once on ${schedule.start_date}`;
  return schedule.recurrence_rule;
}

function isoDate(year: number, monthIndex: number, day: number) {
  return `${year}-${String(monthIndex + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function daysInMonth(year: number, monthIndex: number) {
  return new Date(year, monthIndex + 1, 0).getDate();
}

function scheduleOccursOn(schedule: ScheduleResponse, dateText: string) {
  if (!schedule.active) return false;
  if (dateText < schedule.start_date) return false;
  if (schedule.end_date && dateText > schedule.end_date) return false;

  const rule = schedule.recurrence_rule.trim().toUpperCase();
  if (rule === "ONCE") return dateText === schedule.start_date;
  if (rule === "DAILY") return true;
  if (rule === "WEEKLY") {
    const start = new Date(`${schedule.start_date}T00:00:00`);
    const candidate = new Date(`${dateText}T00:00:00`);
    const differenceDays = Math.floor((candidate.getTime() - start.getTime()) / 86_400_000);
    return differenceDays >= 0 && differenceDays % 7 === 0;
  }
  return false;
}

function datePart(value: string) {
  return value.slice(0, 10);
}

function projectedDispenseEvents(
  schedules: ScheduleResponse[],
  medications: MedicationResponse[],
  from: Date,
  horizonDays = 90,
): ProjectedDispenseEvent[] {
  const medicationById = new Map(medications.map((item) => [item.medication_id, item]));
  const grouped = new Map<string, Map<number, ProjectedDoseItem>>();
  const eventDates = new Map<string, Date>();

  for (let offset = 0; offset <= horizonDays; offset += 1) {
    const candidate = new Date(from);
    candidate.setHours(0, 0, 0, 0);
    candidate.setDate(candidate.getDate() + offset);
    const dateText = isoDate(candidate.getFullYear(), candidate.getMonth(), candidate.getDate());

    for (const schedule of schedules) {
      if (!scheduleOccursOn(schedule, dateText)) continue;

      const [hourText = "0", minuteText = "0"] = schedule.time_of_day.split(":");
      const occurrence = new Date(candidate);
      occurrence.setHours(Number(hourText), Number(minuteText), 0, 0);
      if (occurrence < from) continue;

      const key = `${dateText}T${String(hourText).padStart(2, "0")}:${String(minuteText).padStart(2, "0")}`;
      const items = grouped.get(key) ?? new Map<number, ProjectedDoseItem>();
      const medication = medicationById.get(schedule.medication_id);
      const existing = items.get(schedule.medication_id);

      items.set(schedule.medication_id, {
        medication_id: schedule.medication_id,
        quantity: (existing?.quantity ?? 0) + schedule.quantity,
        label: medication
          ? `${medication.name}${medication.strength ? ` ${medication.strength}` : ""}`
          : `Medication #${schedule.medication_id}`,
      });
      grouped.set(key, items);
      eventDates.set(key, occurrence);
    }
  }

  return [...grouped.entries()]
    .map(([key, items]) => ({
      key,
      date: eventDates.get(key) ?? from,
      dateText: key.slice(0, 10),
      items: [...items.values()].sort((a, b) => a.medication_id - b.medication_id),
    }))
    .sort((a, b) => a.date.getTime() - b.date.getTime());
}

function containerMatchesEvent(
  container: ContainerResponse,
  event: ProjectedDispenseEvent,
) {
  if (
    !container.active ||
    container.content_validity !== "MATCHED" ||
    container.assignment_state !== "ASSIGNED" ||
    container.storage_outcome !== "ACCEPTED_ASSIGNED"
  )
    return false;

  const actual = container.contents.filter((item) => item.quantity > 0);
  if (actual.length !== event.items.length) return false;

  const actualByMedication = new Map(
    actual.map((item) => [item.medication_id, item.quantity]),
  );

  return event.items.every(
    (item) => actualByMedication.get(item.medication_id) === item.quantity,
  );
}

function eventIsLoaded(event: ProjectedDispenseEvent, containers: ContainerResponse[]) {
  return containers.some((container) => containerMatchesEvent(container, event));
}

function eventLabel(event: ProjectedDispenseEvent) {
  if (event.items.length === 0) return "Medication not configured";
  if (event.items.length === 1) return event.items[0]?.label ?? "Medication";
  const first = event.items[0]?.label ?? "Medication";
  return `${first} + ${event.items.length - 1} more`;
}

function latestDispensedDose(doses: DoseStatusItemResponse[]) {
  return [...doses]
    .filter((dose) => successfullyDispensedStates.has(dose.state))
    .sort((a, b) => b.due_at.localeCompare(a.due_at))[0] ?? null;
}

export function NextDoseSummary({
  nextDose,
  onViewWorkflows,
}: Pick<SummaryProps, "nextDose" | "onViewWorkflows">) {
  return (
    <section className="landing-card next-dose-card">
      <div className="summary-card__heading">
        <span>NEXT SCHEDULED DOSE</span>
        <button className="text-action" onClick={onViewWorkflows}>View All</button>
      </div>
      {nextDose ? (
        <>
          <strong className="summary-card__primary">{formatDateTime(nextDose.dose.due_at)}</strong>
          <button className="summary-card__link" onClick={onViewWorkflows}>
            {nextDose.container_id ? `Container ${nextDose.container_id}` : "Container not assigned"}
          </button>
        </>
      ) : (
        <strong className="summary-card__primary">No dose scheduled</strong>
      )}
    </section>
  );
}

export function LatestAlertSummary({
  alerts,
  onViewWorkflows,
}: Pick<SummaryProps, "alerts" | "onViewWorkflows">) {
  const latest = [...alerts]
    .filter((item) => item.state === "ACTIVE")
    .sort((a, b) => b.created_at.localeCompare(a.created_at))[0] ?? null;

  return (
    <section className={`landing-card alert-summary-card ${latest ? "has-alert" : ""}`}>
      <div className="summary-card__heading">
        <span>LATEST ALERT</span>
        <button className="text-action" onClick={onViewWorkflows}>View All</button>
      </div>
      {latest ? (
        <>
          <strong className="summary-card__primary alert-text">{latest.message}</strong>
          <span className="summary-card__secondary">{formatDateTime(latest.created_at)}</span>
        </>
      ) : (
        <>
          <strong className="summary-card__primary">No active alerts</strong>
          <span className="summary-card__secondary">Device is operating normally</span>
        </>
      )}
    </section>
  );
}

export function PrescriptionSummary({
  medications,
  schedules,
  onViewAll,
  onAddNew,
}: Pick<SummaryProps, "medications" | "schedules" | "onViewAll" | "onAddNew">) {
  const medicationById = new Map(medications.map((item) => [item.medication_id, item]));
  const rows = schedules.filter((item) => item.active).slice(0, 4);

  return (
    <section className="landing-card prescriptions-card">
      <div className="summary-card__heading">
        <span>PRESCRIPTIONS</span>
        <button className="text-action" onClick={onViewAll}>View All</button>
      </div>
      <div className="prescription-list">
        {rows.length ? rows.map((schedule) => {
          const medication = medicationById.get(schedule.medication_id);
          const label = medication
            ? `${medication.name}${medication.strength ? ` ${medication.strength}` : ""}`
            : `Medication #${schedule.medication_id}`;
          return (
            <div className="prescription-row" key={schedule.schedule_id}>
              <strong>{label}</strong>
              <span>{formatRecurrence(schedule)}</span>
            </div>
          );
        }) : <p className="empty-summary">No prescriptions configured.</p>}
      </div>
      <button className="summary-add-action" onClick={onAddNew}>Add New</button>
    </section>
  );
}

export function ScheduleCalendar({
  schedules,
  medications,
  containers,
  doseWorkflow,
  onViewWorkflows,
}: Pick<
  SummaryProps,
  "schedules" | "medications" | "containers" | "doseWorkflow" | "onViewWorkflows"
>) {
  const simulatedNow = useMemo(
    () => new Date(doseWorkflow?.now ?? new Date().toISOString()),
    [doseWorkflow?.now],
  );
  const [monthOffset, setMonthOffset] = useState(0);
  const viewDate = useMemo(() => {
    const date = new Date(simulatedNow);
    date.setDate(1);
    date.setMonth(date.getMonth() + monthOffset);
    return date;
  }, [monthOffset, simulatedNow]);

  const projected = useMemo(
    () => projectedDispenseEvents(schedules, medications, simulatedNow),
    [medications, schedules, simulatedNow],
  );

  const year = viewDate.getFullYear();
  const monthIndex = viewDate.getMonth();
  const firstWeekday = new Date(year, monthIndex, 1).getDay();
  const monthDays = daysInMonth(year, monthIndex);
  const todayText = isoDate(simulatedNow.getFullYear(), simulatedNow.getMonth(), simulatedNow.getDate());

  const successfulDates = new Set<string>();
  const failedDates = new Set<string>();
  doseWorkflow?.doses.forEach((dose) => {
    if (successfullyDispensedStates.has(dose.state)) successfulDates.add(datePart(dose.due_at));
    if (failedDispenseStates.has(dose.state)) failedDates.add(datePart(dose.due_at));
  });

  const projectedByDate = new Map<string, ProjectedDispenseEvent[]>();
  projected.forEach((event) => {
    const events = projectedByDate.get(event.dateText) ?? [];
    events.push(event);
    projectedByDate.set(event.dateText, events);
  });

  const lastDispensed = latestDispensedDose(doseWorkflow?.doses ?? []);
  const nextNotLoaded = projected.find((event) => !eventIsLoaded(event, containers)) ?? null;
  const monthName = new Intl.DateTimeFormat(undefined, { month: "short", year: "numeric" }).format(viewDate);

  return (
    <section className="landing-card schedule-card">
      <div className="calendar-toolbar">
        <button className="calendar-nav" onClick={() => setMonthOffset((value) => value - 1)} aria-label="Previous month">‹</button>
        <strong>{monthName}</strong>
        <button className="calendar-nav" onClick={() => setMonthOffset((value) => value + 1)} aria-label="Next month">›</button>
      </div>

      <div className="calendar-weekdays" aria-hidden="true">
        {["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"].map((day) => <span key={day}>{day}</span>)}
      </div>
      <div className="calendar-grid">
        {Array.from({ length: firstWeekday }, (_, index) => <span key={`blank-${index}`} />)}
        {Array.from({ length: monthDays }, (_, index) => {
          const day = index + 1;
          const dateText = isoDate(year, monthIndex, day);
          const dayEvents = projectedByDate.get(dateText) ?? [];
          const allLoaded = dayEvents.length > 0 && dayEvents.every((event) => eventIsLoaded(event, containers));
          const scheduledNotLoaded = dayEvents.length > 0 && !allLoaded;
          const dispensed = successfulDates.has(dateText);
          const failed = failedDates.has(dateText);
          const today = dateText === todayText;
          const className = [
            "calendar-day",
            failed ? "is-failed" : "",
            !failed && dispensed ? "is-dispensed" : "",
            !failed && !dispensed && allLoaded ? "is-loaded" : "",
            !failed && !dispensed && scheduledNotLoaded ? "is-not-loaded" : "",
            today ? "is-today" : "",
          ].filter(Boolean).join(" ");
          return <span className={className} key={dateText}>{day}</span>;
        })}
      </div>

      <div className="dose-summary-block">
        <div className="dose-summary-heading">
          <span>LAST DISPENSED DOSE</span>
          <button className="text-action" onClick={onViewWorkflows}>View All</button>
        </div>
        {lastDispensed ? (
          <button className="dose-summary-row" onClick={onViewWorkflows}>
            <strong>{formatDateTime(lastDispensed.due_at)}</strong>
            <span>{lastDispensed.container_id ? `(Container ${lastDispensed.container_id})` : "Container not recorded"}</span>
          </button>
        ) : (
          <p className="empty-summary">No completed dispense recorded.</p>
        )}
      </div>

      <div className="dose-summary-block dose-summary-block--next">
        <div className="dose-summary-heading">
          <span>NEXT DOSE NOT YET LOADED</span>
        </div>
        {nextNotLoaded ? (
          <button className="dose-summary-row" onClick={onViewWorkflows}>
            <strong>{formatDateTime(nextNotLoaded.date.toISOString())}</strong>
            <span>({eventLabel(nextNotLoaded)})</span>
          </button>
        ) : (
          <p className="empty-summary">All projected upcoming doses have matching loaded contents.</p>
        )}
        <button className="summary-add-action" onClick={onViewWorkflows}>Add New</button>
      </div>

      <div className="calendar-legend" aria-label="Calendar status legend">
        <span><i className="calendar-legend__dot is-dispensed" />Dose successfully dispensed</span>
        <span><i className="calendar-legend__dot is-failed" />Dose failed to be dispensed correctly</span>
        <span><i className="calendar-legend__dot is-loaded" />Dose already loaded</span>
        <span><i className="calendar-legend__dot is-not-loaded" />Dose not yet loaded</span>
        <span><i className="calendar-legend__dot is-today" />Today&apos;s date</span>
      </div>
    </section>
  );
}
