import { Plus, Trash2 } from "lucide-react";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";

/** An option while it is typed. With an id, one the service already has. */
export interface OptionDraft {
  key: number;
  id?: string;
  name: string;
  price: string;
  duration_minutes: string;
}

export const MOST_OPTIONS = 10;

/** What is wrong with these options, or null. The API checks the same. */
export function optionsProblem(options: OptionDraft[]): string | null {
  const names = options.map((option) => option.name.trim().toLowerCase());
  if (names.some((name) => !name)) return "Give each option a name.";
  if (new Set(names).size < names.length) return "Give each option a different name.";
  if (options.some(({ price }) => price === "" || !(Number(price) >= 0))) return "Enter a price of 0 or more for each option.";
  if (options.some(({ duration_minutes: minutes }) => !Number.isInteger(Number(minutes)) || Number(minutes) < 5)) return "Enter each length in whole minutes, 5 or more.";
  return null;
}

interface OptionsEditorProps {
  options: OptionDraft[];
  onChange: (options: OptionDraft[]) => void;
  error?: string;
}

/** The ways to have one service, each with its own price and length. */
export default function OptionsEditor({ options, onChange, error }: OptionsEditorProps) {
  const set = (key: number, part: Partial<OptionDraft>) => onChange(options.map((option) => (option.key === key ? { ...option, ...part } : option)));
  return (
    <fieldset className="space-y-3">
      <legend className="text-[13px] font-medium text-ink">Price options</legend>
      <p className="text-xs text-taupe">Clients choose one of these. They see the lowest price first, as &ldquo;From&rdquo;.</p>
      {options.map((option, i) => (
        <div key={option.key} className="grid grid-cols-[1fr_1fr_auto] gap-2 sm:grid-cols-[1fr_7rem_6rem_auto]">
          <Input className="col-span-3 sm:col-span-1" aria-label={`Name of option ${i + 1}`} placeholder="e.g. Long hair" maxLength={60} value={option.name} onChange={(e) => set(option.key, { name: e.target.value })} />
          <Input aria-label={`Price of option ${i + 1} (Rs.)`} placeholder="Rs." type="number" inputMode="decimal" min={0} step="50" value={option.price} onChange={(e) => set(option.key, { price: e.target.value })} />
          <Input aria-label={`Minutes for option ${i + 1}`} placeholder="Minutes" type="number" inputMode="numeric" min={5} step="5" value={option.duration_minutes} onChange={(e) => set(option.key, { duration_minutes: e.target.value })} />
          <Button type="button" variant="ghost" size="icon" aria-label={`Remove option ${i + 1}`} onClick={() => onChange(options.filter((other) => other.key !== option.key))}>
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      ))}
      {error && <p className="text-xs text-danger" role="alert">{error}</p>}
      {options.length < MOST_OPTIONS && (
        <Button type="button" variant="ghost" size="sm" onClick={() => onChange([...options, { key: Math.max(...options.map((o) => o.key)) + 1, name: "", price: "", duration_minutes: "" }])}>
          <Plus className="h-3.5 w-3.5" aria-hidden /> Add another option
        </Button>
      )}
    </fieldset>
  );
}
