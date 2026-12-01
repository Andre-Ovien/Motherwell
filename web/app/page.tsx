import { LandingContent } from "@/components/landing/landing-content";
import { LandingFooter } from "@/components/landing/landing-footer";
import { LandingHeader } from "@/components/landing/landing-header";
import "@/styles/landing-content.css";

export default function HomePage() {
  return (
    <div className="mw-site">
      <LandingHeader />
      <main id="main-content"><LandingContent /></main>
      <LandingFooter />
    </div>
  );
}
