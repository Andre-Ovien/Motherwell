import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, Heart, MessageCircle, Users } from "lucide-react";
import { SiteLayout } from "@/components/layout/site-layout";
import { PageIntro } from "@/components/sections/page-intro";

export const metadata: Metadata = { title: "The program" };
const areas = [
  { id: "wellbeing", icon: Heart, title: "Your wellbeing has a place here.", text: "Wellness check-ins make space for how you are feeling through pregnancy and postpartum. Your experience is the starting point for the program." },
  { id: "care", icon: MessageCircle, title: "Keep your next steps in view.", text: "Care-team communication, program updates and resources belong together, so the information around your care feels easier to follow." },
  { id: "community", icon: Users, title: "There is room for shared experience.", text: "Moderated conversations and scheduled group sessions are part of the MotherWell community experience, with clear boundaries for participation." },
];
export default function ProgramPage() {
  return <SiteLayout><PageIntro eyebrow="The MotherWell program" title="A place for each part of your journey."><p>Wellbeing, care-team connection and community, brought together for pregnancy and postpartum.</p></PageIntro><section className="program-areas container" aria-label="Program areas">{areas.map(({ icon: Icon, ...area }, index) => <article className="program-area" id={area.id} key={area.id}><span className="area-number">0{index + 1}</span><div className="area-heading"><Icon size={30} strokeWidth={1.5} aria-hidden="true" /><h2>{area.title}</h2></div><p>{area.text}</p></article>)}</section><section className="quiet-section container"><p className="eyebrow">Getting started</p><h2>A clear beginning.<br />A pace that feels human.</h2><ol className="steps"><li><span>01</span><div><h3>Create your account.</h3><p>Set up your member account and verify your email in the MotherWell app.</p></div></li><li><span>02</span><div><h3>Tell us about your chapter.</h3><p>Review your profile and the pregnancy or postpartum details relevant to you.</p></div></li><li><span>03</span><div><h3>Follow the enrollment steps.</h3><p>Complete the program's questions and required documents before enrollment review.</p></div></li></ol><Link className="text-link" href="/contact">Questions about the program? <ArrowUpRight size={18} aria-hidden="true" /></Link></section></SiteLayout>;
}
