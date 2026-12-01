"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, ClipboardList, HeartHandshake, LayoutDashboard, ShieldCheck, UserRound } from "lucide-react";
import { staffSections } from "@/lib/navigation/routes";
import type { StaffSectionKey } from "@/types/navigation";

const icons = { members: UserRound, "check-ins": ClipboardList, concerns: HeartHandshake, moderation: ShieldCheck, programs: BookOpen } satisfies Record<StaffSectionKey, typeof UserRound>;
export function StaffNavigation() {
  const pathname = usePathname();
  return <nav className="staff-navigation" aria-label="Staff workspace"><Link href="/staff" aria-current={pathname === "/staff" ? "page" : undefined}><LayoutDashboard size={19} aria-hidden="true" />Overview</Link>{staffSections.map((section) => { const Icon = icons[section.key]; return <Link key={section.key} href={section.href} aria-current={pathname === section.href ? "page" : undefined}><Icon size={19} aria-hidden="true" />{section.label}</Link>; })}</nav>;
}
