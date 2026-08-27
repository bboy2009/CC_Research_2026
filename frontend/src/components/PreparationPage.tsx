import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type {
  CarouselResponse,
  ContainerResponse,
  PreparationEventResponse,
} from "../models/api";

export function PreparationPage({ onBack }: { onBack: () => void }) {
  const [events, setEvents] = useState<PreparationEventResponse[]>([]);
  const [containers, setContainers] = useState<ContainerResponse[]>([]);
  const [carousel, setCarousel] = useState<CarouselResponse | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    const [eventData, containerData, carouselData] = await Promise.all([
      api.preparationEvents(),
      api.containers(),
      api.carousel(),
    ]);
    setEvents(eventData);
    setContainers(containerData);
    setCarousel(carouselData);
  }

  useEffect(() => {
    void refresh().catch((e) =>
      setError(e instanceof Error ? e.message : "Unable to load preparation")
    );
  }, []);

  const affected = useMemo(
    () => containers.filter((container) => container.recovery_needed),
    [containers]
  );

  async function ejectForReprepare(containerId: string) {
    setBusy(containerId);
    setError(null);
    try {
      await api.ejectForReprepare(containerId);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to eject Container");
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="flow-page">
      <div className="flow-page__header">
        <div>
          <span className="landing-kicker">Upcoming</span>
          <h1>Preparation</h1>
        </div>
        <button className="text-action" onClick={onBack}>Home</button>
      </div>

      {error ? <div className="error-banner">{error}</div> : null}

      <article className="landing-card">
        <div className="summary-card__heading">
          <span>Capacity</span>
          <strong>{carousel?.installable_headroom ?? "–"} free</strong>
        </div>
        <p>
          {carousel
            ? `${carousel.installed_count} / ${carousel.maximum_operational_containers} Containers installed`
            : "Loading capacity…"}
        </p>
      </article>

      {affected.length > 0 ? (
        <div className="preparation-list">
          {affected.map((container) => (
            <article className="landing-card" key={container.container_id}>
              <div className="summary-card__heading">
                <span>Needs attention</span>
                <strong>{container.container_id}</strong>
              </div>
              <p>{container.recovery_reason ?? "Not eligible for normal dispensing"}</p>
              <span className="summary-card__secondary">
                {container.content_validity ?? "UNKNOWN"} · {container.storage_outcome ?? "UNASSIGNED"}
              </span>
              <button
                className="text-action"
                disabled={busy === container.container_id}
                onClick={() => void ejectForReprepare(container.container_id)}
              >
                {busy === container.container_id ? "Ejecting…" : "Eject / Reprepare"}
              </button>
            </article>
          ))}
        </div>
      ) : null}

      <div className="preparation-list">
        {events.length ? events.map((event) => (
          <article className="landing-card" key={event.event_key}>
            <div className="summary-card__heading">
              <span>{new Date(event.due_at).toLocaleString()}</span>
              <strong>{event.readiness.replaceAll("_", " ")}</strong>
            </div>
            <p>
              {event.items
                .map((item) => `Medication ${item.medication_id} ×${item.quantity}`)
                .join(" · ")}
            </p>
            <span className="summary-card__secondary">
              {event.assigned_container_id
                ? `Container ${event.assigned_container_id}`
                : "Needs prep"}
            </span>
          </article>
        )) : <div className="landing-card">No upcoming preparation.</div>}
      </div>
    </section>
  );
}
