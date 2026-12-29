import { StaffMember } from "@/lib/adminData";
import Field from "@/components/ui/Field";
import { controlClasses } from "@/components/ui/Input";
import { cn } from "@/components/ui/cn";

interface StylistSelectProps {
  staff: StaffMember[];
  serviceId: string;
  /** Empty for anyone who is free. */
  value: string;
  onChange: (staffId: string) => void;
}

/** The people who do this service. */
export default function StylistSelect({ staff, serviceId, value, onChange }: StylistSelectProps) {
  return (
    <Field label="With" htmlFor="booking-stylist">
      <select id="booking-stylist" className={cn(controlClasses, "h-10")} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Anyone who is free</option>
        {staff.filter((member) => !member.archived && member.service_ids.includes(serviceId)).map((member) => (
          <option key={member.id} value={member.id}>{member.name}</option>
        ))}
      </select>
    </Field>
  );
}
