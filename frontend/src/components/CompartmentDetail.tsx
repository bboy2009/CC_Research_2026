import type { CarouselResponse, CompartmentResponse } from "../models/api";

interface Props {
  compartment: CompartmentResponse | null;
  carousel: CarouselResponse | null;
}

export function CompartmentDetail({ compartment, carousel }: Props) {
  if (!compartment) {
    return (
      <section className="panel detail-panel empty-state">
        <div className="empty-state__marker" aria-hidden="true">C-ID</div>
        <span className="eyebrow">Compartment detail</span>
        <h2>Select an installed compartment</h2>
        <p>Choose an occupied position on the carousel to inspect its persisted state.</p>
        <ul className="empty-state__list">
          <li>Compartment identity and lifecycle</li>
          <li>Carrier position and fixed-station alignment</li>
          <li>Expected medication contents</li>
        </ul>
      </section>
    );
  }

  const alignment = carousel?.positions.find(
    (item) => item.position === compartment.carrier_position,
  )?.station;

  return (
    <section className="panel detail-panel">
      <div className="panel__heading">
        <div>
          <span className="eyebrow">Compartment detail</span>
          <h2>{compartment.compartment_id}</h2>
        </div>
        <span className="lifecycle-chip">{compartment.lifecycle}</span>
      </div>

      <dl className="detail-grid">
        <div>
          <dt>Carrier position</dt>
          <dd>
            {compartment.carrier_position
              ? `P${String(compartment.carrier_position).padStart(2, "0")}`
              : "Not installed"}
          </dd>
        </div>
        <div>
          <dt>Fixed station alignment</dt>
          <dd>{alignment ?? "—"}</dd>
        </div>
        <div>
          <dt>Active</dt>
          <dd>{compartment.active ? "Yes" : "No"}</dd>
        </div>
        <div>
          <dt>Expected contents</dt>
          <dd>
            {compartment.contents.length
              ? `${compartment.contents.length} medication record(s)`
              : "No contents configured"}
          </dd>
        </div>
      </dl>

      {compartment.contents.length ? (
        <div className="contents-section">
          <h3>Medication records</h3>
          <div className="contents-list">
            {compartment.contents.map((item) => (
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
