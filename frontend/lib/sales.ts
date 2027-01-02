import { adminFetch } from "./adminApi";
import { Period, periodQuery } from "@/components/admin/PeriodPicker";

export type PaymentMethod = "cash" | "card" | "bank_transfer" | "other";

export const METHODS: { value: PaymentMethod; label: string }[] = [
  { value: "cash", label: "Cash" },
  { value: "card", label: "Card" },
  { value: "bank_transfer", label: "Bank transfer" },
  { value: "other", label: "Other" },
];

export const methodLabel = (method: PaymentMethod) => METHODS.find((m) => m.value === method)?.label ?? method;

export interface Sale {
  id: string;
  booking_id: string | null;
  /** The receipt number. */
  number: number;
  customer_name: string;
  subtotal: number;
  discount: number;
  discount_reason: string;
  total: number;
  /** Before refunds. */
  paid: number;
  refunded: number;
  /** Still to be paid by the client. */
  owed: number;
  /** Was owed, and will not be paid. */
  written_off: number;
  /** Percent, 0 without tax. Copied when sold, like the number. */
  tax_rate: number;
  tax_number: string;
  /** The part of the total that is tax, before refunds. */
  tax: number;
  tax_back: number;
  /** Everything paid was given back, or undone when nothing was paid. */
  cancelled: boolean;
  created_at: string;
  lines: { kind: string; name: string; quantity: number; unit_price: number; amount: number }[];
  payments: { kind: "payment" | "refund"; method: PaymentMethod; amount: number; reason: string; created_at: string }[];
}

export interface SalesPeriod {
  sales: Sale[];
  methods: { method: PaymentMethod; taken: number; refunded: number }[];
  taken: number;
  refunded: number;
}

export interface MoneyOwed {
  total: number;
  /** The oldest first. */
  sales: { client_id: string | null; phone: string; days: number; sale: Sale }[];
}

export interface NewSale {
  /** The same one again returns the first receipt instead of selling twice. */
  request_id: string;
  booking_id?: string;
  customer_name?: string;
  /** Someone known who walked in. A booking has its own client. */
  client_id?: string;
  /** The client pays the rest another day. */
  rest_later?: boolean;
  /** For someone without a booking. */
  services?: { service_id: string; option_id: string | null; staff_id: string | null; extras: { name: string; price: string }[] }[];
  products: { product_id: string; quantity: number }[];
  /** Of a visit with several services, each says which one it goes with. */
  extras: { name: string; price: string; booked_service_id?: string }[];
  discount_amount?: string;
  discount_percent?: number;
  discount_reason: string;
  /** Instead of a discount. */
  promotion_id?: string;
  used_package_id?: string;
  payments: { method: PaymentMethod; amount: string }[];
}

const post = <T>(path: string, body: unknown = {}) => adminFetch<T>(`/dashboard/sales${path}`, { method: "POST", body: JSON.stringify(body) });

export const recordSale = (sale: NewSale) => post<Sale>("", sale);
export const refundSale = (id: string, refund: { method: PaymentMethod; amount: string; reason: string; restock: boolean }) => post<Sale>(`/${id}/refunds`, refund);
export const cancelSale = (id: string, undo: { reason: string; restock: boolean }) => post<Sale>(`/${id}/cancel`, undo);
export const addPayment = (id: string, payment: { method: PaymentMethod; amount: string; request_id: string }) => post<Sale>(`/${id}/payments`, payment);
export const writeOff = (id: string, reason: string) => post<Sale>(`/${id}/write-off`, { reason });
export const fetchOwed = () => adminFetch<MoneyOwed>("/dashboard/sales/owed");
export const emailReceipt = (id: string) => post<{ email_sent: boolean }>(`/${id}/email`);
export const fetchBookingSales = (bookingId: string) => adminFetch<SalesPeriod>(`/dashboard/sales?booking_id=${bookingId}`).then((p) => p.sales);
export const fetchSales = (days: Period) => adminFetch<SalesPeriod>(`/dashboard/sales?${periodQuery(days)}`);

export interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
  /** Running low at this many or fewer. */
  low_stock_at: number;
  low: boolean;
  archived: boolean;
}

export const fetchProducts = () => adminFetch<Product[]>("/dashboard/products");

/** Whole cents, so sums are exact. Null when it isn't an amount of money. */
export function toCents(typed: string): number | null {
  const clean = typed.replace(/[\s,]/g, "");
  return /^\d{1,8}(\.\d{1,2})?$/.test(clean) ? Math.round(Number(clean) * 100) : null;
}

export const fromCents = (cents: number) => (cents / 100).toFixed(2);
