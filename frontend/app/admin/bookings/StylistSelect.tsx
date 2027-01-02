import { StaffMember } from "@/lib/adminData";
import Field from "@/components/ui/Field";
import { controlClasses } from "@/components/ui/Input";
import { cn } from "@/components/ui/cn";

interface StylistSelectProps {
  id: string;
  /** Which service, when there are several. */
  of?: string;
  staff: StaffMember[];
  serviceId: string;
  /** Empty for anyone who is free. */
  value: string;
  /** Offered too, even if they don't do this service any more. */
  doneBy?: string | null;
  /** The visit has started, so someone must have done it. */
  started?: boolean;
  onChange: (staffId: string) => void;
}

/** The people who do this service. */
export default function StylistSelect({ id, of, staff, serviceId, value, doneBy, started = false, onChange }: StylistSelectProps) {
  const able = staff.filter((member) => member.id === doneBy || (!member.archived && member.service_ids.includes(serviceId)));
  return (
    <Field label="With" htmlFor={id}>
      <select
        id={id}
        aria-label={of && `With, for ${of}`}
        required={started && able.length > 0}
        className={cn(controlClasses, "h-10")}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">{started ? "Who did it?" : "Anyone who is free"}</option>
        {able.map((member) => (
          <option key={member.id} value={member.id}>{member.name}</option>
        ))}
      </select>
    </Field>
  );
}
