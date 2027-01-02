import { formatMoney } from "@/lib/format";
import { formatDate, formatTime } from "@/lib/salonTime";
import { methodLabel, Sale } from "@/lib/sales";
import type { SalonProfile } from "@/lib/adminData";

function Row({ label, amount, strong }: { label: string; amount: string; strong?: boolean }) {
  return (
    <div className={strong ? "flex justify-between gap-4 font-semibold" : "flex justify-between gap-4"}>
      <span className="min-w-0 break-words">{label}</span>
      <span className="shrink-0 tabular">{amount}</span>
    </div>
  );
}

/** The receipt itself, the same on screen and on paper. */
export default function Receipt({ sale, salon }: { sale: Sale; salon: SalonProfile | null }) {
  return (
    <div className="space-y-4 text-sm text-ink">
      {salon && (
        <div>
          <p className="font-serif text-2xl font-semibold leading-tight">{salon.name}</p>
          <p className="text-taupe">{salon.address}, {salon.city}{salon.phone && `, ${salon.phone}`}</p>
          {sale.tax_rate > 0 && <p className="text-taupe">Tax registration number {sale.tax_number}</p>}
        </div>
      )}
      <p className="text-taupe">Receipt {sale.number}, {formatDate(sale.created_at, { day: "numeric", month: "long", year: "numeric" })}, {formatTime(sale.created_at)}{sale.customer_name && <br />}{sale.customer_name}</p>
      <div className="space-y-1.5 border-t border-line pt-3">
        {sale.lines.map((item, i) => (
          <Row key={i} label={item.quantity > 1 ? `${item.name} × ${item.quantity}` : item.name} amount={formatMoney(item.amount)} />
        ))}
        {sale.discount > 0 && <Row label={sale.discount_reason ? `Discount: ${sale.discount_reason}` : "Discount"} amount={`− ${formatMoney(sale.discount)}`} />}
      </div>
      <div className="space-y-1.5 border-t border-line pt-3">
        <Row label="Total" amount={formatMoney(sale.total)} strong />
        {sale.tax_rate > 0 && <Row label={`Tax in the total (${sale.tax_rate}%)`} amount={formatMoney(sale.tax)} />}
        {sale.payments.map((payment, i) => (
          <Row
            key={i}
            label={payment.kind === "payment" ? `Paid by ${methodLabel(payment.method).toLowerCase()}` : `Refunded by ${methodLabel(payment.method).toLowerCase()}: ${payment.reason}`}
            amount={payment.kind === "payment" ? formatMoney(payment.amount) : `− ${formatMoney(payment.amount)}`}
          />
        ))}
        {sale.tax_back > 0 && <Row label={sale.refunded > 0 ? "Tax in the refund" : "Tax taken back"} amount={`− ${formatMoney(sale.tax_back)}`} />}
        {sale.owed > 0 && <Row label="Still to pay" amount={formatMoney(sale.owed)} strong />}
        {sale.written_off > 0 && <Row label="Not paid" amount={formatMoney(sale.written_off)} />}
      </div>
    </div>
  );
}
