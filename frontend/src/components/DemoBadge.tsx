/** Small badge marking data that comes from the mock dataset, not the API. */
export default function DemoBadge({ isReal }: { isReal: boolean }) {
  if (isReal) return null;
  return (
    <span
      className="ml-2 inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-amber-50 text-amber-700 border border-amber-200"
      title="This view contains examples or results from sample files."
    >
      Demo data
    </span>
  );
}

/** Badge shown when the visible data comes from a real backend report. */
export function LiveBadge({ isReal }: { isReal: boolean }) {
  if (!isReal) return null;
  return (
    <span
      className="ml-2 inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200"
      title="Data from the latest backend analysis run"
    >
      Live data
    </span>
  );
}
