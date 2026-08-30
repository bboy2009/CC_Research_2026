import type { CarouselResponse, ContainerResponse, LoadWorkflowResponse } from "../models/api";

interface CarouselViewProps {
  carousel: CarouselResponse;
  containers: ContainerResponse[];
  selectedContainer: string | null;
  activeInsertion?: LoadWorkflowResponse | null;
  onSelectContainer: (id: string) => void;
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

function basePositionAngle(basePosition: string) {
  const index = basePosition.charCodeAt(0) - "A".charCodeAt(0);
  return 60 - index * 30;
}

function containerDisplay(id: string | null) {
  if (!id) return "";
  return id.replace(/^C-?/, "");
}

export function CarouselView({
  carousel,
  containers,
  selectedContainer,
  activeInsertion = null,
  onSelectContainer,
}: CarouselViewProps) {
  const containerById = new Map(
    containers.map((item) => [item.container_id, item]),
  );
  const bySlot = [...carousel.slots].sort(
    (a, b) => a.base_position.charCodeAt(0) - b.base_position.charCodeAt(0),
  );

  return (
    <section className="landing-card carousel-card">
      <div className="carousel-card__status">
        <span data-testid="carousel-loaded-count">
          {carousel.installed_count}/{carousel.maximum_operational_containers} loaded · {Math.max(
            0,
            carousel.maximum_operational_containers - carousel.installed_count,
          )} free
        </span>
        <strong
          data-testid="carousel-position-at-l"
          data-position-at-l={carousel.slot_at_position_l}
          className={carousel.slot_at_position_l === 1 ? "home-state is-home" : "home-state"}
        >
          {carousel.slot_at_position_l === 1 ? "HOME" : `Slot ${carousel.slot_at_position_l} @ Position L`}
        </strong>
      </div>

      <div className="landing-carousel-wrap">
        <svg
          className="landing-carousel"
          viewBox="0 0 520 520"
          role="img"
          aria-label="Medicine dispenser carousel with Base Positions A through L and Carrier Slots 1 through 12"
        >
          <circle cx="260" cy="260" r="218" className="landing-carousel__outer-ring" />
          <circle cx="260" cy="260" r="92" className="landing-carousel__inner-ring" />

          {bySlot.map((item) => {
            const angle = basePositionAngle(item.base_position);
            const occupied = item.container_id !== null;
            const container = item.container_id
              ? containerById.get(item.container_id)
              : undefined;
            const lifecycle = container?.lifecycle ?? null;
            const selected =
              item.container_id !== null && item.container_id === selectedContainer;
            const evaluating =
              occupied &&
              (item.base_position === "A" || item.base_position === "L") &&
              lifecycle === "DUE";
            const needsAttention =
              lifecycle === "ERROR" ||
              container?.content_validity === "MISMATCHED" ||
              container?.storage_outcome === "ACCEPTED_UNASSIGNED" ||
              container?.recovery_needed === true;
            const containerPoint = polar(260, 260, 155, angle);
            const basePositionPoint = polar(260, 260, 238, angle);
            const carrierSlotPoint = polar(260, 260, 74, angle);
            const containerStateClass = !occupied
              ? "is-empty"
              : evaluating
                ? "is-evaluating"
                : needsAttention
                  ? "is-faulted"
                  : "is-occupied";
            const selectionClass = selected ? " is-selected" : "";
            const insertionTarget = activeInsertion !== null && item.base_position === "L";
            const insertionDetected =
              insertionTarget &&
              (activeInsertion.phase === "INSERTION_DETECTED" ||
                activeInsertion.phase === "VERIFICATION_FAILED" ||
                activeInsertion.phase === "COMPLETED" ||
                activeInsertion.phase === "COMPLETED_REPOSITION_FAILED");
            const insertionClass = insertionTarget
              ? insertionDetected
                ? " is-insertion-target is-insertion-detected"
                : " is-insertion-target"
              : "";
            const occupancyStateClass = occupied ? "is-occupied" : "is-empty";

            return (
              <g
                key={item.base_position}
                data-testid={`carousel-slot-${item.base_position}`}
                data-base-position={item.base_position}
                data-carrier-slot={item.slot}
                data-container={item.container_id ?? ""}
                data-lifecycle={lifecycle ?? "EMPTY"}
                data-visual-state={containerStateClass.replace("is-", "")}
                data-occupancy={occupied ? "occupied" : "empty"}
                className={`landing-segment ${containerStateClass}${selectionClass}${insertionClass}`}
                role={occupied ? "button" : undefined}
                tabIndex={occupied ? 0 : undefined}
                onClick={() => item.container_id && onSelectContainer(item.container_id)}
                onKeyDown={(event) => {
                  if (item.container_id && (event.key === "Enter" || event.key === " ")) {
                    onSelectContainer(item.container_id);
                  }
                }}
                aria-label={`Position ${item.base_position}, Carrier Slot ${item.slot}, ${item.container_id ?? "empty"}`}
              >
                <path
                  d={wedgePath(260, 260, 102, 210, angle)}
                  className={`landing-segment__wedge ${containerStateClass}`}
                />
                {occupied ? (
                  <>
                    <circle
                      cx={containerPoint.x}
                      cy={containerPoint.y}
                      r="16"
                      className="landing-segment__container-badge"
                    />
                    <text
                      x={containerPoint.x}
                      y={containerPoint.y}
                      className="landing-segment__container"
                      textAnchor="middle"
                      dominantBaseline="middle"
                    >
                      {containerDisplay(item.container_id)}
                    </text>
                  </>
                ) : null}

                {item.base_position === "L" ? (
                  <g className="landing-position-l-marker" aria-hidden="true">
                    <rect
                      x={basePositionPoint.x - 58}
                      y={basePositionPoint.y - 12}
                      width="12"
                      height="44"
                      rx="2.5"
                      className="landing-position-l-marker__bar"
                    />
                    <rect
                      x={basePositionPoint.x + 46}
                      y={basePositionPoint.y - 12}
                      width="12"
                      height="44"
                      rx="2.5"
                      className="landing-position-l-marker__bar"
                    />
                  </g>
                ) : null}
                <circle
                  cx={basePositionPoint.x}
                  cy={basePositionPoint.y}
                  r="15"
                  className={`landing-segment__base-position-indicator ${occupancyStateClass}`}
                />
                <text
                  x={basePositionPoint.x}
                  y={basePositionPoint.y}
                  className="landing-segment__base-position-label"
                  textAnchor="middle"
                  dominantBaseline="middle"
                >
                  {item.base_position}
                </text>

                <circle
                  cx={carrierSlotPoint.x}
                  cy={carrierSlotPoint.y}
                  r="18"
                  className={`landing-segment__carrier-slot-indicator ${occupancyStateClass}`}
                />
                <text
                  x={carrierSlotPoint.x}
                  y={carrierSlotPoint.y}
                  className="landing-segment__carrier-slot-label"
                  textAnchor="middle"
                  dominantBaseline="middle"
                >
                  {item.slot}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </section>
  );
}
