"use client";

import { useState } from "react";
import { useAiUsage } from "@/hooks/useAdmin";
import type { AiUsageReport } from "@/lib/api/types";
import {
  USAGE_PERIODS,
  featureBreakdown,
  periodText,
  personLabel,
  tokenCount,
  usd,
  type UsageDays,
} from "@/lib/aiUsage";
import { cn } from "@/lib/cn";
import { dateTime } from "@/lib/format";
import { ErrorNote, Loading } from "@/components/ui/Feedback";

/** Who used the AI how much (spec §10.4): the server logs every call. */
export function AiUsage() {
  const [days, setDays] = useState<UsageDays>(7);
  const usage = useAiUsage(days);

  return (
    <section aria-labelledby="ai-usage-title" className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="ai-usage-title" className="font-semibold">
            AI usage
          </h2>
          <p className="mt-1 text-sm text-stone-600">
            Every call StudyPilot made to the AI, and who it was for.
          </p>
        </div>
        <div
          className="inline-flex rounded-xl bg-stone-100 p-1"
          role="group"
          aria-label="Period"
        >
          {USAGE_PERIODS.map((p) => (
            <button
              key={p.days}
              type="button"
              aria-pressed={days === p.days}
              onClick={() => setDays(p.days)}
              className={cn(
                "rounded-[10px] px-3.5 py-1.5 text-sm font-semibold",
                days === p.days
                  ? "bg-white text-ink shadow-sm"
                  : "text-stone-600 hover:text-ink",
              )}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>
      {usage.isPending ? (
        <Loading />
      ) : usage.isError ? (
        <ErrorNote error={usage.error} />
      ) : (
        <Report report={usage.data} />
      )}
    </section>
  );
}

function Report({ report }: { report: AiUsageReport }) {
  const tiles = [
    { label: "AI calls", value: String(report.calls) },
    {
      label: "Tokens",
      value: tokenCount(report.input_tokens + report.output_tokens),
      note: `${tokenCount(report.input_tokens)} in · ${tokenCount(report.output_tokens)} out`,
    },
    {
      label: "Estimated cost",
      value: usd(report.cost_usd),
      note:
        report.cost_usd === null
          ? "Set AI_PRICES on the server to see it"
          : "From AI_PRICES",
    },
  ];

  return (
    <div className="space-y-4">
      <dl className="grid gap-3 sm:grid-cols-3">
        {tiles.map((t) => (
          <div
            key={t.label}
            className="rounded-card bg-white px-4 py-3 shadow-[0_1px_2px_rgb(20_33_61/0.05)]"
          >
            <dt className="text-xs font-semibold text-stone-500">{t.label}</dt>
            <dd className="mt-1 text-2xl font-extrabold text-ink">{t.value}</dd>
            {t.note && <dd className="text-[11px] text-stone-500">{t.note}</dd>}
          </div>
        ))}
      </dl>

      {report.calls === 0 ? (
        <p className="rounded-xl border border-stone-200 bg-white px-4 py-3 text-sm text-stone-600">
          No AI calls {periodText(report.days)}.
        </p>
      ) : (
        <>
          <div className="overflow-x-auto rounded-xl border border-stone-200 bg-white">
            <table className="w-full text-sm">
              <caption className="sr-only">
                AI calls per person, {periodText(report.days)}
              </caption>
              <thead className="bg-stone-50 text-xs whitespace-nowrap text-stone-500">
                <tr>
                  <th className="px-4 py-2 text-start font-medium">Person</th>
                  <th className="px-4 py-2 text-end font-medium">Calls</th>
                  <th className="px-4 py-2 text-start font-medium">What for</th>
                  <th className="px-4 py-2 text-end font-medium">Tokens</th>
                  <th className="px-4 py-2 text-end font-medium">Cost</th>
                  <th className="px-4 py-2 text-start font-medium">
                    Last used
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {report.people.map((p) => (
                  <tr key={p.user_id ?? "background"}>
                    <td className="px-4 py-3">
                      <div className="font-medium text-ink">
                        {personLabel(p)}
                      </div>
                      <div className="text-xs text-stone-500">
                        {p.user_id === null
                          ? "Catching up after a restart: nobody asked"
                          : p.name && p.email
                            ? p.email
                            : null}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-end font-semibold tabular-nums">
                      {p.calls}
                    </td>
                    <td className="min-w-48 px-4 py-3 text-stone-600">
                      {featureBreakdown(p.by_feature)}
                    </td>
                    <td className="px-4 py-3 text-end whitespace-nowrap text-stone-600 tabular-nums">
                      {tokenCount(p.input_tokens)} in ·{" "}
                      {tokenCount(p.output_tokens)} out
                    </td>
                    <td className="px-4 py-3 text-end tabular-nums">
                      {usd(p.cost_usd)}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-stone-600">
                      {dateTime(p.last_used_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto rounded-xl border border-stone-200 bg-white">
            <table className="w-full text-sm">
              <caption className="sr-only">
                AI calls per model, {periodText(report.days)}
              </caption>
              <thead className="bg-stone-50 text-xs whitespace-nowrap text-stone-500">
                <tr>
                  <th className="px-4 py-2 text-start font-medium">Model</th>
                  <th className="px-4 py-2 text-end font-medium">Calls</th>
                  <th className="px-4 py-2 text-end font-medium">Tokens in</th>
                  <th className="px-4 py-2 text-end font-medium">Tokens out</th>
                  <th className="px-4 py-2 text-end font-medium">Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {report.models.map((m) => (
                  <tr key={m.model}>
                    <td className="px-4 py-2.5 font-mono text-xs whitespace-nowrap text-stone-700">
                      {m.model}
                    </td>
                    <td className="px-4 py-2.5 text-end tabular-nums">
                      {m.calls}
                    </td>
                    <td className="px-4 py-2.5 text-end tabular-nums">
                      {tokenCount(m.input_tokens)}
                    </td>
                    <td className="px-4 py-2.5 text-end tabular-nums">
                      {tokenCount(m.output_tokens)}
                    </td>
                    <td className="px-4 py-2.5 text-end tabular-nums">
                      {usd(m.cost_usd)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="text-xs text-stone-500">
            A call is one request to the AI: one question to the tutor can take
            a few. Tokens are as the AI reported them, except Search &amp;
            indexing, which are estimated (about 4 characters a token).
          </p>
        </>
      )}
    </div>
  );
}
