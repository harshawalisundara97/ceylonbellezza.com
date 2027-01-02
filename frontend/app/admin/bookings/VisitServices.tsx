import { Plus, Trash2 } from "lucide-react";
import { AdminService, BookedService, StaffMember, VisitChoice, menuItems, menuKey } from "@/lib/adminData";
import { MOST_SERVICES } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import { controlClasses } from "@/components/ui/Input";
import { cn } from "@/components/ui/cn";
import StylistSelect from "./StylistSelect";

interface VisitServicesProps {
  choices: VisitChoice[];
  onChange: (choices: VisitChoice[]) => void;
  /** Null while they load. */
  services: AdminService[] | null;
  staff: StaffMember[];
  /** What the booking already has. These keep the price and length agreed. */
  booked?: BookedService[];
  started?: boolean;
  /** Paid, so only the stylists can change. */
  paid?: boolean;
}

/** The services of one visit, straight after each other, each with its stylist. */
export default function VisitServices({ choices, onChange, services, staff, booked = [], started, paid }: VisitServicesProps) {
  const menu = menuItems(services ?? []);
  const details = choices.map((choice) => {
    const kept = booked.find((row) => row.id === choice.id);
    const item = menu.find((other) => other.key === menuKey(choice.service_id, choice.option_id));
    return { kept, name: kept?.service_name ?? item?.name, minutes: (kept ?? item)?.duration_minutes ?? 0, price: (kept ?? item)?.price ?? 0 };
  });
  const set = (index: number, change: Partial<VisitChoice>) => onChange(choices.map((choice, i) => (i === index ? { ...choice, ...change } : choice)));
  const several = choices.length > 1;

  return (
    <div className="space-y-4">
      {choices.map((choice, i) => {
        const { kept, name, minutes, price } = details[i];
        const number = several ? ` ${i + 1}` : "";
        return (
          <div key={choice.key} className="grid grid-cols-[1fr_auto] items-end gap-x-2 gap-y-3 sm:grid-cols-[1fr_1fr_auto]">
            {kept ? (
              <div className="min-w-0 text-sm">
                <p className="break-words font-medium text-ink">{name}</p>
                <p className="text-taupe">{minutes} min, {formatCurrency(price)}</p>
              </div>
            ) : (
              <Field label={`Service${number}`} htmlFor={`service-${choice.key}`}>
                <select
                  id={`service-${choice.key}`}
                  required
                  className={cn(controlClasses, "h-10")}
                  value={menuKey(choice.service_id, choice.option_id)}
                  onChange={(e) => {
                    const item = menu.find((other) => other.key === e.target.value);
                    if (item) set(i, { service_id: item.service.id, option_id: item.option_id, staff_id: "" });
                  }}
                >
                  <option value="" disabled>{services?.length === 0 ? "Add a service first" : "Choose a service"}</option>
                  {menu.map((item) => (
                    <option key={item.key} value={item.key}>{item.name}, {item.duration_minutes} min, {formatCurrency(item.price)}</option>
                  ))}
                </select>
              </Field>
            )}
            <div className="col-start-1 sm:col-start-2">
              <StylistSelect
                id={`stylist-${choice.key}`}
                of={several ? name ?? `service ${i + 1}` : undefined}
                staff={staff}
                serviceId={choice.service_id}
                value={choice.staff_id}
                doneBy={started ? kept?.staff_id : null}
                started={started}
                onChange={(id) => set(i, { staff_id: id })}
              />
            </div>
            {several && !paid && (
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="col-start-2 row-start-1 sm:col-start-3"
                aria-label={`Remove ${name ?? `service ${i + 1}`}`}
                onClick={() => onChange(choices.filter((other) => other.key !== choice.key))}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            )}
          </div>
        );
      })}
      <div className="flex flex-wrap items-center justify-between gap-2">
        {!paid && choices.length < MOST_SERVICES && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onChange([...choices, { key: Math.max(...choices.map((c) => c.key)) + 1, service_id: "", staff_id: "" }])}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden /> Add another service
          </Button>
        )}
        {paid && <p className="text-[13px] text-taupe">This visit is paid. To change its services, refund the receipt first.</p>}
        {several && (
          <p className="ml-auto text-sm font-medium text-ink" aria-live="polite">
            Together {details.reduce((sum, d) => sum + d.minutes, 0)} min, {formatCurrency(details.reduce((sum, d) => sum + d.price, 0))}
          </p>
        )}
      </div>
    </div>
  );
}
