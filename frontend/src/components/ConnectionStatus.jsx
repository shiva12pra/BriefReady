export default function ConnectionStatus({ status, details, error, onRetry }) {
  const isChecking = status === "checking";
  const isConnected = status === "connected";

  const badgeStyles = isChecking
    ? "bg-amber-50 text-amber-700 border-amber-200"
    : isConnected
      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
      : "bg-rose-50 text-rose-700 border-rose-200";

  const dotStyles = isChecking
    ? "bg-amber-500 animate-pulse"
    : isConnected
      ? "bg-emerald-500"
      : "bg-rose-500";

  const label = isChecking
    ? "Checking backend..."
    : isConnected
      ? `Backend connected${details?.version ? ` (v${details.version})` : ""}`
      : "Backend disconnected";

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span
        className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${badgeStyles}`}
        title={error || undefined}
      >
        <span className={`h-2 w-2 rounded-full ${dotStyles}`} />
        {label}
      </span>

      {!isConnected && !isChecking && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-full border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
        >
          Retry
        </button>
      )}
    </div>
  );
}
