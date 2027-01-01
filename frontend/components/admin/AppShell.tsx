"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { KeyboardEvent, ReactNode, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import { LogOut, Menu, X } from "lucide-react";
import SkipLink from "@/components/ui/SkipLink";
import { cn } from "@/components/ui/cn";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Match nested routes as active (default true except for the root item). */
  exact?: boolean;
  /** Something to do there, e.g. 3 "to answer". */
  todo?: { count: number; label: string };
}

export interface NavGroup {
  label?: string;
  items: NavItem[];
}

interface AppShellProps {
  consoleLabel: string;
  groups: NavGroup[];
  identity: ReactNode;
  onLogout: () => void;
  topBarRight?: ReactNode;
  children: ReactNode;
}

function isActive(pathname: string, item: NavItem) {
  if (item.exact) return pathname === item.href;
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}

function Wordmark({ consoleLabel }: { consoleLabel: string }) {
  return (
    <Link href="/" className="group block px-2" aria-label="Ceylon Bellezza home">
      <span className="block font-serif text-[1.65rem] font-semibold leading-none tracking-tight text-white">
        Ceylon <span className="italic text-champagne">Bellezza</span>
      </span>
      <span className="mt-2 block text-2xs font-semibold uppercase tracking-[0.2em] text-white/60">{consoleLabel}</span>
    </Link>
  );
}

function SidebarContent({
  consoleLabel,
  groups,
  identity,
  onLogout,
  pathname,
  onNavigate,
}: Omit<AppShellProps, "children" | "topBarRight"> & { pathname: string; onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col">
      <div className="px-4 pb-6 pt-7">
        <Wordmark consoleLabel={consoleLabel} />
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 pb-6 no-scrollbar" aria-label="Console">
        {groups.map((group, index) => (
          <div key={group.label ?? index}>
            {group.label && (
              <p className="mb-2 px-3 text-2xs font-semibold uppercase tracking-[0.16em] text-white/60">{group.label}</p>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const active = isActive(pathname, item);
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "group relative flex items-center gap-3 rounded-sm px-3 py-2 text-[14px] font-medium transition-colors",
                        active ? "bg-white/[0.08] text-white" : "text-white/60 hover:bg-white/[0.04] hover:text-white"
                      )}
                    >
                      {active && (
                        <motion.span
                          layoutId="nav-active"
                          className="absolute inset-y-1.5 left-0 w-[3px] rounded-r bg-champagne"
                          transition={{ duration: 0.2 }}
                          aria-hidden
                        />
                      )}
                      <Icon className={cn("h-[18px] w-[18px]", active ? "text-champagne" : "text-white/60 group-hover:text-white/80")} aria-hidden />
                      {item.label}
                      {item.todo && item.todo.count > 0 && (
                        <span className="ml-auto rounded-pill bg-champagne px-2 py-0.5 text-xs font-semibold leading-none text-forest">
                          {item.todo.count}
                          <span className="sr-only"> {item.todo.label}</span>
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
      <div className="border-t border-white/[0.08] p-3">
        {identity}
        <button
          type="button"
          onClick={onLogout}
          className="mt-1 flex w-full items-center gap-3 rounded-sm px-3 py-2 text-[14px] font-medium text-white/60 transition-colors hover:bg-white/[0.04] hover:text-white"
        >
          <LogOut className="h-[18px] w-[18px] text-white/60" aria-hidden />
          Log out
        </button>
      </div>
    </div>
  );
}

/** Deep-forest console frame shared by the salon admin and platform admin. */
export default function AppShell({ consoleLabel, groups, identity, onLogout, topBarRight, children }: AppShellProps) {
  const pathname = usePathname();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const drawer = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);

  useEffect(() => setDrawerOpen(false), [pathname]);

  function keepInDrawer(event: KeyboardEvent) {
    if (event.key === "Escape") {
      setDrawerOpen(false);
      menuButton.current?.focus();
    }
    if (event.key !== "Tab" || !drawer.current) return;
    const stops = drawer.current.querySelectorAll<HTMLElement>("a[href], button");
    const [first, last] = [stops[0], stops[stops.length - 1]];
    const edge = event.shiftKey ? first : last;
    if (document.activeElement !== edge) return;
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }

  const items = groups.flatMap((g) => g.items);
  const current = items.find((item) => isActive(pathname, item));
  const todo = items.reduce((sum, item) => sum + (item.todo?.count ?? 0), 0);

  return (
    <div className="min-h-screen bg-bg">
      <SkipLink />
      {/* Desktop sidebar */}
      <aside aria-label="Sidebar" className="fixed inset-y-0 left-0 z-30 hidden w-[248px] bg-forest lg:block">
        <span className="absolute inset-y-0 right-0 w-px bg-gradient-to-b from-champagne/0 via-champagne/40 to-champagne/0" aria-hidden />
        <SidebarContent consoleLabel={consoleLabel} groups={groups} identity={identity} onLogout={onLogout} pathname={pathname} />
      </aside>

      {/* Mobile drawer */}
      <AnimatePresence>
        {drawerOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              className="absolute inset-0 bg-forest/50 backdrop-blur-[2px]"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setDrawerOpen(false)}
            />
            <motion.div
              role="dialog"
              aria-modal="true"
              aria-label="Menu"
              ref={drawer}
              onKeyDown={keepInDrawer}
              className="absolute inset-y-0 left-0 w-[272px] bg-forest shadow-lg"
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
            >
              <button
                type="button"
                autoFocus
                onClick={() => setDrawerOpen(false)}
                className="absolute right-3 top-4 rounded-sm p-2 text-white/60 hover:bg-white/10 hover:text-white"
                aria-label="Close menu"
              >
                <X className="h-5 w-5" />
              </button>
              <SidebarContent
                consoleLabel={consoleLabel}
                groups={groups}
                identity={identity}
                onLogout={onLogout}
                pathname={pathname}
                onNavigate={() => setDrawerOpen(false)}
              />
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      <div className="lg:pl-[248px]">
        <header className="sticky top-0 z-20 border-b border-line/70 bg-bg/85 backdrop-blur-md">
          <div className="mx-auto flex h-14 max-w-[1320px] items-center gap-3 px-4 sm:px-6 lg:px-10">
            <button
              type="button"
              ref={menuButton}
              onClick={() => setDrawerOpen(true)}
              aria-expanded={drawerOpen}
              className="relative -ml-1.5 rounded-sm p-2 text-ink hover:bg-ink/5 lg:hidden"
              aria-label={todo > 0 ? `Open menu, ${todo} to answer` : "Open menu"}
            >
              <Menu className="h-5 w-5" />
              {todo > 0 && (
                <span className="absolute -right-1 top-0 rounded-pill bg-accent px-1.5 py-0.5 text-2xs font-semibold leading-none text-white" aria-hidden>{todo}</span>
              )}
            </button>
            <p className="font-serif text-lg font-semibold text-ink lg:hidden">
              Ceylon <span className="italic text-accent">Bellezza</span>
            </p>
            <p className="hidden items-center gap-2 text-[13px] text-taupe lg:flex">
              <span>{consoleLabel}</span>
              {current && (
                <>
                  <span className="text-line" aria-hidden>/</span>
                  <span className="font-medium text-ink">{current.label}</span>
                </>
              )}
            </p>
            <div className="ml-auto flex items-center gap-2">{topBarRight}</div>
          </div>
        </header>
        <main id="content" tabIndex={-1} className="outline-none mx-auto max-w-[1320px] px-4 pb-16 pt-6 sm:px-6 sm:pt-8 lg:px-10">{children}</main>
      </div>
    </div>
  );
}
