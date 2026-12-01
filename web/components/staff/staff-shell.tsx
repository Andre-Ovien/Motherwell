import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowUpRight, LockKeyhole } from "lucide-react";
import { Brand } from "@/components/layout/brand";
import { StaffNavigation } from "./staff-navigation";

export function StaffShell({ children }: { children: ReactNode }) {
  return <div className="staff-shell"><aside className="staff-sidebar"><Brand compact /><p className="staff-sidebar-label">Staff workspace</p><StaffNavigation /><div className="staff-sidebar-footer"><LockKeyhole size={18} aria-hidden="true" /><p>Layout foundation.<br />No member data is connected.</p></div><Link className="staff-public-link" href="/">Back to public site <ArrowUpRight size={15} aria-hidden="true" /></Link></aside><div className="staff-workspace"><header className="staff-topbar"><span>MotherWell / Staff workspace</span><span className="connection-status"><i aria-hidden="true" />Not connected</span></header><main className="staff-main" id="main-content">{children}</main></div></div>;
}
