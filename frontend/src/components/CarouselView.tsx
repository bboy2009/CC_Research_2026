import type { CSSProperties } from "react";

import type { CarouselPosition, CarouselResponse } from "../models/api";

interface CarouselViewProps {
  carousel: CarouselResponse;
  selectedCompartment: string | null;
  onSelectCompartment: (id: string) => void;
}

function stationOrder(position: CarouselPosition) {
  return position.station.charCodeAt(0) - "A".charCodeAt(0);
}

export function CarouselView({
  carousel,
  selectedCompartment,
  onSelectCompartment,
}: CarouselViewProps) {
  const byStation = [...carousel.positions].sort((a, b) => stationOrder(a) - stationOrder(b));

  return (
    <section className="panel carousel-panel">
      <div className="panel__heading">
        <div>
          <span className="eyebrow">Mechanical Design V3</span>
          <h2>Carousel state</h2>
        </div>
        <div className="pose-chip">
          P{String(carousel.position_at_station_a).padStart(2, "0")} at A
        </div>
      </div>

      <div className="carousel" aria-label="Twelve fixed stations and current carrier mapping">
        <div className="carousel__hub">
          <span>Rotating carrier</span>
          <strong>{carousel.installed_count}/11</strong>
          <small>installed</small>
        </div>
        {byStation.map((item, index) => {
          const angle = (index * 360) / 12 - 90;
          const occupied = item.compartment_id !== null;
          const selected = item.compartment_id === selectedCompartment;
          const compartmentLabel = item.compartment_id ?? "EMPTY";

          return (
            <button
              type="button"
              className={`carousel__slot station-${item.station} ${occupied ? "is-occupied" : "is-empty"} ${selected ? "is-selected" : ""}`}
              key={item.station}
              style={{ "--angle": `${angle}deg` } as CSSProperties}
              onClick={() => item.compartment_id && onSelectCompartment(item.compartment_id)}
              disabled={!occupied}
              title={`${item.position_code} aligned with Station ${item.station}${occupied ? ` — ${item.compartment_id}` : " — empty"}`}
              aria-label={`Station ${item.station}, ${compartmentLabel}, ${item.position_code}`}
            >
              <span className="carousel__station">{item.station}</span>
              <strong
                className={`carousel__compartment ${occupied ? "" : "carousel__compartment--empty"}`}
              >
                {compartmentLabel}
              </strong>
              <span className="carousel__position">{item.position_code}</span>
            </button>
          );
        })}
      </div>

      <div className="carousel-legend">
        <span>
          <i className="legend-dot legend-dot--a" />Station A inspection
        </span>
        <span>
          <i className="legend-dot legend-dot--l" />Station L access/handoff
        </span>
        <span>
          <i className="legend-dot" />Fixed station + moving C-ID
        </span>
      </div>
    </section>
  );
}
