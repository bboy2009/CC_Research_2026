# M5 Luna -> GPT-5.6 Cascade: Confidence OR Mismatch

Production medication recognition now uses two stages.

1. Run `gpt-5.6-luna`.
2. Escalate to `gpt-5.6` when either:
   - any Luna detection confidence is below
     `VISION_FALLBACK_CONFIDENCE_THRESHOLD`, or
   - Luna's detected pill-type/count multiset does not exactly match the expected
     pill-type/count multiset for the compartment.
3. When escalation occurs, the `gpt-5.6` inference is authoritative and its
   verification decision is final. The Luna result is retained only as evidence.

Default configuration:

```env
VISION_PRIMARY_MODEL=gpt-5.6-luna
VISION_FALLBACK_MODEL=gpt-5.6
VISION_FALLBACK_CONFIDENCE_THRESHOLD=0.85
VISION_MINIMUM_CONFIDENCE=0.80
```

The recognition model itself is not told the expected counts. Expected contents are
used only by the cascade after Luna returns, which avoids biasing the first-pass
classification toward the requested medication list.

Examples:

- Luna detects the exact expected pills, all confidence >= 0.85:
  Luna is final.
- Luna detects the exact expected pills but one confidence is 0.72:
  run GPT-5.6; GPT-5.6 is final.
- Luna confidently detects 2 pills when 3 are expected:
  run GPT-5.6; GPT-5.6 is final.
- Luna confidently detects an extra pill:
  run GPT-5.6; GPT-5.6 is final.
- Luna detects nothing while pills are expected:
  this is a mismatch, so run GPT-5.6.
- GPT-5.6 still mismatches:
  final decision is MISMATCH.
- GPT-5.6 result contains confidence below `VISION_MINIMUM_CONFIDENCE`:
  final decision is AMBIGUOUS.

Evidence metadata records:

- `fallback_used`
- `fallback_reasons` (`low_confidence`, `mismatch`, or both)
- expected pill counts
- primary detected pill counts and minimum confidence
- fallback detected pill counts and minimum confidence
- selected model
- combined processing time
