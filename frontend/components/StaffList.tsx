import { Staff } from "@/lib/types";
import Avatar from "@/components/ui/Avatar";
import { getT } from "@/lib/i18n/server";

export default async function StaffList({ staff }: { staff: Staff[] }) {
  const t = await getT();
  return (
    <section id="team" className="scroll-mt-32 border-t border-line/70 py-10">
      <h2 className="font-serif text-[2.2rem] font-semibold leading-none text-ink">{t("Meet the team")}</h2>
      <div className="mt-7 grid grid-cols-1 gap-4 sm:grid-cols-2">
        {staff.map((member) => (
          <div key={member.id} className="flex items-start gap-4 rounded-lg border border-line/80 bg-card p-4 shadow-xs">
            <Avatar name={member.name} src={member.photo_url} size="xl" />
            <div className="min-w-0 pt-1">
              <p className="font-serif text-xl font-semibold leading-tight text-ink">{member.name}</p>
              {member.bio && <p className="mt-1 text-sm leading-relaxed text-taupe">{member.bio}</p>}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
