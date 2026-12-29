export default function AboutContact({ content }: { content: Record<string, string> }) {
  if (!content.about_us && !content.contact_info) {
    return null;
  }

  return (
    <section id="about" className="scroll-mt-32 border-t border-line/70 py-10">
      <div className="grid gap-5 md:grid-cols-[1.4fr_1fr]">
        {content.about_us && (
          <div>
            <h2 className="font-serif text-[2.2rem] font-semibold leading-none text-ink">About</h2>
            <p className="mt-4 whitespace-pre-line text-[15px] leading-relaxed text-taupe">{content.about_us}</p>
          </div>
        )}
        {content.contact_info && (
          <div className="h-fit rounded-lg border border-line/80 bg-card p-5 shadow-xs">
            <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-champagne-dark">Contact</p>
            <p className="mt-2 whitespace-pre-line text-[15px] leading-relaxed text-ink">{content.contact_info}</p>
          </div>
        )}
      </div>
    </section>
  );
}
