import type { SalonSummary, SalonDetail } from "./types";

export const CATEGORY_LABEL: Record<string, string> = {
  mens: "Men's",
  womens: "Women's",
  unisex: "Unisex",
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABEL[category] ?? category.charAt(0).toUpperCase() + category.slice(1);
}

/** The salon's own cover photo, if it has set one. No stand-in imagery is used. */
export function salonCover(salon: SalonSummary | SalonDetail): string | null {
  const settings = salon.template_settings as { hero_image?: unknown };
  return typeof settings.hero_image === "string" && settings.hero_image ? settings.hero_image : null;
}
