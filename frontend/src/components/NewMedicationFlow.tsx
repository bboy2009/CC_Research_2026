import { FormEvent, useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import type {
  FrequencyCode,
  MealRelationship,
  MedicationForm,
  MedicationPlanRequest,
  MedicationResponse,
  PrescriptionDurationType,
  PrescriptionImpactResponse,
  PrescriptionResponse,
  ScheduleResponse,
  StrengthUnit,
} from "../models/api";

interface Props {
  schedules: ScheduleResponse[];
  onSaved: () => Promise<void> | void;
  onCancel: () => void;
  medication?: MedicationResponse | null;
  prescription?: PrescriptionResponse | null;
  medicationSchedules?: ScheduleResponse[];
  prescriptionId?: number | null;
  preferredStartDate?: string | null;
  initialStep?: 1 | 2 | 3 | 4;
  knownManufacturers?: string[];
}

const STEP_TITLES = ["Medication", "Instructions / dose", "Schedule", "Review"];

const FREQUENCY_OPTIONS: Array<{ value: FrequencyCode; label: string }> = [
  { value: "ONCE_DAILY", label: "Once per day" },
  { value: "TWICE_DAILY", label: "Twice per day" },
  { value: "THREE_TIMES_DAILY", label: "Three times per day" },
  { value: "EVERY_6_HOURS", label: "Every 6 hours" },
  { value: "EVERY_4_HOURS", label: "Every 4 hours" },
  { value: "AS_NEEDED", label: "As needed" },
];

const FORM_OPTIONS: Array<{ value: MedicationForm; label: string; singular: string; plural: string }> = [
  { value: "CAPSULE", label: "Capsule", singular: "capsule", plural: "capsules" },
  { value: "TABLET", label: "Tablet", singular: "tablet", plural: "tablets" },
  { value: "PACKET", label: "Individual packet", singular: "packet", plural: "packets" },
];

const DEFAULT_MANUFACTURERS = [
  "Bayer",
  "GSK",
  "Johnson & Johnson",
  "Merck",
  "Novartis",
  "Pfizer",
  "Sanofi",
];

const DEFAULT_TIMES: Record<Exclude<FrequencyCode, "AS_NEEDED">, string[]> = {
  ONCE_DAILY: ["08:00"],
  TWICE_DAILY: ["06:00", "18:00"],
  THREE_TIMES_DAILY: ["06:00", "12:00", "18:00"],
  EVERY_6_HOURS: ["06:00", "12:00", "18:00", "00:00"],
  EVERY_4_HOURS: ["06:00", "10:00", "14:00", "18:00", "22:00", "02:00"],
};

type MealAnchoredFrequency = "ONCE_DAILY" | "TWICE_DAILY" | "THREE_TIMES_DAILY";

const MEAL_ANCHOR_TIMES: Record<MealAnchoredFrequency, string[]> = {
  ONCE_DAILY: ["06:00"],
  TWICE_DAILY: ["06:00", "18:00"],
  THREE_TIMES_DAILY: ["06:00", "12:00", "18:00"],
};

function localTodayText() {
  const date = new Date();
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

function parseStrength(value: string | null | undefined): { value: string; unit: StrengthUnit } {
  const match = (value ?? "").trim().match(/^(\d+)\s*(mg|mcg|g|IU)$/i);
  if (!match) return { value: "", unit: "mg" };
  const unit = match[2].toLowerCase() === "iu" ? "IU" : match[2].toLowerCase();
  return { value: match[1], unit: unit as StrengthUnit };
}

function inferForm(value: string | null | undefined): MedicationForm {
  const normalized = (value ?? "").toUpperCase();
  if (normalized.includes("CAPSULE")) return "CAPSULE";
  if (normalized.includes("PACKET")) return "PACKET";
  return "TABLET";
}

function inferFrequency(items: ScheduleResponse[]): FrequencyCode {
  const explicit = items.find((item) => item.frequency)?.frequency;
  if (explicit) return explicit;
  if (items.length === 2) return "TWICE_DAILY";
  if (items.length === 3) return "THREE_TIMES_DAILY";
  if (items.length === 4) return "EVERY_6_HOURS";
  if (items.length === 6) return "EVERY_4_HOURS";
  return "ONCE_DAILY";
}

function frequencyLabel(value: FrequencyCode) {
  return FREQUENCY_OPTIONS.find((item) => item.value === value)?.label ?? value;
}

function formUnit(form: MedicationForm, quantity: number) {
  const item = FORM_OPTIONS.find((candidate) => candidate.value === form) ?? FORM_OPTIONS[0];
  return quantity === 1 ? item.singular : item.plural;
}

function dailyDoseCount(frequency: FrequencyCode) {
  switch (frequency) {
    case "ONCE_DAILY": return 1;
    case "TWICE_DAILY": return 2;
    case "THREE_TIMES_DAILY": return 3;
    case "EVERY_6_HOURS": return 4;
    case "EVERY_4_HOURS": return 6;
    case "AS_NEEDED": return null;
  }
}

function addMinutes(time: string, minutes: number) {
  const [hour, minute] = time.split(":").map(Number);
  const total = ((hour * 60 + minute + minutes) % 1440 + 1440) % 1440;
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

function defaultTimes(frequency: FrequencyCode, mealRelationship: MealRelationship) {
  if (frequency === "AS_NEEDED") return [];

  const standardTimes = DEFAULT_TIMES[frequency];
  const mealAnchored =
    frequency === "ONCE_DAILY" ||
    frequency === "TWICE_DAILY" ||
    frequency === "THREE_TIMES_DAILY";

  if (!mealAnchored || mealRelationship === "NONE") {
    return [...standardTimes];
  }

  const mealTimes = MEAL_ANCHOR_TIMES[frequency];

  if (mealRelationship === "BEFORE_MEAL") {
    return mealTimes.map((time) => addMinutes(time, -30));
  }

  if (mealRelationship === "AFTER_MEAL") {
    return mealTimes.map((time) => addMinutes(time, 30));
  }

  return [...mealTimes];
}

function timeContext(frequency: FrequencyCode, index: number, mealRelationship: MealRelationship) {
  if (!["ONCE_DAILY", "TWICE_DAILY", "THREE_TIMES_DAILY"].includes(frequency)) return null;
  const meals = frequency === "ONCE_DAILY"
    ? ["breakfast"]
    : frequency === "TWICE_DAILY"
      ? ["breakfast", "dinner"]
      : ["breakfast", "lunch", "dinner"];
  const meal = meals[index];
  if (!meal) return null;
  if (mealRelationship === "BEFORE_MEAL") return `Before ${meal}`;
  if (mealRelationship === "AFTER_MEAL") return `After ${meal}`;
  return `Around ${meal}`;
}

function calculateEndDate(startDate: string, courseQuantity: number, quantity: number, frequency: FrequencyCode) {
  const doses = dailyDoseCount(frequency);
  if (!doses || !startDate || courseQuantity < 1 || quantity < 1) return null;
  const days = Math.max(1, Math.ceil(courseQuantity / (quantity * doses)));
  const date = new Date(`${startDate}T12:00:00`);
  date.setDate(date.getDate() + days - 1);
  return date.toISOString().slice(0, 10);
}

function isPositiveInteger(value: number) {
  return Number.isInteger(value) && value > 0;
}

function medicationLabel(name: string, strengthValue: string, strengthUnit: StrengthUnit) {
  const strength = strengthValue ? `${strengthValue} ${strengthUnit}` : "";
  return [name.trim(), strength].filter(Boolean).join(" ") || "New medication";
}

export function NewMedicationFlow({
  schedules,
  onSaved,
  onCancel,
  medication = null,
  prescription = null,
  medicationSchedules = [],
  prescriptionId = null,
  preferredStartDate = null,
  initialStep = 1,
  knownManufacturers = [],
}: Props) {
  const editing = medication !== null;
  const parsedStrength = parseStrength(medication?.strength);
  const initialFrequency = prescription?.frequency ?? inferFrequency(medicationSchedules);
  const initialDuration: PrescriptionDurationType = prescription?.duration_type ?? (medicationSchedules.some((item) => item.end_date)
    ? "LIMITED"
    : "LIFETIME");
  const initialQuantity = prescription?.dose_quantity ?? medicationSchedules[0]?.quantity ?? 1;
  const derivedStartDate =
    prescription?.start_date ??
    medicationSchedules[0]?.start_date ??
    preferredStartDate ??
    localTodayText();
  const initialEndDate =
    prescription?.end_date ??
    medicationSchedules.find((item) => item.end_date)?.end_date ??
    null;
  const estimatedCourse = prescription?.course_quantity ?? (initialEndDate && dailyDoseCount(initialFrequency)
    ? Math.max(
        1,
        Math.round(
          ((new Date(`${initialEndDate}T12:00:00`).getTime() - new Date(`${derivedStartDate}T12:00:00`).getTime()) /
            86_400_000 + 1) *
            initialQuantity *
            (dailyDoseCount(initialFrequency) ?? 1),
        ),
      )
    : 30);

  const [step, setStep] = useState(initialStep);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [impact, setImpact] = useState<PrescriptionImpactResponse | null>(null);
  const [impactLoading, setImpactLoading] = useState(false);

  const [name, setName] = useState(medication?.name ?? "");
  const [strengthValue, setStrengthValue] = useState(parsedStrength.value);
  const [strengthUnit, setStrengthUnit] = useState<StrengthUnit>(parsedStrength.unit);
  const [form, setForm] = useState<MedicationForm>(inferForm(medication?.form));
  const initialManufacturer = medication?.manufacturer?.trim() ?? "";
  const manufacturers = useMemo(() => {
    const options: string[] = [];
    const seen = new Set<string>();

    function add(value: string | null | undefined) {
      const manufacturer = value?.trim();
      if (!manufacturer) return;
      const key = manufacturer.toLocaleLowerCase();
      if (seen.has(key)) return;
      seen.add(key);
      options.push(manufacturer);
    }

    DEFAULT_MANUFACTURERS.forEach(add);
    knownManufacturers.forEach(add);
    add(initialManufacturer);
    return options;
  }, [initialManufacturer, knownManufacturers]);
  const [manufacturerChoice, setManufacturerChoice] = useState(
    initialManufacturer && manufacturers.includes(initialManufacturer) ? initialManufacturer : "",
  );
  const [manufacturerOther, setManufacturerOther] = useState("");

  const [quantity, setQuantity] = useState(initialQuantity);
  const [frequency, setFrequency] = useState<FrequencyCode>(initialFrequency);
  const [mealRelationship, setMealRelationship] = useState<MealRelationship>(
    prescription?.meal_relationship ?? medicationSchedules.find((item) => item.meal_relationship)?.meal_relationship ?? "NONE",
  );
  const [instructions, setInstructions] = useState(
    prescription?.instructions ?? medicationSchedules.find((item) => item.instructions)?.instructions ?? "",
  );
  const [startDate, setStartDate] = useState(derivedStartDate);
  const [durationType, setDurationType] = useState<PrescriptionDurationType>(
    prescription?.duration_type ?? medicationSchedules.find((item) => item.duration_type)?.duration_type ?? initialDuration,
  );
  const [courseQuantity, setCourseQuantity] = useState(
    prescription?.course_quantity ?? medicationSchedules.find((item) => item.course_quantity)?.course_quantity ?? estimatedCourse,
  );

  const initialTimes = initialFrequency === "AS_NEEDED"
    ? []
    : medicationSchedules.length
      ? [...medicationSchedules].sort((a, b) => a.time_of_day.localeCompare(b.time_of_day)).map((item) => item.time_of_day.slice(0, 5))
      : defaultTimes(initialFrequency, prescription?.meal_relationship ?? "NONE");
  const [times, setTimes] = useState<string[]>(initialTimes);
  const [groupingByTime, setGroupingByTime] = useState<Record<string, boolean>>({});

  const manufacturer = manufacturerChoice === "OTHER" ? manufacturerOther.trim() : manufacturerChoice || null;
  const displayMedication = medicationLabel(name, strengthValue, strengthUnit);
  const calculatedEndDate = durationType === "LIMITED"
    ? calculateEndDate(startDate, courseQuantity, quantity, frequency)
    : null;

  const sameTimeSchedules = useMemo(() => {
    const ownScheduleIds = new Set(medicationSchedules.map((item) => item.schedule_id));
    const matches = new Map<string, ScheduleResponse[]>();
    times.forEach((time) => {
      matches.set(
        time,
        schedules.filter(
          (item) => item.active && !ownScheduleIds.has(item.schedule_id) && item.time_of_day.slice(0, 5) === time,
        ),
      );
    });
    return matches;
  }, [medicationSchedules, schedules, times]);

  function applyFrequency(nextFrequency: FrequencyCode) {
    setFrequency(nextFrequency);
    setTimes(defaultTimes(nextFrequency, mealRelationship));
    setGroupingByTime({});
  }

  function applyMealRelationship(nextRelationship: MealRelationship) {
    setMealRelationship(nextRelationship);
    setTimes(defaultTimes(frequency, nextRelationship));
    setGroupingByTime({});
  }

  function updateTime(index: number, value: string) {
    setTimes((current) => current.map((time, itemIndex) => (itemIndex === index ? value : time)));
  }

  function addTime() {
    setTimes((current) => [...current, "20:00"]);
  }

  function removeTime(index: number) {
    setTimes((current) => current.filter((_, itemIndex) => itemIndex !== index));
  }

  function validateStepOne() {
    if (!name.trim()) return "Medication name is required.";
    const numericStrength = Number(strengthValue);
    if (!strengthValue || !isPositiveInteger(numericStrength)) return "Strength must be a positive whole number.";
    return null;
  }

  function validateStepTwo() {
    if (!isPositiveInteger(quantity)) return "Quantity per dose must be a positive whole number.";
    if (!startDate) return "Prescription start date is required.";
    if (durationType === "LIMITED" && !isPositiveInteger(courseQuantity)) {
      return "Course quantity must be a positive whole number.";
    }
    return null;
  }

  function validateStepThree() {
    if (frequency === "AS_NEEDED") return null;
    const required = dailyDoseCount(frequency);
    if (required !== null && times.length !== required) {
      return `${frequencyLabel(frequency)} requires exactly ${required} scheduled ${required === 1 ? "time" : "times"}.`;
    }
    if (times.some((time) => !time)) return "Every scheduled dose must have a time.";
    if (new Set(times).size !== times.length) return "Scheduled times must be unique.";
    return null;
  }

  function buildPayload(patientId: number): MedicationPlanRequest {
    const grouping = times.flatMap((time) => {
      const matches = sameTimeSchedules.get(time) ?? [];
      if (!matches.length) return [];
      return [{
        time_of_day: time,
        existing_schedule_ids: matches.map((item) => item.schedule_id),
        mode: groupingByTime[time] === false ? "SEPARATE" as const : "TOGETHER" as const,
      }];
    });

    return {
      patient_id: patientId,
      name: name.trim(),
      strength: `${Number(strengthValue)} ${strengthUnit}`,
      strength_value: Number(strengthValue),
      strength_unit: strengthUnit,
      form,
      manufacturer,
      description: null,
      dose_quantity: quantity,
      frequency,
      meal_relationship: mealRelationship,
      instructions: instructions.trim() || null,
      duration_type: durationType,
      course_quantity: durationType === "LIMITED" ? courseQuantity : null,
      recurrence_rule: frequency === "AS_NEEDED" ? "PRN" : "DAILY",
      times_of_day: frequency === "AS_NEEDED" ? [] : times,
      start_date: startDate,
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
      end_date: calculatedEndDate,
      safety_policy: null,
      grouping,
    };
  }

  useEffect(() => {
    if (step !== 4 || !editing || !prescriptionId) {
      setImpact(null);
      return;
    }
    let cancelled = false;
    setImpactLoading(true);
    setImpact(null);
    void (async () => {
      try {
        const patients = await api.patients();
        const activePatient = patients.find((patient) => patient.active);
        if (!activePatient) throw new Error("No active patient is configured.");
        const result = await api.previewMedicationPlanUpdate(prescriptionId, buildPayload(activePatient.patient_id));
        if (!cancelled) setImpact(result);
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof Error ? caught.message : "Unable to calculate prescription impact.");
        }
      } finally {
        if (!cancelled) setImpactLoading(false);
      }
    })();
    return () => { cancelled = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, editing, prescriptionId]);

  async function submit(event: FormEvent) {
    event.preventDefault();

    const validation = step === 1
      ? validateStepOne()
      : step === 2
        ? validateStepTwo()
        : step === 3
          ? validateStepThree()
          : validateStepOne() ?? validateStepTwo() ?? validateStepThree();
    if (validation) {
      setError(validation);
      return;
    }

    setError(null);
    if (step < 4) {
      setStep((value) => Math.min(4, value + 1) as 1 | 2 | 3 | 4);
      return;
    }

    setSaving(true);
    try {
      const patients = await api.patients();
      const activePatient = patients.find((patient) => patient.active);
      if (!activePatient) throw new Error("No active patient is configured.");
      const payload = buildPayload(activePatient.patient_id);
      if (editing) {
        if (!prescriptionId) throw new Error("This prescription cannot be edited because it has no prescription ID.");
        await api.updateMedicationPlan(prescriptionId, payload);
      } else {
        await api.createMedicationPlan(payload);
      }
      await onSaved();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save medication");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="flow-page medication-wizard">
      <form className="medication-wizard__screen" onSubmit={submit}>
        <div className="medication-wizard__top">
          <div>
            <span className="medication-wizard__step-label">Step {step} of 4</span>
            <h1>{editing ? `Edit ${STEP_TITLES[step - 1]}` : STEP_TITLES[step - 1]}</h1>
          </div>
          <span className="medication-wizard__pill">{step === 1 && !editing ? "New" : displayMedication}</span>
        </div>

        <div className="medication-wizard__content">
          <div className="medication-wizard__progress" aria-label={`Step ${step} of 4`}>
            {[1, 2, 3, 4].map((item) => <span key={item} className={item <= step ? "is-on" : ""} />)}
          </div>

          {error ? <div className="error-banner">{error}</div> : null}

          {step === 1 ? (
            <div className="medication-wizard__fields">
              <label>
                Medication name
                <input required value={name} onChange={(event) => setName(event.target.value)} placeholder="Medication name" />
              </label>
              <div className="medication-wizard__split medication-wizard__split--strength">
                <label>
                  Strength
                  <input
                    required
                    type="number"
                    min="1"
                    step="1"
                    inputMode="numeric"
                    value={strengthValue}
                    onChange={(event) => setStrengthValue(event.target.value)}
                    placeholder="900"
                  />
                </label>
                <label>
                  Unit
                  <select value={strengthUnit} onChange={(event) => setStrengthUnit(event.target.value as StrengthUnit)}>
                    <option value="mg">milligrams (mg)</option>
                    <option value="mcg">micrograms (mcg)</option>
                    <option value="g">grams (g)</option>
                    <option value="IU">international units (IU)</option>
                  </select>
                </label>
              </div>
              <label>
                Form
                <select value={form} onChange={(event) => setForm(event.target.value as MedicationForm)}>
                  {FORM_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </label>
              <label>
                Manufacturer <span className="field-optional">optional</span>
                <select value={manufacturerChoice} onChange={(event) => setManufacturerChoice(event.target.value)}>
                  <option value="">Not specified</option>
                  {manufacturers.map((item) => <option key={item} value={item}>{item}</option>)}
                  <option value="OTHER">Other…</option>
                </select>
              </label>
              {manufacturerChoice === "OTHER" ? (
                <label>
                  Manufacturer name
                  <input value={manufacturerOther} onChange={(event) => setManufacturerOther(event.target.value)} placeholder="Manufacturer" />
                </label>
              ) : null}
            </div>
          ) : null}

          {step === 2 ? (
            <div className="medication-wizard__fields">
              <div className="medication-wizard__split medication-wizard__split--dose">
                <label>
                  Quantity per dose
                  <select value={quantity} onChange={(event) => setQuantity(Number(event.target.value))}>
                    {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value}</option>)}
                  </select>
                </label>
                <div className="medication-wizard__derived-unit" aria-label="Dose unit">{formUnit(form, quantity)}</div>
              </div>
              <label>
                Frequency
                <select value={frequency} onChange={(event) => applyFrequency(event.target.value as FrequencyCode)}>
                  {FREQUENCY_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </label>
              <label>
                Meal relationship
                <select value={mealRelationship} onChange={(event) => applyMealRelationship(event.target.value as MealRelationship)}>
                  <option value="NONE">No preference</option>
                  <option value="BEFORE_MEAL">Before a meal</option>
                  <option value="AFTER_MEAL">After a meal</option>
                </select>
              </label>
              <label>
                Additional note <span className="field-optional">optional</span>
                <input value={instructions} onChange={(event) => setInstructions(event.target.value)} placeholder="e.g. Take with plenty of water" />
              </label>
              <label>
                Starts
                <input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} />
              </label>
              <label>
                Prescription duration
                <select value={durationType} onChange={(event) => setDurationType(event.target.value as PrescriptionDurationType)}>
                  <option value="LIMITED">Limited course</option>
                  <option value="LIFETIME">Lifetime / no end date</option>
                </select>
              </label>
              {durationType === "LIMITED" ? (
                <div className="medication-wizard__split medication-wizard__split--dose">
                  <label>
                    Course quantity
                    <input
                      type="number"
                      min="1"
                      step="1"
                      inputMode="numeric"
                      value={courseQuantity}
                      onChange={(event) => setCourseQuantity(Number(event.target.value))}
                    />
                  </label>
                  <div className="medication-wizard__derived-unit">{formUnit(form, courseQuantity)}</div>
                </div>
              ) : null}
              {durationType === "LIMITED" && calculatedEndDate ? (
                <p className="medication-wizard__hint">Calculated course end: {calculatedEndDate}</p>
              ) : durationType === "LIMITED" && frequency === "AS_NEEDED" ? (
                <p className="medication-wizard__hint">For an as-needed prescription, the course quantity is stored but an end date cannot be predicted.</p>
              ) : (
                <p className="medication-wizard__hint">This prescription has no planned end date.</p>
              )}
            </div>
          ) : null}

          {step === 3 ? (
            <div className="medication-wizard__fields">
              {frequency === "AS_NEEDED" ? (
                <div className="medication-wizard__callout medication-wizard__callout--neutral">
                  <strong>As needed</strong>
                  <span>No time needs to be selected because this medication is taken as needed.</span>
                </div>
              ) : (
                <>
                  <div className="medication-wizard__section-label">Times</div>
                  {times.map((time, index) => {
                    const matches = sameTimeSchedules.get(time) ?? [];
                    const together = groupingByTime[time] !== false;
                    const context = timeContext(frequency, index, mealRelationship);
                    return (
                      <div className="medication-time-card" key={`${index}-${time}`}>
                        <div className="medication-time-card__row">
                          <input aria-label={`Dose time ${index + 1}`} type="time" value={time} onChange={(event) => updateTime(index, event.target.value)} />
                          {context ? <span className="medication-time-card__context">{context}</span> : null}
                          <button type="button" className="text-action" onClick={() => removeTime(index)}>Remove</button>
                        </div>
                        {matches.length ? (
                          <fieldset className="grouping-choice medication-time-card__grouping">
                            <legend>Another medication is already due at {time}</legend>
                            <p>Choose how these exact same-time occurrences should be dispensed.</p>
                            <label>
                              <input type="radio" name={`group-${time}`} checked={together} onChange={() => setGroupingByTime((current) => ({ ...current, [time]: true }))} />
                              Together in one DeviceDispenseEvent
                            </label>
                            <label>
                              <input type="radio" name={`group-${time}`} checked={!together} onChange={() => setGroupingByTime((current) => ({ ...current, [time]: false }))} />
                              Keep separate
                            </label>
                          </fieldset>
                        ) : null}
                      </div>
                    );
                  })}
                  <button type="button" className="secondary-button medication-add-time" onClick={addTime}>+ Add time</button>
                  <div className="medication-wizard__callout">
                    <strong>Recommended defaults</strong>
                    <span>Times are generated from the selected frequency and meal relationship, but remain caregiver-editable. Different due times are never moved automatically to create a group.</span>
                  </div>
                </>
              )}
            </div>
          ) : null}

          {step === 4 ? (
            <div className="medication-review">
              <div className="medication-review__summary">
                <strong>{displayMedication}</strong>
                {manufacturer ? <p>Manufacturer: {manufacturer}</p> : null}
                <p>{quantity} {formUnit(form, quantity)} · {frequencyLabel(frequency)}</p>
                {mealRelationship !== "NONE" ? <p>{mealRelationship === "BEFORE_MEAL" ? "Before a meal" : "After a meal"}</p> : null}
                {instructions ? <p>{instructions}</p> : null}
                {frequency === "AS_NEEDED" ? (
                  <p>No scheduled time — taken as needed.</p>
                ) : (
                  <div className="medication-review__times">
                    {times.map((time, index) => (
                      <span key={`${time}-${index}`}>{time}{timeContext(frequency, index, mealRelationship) ? ` — ${timeContext(frequency, index, mealRelationship)}` : ""}</span>
                    ))}
                  </div>
                )}
                <span>
                  Starts {startDate} · {durationType === "LIFETIME" ? "lifetime / no end date" : `${courseQuantity} ${formUnit(form, courseQuantity)}${calculatedEndDate ? ` · calculated end ${calculatedEndDate}` : ""}`}
                </span>
              </div>

              <div className="medication-review__summary">
                <strong>{editing ? "Prescription change impact" : "Schedule impact"}</strong>
                {editing ? (
                  impactLoading ? <p>Checking affected future doses and prepared Containers…</p> : impact ? (
                    <>
                      <p>{impact.affected_future_dose_count} future dose event{impact.affected_future_dose_count === 1 ? "" : "s"} will be affected.</p>
                      {impact.affected_container_ids.length ? <p>Affected Containers: {impact.affected_container_ids.join(", ")}</p> : <p>No currently prepared Containers are affected.</p>}
                      {impact.requires_repreparation ? <span>Affected loaded Containers will be marked as requiring re-preparation by the backend.</span> : <span>No re-preparation is currently required.</span>}
                    </>
                  ) : <p>No impact information is available.</p>
                ) : times.some((time) => (sameTimeSchedules.get(time) ?? []).length > 0) ? (
                  <p>Exact same-time occurrences will follow the Together/Separate choices made on the Schedule step. Existing medication times are not changed.</p>
                ) : (
                  <p>No existing exact same-time schedule conflicts were found.</p>
                )}
                {!editing ? <span>Future preparation/readiness will be calculated by the backend after save.</span> : null}
              </div>
            </div>
          ) : null}

          <div className="medication-wizard__actions">
            {step === 1 ? (
              <button type="button" className="secondary-button" onClick={onCancel}>Cancel</button>
            ) : (
              <button type="button" className="secondary-button" onClick={() => { setError(null); setStep((value) => Math.max(1, value - 1) as 1 | 2 | 3 | 4); }}>Back</button>
            )}
            <button className="primary-button" disabled={saving || impactLoading} type="submit">
              {step === 1 ? "Continue" : step === 2 ? "Schedule" : step === 3 ? "Review" : saving ? "Saving…" : editing ? "Save changes" : "Save medication"}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
