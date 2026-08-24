# Superseded M5 fallback behavior

The confidence-only cascade has been superseded. The current behavior is documented in `M5_CONFIDENCE_OR_MISMATCH_FALLBACK.md`: GPT-5.6 is invoked when the Luna result is below the fallback confidence threshold **or** its detected pill/count multiset mismatches the expected contents. The GPT-5.6 result is final.
