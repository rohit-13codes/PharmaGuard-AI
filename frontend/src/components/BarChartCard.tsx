interface BarItem {
  label: string;
  value: number;
}

export function BarChartCard({
  title,
  unitLabel,
  denominator,
  sourceNote,
  items
}: {
  title: string;
  unitLabel: string;
  denominator: number;
  sourceNote: string;
  items: BarItem[];
}) {
  const maxVal = Math.max(1, ...items.map((item) => item.value));

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
          {title}
        </h3>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          Unit: {unitLabel} • Denominator N = {denominator}
        </span>
      </div>

      {items.length === 0 ? (
        <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">
          No data points available for the selected filters.
        </p>
      ) : (
        <div className="mt-4 space-y-2.5">
          {items.map((item) => {
            const pct = Math.round((item.value / maxVal) * 100);
            return (
              <div key={item.label} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-200 truncate max-w-[70%]">
                    {item.label}
                  </span>
                  <span className="tabular-nums text-slate-600 dark:text-slate-400">
                    {item.value}
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className="h-full rounded-full bg-sky-600 dark:bg-sky-500"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}

      <p className="mt-4 text-[11px] text-slate-500 dark:text-slate-400">
        {sourceNote}
      </p>
    </section>
  );
}
