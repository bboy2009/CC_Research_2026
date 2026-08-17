interface StatusCardProps {
  label: string;
  value: string;
  detail?: string;
  tone?: "normal" | "warning" | "danger" | "success";
}

export function StatusCard({ label, value, detail, tone = "normal" }: StatusCardProps) {
  return (
    <section className={`status-card status-card--${tone}`}>
      <span className="status-card__label">{label}</span>
      <strong className="status-card__value">{value}</strong>
      {detail ? <span className="status-card__detail">{detail}</span> : null}
    </section>
  );
}
