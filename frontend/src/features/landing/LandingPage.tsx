import { ArrowRight, ArrowUpRight, Fingerprint } from 'lucide-react'
import { ButtonLink } from '../../components/ui/Button'
import { ProjectLogo } from '../../components/ui/ProjectLogo'
import type { Theme } from '../../theme/theme'
import { LandingHeader } from './LandingHeader'
import { EvidenceAndPrivacy, Features, Workflow } from './LandingSections'

function AccountButtons() {
  return (
    <>
      <ButtonLink variant="secondary" href="/login">Login</ButtonLink>
      <ButtonLink href="/register">Register</ButtonLink>
    </>
  )
}

interface LandingPageProps {
  theme: Theme
  onThemeChange: (theme: Theme) => void
}

export function LandingPage({ theme, onThemeChange }: LandingPageProps) {
  return (
    <div id="top" className="landing-page">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <LandingHeader theme={theme} onThemeChange={onThemeChange} />

      <main id="main-content" tabIndex={-1}>
        <div className="hero-wrap">
          <section className="layout-width intro" aria-labelledby="intro-title">
            <div className="intro__copy">
              <div className="section-kicker"><Fingerprint size={18} aria-hidden="true" /> Digital evidence &amp; investigation</div>
              <h1 id="intro-title">
                Cyber-Harassment <span>Forensic System</span>
              </h1>
              <p>Report online harassment, keep supporting files together, and follow your case from submission through investigation.</p>
              <div className="landing-actions intro__actions">
                <ButtonLink href="/register">
                  Report Cyber Harassment <ArrowRight size={17} aria-hidden="true" />
                </ButtonLink>
                <ButtonLink variant="secondary" href="/login">Login</ButtonLink>
              </div>
            </div>
            <div className="intro__visual" aria-hidden="true">
              <img src="/forensic-shield.webp" alt="" width="900" height="900" fetchPriority="high" />
            </div>
          </section>
        </div>

        <section id="about" className="layout-width landing-section section-split" aria-labelledby="about-title">
          <div><span className="section-kicker">01 / Overview</span><h2 id="about-title">About the system</h2></div>
          <div className="about-copy">
            <p>When harassment happens online, the details can be scattered across conversations, screenshots, and emails. The system gives complainants a place to bring those details together in a case.</p>
            <p>Assigned investigators can examine the material, reconstruct a timeline, and document findings in a forensic report.</p>
          </div>
        </section>

        <Features />
        <Workflow />
        <EvidenceAndPrivacy />

        <section id="reporting-access" className="layout-width landing-section" aria-labelledby="access-title">
          <div className="access-panel">
            <div>
              <h2 id="access-title">Ready to report an incident?</h2>
              <p>Create a complainant account or sign in to submit a complaint and track its status.</p>
            </div>
            <div className="landing-actions">
              <AccountButtons />
              <ButtonLink href="#workflow" variant="ghost">
                See how reporting works <ArrowUpRight size={16} aria-hidden="true" />
              </ButtonLink>
            </div>
          </div>
        </section>
      </main>

      <footer className="layout-width site-footer">
        <span><ProjectLogo /> Cyber-Harassment Forensic System</span>
        <a href="#top">Back to top <ArrowUpRight size={15} aria-hidden="true" /></a>
      </footer>
    </div>
  )
}
