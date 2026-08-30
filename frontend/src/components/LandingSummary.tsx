import { useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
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
  onSelectPreparationDate?: (date: string) => void;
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

function dueMinuteKey(value: string) {
  /*
   * Both projected schedule events and persisted ScheduledDose events are
   * identified to the minute. Keep the ISO date/time prefix so an exact
   * scheduled occurrence is matched rather than a Container with coincidentally
   * identical contents.
   */
  const match = value.match(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/);
  return match?.[0] ?? value.slice(0, 16);
}

function containerIsActuallyLoaded(container: ContainerResponse | undefined) {
  return Boolean(
    container &&
      container.active &&
      container.carrier_slot !== null &&
      container.content_validity === "MATCHED" &&
      container.assignment_state === "ASSIGNED" &&
      container.storage_outcome === "ACCEPTED_ASSIGNED" &&
      container.recovery_needed !== true,
  );
}

function eventIsLoaded(
  event: ProjectedDispenseEvent,
  containers: ContainerResponse[],
  doseWorkflow: DoseWorkflowOverviewResponse | null,
) {
  const exactEvents = (doseWorkflow?.events ?? []).filter(
    (actual) => dueMinuteKey(actual.due_at) === event.key,
  );

  // A projection alone is never enough to mark a date Loaded. There must be an
  // actual persisted ScheduledDose/dispense event for this exact date and time.
  if (exactEvents.length === 0) return false;

  const containerById = new Map(
    containers.map((container) => [container.container_id, container]),
  );

  // More than one physical dispense event can intentionally exist at the same
  // clock time. The projected time is Loaded only when every actual event at
  // that time has its own verified, assigned, physically inserted Container.
  return exactEvents.every((actual) => {
    if (!actual.container_id) return false;
    return containerIsActuallyLoaded(containerById.get(actual.container_id));
  });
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

interface ScheduleCalendarProps {
  schedules: ScheduleResponse[];
  medications: MedicationResponse[];
  containers: ContainerResponse[];
  doseWorkflow: DoseWorkflowOverviewResponse | null;
  onViewWorkflows: () => void;
  onSelectDate?: (date: string) => void;
  selectedDate?: string | null;
  variant?: "home" | "schedule";
}

function formatCalendarEventDate(value: Date) {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
  }).format(value);
}

function formatCalendarEventTime(value: Date) {
  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
  }).format(value);
}

export function ScheduleCalendar({
  schedules,
  medications,
  containers,
  doseWorkflow,
  onViewWorkflows,
  onSelectDate,
  selectedDate = null,
  variant = "home",
}: ScheduleCalendarProps) {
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

  const year = viewDate.getFullYear();
  const monthIndex = viewDate.getMonth();
  const [preparationDates, setPreparationDates] = useState<Set<string> | null>(null);

  useEffect(() => {
    let active = true;
    setPreparationDates(null);
    void api
      .preparationCalendar(year, monthIndex + 1)
      .then((response) => {
        if (active) setPreparationDates(new Set(response.dates));
      })
      .catch(() => {
        if (active) setPreparationDates(null);
      });
    return () => {
      active = false;
    };
  }, [monthIndex, year]);

  const calendarProjectionStart = useMemo(
    () => new Date(year, monthIndex, 1, 0, 0, 0, 0),
    [monthIndex, year],
  );
  const calendarProjectionDays = daysInMonth(year, monthIndex) - 1;
  const projected = useMemo(
    () => projectedDispenseEvents(
      schedules,
      medications,
      calendarProjectionStart,
      calendarProjectionDays,
    ),
    [calendarProjectionDays, calendarProjectionStart, medications, schedules],
  );
  const upcomingProjected = useMemo(
    () => projectedDispenseEvents(schedules, medications, simulatedNow, 90),
    [medications, schedules, simulatedNow],
  );

  const firstWeekday = new Date(year, monthIndex, 1).getDay();
  const monthDays = daysInMonth(year, monthIndex);
  const todayText = isoDate(
    simulatedNow.getFullYear(),
    simulatedNow.getMonth(),
    simulatedNow.getDate(),
  );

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

  const upcomingGroups = new Map<string, ProjectedDispenseEvent[]>();
  for (const event of upcomingProjected) {
    if (!upcomingGroups.has(event.dateText) && upcomingGroups.size >= 5) break;
    const existing = upcomingGroups.get(event.dateText) ?? [];
    existing.push(event);
    upcomingGroups.set(event.dateText, existing);
  }
  const upcomingPreparationGroups = [...upcomingGroups.entries()].slice(0, 5);

  const lastDispensed = latestDispensedDose(doseWorkflow?.doses ?? []);
  const nextNotLoaded = upcomingProjected.find((event) => !eventIsLoaded(event, containers, doseWorkflow)) ?? null;
  const monthName = new Intl.DateTimeFormat(undefined, {
    month: "long",
    year: "numeric",
  }).format(viewDate);

  const calendar = (
    <div className="v5-calendar-pane">
      <div className="calendar-toolbar">
        <button
          className="calendar-nav"
          type="button"
          onClick={() => setMonthOffset((value) => value - 1)}
          aria-label="Previous month"
        >
          ‹
        </button>
        <strong>{monthName}</strong>
        <button
          className="calendar-nav"
          type="button"
          onClick={() => setMonthOffset((value) => value + 1)}
          aria-label="Next month"
        >
          ›
        </button>
      </div>

      <div className="calendar-weekdays" aria-hidden="true">
        {["S", "M", "T", "W", "T", "F", "S"].map((day, index) => (
          <span key={`${day}-${index}`}>{day}</span>
        ))}
      </div>
      <div className="calendar-grid">
        {Array.from({ length: firstWeekday }, (_, index) => (
          <span key={`blank-${index}`} />
        ))}
        {Array.from({ length: monthDays }, (_, index) => {
          const day = index + 1;
          const dateText = isoDate(year, monthIndex, day);
          const dayEvents = projectedByDate.get(dateText) ?? [];
          const hasPreparation = preparationDates?.has(dateText) ?? dayEvents.length > 0;
          const allLoaded =
            dayEvents.length > 0 && dayEvents.every((event) => eventIsLoaded(event, containers, doseWorkflow));
          const scheduledNotLoaded = hasPreparation && !allLoaded;
          const dispensed = successfulDates.has(dateText);
          const failed = failedDates.has(dateText);
          const today = dateText === todayText;
          const selected = dateText === selectedDate;
          const className = [
            "calendar-day",
            failed ? "is-failed" : "",
            !failed && dispensed ? "is-dispensed" : "",
            !failed && !dispensed && allLoaded ? "is-loaded" : "",
            !failed && !dispensed && scheduledNotLoaded ? "is-not-loaded" : "",
            today ? "is-today" : "",
            selected ? "is-selected" : "",
          ].filter(Boolean).join(" ");

          if (hasPreparation && onSelectDate) {
            return (
              <button
                className={className}
                key={dateText}
                type="button"
                aria-label={`Select ${dateText} for preparation`}
                aria-pressed={selected}
                onClick={() => onSelectDate(dateText)}
              >
                {day}
              </button>
            );
          }
          return <span className={className} key={dateText}>{day}</span>;
        })}
      </div>
    </div>
  );

  const legend = (
    <div className="calendar-legend" aria-label="Calendar status legend">
      <span><i className="calendar-legend__dot is-dispensed" />Dispensed</span>
      <span><i className="calendar-legend__dot is-failed" />Failed</span>
      <span><i className="calendar-legend__dot is-loaded" />Loaded</span>
      <span><i className="calendar-legend__dot is-not-loaded" />Not loaded</span>
    </div>
  );

  const doseSummary = (
    <div className="v5-calendar-summary">
      <div className="dose-summary-block">
        <div className="dose-summary-heading">
          <span>LAST DISPENSED DOSE</span>
        </div>
        {lastDispensed ? (
          <button className="dose-summary-row" type="button" onClick={onViewWorkflows}>
            <strong>{formatDateTime(lastDispensed.due_at)}</strong>
            <span>
              {lastDispensed.container_id
                ? `Container ${lastDispensed.container_id}`
                : "Container not recorded"}
            </span>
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
          <button
            className="dose-summary-row"
            type="button"
            onClick={() => onSelectDate?.(nextNotLoaded.dateText)}
          >
            <strong>{formatDateTime(nextNotLoaded.date.toISOString())}</strong>
            <span>{eventLabel(nextNotLoaded)}</span>
          </button>
        ) : (
          <p className="empty-summary">All projected upcoming doses are loaded.</p>
        )}
      </div>
    </div>
  );

  if (variant === "schedule") {
    return (
      <section className="landing-card schedule-card schedule-card--workflow">
        <div className="v5-schedule-layout">
          <div>
            {calendar}
            {legend}
          </div>
          <aside className="v5-schedule-side">
            {doseSummary}
            <div className="v5-upcoming-preparations">
              <div className="dose-summary-heading">
                <span>UPCOMING PREPARATIONS</span>
                <button className="text-action" type="button" onClick={onViewWorkflows}>
                  View all
                </button>
              </div>
              <div className="v5-upcoming-preparations__list">
                {upcomingPreparationGroups.length ? upcomingPreparationGroups.map(([dateText, events]) => (
                  <button
                    type="button"
                    className="v5-preparation-date-row"
                    key={dateText}
                    onClick={() => onSelectDate?.(dateText)}
                  >
                    <span>
                      <strong>{formatCalendarEventDate(events[0]?.date ?? new Date(`${dateText}T00:00:00`))}</strong>
                      <small>{events.map((event) => `${formatCalendarEventTime(event.date)} · ${eventLabel(event)}`).join(" · ")}</small>
                    </span>
                    {events.length > 1 ? <em>{events.length} time slots</em> : null}
                  </button>
                )) : <p className="empty-summary">No upcoming preparation.</p>}
              </div>
            </div>
          </aside>
        </div>
      </section>
    );
  }

  return (
    <section className="landing-card schedule-card schedule-card--home">
      {calendar}
      {doseSummary}
      {legend}
    </section>
  );
}
