# PrototypeDesignV4b Compatibility Review

## Result

PrototypeDesignV4b is largely compatible with the existing M4-V4 corrective landing-page package.

## No conflict

- Home = P1 at Slot L.
- Load and Eject remain first-class controls.
- CW / CCW remain 30-degree increments.
- No separate Debug Mode is required.
- P1-P12 and Slot A-L indicators remain visible.
- Home is visually red only at Home.
- Light and Dark modes remain appropriate; V4b explicitly depicts the toggle.
- Medication / prescription wizard direction is unchanged.
- V4b corrects the reinsertion table so C1 is restored as C1 rather than duplicating C4; the software's C-ID model already preserves identity independently of carrier position.

## Package changes required

V4b refines the landing-page calendar/right column. The updated implementation now adds:

1. last dispensed dose;
2. next dose not yet loaded;
3. solid-green successfully dispensed calendar dates;
4. solid-red failed-dispense dates;
5. green-outline loaded future dates;
6. red-outline not-yet-loaded future dates;
7. solid-blue current simulated date;
8. matching five-item legend;
9. grouped same-time medication requirements when evaluating whether a projected dispense is loaded.

## Known source-model limitation

PrototypeDesignV4b's Latest Alert example displays a related C-ID. The current Alert domain/read model does not contain a compartment reference, so the landing page continues to show the supported alert message and timestamp only. Adding alert-context linkage should be done as an explicit domain/API change rather than inferred from message text.
