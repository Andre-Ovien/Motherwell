import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { SiteLayout } from "@/components/layout/site-layout";
import { PageIntro } from "@/components/sections/page-intro";

export const metadata: Metadata = { title: "About" };
export default function AboutPage() {
  return <SiteLayout><PageIntro eyebrow="About MotherWell" title="Motherhood includes you."><p>MotherWell is being built around the emotional wellbeing of mothers through pregnancy and postpartum.</p></PageIntro><section className="about-story container"><div className="about-art"><img src="/brand/mother-and-child.png" alt="Mother and child illustration" width="1122" height="1402" loading="lazy" /></div><div><p className="eyebrow">The idea at the heart of it</p><h2>Make room for the person<br />behind the parent.</h2><p>Pregnancy and postpartum bring everyday questions, changing feelings and new relationships. The MotherWell program gives those experiences a place alongside program information and care-team connection.</p><p>The app brings together check-ins, community, messages and your program, with a distinct pathway for finding support.</p><Link className="text-link" href="/program">Explore the program <ArrowUpRight size={18} aria-hidden="true" /></Link></div></section><section className="values container"><article><p className="eyebrow">01 / Thoughtfulness</p><h3>Clear, calm experiences.</h3><p>Simple language and considered spaces, with the next step easy to understand.</p></article><article><p className="eyebrow">02 / Connection</p><h3>A place for people.</h3><p>Room for shared experiences and communication around the member's program.</p></article><article><p className="eyebrow">03 / Respect</p><h3>Your experience matters.</h3><p>Personal details and support workflows deserve careful, deliberate handling.</p></article></section></SiteLayout>;
}
