import { CircleDashed, LockKeyhole } from "lucide-react";

export function WorkspaceEmptyState({ title, description }: { title: string; description: string }) {
  return <section className="workspace-empty" aria-labelledby="workspace-empty-title"><div className="empty-mark"><CircleDashed size={32} strokeWidth={1.4} aria-hidden="true" /></div><p className="eyebrow">Ready for the next phase</p><h2 id="workspace-empty-title">{title}</h2><p>{description}</p><div className="workspace-boundary"><LockKeyhole size={16} aria-hidden="true" /><span>Staff authentication and authorized server data are required before this area can be used.</span></div></section>;
}
