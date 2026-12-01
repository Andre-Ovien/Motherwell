import type { Metadata } from "next";
import Link from "next/link";
import { LandingFooter } from "@/components/landing/landing-footer";
import { SiteLayout } from "@/components/layout/site-layout";
import { PageIntro } from "@/components/sections/page-intro";
import { supportEmail } from "@/lib/public-contact";

export const metadata: Metadata = { title: "Support" };

export default function SupportPage() {
  const email = supportEmail();

  return (
    <SiteLayout footer={<LandingFooter topHref="#main-content" />}>
      <PageIntro eyebrow="MotherWell" title="Support">
        <p>Get help with sign-in, your account, or using the app.</p>
      </PageIntro>
      <div className="container policy-content">
        <section>
          <h2>Contact support</h2>
          {email ? (
            <>
              <a className="button" href={`mailto:${email}`}>Email support</a>
              <p className="support-address">{email}</p>
              <p>Describe the issue and the screen where it occurred. Keep passwords and health information out of email.</p>
            </>
          ) : (
            <p>The public support email is pending confirmation.</p>
          )}
        </section>
        <section>
          <h2>Care and urgent help</h2>
          <p>Use Messages in the app to contact your assigned care team. For an emergency, call emergency services.</p>
        </section>
        <section>
          <h2>Privacy and account deletion</h2>
          <p>Read the <Link href="/privacy">Privacy Policy</Link> or open <Link href="/account-deletion">Account Deletion</Link> to learn how to request deletion.</p>
        </section>
      </div>
    </SiteLayout>
  );
}
