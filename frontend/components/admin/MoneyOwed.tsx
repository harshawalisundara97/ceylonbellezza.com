"use client";

import { formatMoney } from "@/lib/format";
import { MoneyOwed as Owed, Sale } from "@/lib/sales";

const AGES = [
  { from: 91, label: "More than 90 days" },
  { from: 61, label: "61 to 90 days" },
  { from: 31, label: "31 to 60 days" },
  { from: 0, label: "Up to 30 days" },
];

/** What clients still have to pay, the oldest first. */
export default function MoneyOwed({ owed, onOpen }: { owed: Owed; onOpen: (sale: Sale) => void }) {
  const groups = AGES.map((age, i) => ({ ...age, rows: owed.sales.filter((row) => row.days >= age.from && (i === 0 || row.days < AGES[i - 1].from)) })).filter((group) => group.rows.length > 0);
  return (
    <section aria-labelledby="money-owed" className="rounded-lg border border-line/80 bg-card shadow-xs">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-5 py-4">
        <h2 id="money-owed" className="font-serif text-2xl font-semibold text-ink">Money owed to you</h2>
        <p className="font-serif text-2xl font-semibold tabular text-ink">{formatMoney(owed.total)}</p>
      </div>
      {groups.map((group) => (
        <div key={group.from} className="border-t border-hairline">
          <h3 className="flex justify-between gap-6 px-5 pb-1 pt-3 text-[13px] text-taupe">
            <span>{group.label}</span><span className="tabular">{formatMoney(group.rows.reduce((sum, row) => sum + Math.round(row.sale.owed * 100), 0) / 100)}</span>
          </h3>
          <ul>
            {group.rows.map(({ sale, phone, days }) => (
              <li key={sale.id}>
                <button type="button" onClick={() => onOpen(sale)} className="flex w-full flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-2.5 text-left text-sm hover:bg-surface/50">
                  <span className="min-w-0 break-words"><span className="font-semibold text-ink">{sale.customer_name}</span> <span className="text-taupe">{phone && `${phone}, `}receipt {sale.number}, {days === 0 ? "today" : days === 1 ? "1 day" : `${days} days`}</span></span>
                  <span className="font-semibold tabular text-ink">{formatMoney(sale.owed)}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
