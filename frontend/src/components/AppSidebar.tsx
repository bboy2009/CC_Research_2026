import darkLogo from "../assets/medicare-taker-dark.png";
import lightLogo from "../assets/medicare-taker-light.png";

export type PrimaryView = "home" | "medications" | "schedule" | "activity" | "device-settings";

interface Props {
  current: PrimaryView;
  onNavigate: (view: PrimaryView) => void;
}

const ITEMS = [
  ["home", "Home"],
  ["medications", "Medications"],
  ["schedule", "Schedule"],
  ["activity", "Activity"],
  ["device-settings", "Device & Settings"],
] as const;

export function AppSidebar({ current, onNavigate }: Props) {
  return (
    <aside className="app-sidebar" aria-label="Primary navigation">
      <div className="app-sidebar__brand">
        <img className="app-sidebar__brand-logo app-sidebar__brand-logo--dark" src={darkLogo} alt="MediCare-taker" />
        <img className="app-sidebar__brand-logo app-sidebar__brand-logo--light" src={lightLogo} alt="MediCare-taker" />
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
    </aside>
  );
}
