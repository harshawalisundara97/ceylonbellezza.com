export interface SalonSummary {
  id: string;
  slug: string;
  name: string;
  category: string;
  city: string;
  template_settings: Record<string, unknown>;
  starting_price: number | null;
}

export interface SearchedSalon extends SalonSummary {
  /** 1 to 5, null without reviews. */
  rating: number | null;
  review_count: number;
  /** A few services that match the words searched for. */
  matching_services: { name: string; price: number; has_options: boolean }[];
  /** Null without a shared location, or for a salon without a position. */
  distance_km: number | null;
}

export interface SalonSearch {
  salons: SearchedSalon[];
  total: number;
  page: number;
  pages: number;
  /** About every listed salon, whatever was searched for. */
  cities: { name: string; count: number }[];
  lowest_price: number | null;
  highest_price: number | null;
}

/** One way to have a service, such as "Long hair". */
export interface ServiceOption {
  id: string;
  name: string;
  price: number;
  duration_minutes: number;
}

export interface Service {
  id: string;
  name: string;
  description: string;
  category: string;
  /** With options, the lowest price and the shortest length among them. */
  price: number;
  duration_minutes: number;
  /** Empty, or at least two: clients then choose one. */
  options: ServiceOption[];
}

export interface Staff {
  id: string;
  name: string;
  photo_url: string | null;
  bio: string;
  service_ids: string[];
}

export interface GalleryItem {
  id: string;
  image_url: string;
  caption: string;
}

export interface DayHours {
  day_of_week: number; // 0 = Monday
  start_time: string;
  end_time: string;
}

export interface SalonDetail {
  id: string;
  slug: string;
  name: string;
  category: string;
  city: string;
  address: string;
  /** Empty when there is none, or the salon's contact details are switched off. */
  phone: string;
  rating: number | null;
  review_count: number;
  latitude: number | null;
  longitude: number | null;
  template_settings: Record<string, unknown>;
  services: Service[];
  staff: Staff[];
  gallery: GalleryItem[];
  content: Record<string, string>;
  /** Running today and not used up. */
  promotions: { name: string; percent: number | null; amount: number | null; service_name: string | null; last_day: string; once_per_client: boolean }[];
  packages: { name: string; service_name: string; visits: number; price: number; valid_days: number }[];
  opening_hours: DayHours[];
  takes_online_bookings: boolean;
  booking_rules: BookingRules;
}

/** What clients can do online. */
export interface BookingRules {
  /** How long before the appointment they can still book it. */
  notice_hours: number;
  days_ahead: number;
  /** How long before it they can still cancel or move it. */
  change_notice_hours: number;
  /** An online booking is confirmed at once, without an answer from the salon. */
  confirms_automatically: boolean;
}

export interface FreeTimes {
  /** False when no hours have been set, so nothing can be booked. */
  takes_bookings: boolean;
  last_date: string;
  days: { date: string; times: string[] }[];
}

/** The same limit as MOST_SERVICES in backend/app/booking_rules.py. */
export const MOST_SERVICES = 5;

/** One service of a visit. No stylist means anyone who is free. */
export interface ChosenService {
  service_id: string;
  staff_id: string | null;
  /** Needed when the service has options. */
  option_id: string | null;
}

export interface BookingCreatePayload {
  /** In the order they are done. */
  services: ChosenService[];
  scheduled_at: string;
  customer_name: string;
  customer_phone: string;
  customer_email: string;
  gender: "male" | "female" | "other" | "child";
}

export interface Booking {
  id: string;
  salon_id: string;
  service_id: string;
  staff_id: string | null;
  customer_name: string;
  customer_phone: string;
  customer_email: string;
  gender: string;
  scheduled_at: string;
  ends_at: string;
  duration_minutes: number;
  price: number;
  reference: string;
  status: string;
}

/** One service of a visit, as its client sees it. */
export interface ClientService {
  service_name: string;
  staff_name: string | null;
  starts_at: string;
  duration_minutes: number;
  price: number;
}

export interface CreatedBooking extends Booking {
  services: ClientService[];
  /** Opens the client's own booking page. */
  manage_token: string;
  email_sent: boolean;
}

/** What the private booking link shows. */
export interface ClientBooking {
  reference: string;
  status: "pending" | "confirmed" | "completed" | "no_show" | "cancelled";
  salon_name: string;
  salon_slug: string | null;
  salon_address: string;
  /** Of every service. */
  service_name: string;
  /** Everyone who does something. */
  staff_name: string | null;
  services: ClientService[];
  scheduled_at: string;
  duration_minutes: number;
  price: number;
  /** Waiting or confirmed, and not started yet. */
  upcoming: boolean;
  /** A new time is confirmed at once. */
  confirms_automatically: boolean;
  /** The last moment to cancel or move it online. */
  change_until: string;
  can_cancel: boolean;
  can_move: boolean;
  can_review: boolean;
  review: { rating: number; comment: string } | null;
}

export interface Review {
  id: string;
  author: string;
  rating: number;
  comment: string;
  service_name: string;
  created_at: string;
}

export interface LeadCreatePayload {
  contact_name: string;
  contact_phone: string;
  contact_email: string;
  message: string;
}
