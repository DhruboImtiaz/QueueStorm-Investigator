export default function Skeleton({
  label,
  rows = 3,
  summary = false,
}: {
  label: string;
  rows?: number;
  summary?: boolean;
}) {
  return (
    <div className="skeleton" role="status" aria-label={label}>
      {summary && (
        <div aria-hidden className="skeleton-summary">
          {[1, 2, 3, 4].map((i) => (
            <i key={i} />
          ))}
        </div>
      )}
      {Array.from({ length: rows }, (_, i) => (
        <div aria-hidden className="skeleton-row" key={i}>
          <i />
          <i />
          <i />
        </div>
      ))}
    </div>
  );
}
