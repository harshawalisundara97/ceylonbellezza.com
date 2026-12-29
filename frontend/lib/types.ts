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
  matching_services: { name: string; price: number }[];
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

export interface Service {
  id: string;
  name: string;
  description: string;
  category: string;
  price: number;
  duration_minutes: number;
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
}

export interface FreeTimes {
  /** False when no hours have been set, so nothing can be booked. */
  takes_bookings: boolean;
  last_date: string;
  days: { date: string; times: string[] }[];
}

export interface BookingCreatePayload {
  service_id: string;
  staff_id?: string | null;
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

export interface CreatedBooking extends Booking {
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
  service_name: string;
  staff_name: string | null;
  scheduled_at: string;
  duration_minutes: number;
  price: number;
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
