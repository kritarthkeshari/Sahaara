// Grey shimmering lines while something loads.
export function Loading({ lines = 3 }: { lines?: number }) {
  return (
    <div className="loading" role="status" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => <span key={i} className="skeleton" />)}
    </div>
  );
}
