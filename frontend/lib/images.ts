/**
 * Locally hosted, CC0-licensed photography (see public/images/stock/CREDITS.md).
 * Nothing here is loaded from a third-party host at runtime.
 */
export interface StockImage {
  src: string;
  alt: string;
}

const img = (file: string, alt: string): StockImage => ({ src: `/images/stock/${file}`, alt });

export const STOCK = {
  hero: img("hero-salon.jpg", "A stylist finishing a client's haircut in a bright salon"),
  loginSalon: img("salon-interior.jpg", "Salon chairs and mirrors in a quiet salon interior"),
  loginPlatform: img("hair-styling.jpg", "A hairdresser styling a client's hair"),
  join: img("barber-tools.jpg", "Barber tools laid out on a counter"),
  categories: {
    hair: img("hair-styling.jpg", "A hairdresser styling a client's hair"),
    barber: img("barber-cut.jpg", "A barber trimming a client's hair"),
    makeup: img("makeup.jpg", "Makeup brushes and palettes"),
    spa: img("spa.jpg", "Spa stones, towels and candles"),
    nails: img("manicure.jpg", "A manicure in progress"),
  },
} as const;
