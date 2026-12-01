import type { Metadata } from "next";
import Link from "next/link";
import { LandingFooter } from "@/components/landing/landing-footer";
import { SiteLayout } from "@/components/layout/site-layout";
import { PageIntro } from "@/components/sections/page-intro";
import { deletionRequestUrl } from "@/lib/public-contact";

export const metadata: Metadata = {
  title: "Account Deletion",
  description: "How to request deletion of your Matercove member account and associated data.",
};

export default function AccountDeletionPage() {
  const requestUrl = deletionRequestUrl();

  return (
    <SiteLayout footer={<LandingFooter topHref="#main-content" />}>
      <PageIntro eyebrow="Your account" title="Account Deletion">
        <p>Request deletion of your Matercove account and associated personal data.</p>
      </PageIntro>
      <div className="container policy-content">
        <section>
          <h2>Submit a request</h2>
          {requestUrl ? (
            <>
              <p>Have the email address and password for your verified Matercove account ready. The request form will ask you to confirm your choice.</p>
              <a className="button" href={requestUrl}>Open request form</a>
            </>
          ) : (
            <p>Contact <Link href="/contact">Support</Link> for help submitting an account deletion request.</p>
          )}
        </section>
        <section>
          <h2>What happens after you submit</h2>
          <ol>
            <li>We verify your account before processing your request.</li>
            <li>Your account remains active and your data stays in place while we review your request.</li>
            <li>Closing your account ends access to the app. We may keep records that we are required to retain.</li>
          </ol>
          <p>See the <Link href="/privacy">Privacy Policy</Link> for information about account data and retention.</p>
        </section>
        <section>
          <h2>Need help accessing your account?</h2>
          <p>Use Forgot password on the app’s sign-in screen, or visit <Link href="/contact">Support</Link> for help recovering access.</p>
        </section>
      </div>
    </SiteLayout>
  );
}
