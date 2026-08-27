import type { CarouselResponse, ContainerResponse } from "../models/api";

interface Props {
  container: ContainerResponse | null;
  carousel: CarouselResponse | null;
}

export function ContainerDetail({ container, carousel }: Props) {
  if (!container) {
    return (
      <section className="panel detail-panel empty-state">
        <div className="empty-state__marker" aria-hidden="true">C-ID</div>
        <span className="eyebrow">Container detail</span>
        <h2>Select an installed container</h2>
        <p>Choose an occupied position on the carousel to inspect its persisted state.</p>
        <ul className="empty-state__list">
          <li>Container identity and lifecycle</li>
          <li>Carrier position and fixed-station alignment</li>
          <li>Expected medication contents</li>
        </ul>
      </section>
    );
  }

  const alignment = carousel?.slots.find(
    (item) => item.slot === container.carrier_slot,
  )?.base_position;

  return (
    <section className="panel detail-panel">
      <div className="panel__heading">
        <div>
          <span className="eyebrow">Container detail</span>
          <h2>{container.container_id}</h2>
        </div>
        <span className="lifecycle-chip">{container.lifecycle}</span>
      </div>

      <dl className="detail-grid">
        <div>
          <dt>Carrier position</dt>
          <dd>
            {container.carrier_slot
              ? `Slot ${container.carrier_slot}`
              : "Not installed"}
          </dd>
        </div>
        <div>
          <dt>Fixed station alignment</dt>
          <dd>{alignment ?? "—"}</dd>
        </div>
        <div>
          <dt>Active</dt>
          <dd>{container.active ? "Yes" : "No"}</dd>
        </div>
        <div>
          <dt>Expected contents</dt>
          <dd>
            {container.contents.length
              ? `${container.contents.length} medication record(s)`
              : "No contents configured"}
          </dd>
        </div>
      </dl>

      {container.contents.length ? (
        <div className="contents-section">
          <h3>Medication records</h3>
          <div className="contents-list">
            {container.contents.map((item) => (
              <div className="content-record" key={item.medication_id}>
                <span>Medication #{item.medication_id}</span>
                <strong>Qty {item.quantity}</strong>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
