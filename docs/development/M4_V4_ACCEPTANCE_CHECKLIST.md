# M4-V4 Corrective Alignment Acceptance Checklist

## Mechanical reference

- [ ] Home command results in P1 aligned with fixed Slot L.
- [ ] At Home, P2 is aligned with Slot A.
- [ ] CW changes P-at-L by exactly one position / 30 degrees.
- [ ] CCW changes P-at-L by exactly one position / 30 degrees in the opposite direction.
- [ ] persisted pose round-trips correctly through SQLite.

## Insert / eject

- [ ] Insert uses the Pxx currently aligned with Slot L.
- [ ] Eject is only allowed for an occupied Pxx at Slot L.
- [ ] successful ejection deletes the CompartmentPlacement.
- [ ] ejected C-ID remains registered and can later be reinserted.
- [ ] ejection failure retains placement and surfaces a fault.

## Scheduled dispense

- [ ] due schedules at the same patient/date/time are handled as one physical dispense event.
- [ ] combined medication quantities are verified at Slot A.
- [ ] the same physical C-ID/Pxx moves from Slot A to Slot L.
- [ ] successful dispense ejects the compartment and leaves the Pxx empty.
- [ ] grouped ScheduledDose rows are assigned to the same C-ID.
- [ ] failed verification marks the compartment ERROR/red and retains its placement.
- [ ] another eligible compartment remains serviceable after an unrelated failure.
- [ ] COLLECTED/NOT_COLLECTED/AMBIGUOUS_PICKUP remain adherence evidence, not proof of ingestion.

## V4 UI / primary landing page

- [ ] carousel uses V4 green/yellow/red/empty visual semantics.
- [ ] fixed A-L labels are visible.
- [ ] P1-P12 indicators are always visible on the primary carousel.
- [ ] Eject, Load, Rotate CW, Home and Rotate CCW are always directly accessible; there is no Debug Mode.
- [ ] Home is visually distinguishable only when P1 is actually aligned with Slot L.
- [ ] simulation-only fault controls remain secondary/collapsible.
- [ ] primary landing page follows the approved three-column structure: Device / Summary / Calendar.
- [ ] next scheduled dose, latest alert, and prescriptions are visible without opening workflow panels.
- [ ] calendar shows solid green for successfully dispensed dates.
- [ ] calendar shows solid red for failed-dispense dates.
- [ ] calendar shows green outline for scheduled dose content already loaded.
- [ ] calendar shows red outline for scheduled dose content not yet loaded.
- [ ] calendar shows today's simulated date in blue.
- [ ] right column shows the latest successfully dispensed dose.
- [ ] right column shows the next projected dose whose contents are not yet loaded.
- [ ] same-time medication schedules are grouped when evaluating loaded/not-loaded status.
- [ ] five-state calendar legend is visible in both Light and Dark modes.
- [ ] layout remains usable on mobile width.

## Remaining product alignment

- [ ] medication/prescription wizard implemented.
- [ ] prescription generates an editable schedule.
- [ ] device-level schedule groups medication schedules sharing date/time.
- [ ] schedule generates expected compartment preparation contents.
- [ ] loading/refill verifies against generated preparation plan.
- [ ] summary page is mobile-first with richer desktop details.
- [ ] key V4 sequence-table states are automated as golden tests.

## Engineering gate

- [ ] `scripts/run_m4_v4_checks.ps1` passes.
- [ ] manual V4 browser scenario passes.
- [ ] Git status contains only intended changes.
- [ ] GitHub CI passes.
- [ ] PR is merged before any final M4-V4 completion tag is created.


## Landing-page appearance

- [ ] Light mode renders the landing page with readable contrast.
- [ ] Dark mode renders the landing page with readable contrast.
- [ ] User can switch between Light and Dark without reloading.
- [ ] Selected appearance persists after browser refresh.
- [ ] First visit follows the browser/OS preferred color scheme.
- [ ] Green/yellow/red carousel semantics remain understandable in both appearances.
- [ ] Expanded workflows remain readable in both appearances.

## QA correction - Slot-L occupancy, secure storage, and development reset

- [ ] A visually/persistently empty rotating position at Slot L is not blocked by stale `FULLY_PRESENT` simulator evidence.
- [ ] An unresolved scheduled-dispense access state still blocks a new manual LOAD.
- [ ] Primary LOAD persists the C-ID at the P-position that was aligned with Slot L.
- [ ] After primary LOAD, the carrier automatically rotates clockwise to the nearest empty P-position at Slot L.
- [ ] The newly loaded compartment is therefore moved away from the Slot-L access opening.
- [ ] Sequential empty-device loads follow P1 -> P2 -> P3 ... storage progression and leave the next empty P-position at Slot L.
- [ ] Manual EJECT removes the placement and returns the primary Slot-L simulation state to `EMPTY`.
- [ ] Simulation RESET requires explicit confirmation in the UI.
- [ ] Simulation RESET deletes all runtime/product rows while preserving schema-version metadata.
- [ ] Simulation RESET clears any active refill/load interaction.
- [ ] Simulation RESET returns the carousel to HOME (`P1` at Slot L), zero installed compartments, and `EMPTY` Slot L.
- [ ] Simulation RESET returns the simulated clock to approximately current wall time.

## QA-02 secure storage and golden sequence

- [ ] Store selects the start of the longest contiguous circular empty Slot range.
- [ ] Equal-length ranges use shortest movement, then CW, then fixed Slot order.
- [ ] Every stable Store state leaves Slot L aligned with an empty P-position.
- [ ] Temporary occupied Slot-L alignment is permitted only during transient activity.
- [ ] LOAD rejects a proposed twelfth installed compartment before persistence.
- [ ] Primary LOAD automatically stores the inserted compartment away from Slot L.
- [ ] Guided refill uses the same Store planner.
- [ ] Failed verification retains the compartment ERROR/red and then parks securely.
- [ ] Manual removal/eject is followed by secure Store parking.
- [ ] Post-dispense pickup/timed-out resolution is followed by secure Store parking.
- [ ] Built-in V4 UI QA scenarios 01-26 all pass.
- [ ] Scenario 25 uses the corrected C1 insertion.
- [ ] Final scenario contains 11 compartments, P6 empty at Slot L.
- [ ] Secure-capacity guard rejects C12 without changing state.
