import { adminFetch } from "./adminApi";
import { formatMoney } from "./format";
import type { PaymentMethod, Sale } from "./sales";
import { formatDate, fromIsoDate } from "./salonTime";

export interface Promotion {
  id: string;
  name: string;
  percent: number | null;
  amount: number | null;
  /** Null for every service. */
  service_name: string | null;
  first_day: string;
  last_day: string;
  use_limit: number | null;
  once_per_client: boolean;
  archived: boolean;
  used: number;
  state: "active" | "coming" | "over" | "used_up" | "ended";
}

export interface NewPromotion {
  name: string;
  percent: number | null;
  amount: string | null;
  service_id: string | null;
  first_day: string;
  last_day: string;
  use_limit: number | null;
  once_per_client: boolean;
}

export interface Package {
  id: string;
  name: string;
  service_name: string;
  visits: number;
  price: number;
  valid_days: number;
  archived: boolean;
}

/** A package this client bought. */
export interface ClientPackage {
  id: string;
  name: string;
  service_name: string;
  visits: number;
  left: number;
  last_day: string;
  state: "active" | "over" | "used_up" | "refunded";
}

export interface BookingOffers {
  promotions: { id: string; name: string; discount: number }[];
  /** The discount is the price of the one service it pays for. */
  packages: (ClientPackage & { discount: number })[];
}

const send = <T>(path: string, method: string, body: unknown) => adminFetch<T>(`/dashboard${path}`, { method, body: JSON.stringify(body) });

// Creating and archiving answer with the whole list.
export const fetchPromotions = () => adminFetch<Promotion[]>("/dashboard/promotions");
export const createPromotion = (promotion: NewPromotion) => send<Promotion[]>("/promotions", "POST", promotion);
export const archivePromotion = (id: string, archived: boolean) => send<Promotion[]>(`/promotions/${id}/archived`, "PUT", { archived });
export const fetchPackages = () => adminFetch<Package[]>("/dashboard/packages");
export const createPackage = (offer: { name: string; service_id: string; visits: number; price: string; valid_days: number }) => send<Package[]>("/packages", "POST", offer);
export const archivePackage = (id: string, archived: boolean) => send<Package[]>(`/packages/${id}/archived`, "PUT", { archived });

export const fetchBookingOffers = (bookingId: string) => adminFetch<BookingOffers>(`/dashboard/sales/offers/${bookingId}`);
export const fetchClientPackages = (clientId: string) => adminFetch<ClientPackage[]>(`/dashboard/clients/${clientId}/packages`);
export const sellPackage = (clientId: string, sale: { request_id: string; package_id: string; method: PaymentMethod }) =>
  send<Sale>(`/clients/${clientId}/packages`, "POST", sale);

export const takesOff = (promotion: { percent: number | null; amount: number | null }) =>
  promotion.percent !== null ? `${promotion.percent}% off` : `${formatMoney(promotion.amount ?? 0)} off`;
export const longDay = (iso: string) => formatDate(fromIsoDate(iso), { day: "numeric", month: "long", year: "numeric" });
