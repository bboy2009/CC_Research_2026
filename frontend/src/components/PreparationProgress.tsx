interface Props {
  activeStep: 1 | 2 | 3 | 4;
}

const STEPS = [
  [1, "Date"],
  [2, "Time Slot"],
  [3, "Container"],
  [4, "Review"],
] as const;

export function PreparationProgress({ activeStep }: Props) {
  return (
    <section className="v5-progress" aria-label={`Preparation step ${activeStep} of 4`}>
      <div className="v5-progress__eyebrow">Step {activeStep} of 4</div>
      <div className="v5-progress__track">
        {STEPS.map(([step, label]) => {
          const complete = step < activeStep;
          const current = step === activeStep;
          return (
            <div
              className={`v5-progress__step ${complete ? "is-complete" : ""} ${current ? "is-current" : ""}`}
              key={step}
            >
              <span className="v5-progress__number">{complete ? "✓" : step}</span>
              <span className="v5-progress__copy">
                <small>Step {step}</small>
                <strong>{label}</strong>
              </span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
