import medicareTakerDark from "../assets/medicare-taker-dark.png";
import medicareTakerLight from "../assets/medicare-taker-light.png";

export type PrimaryView = "home" | "medications" | "schedule" | "activity" | "device-settings";

interface Props {
  current: PrimaryView;
  onNavigate: (view: PrimaryView) => void;
  systemState?: string | null;
  activeFault?: string | null;
}

const ITEMS = [
  ["home", "Home"],
  ["medications", "Medications"],
  ["schedule", "Schedule"],
  ["activity", "Activity"],
  ["device-settings", "Device & Settings"],
] as const;

export function AppSidebar({ current, onNavigate, systemState, activeFault }: Props) {
  const statusText = activeFault
    ? "Attention required"
    : (systemState ?? "Connecting").replaceAll("_", " ");

  return (
    <aside className="app-sidebar" aria-label="Primary navigation">
      <div className="app-sidebar__brand">
        <div className="brand-lockup" aria-label="MediCare-taker">
          <img
            className="brand-lockup__image brand-lockup__image--light"
            src={medicareTakerLight}
            alt="MediCare-taker"
          />
          <img
            className="brand-lockup__image brand-lockup__image--dark"
            src={medicareTakerDark}
            alt="MediCare-taker"
          />
        </div>
        <span className="app-sidebar__brand-subtitle">Caregiver console</span>
      </div>
      <nav className="app-sidebar__nav">
        {ITEMS.map(([view, label]) => (
          <button
            key={view}
            type="button"
            className={current === view ? "is-current" : ""}
            aria-current={current === view ? "page" : undefined}
            onClick={() => onNavigate(view)}
          >
            <span className="app-sidebar__nav-dot" aria-hidden="true" />
            {label}
          </button>
        ))}
      </nav>
      <div className={`app-sidebar__system ${activeFault ? "has-fault" : ""}`}>
        <span className="app-sidebar__system-label">System</span>
        <strong><i />{statusText}</strong>
      </div>
    </aside>
  );
}
