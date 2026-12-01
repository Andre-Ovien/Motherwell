import Link from "next/link";
import { ArrowUpRight, MoveRight } from "lucide-react";
import { staffSections } from "@/lib/navigation/routes";
import { WorkspaceEmptyState } from "@/components/staff/workspace-empty-state";

export default function StaffOverviewPage() {
  return <><div className="workspace-heading"><div><p className="eyebrow">Overview</p><h1>A calm place to<br />keep care moving.</h1><p>The foundation for MotherWell's staff workflows.</p></div><span className="workspace-tag">Workspace layout</span></div><section className="workspace-areas" aria-label="Workspace areas">{staffSections.map((section, index) => <Link href={section.href} key={section.key}><span className="area-index">0{index + 1}</span><ArrowUpRight size={20} aria-hidden="true" /><h2>{section.label}</h2><p>{section.description}</p><span className="area-open">Open layout <MoveRight size={16} aria-hidden="true" /></span></Link>)}</section><WorkspaceEmptyState title="A clear foundation. No invented records." description="Member queues, care reviews and program activity will appear only after the authenticated Django integration is connected." /></>;
}
