import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { StaffShell } from "@/components/staff/staff-shell";

export const metadata: Metadata = { title: "Staff workspace", robots: { index: false, follow: false } };
export default function StaffLayout({ children }: { children: ReactNode }) {
  if (process.env.NODE_ENV === "production") notFound();
  return <StaffShell>{children}</StaffShell>;
}
