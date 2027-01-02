import { adminFetch, adminFile } from "./adminApi";
import { saveFile } from "./saveFile";
import { Period, periodQuery } from "@/components/admin/PeriodPicker";

export interface TaxEntry {
  /** yyyy-mm-dd, in Sri Lanka. */
  starts_on: string;
  /** Percent, included in the prices. 0 stops the tax. */
  rate: number;
  registration_number: string;
}

export interface TaxSettings {
  now: TaxEntry | null;
  /** The newest first, with those that have yet to start. */
  entries: TaxEntry[];
}

export const fetchTax = () => adminFetch<TaxSettings>("/dashboard/tax");
export const saveTax = (change: { starts_on: string; rate: string; registration_number: string }) =>
  adminFetch<TaxSettings>("/dashboard/tax", { method: "PUT", body: JSON.stringify(change) });
export const removePlannedTax = (startsOn: string) => adminFetch<TaxSettings>(`/dashboard/tax/${startsOn}`, { method: "DELETE" });

export const downloadTaxReceipts = async (days: Period) =>
  saveFile(await adminFile(`/dashboard/tax/receipts.csv?${periodQuery(days)}`), `tax-${days.from}-to-${days.to}.csv`);
