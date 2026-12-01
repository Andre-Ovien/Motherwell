import { notFound } from "next/navigation";
import { Check, PanelTop } from "lucide-react";
import { staffSections } from "@/lib/navigation/routes";
import { WorkspaceEmptyState } from "@/components/staff/workspace-empty-state";

export default async function StaffSectionPage({ params }: { params: Promise<{ section: string }> }) {
  const { section: key } = await params;
  const section = staffSections.find((item) => item.key === key);
  if (!section) notFound();
  return <><div className="workspace-heading"><div><p className="eyebrow">{section.label}</p><h1>{section.heading}</h1><p>{section.description}</p></div><span className="workspace-tag"><PanelTop size={14} aria-hidden="true" />Layout only</span></div><div className="module-layout"><WorkspaceEmptyState title={`${section.label} will live here.`} description="This layout contains no live records. Server authorization, loading, empty and error states belong to the next integration phase." /><aside className="module-guide"><p className="eyebrow">Planned workspace</p><h2>A focused place for</h2><ul>{section.preparation.map((item) => <li key={item}><Check size={16} aria-hidden="true" /><span>{item}</span></li>)}</ul></aside></div></>;
}
