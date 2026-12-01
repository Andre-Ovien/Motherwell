import Link from "next/link";
import { SiteLayout } from "@/components/layout/site-layout";

export default function NotFound() {
  return <SiteLayout><section className="page-intro container"><p className="eyebrow">Page not found</p><h1>Let’s find your way back.</h1><p>This page is not part of MotherWell’s current website foundation.</p><Link className="button" href="/">Back to MotherWell</Link></section></SiteLayout>;
}
