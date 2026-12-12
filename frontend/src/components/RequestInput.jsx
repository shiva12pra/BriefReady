const EXAMPLE_REQUEST =
  "Build a modern website quickly for my restaurant. Need a menu page and reservation form. Launch ASAP.";

export default function RequestInput({
  value,
  onChange,
  onSubmit,
  isLoading,
  error,
}) {
  const trimmedLength = value.trim().length;
  const isTooShort = trimmedLength > 0 && trimmedLength < 5;

  const handleFormSubmit = (event) => {
    event.preventDefault();
    if (isLoading) return;
    onSubmit();
  };

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <form onSubmit={handleFormSubmit} className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="client-request-input"
            className="text-sm font-semibold text-slate-900"
          >
            Client Project Request
          </label>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onChange(EXAMPLE_REQUEST)}
              disabled={isLoading}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Try example request
            </button>
            {value.length > 0 && (
              <button
                type="button"
                onClick={() => onChange("")}
                disabled={isLoading}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Clear
              </button>
            )}
          </div>
        </div>

        <textarea
          id="client-request-input"
          rows={6}
          maxLength={15000}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={isLoading}
          placeholder="Paste the client's email, message, or project request here..."
          className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none disabled:bg-slate-50 disabled:text-slate-500"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500">
            {value.length.toLocaleString()} / 15,000 characters
            {isTooShort && (
              <span className="ml-2 text-amber-600">
                Enter at least 5 characters to analyse.
              </span>
            )}
          </p>

          <button
            type="submit"
            disabled={isLoading || trimmedLength < 5}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus:ring-2 focus:ring-indigo-500/40 focus:outline-none disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            {isLoading && (
              <span
                aria-hidden="true"
                className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"
              />
            )}
            {isLoading ? "Analysing Request..." : "Analyse Request"}
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
          >
            <strong className="font-semibold">Analysis failed: </strong>
            {error}
          </div>
        )}
      </form>
    </section>
  );
}
