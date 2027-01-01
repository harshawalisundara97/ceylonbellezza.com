import Link from "next/link";
import { Circle, CircleCheck } from "lucide-react";
import type { SalonSetup, SetupStepName } from "@/lib/adminData";
import { buttonClasses } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";

const STEPS: Record<SetupStepName, { title: string; why: string; href: string; action: string; some?: string }> = {
  profile: { title: "Add your phone number", why: "Clients can tap it to call you.", href: "/admin/profile", action: "Open profile" },
  services: { title: "Add your services", why: "Clients choose a service first.", href: "/admin/services", action: "Add services" },
  hours: {
    title: "Set your opening hours",
    why: "Without them nobody can pick a time.",
    href: "/admin/staff?tab=hours",
    action: "Set hours",
    some: "Too long for your hours, so they can't be booked:",
  },
  team: {
    title: "Add your team",
    why: "Without a team you take one booking at a time.",
    href: "/admin/staff",
    action: "Open team",
    some: "Nobody in your team does these, so they can't be booked:",
  },
};

/** Shown until everything that online booking needs is there. */
export default function SetupChecklist({ setup }: { setup: SalonSetup }) {
  if (setup.steps.every((step) => step.done || step.optional)) return null;
  return (
    <Card as="section" aria-label="Get ready for online booking">
      <CardHeader
        title={setup.ready ? "Some services can't be booked online" : "Get ready for online booking"}
        description={
          !setup.online_booking
            ? "Online booking is switched off for your salon. Ask Ceylon Bellezza to switch it on."
            : setup.ready
              ? "Clients can already book the others."
              : "Clients can't book online until the steps below are done."
        }
      />
      <ul className="mt-4 divide-y divide-hairline">
        {setup.steps.map((step) => {
          const { title, why, href, action, some } = STEPS[step.name];
          const Icon = step.done ? CircleCheck : Circle;
          return (
            <li key={step.name} className="flex flex-wrap items-center gap-3 py-3 text-sm">
              <Icon className={step.done ? "h-5 w-5 text-success" : "h-5 w-5 text-taupe"} aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="font-medium text-ink">
                  {title}
                  {step.done && <span className="font-normal text-taupe"> · Done</span>}
                  {!step.done && step.optional && <span className="font-normal text-taupe"> · Optional</span>}
                </p>
                {!step.done && (
                  <p className="break-words text-taupe">{step.services.length > 0 ? `${some} ${step.services.join(", ")}` : why}</p>
                )}
              </div>
              {!step.done && <Link href={href} className={buttonClasses("secondary", "sm")}>{action}</Link>}
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
