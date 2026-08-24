import type { CarouselResponse, CompartmentResponse } from "../models/api";

interface CarouselViewProps {
  carousel: CarouselResponse;
  compartments: CompartmentResponse[];
  selectedCompartment: string | null;
  onSelectCompartment: (id: string) => void;
}

function polar(cx: number, cy: number, radius: number, degrees: number) {
  const radians = (degrees * Math.PI) / 180;
  return {
    x: cx + radius * Math.cos(radians),
    y: cy + radius * Math.sin(radians),
  };
}

function wedgePath(
  cx: number,
  cy: number,
  innerRadius: number,
  outerRadius: number,
  centerAngle: number,
) {
  const start = centerAngle - 13;
  const end = centerAngle + 13;
  const outerStart = polar(cx, cy, outerRadius, start);
  const outerEnd = polar(cx, cy, outerRadius, end);
  const innerEnd = polar(cx, cy, innerRadius, end);
  const innerStart = polar(cx, cy, innerRadius, start);
  return [
    `M ${outerStart.x} ${outerStart.y}`,
    `A ${outerRadius} ${outerRadius} 0 0 1 ${outerEnd.x} ${outerEnd.y}`,
    `L ${innerEnd.x} ${innerEnd.y}`,
    `A ${innerRadius} ${innerRadius} 0 0 0 ${innerStart.x} ${innerStart.y}`,
    "Z",
  ].join(" ");
}

function slotAngle(slot: string) {
  const index = slot.charCodeAt(0) - "A".charCodeAt(0);
  return 60 - index * 30;
}

function compartmentDisplay(id: string | null) {
  if (!id) return "";
  return id.replace(/^C-?/, "");
}

export function CarouselView({
  carousel,
  compartments,
  selectedCompartment,
  onSelectCompartment,
}: CarouselViewProps) {
  const lifecycleById = new Map(
    compartments.map((item) => [item.compartment_id, item.lifecycle]),
  );
  const bySlot = [...carousel.positions].sort(
    (a, b) => a.station.charCodeAt(0) - b.station.charCodeAt(0),
  );

  return (
    <section className="landing-card carousel-card">
      <div className="carousel-card__status">
        <span data-testid="carousel-loaded-count">
          {carousel.installed_count}/{carousel.maximum_operational_compartments} loaded
        </span>
        <strong
          data-testid="carousel-position-at-l"
          data-position-at-l={carousel.position_at_slot_l}
          className={carousel.position_at_slot_l === 1 ? "home-state is-home" : "home-state"}
        >
          {carousel.position_at_slot_l === 1 ? "HOME" : `P${carousel.position_at_slot_l} at L`}
        </strong>
      </div>

      <div className="landing-carousel-wrap">
        <svg
          className="landing-carousel"
          viewBox="0 0 520 520"
          role="img"
          aria-label="Medicine dispenser carousel with fixed Slots A through L and rotating Positions P1 through P12"
        >
          <circle cx="260" cy="260" r="218" className="landing-carousel__outer-ring" />
          <circle cx="260" cy="260" r="92" className="landing-carousel__inner-ring" />

          {bySlot.map((item) => {
            const angle = slotAngle(item.station);
            const occupied = item.compartment_id !== null;
            const lifecycle = item.compartment_id
              ? lifecycleById.get(item.compartment_id)
              : null;
            const selected = item.compartment_id === selectedCompartment;
            const active = lifecycle === "DUE" || lifecycle === "PRESENTED" || selected;
            const faulted = lifecycle === "ERROR";
            const compartmentPoint = polar(260, 260, 155, angle);
            const slotPoint = polar(260, 260, 238, angle);
            const positionPoint = polar(260, 260, 74, angle);
            const compartmentStateClass = faulted
              ? "is-faulted"
              : active
                ? "is-active"
                : occupied
                  ? "is-occupied"
                  : "is-empty";
            const occupancyStateClass = occupied ? "is-occupied" : "is-empty";

            return (
              <g
                key={item.station}
                data-testid={`carousel-slot-${item.station}`}
                data-slot={item.station}
                data-position={item.position_code.replace("P0", "P")}
                data-compartment={item.compartment_id ?? ""}
                data-lifecycle={lifecycle ?? "EMPTY"}
                data-visual-state={compartmentStateClass.replace("is-", "")}
                data-occupancy={occupied ? "occupied" : "empty"}
                className={`landing-segment ${compartmentStateClass}`}
                role={occupied ? "button" : undefined}
                tabIndex={occupied ? 0 : undefined}
                onClick={() => item.compartment_id && onSelectCompartment(item.compartment_id)}
                onKeyDown={(event) => {
                  if (item.compartment_id && (event.key === "Enter" || event.key === " ")) {
                    onSelectCompartment(item.compartment_id);
                  }
                }}
                aria-label={`Slot ${item.station}, ${item.position_code}, ${item.compartment_id ?? "empty"}`}
              >
                <path
                  d={wedgePath(260, 260, 102, 210, angle)}
                  className={`landing-segment__wedge ${compartmentStateClass}`}
                />
                {occupied ? (
                  <>
                    <circle
                      cx={compartmentPoint.x}
                      cy={compartmentPoint.y}
                      r="16"
                      className="landing-segment__compartment-badge"
                    />
                    <text
                      x={compartmentPoint.x}
                      y={compartmentPoint.y}
                      className="landing-segment__compartment"
                      textAnchor="middle"
                      dominantBaseline="middle"
                    >
                      {compartmentDisplay(item.compartment_id)}
                    </text>
                  </>
                ) : null}

                <circle
                  cx={slotPoint.x}
                  cy={slotPoint.y}
                  r="15"
                  className={`landing-segment__slot-indicator ${occupancyStateClass}`}
                />
                <text
                  x={slotPoint.x}
                  y={slotPoint.y}
                  className="landing-segment__slot-label"
                  textAnchor="middle"
                  dominantBaseline="middle"
                >
                  {item.station}
                </text>

                <circle
                  cx={positionPoint.x}
                  cy={positionPoint.y}
                  r="18"
                  className={`landing-segment__position-indicator ${occupancyStateClass}`}
                />
                <text
                  x={positionPoint.x}
                  y={positionPoint.y}
                  className="landing-segment__position-label"
                  textAnchor="middle"
                  dominantBaseline="middle"
                >
                  {item.position_code.replace("P0", "P")}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </section>
  );
}
