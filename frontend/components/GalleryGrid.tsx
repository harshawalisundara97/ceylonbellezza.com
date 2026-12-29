import { GalleryItem } from "@/lib/types";
import SmartImage from "@/components/ui/SmartImage";
import { getT } from "@/lib/i18n/server";

export default async function GalleryGrid({ items }: { items: GalleryItem[] }) {
  const t = await getT();
  return (
    <section id="gallery" className="scroll-mt-32 border-t border-line/70 py-10">
      <h2 className="font-serif text-[2.2rem] font-semibold leading-none text-ink">{t("Gallery")}</h2>
      <div className="mt-7 grid grid-cols-2 gap-3 sm:grid-cols-3">
        {items.map((item, index) => (
          <figure key={item.id} className={index % 5 === 0 ? "col-span-2 row-span-2 sm:col-span-2" : ""}>
            <SmartImage
              src={item.image_url}
              alt={item.caption || "Salon photo"}
              className={`w-full rounded-lg ${index % 5 === 0 ? "aspect-square sm:aspect-[4/3]" : "aspect-square"}`}
            />
            {item.caption && <figcaption className="mt-1.5 truncate text-xs text-taupe">{item.caption}</figcaption>}
          </figure>
        ))}
      </div>
    </section>
  );
}
