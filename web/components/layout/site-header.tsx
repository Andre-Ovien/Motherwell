"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, Menu } from "lucide-react";
import { publicNavigation } from "@/lib/navigation/routes";
import { Brand } from "./brand";

export function SiteHeader() {
  const pathname = usePathname();
  const navigation = publicNavigation.map((item) => (
    <Link key={item.href} href={item.href} aria-current={pathname === item.href ? "page" : undefined}>
      {item.label}
    </Link>
  ));
  return (
    <header className="site-header container">
      <Brand />
      <nav className="desktop-navigation" aria-label="Main navigation">{navigation}</nav>
      <Link className="button button--small header-action" href="/program">Explore the program <ArrowUpRight size={17} aria-hidden="true" /></Link>
      <details className="mobile-navigation">
        <summary aria-label="Open navigation"><Menu size={24} aria-hidden="true" /></summary>
        <nav aria-label="Mobile navigation">{navigation}</nav>
      </details>
    </header>
  );
}
