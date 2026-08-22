import { useState } from "react";

import { api } from "../api/client";
import type { CarouselResponse, CompartmentResponse } from "../models/api";

interface Props {
  onChanged: () => Promise<void>;
}

interface QaResult {
  id: string;
  description: string;
  passed: boolean;
  detail: string;
}

interface Snapshot {
  carousel: CarouselResponse;
  compartments: CompartmentResponse[];
}

type AfterQaStep = () => Promise<void>;

const QA_STEP_DELAY_OPTIONS = [
  { label: "No delay", milliseconds: 0 },
  { label: "0.25 sec", milliseconds: 250 },
  { label: "0.5 sec", milliseconds: 500 },
  { label: "1.0 sec", milliseconds: 1000 },
  { label: "2.0 sec", milliseconds: 2000 },
] as const;

function delay(milliseconds: number): Promise<void> {
  if (milliseconds <= 0) {
    return Promise.resolve();
  }

  return new Promise((resolve) => {
    window.setTimeout(resolve, milliseconds);
  });
}

function positionForCompartment(snapshot: Snapshot, compartmentId: string) {
  return (
    snapshot.carousel.positions.find(
      (item) => item.compartment_id === compartmentId,
    ) ?? null
  );
}

function compartment(snapshot: Snapshot, compartmentId: string) {
  return (
    snapshot.compartments.find(
      (item) => item.compartment_id === compartmentId,
    ) ?? null
  );
}

async function snapshot(): Promise<Snapshot> {
  const [carousel, compartments] = await Promise.all([
    api.carousel(),
    api.compartments(),
  ]);
  return { carousel, compartments };
}

function assert(condition: boolean, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

function assertStored(
  snapshotValue: Snapshot,
  expectedPositionAtL: number,
  expectedCount: number,
) {
  assert(
    snapshotValue.carousel.position_at_slot_l === expectedPositionAtL,
    `Expected P${expectedPositionAtL} at Slot L; found P${snapshotValue.carousel.position_at_slot_l}.`,
  );
  assert(
    snapshotValue.carousel.installed_count === expectedCount,
    `Expected ${expectedCount} installed; found ${snapshotValue.carousel.installed_count}.`,
  );
  const atL = snapshotValue.carousel.positions.find(
    (item) => item.station === "L",
  );
  assert(atL !== undefined, "Slot L was not present in carousel response.");
  assert(
    atL.compartment_id === null,
    `Stable Store invariant failed: Slot L contains ${atL.compartment_id}.`,
  );
}

function assertAtSlot(
  snapshotValue: Snapshot,
  compartmentId: string,
  slot: string,
) {
  const item = positionForCompartment(snapshotValue, compartmentId);
  assert(item !== null, `${compartmentId} is not installed.`);
  assert(
    item.station === slot,
    `${compartmentId} expected at Slot ${slot}; found Slot ${item.station}.`,
  );
}

async function runInsert(
  compartmentId: string,
  expectedStorePosition: number,
  count: number,
  afterStep: AfterQaStep,
) {
  await api.qaInsertOnly(compartmentId);
  await afterStep();

  let state = await snapshot();
  assertAtSlot(state, compartmentId, "L");
  assert(
    compartment(state, compartmentId)?.lifecycle === "DUE",
    `${compartmentId} should be yellow/DUE during Insert.`,
  );

  await api.qaStore();
  await afterStep();

  state = await snapshot();
  assertStored(state, expectedStorePosition, count);
  assert(
    compartment(state, compartmentId)?.lifecycle === "VERIFIED",
    `${compartmentId} should be green/VERIFIED after Store.`,
  );
}

async function runSuccessDispense(
  compartmentId: string,
  expectedStorePosition: number,
  count: number,
  afterStep: AfterQaStep,
) {
  await api.qaCheck(compartmentId);
  await afterStep();

  let state = await snapshot();
  assertAtSlot(state, compartmentId, "A");
  assert(
    compartment(state, compartmentId)?.lifecycle === "DUE",
    `${compartmentId} should be active during Check.`,
  );

  await api.qaDispense(compartmentId);
  await afterStep();

  state = await snapshot();
  assertAtSlot(state, compartmentId, "L");

  await api.qaConsume(compartmentId);
  await afterStep();

  state = await snapshot();
  assert(
    positionForCompartment(state, compartmentId) === null,
    `${compartmentId} should have left the carrier.`,
  );

  await api.qaStore();
  await afterStep();

  state = await snapshot();
  assertStored(state, expectedStorePosition, count);
}

async function runFailedDispense(
  compartmentId: string,
  expectedStorePosition: number,
  count: number,
  afterStep: AfterQaStep,
) {
  await api.qaCheck(compartmentId);
  await afterStep();

  let state = await snapshot();
  assertAtSlot(state, compartmentId, "A");

  await api.qaFail(compartmentId);
  await afterStep();

  state = await snapshot();
  assert(
    compartment(state, compartmentId)?.lifecycle === "ERROR",
    `${compartmentId} should be red/ERROR after failed verification.`,
  );

  await api.qaStore();
  await afterStep();

  state = await snapshot();
  assertStored(state, expectedStorePosition, count);
  assert(
    compartment(state, compartmentId)?.lifecycle === "ERROR",
    `${compartmentId} ERROR state must survive Store.`,
  );
}

async function runRemove(
  compartmentId: string,
  expectedStorePosition: number,
  count: number,
  afterStep: AfterQaStep,
) {
  await api.qaRemove(compartmentId);
  await afterStep();

  let state = await snapshot();
  assert(
    positionForCompartment(state, compartmentId) === null,
    `${compartmentId} should be removed before Store.`,
  );

  await api.qaStore();
  await afterStep();

  state = await snapshot();
  assertStored(state, expectedStorePosition, count);
}

export function V4QaRunner({ onChanged }: Props) {
  const [running, setRunning] = useState(false);
  const [results, setResults] = useState<QaResult[]>([]);
  const [stepDelayMs, setStepDelayMs] = useState(1000);

  async function afterQaStep(): Promise<void> {
    await onChanged();
    await delay(stepDelayMs);
  }

  async function runScenario(
    id: string,
    description: string,
    action: () => Promise<void>,
  ): Promise<boolean> {
    try {
      await action();
      setResults((current) => [
        ...current,
        { id, description, passed: true, detail: "PASS" },
      ]);
      await onChanged();
      return true;
    } catch (error) {
      const detail =
        error instanceof Error ? error.message : "Unknown QA failure";
      setResults((current) => [
        ...current,
        { id, description, passed: false, detail },
      ]);
      await onChanged();
      return false;
    }
  }

  async function runAll() {
    setRunning(true);
    setResults([]);
    try {
      const sequence: Array<[string, string, () => Promise<void>]> = [
        [
          "01",
          "Start empty / HOME",
          async () => {
            await api.resetSimulation();
            await afterQaStep();

            const state = await snapshot();
            assertStored(state, 1, 0);
          },
        ],
        [
          "02",
          "Insert C1 / Store 1",
          () => runInsert("C-1", 2, 1, afterQaStep),
        ],
        [
          "03",
          "Insert C2 / Store 2",
          () => runInsert("C-2", 3, 2, afterQaStep),
        ],
        [
          "04",
          "Insert C3 / Store 3",
          () => runInsert("C-3", 4, 3, afterQaStep),
        ],
        [
          "05",
          "Insert C4 / Store 4",
          () => runInsert("C-4", 5, 4, afterQaStep),
        ],
        [
          "06",
          "Insert C5 / Store 5",
          () => runInsert("C-5", 6, 5, afterQaStep),
        ],
        [
          "07",
          "Check/dispense/consume C1 / Store 4",
          () => runSuccessDispense("C-1", 6, 4, afterQaStep),
        ],
        [
          "08",
          "Check/dispense/consume C2 / Store 3",
          () => runSuccessDispense("C-2", 6, 3, afterQaStep),
        ],
        [
          "09",
          "Check/dispense/consume C3 / Store 2",
          () => runSuccessDispense("C-3", 6, 2, afterQaStep),
        ],
        [
          "10",
          "Insert C1 / Store 3",
          () => runInsert("C-1", 7, 3, afterQaStep),
        ],
        [
          "11",
          "Insert C2 / Store 4",
          () => runInsert("C-2", 8, 4, afterQaStep),
        ],
        [
          "12",
          "C4 verification failure / Store 4",
          () => runFailedDispense("C-4", 8, 4, afterQaStep),
        ],
        [
          "13",
          "Check/dispense/consume C5 / Store 3",
          () => runSuccessDispense("C-5", 8, 3, afterQaStep),
        ],
        [
          "14",
          "Insert C6 / Store 4",
          () => runInsert("C-6", 9, 4, afterQaStep),
        ],
        [
          "15",
          "Insert C7 / Store 5",
          () => runInsert("C-7", 10, 5, afterQaStep),
        ],
        [
          "16",
          "Insert C8 / Store 6",
          () => runInsert("C-8", 11, 6, afterQaStep),
        ],
        [
          "17",
          "C1 verification failure / Store 6",
          () => runFailedDispense("C-1", 11, 6, afterQaStep),
        ],
        [
          "18",
          "Insert C9 / Store 7",
          () => runInsert("C-9", 12, 7, afterQaStep),
        ],
        [
          "19",
          "Insert C5 / Store 8",
          () => runInsert("C-5", 1, 8, afterQaStep),
        ],
        [
          "20",
          "Insert C11 / Store 9",
          () => runInsert("C-11", 2, 9, afterQaStep),
        ],
        [
          "21",
          "Insert C3 / Store 10",
          () => runInsert("C-3", 3, 10, afterQaStep),
        ],
        [
          "22",
          "Remove failed C4 / Store 9",
          () => runRemove("C-4", 3, 9, afterQaStep),
        ],
        [
          "23",
          "Remove failed C1 / Store 8",
          () => runRemove("C-1", 3, 8, afterQaStep),
        ],
        [
          "24",
          "Insert C4 / Store 9",
          () => runInsert("C-4", 4, 9, afterQaStep),
        ],
        // PrototypeDesignV4/spreadsheet row correction confirmed by the user:
        // scenario 25 inserts C1, not C4.
        [
          "25",
          "Insert C1 / Store 10",
          () => runInsert("C-1", 5, 10, afterQaStep),
        ],
        [
          "26",
          "Insert C10 / Store 11",
          () => runInsert("C-10", 6, 11, afterQaStep),
        ],
      ];

      for (const [id, description, action] of sequence) {
        const passed = await runScenario(id, description, action);
        if (!passed) return;
      }

      await runScenario(
        "SEC",
        "Reject 12th compartment: secure Slot-L reserve",
        async () => {
          let rejected = false;
          try {
            await api.insert("C-12");
          } catch (error) {
            rejected = true;
            const message = error instanceof Error ? error.message : "";
            assert(
              message.toLowerCase().includes("full") ||
                message.toLowerCase().includes("secure storage"),
              `12th insertion was rejected for an unexpected reason: ${message}`,
            );
          }
          assert(
            rejected,
            "12th insertion was accepted even though no secure storage reserve would remain.",
          );
          await afterQaStep();

          const state = await snapshot();
          assertStored(state, 6, 11);

          const expectedFinal: Record<string, string> = {
            P1: "C-11",
            P2: "C-3",
            P3: "C-4",
            P4: "C-1",
            P5: "C-10",
            P6: "",
            P7: "C-2",
            P8: "C-6",
            P9: "C-7",
            P10: "C-8",
            P11: "C-9",
            P12: "C-5",
          };
          for (const item of state.carousel.positions) {
            const code = item.position_code.replace("P0", "P");
            assert(
              (item.compartment_id ?? "") === expectedFinal[code],
              `${code} expected ${expectedFinal[code] || "EMPTY"}; found ${item.compartment_id ?? "EMPTY"}.`,
            );
          }
        },
      );
    } finally {
      setRunning(false);
      await onChanged();
    }
  }

  const passed = results.filter((item) => item.passed).length;
  const failed = results.filter((item) => !item.passed).length;

  return (
    <details className="v4-qa-runner" data-testid="v4-qa-runner">
      <summary>V4 automated QA - 26 scenarios</summary>
      <div className="v4-qa-runner__body">
        <p>
          Replays PrototypeDesignV4 scenarios 01-26 through simulation-only
          transient QA controls while the real landing-page carousel refreshes.
          Every Store step requires an empty rotating position at Slot L. Row 25
          uses the confirmed C1 correction.
        </p>

        <div className="v4-qa-runner__controls">
          <label className="v4-qa-runner__delay">
            <span>Step delay</span>
            <select
              data-testid="qa-step-delay"
              disabled={running}
              value={stepDelayMs}
              onChange={(event) => setStepDelayMs(Number(event.target.value))}
            >
              {QA_STEP_DELAY_OPTIONS.map((option) => (
                <option
                  key={option.milliseconds}
                  value={option.milliseconds}
                >
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <button
            data-testid="qa-run-all"
            disabled={running}
            onClick={() => void runAll()}
          >
            {running ? "Running V4 QA…" : "Run all 26 scenarios"}
          </button>
        </div>

        <span className="v4-qa-runner__summary" data-testid="qa-summary">
          {results.length === 0
            ? "Not run"
            : `${passed} passed / ${failed} failed`}
        </span>

        {running ? (
          <span className="v4-qa-runner__timing">
            Current delay: {(stepDelayMs / 1000).toFixed(2)} sec per action
          </span>
        ) : null}

        {results.length > 0 ? (
          <div className="v4-qa-results" data-testid="qa-results">
            {results.map((item) => (
              <div
                key={item.id}
                className={`v4-qa-result ${
                  item.passed ? "is-pass" : "is-fail"
                }`}
                data-testid={`qa-result-${item.id}`}
              >
                <strong>{item.id}</strong>
                <span>{item.description}</span>
                <em>{item.detail}</em>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </details>
  );
}
