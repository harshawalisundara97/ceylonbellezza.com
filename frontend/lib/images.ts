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
  hero: img("hero-salon.jpg", "A hairdresser cutting a client's blonde hair with scissors"),
  loginSalon: img("salon-interior.jpg", "Empty salon chairs along a styling counter"),
  loginPlatform: img("hair-styling.jpg", "A hairdresser cutting a client's hair"),
  join: img("barber-tools.jpg", "Shaving brush, razors and clipper guards on a barber's counter"),
  categories: {
    hair: img("hair-styling.jpg", "A hairdresser cutting a client's hair"),
    barber: img("barber-cut.jpg", "A barber shaving a client's beard"),
    makeup: img("makeup.jpg", "A makeup artist applying makeup to a client"),
    spa: img("spa.jpg", "Spa stones, towels and candles"),
  },
} as const;
