import { Clock3 } from "lucide-react";
import { Service } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import BookServiceButton from "./BookServiceButton";
import { getT } from "@/lib/i18n/server";

function groupByCategory(services: Service[]): Record<string, Service[]> {
  return services.reduce<Record<string, Service[]>>((groups, service) => {
    (groups[service.category] ??= []).push(service);
    return groups;
  }, {});
}

export default async function ServiceList({ services, bookable }: { services: Service[]; bookable: boolean }) {
  const t = await getT();
  const grouped = groupByCategory(services);

  return (
    <section id="services" className="scroll-mt-32 py-10">
      <h2 className="font-serif text-[2.2rem] font-semibold leading-none text-ink">{t("Services & prices")}</h2>
      {services.length === 0 ? (
        <p className="mt-4 text-taupe">{t("This salon hasn’t listed its services yet.")}</p>
      ) : (
        Object.entries(grouped).map(([category, items]) => (
          <div key={category} className="mt-7">
            <h3 className="flex items-center gap-3 text-2xs font-semibold uppercase tracking-[0.16em] text-champagne-dark">
              {category}
              <span className="h-px flex-1 bg-line" aria-hidden />
            </h3>
            <ul className="mt-2 divide-y divide-hairline">
              {items.map((service) => (
                <li key={service.id} className="flex items-center gap-4 py-4">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink">{service.name}</p>
                    {service.description && <p className="mt-0.5 text-sm text-taupe">{service.description}</p>}
                    {service.options.length > 0 ? (
                      <ul className="mt-1.5 max-w-sm space-y-1 text-sm text-taupe">
                        {service.options.map((option) => (
                          <li key={option.id} className="flex justify-between gap-3">
                            <span className="min-w-0 break-words text-ink">{option.name} <span className="text-xs text-taupe">{t("{count} min", { count: option.duration_minutes })}</span></span>
                            <span className="shrink-0">{formatCurrency(option.price)}</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-1 inline-flex items-center gap-1 text-xs text-taupe">
                        <Clock3 className="h-3 w-3" aria-hidden /> {t("{count} min", { count: service.duration_minutes })}
                      </p>
                    )}
                  </div>
                  <p className="font-serif text-xl font-semibold text-ink">{service.options.length > 0 ? t("From {price}", { price: formatCurrency(service.price) }) : formatCurrency(service.price)}</p>
                  {bookable && <BookServiceButton serviceId={service.id} serviceName={service.name} />}
                </li>
              ))}
            </ul>
          </div>
        ))
      )}
    </section>
  );
}
