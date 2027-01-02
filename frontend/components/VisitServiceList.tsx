import { ClientService } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import { formatTime } from "@/lib/salonTime";
import { useT } from "@/lib/i18n/client";

/** The services of a booked visit, each with its time, stylist and price. */
export default function VisitServiceList({ services }: { services: ClientService[] }) {
  const t = useT();
  return (
    <ol className="space-y-2">
      {services.map((part) => (
        <li key={part.starts_at} className="grid grid-cols-[auto_1fr_auto] gap-x-3 text-sm">
          <span className="font-mono text-[13px] leading-5 text-taupe">{formatTime(part.starts_at)}</span>
          <span className="min-w-0">
            <span className="block break-words font-medium text-ink">{part.service_name}</span>
            <span className="block font-normal text-taupe">
              {part.staff_name && `${part.staff_name} · `}{t("{count} min", { count: part.duration_minutes })}
            </span>
          </span>
          <span className="font-medium text-ink">{formatCurrency(part.price)}</span>
        </li>
      ))}
    </ol>
  );
}
