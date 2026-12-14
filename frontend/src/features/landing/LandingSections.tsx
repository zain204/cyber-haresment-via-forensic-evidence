import {
  ClipboardList, FileText, FileUp, Fingerprint, FolderOpen, LockKeyhole, ScanSearch,
} from 'lucide-react'
import { Card } from '../../components/ui/Surfaces'

const features = [
  {
    title: 'Harassment reporting',
    description: 'Record an incident with a description, date, and relevant details.',
    icon: ClipboardList,
  },
  {
    title: 'Case management',
    description: 'Track case status. Administrators can assign investigators, who can update case status and priority.',
    icon: FolderOpen,
  },
  {
    title: 'Digital evidence upload',
    description: 'Attach screenshots, email files, chat exports, or PDFs to a case.',
    icon: FileUp,
  },
  {
    title: 'Integrity verification',
    description: 'Check whether a stored file matches the SHA-256 hash recorded at upload.',
    icon: Fingerprint,
  },
  {
    title: 'Investigation workspace',
    description: 'Examine supported chat exports and emails, read extracted messages and entities, and build a timeline.',
    icon: ScanSearch,
  },
  {
    title: 'Forensic reporting',
    description: 'Generate a case PDF with evidence and integrity results, then verify the generated document.',
    icon: FileText,
  },
]

const steps = [
  { title: 'Submit a complaint', description: 'Describe what happened and attach relevant files to your case.' },
  { title: 'Assign the case', description: 'An administrator assigns an investigator who can access the case and update its status.' },
  { title: 'Examine the evidence', description: 'The investigator checks file integrity, reviews the custody record, and reconstructs the timeline.' },
  { title: 'Generate a report', description: 'Authorized staff can produce a forensic PDF and verify its recorded hash.' },
]

export function Features() {
  return (
    <section id="features" className="layout-width landing-section" aria-labelledby="features-title">
      <span className="section-kicker">02 / Capabilities</span>
      <h2 id="features-title">System features</h2>
      <div className="feature-grid">
        {features.map(({ title, description, icon: Icon }) => (
          <Card className="capability" key={title}>
            <span className="capability__icon"><Icon size={21} aria-hidden="true" /></span>
            <div>
              <h3>{title}</h3>
              <p>{description}</p>
            </div>
          </Card>
        ))}
      </div>
    </section>
  )
}

export function Workflow() {
  return (
    <div className="workflow-band">
      <section id="workflow" className="layout-width landing-section section-split" aria-labelledby="workflow-title">
        <div><span className="section-kicker">03 / Case workflow</span><h2 id="workflow-title">How the system works</h2></div>
        <ol className="workflow-steps">
          {steps.map(({ title, description }, index) => (
            <li key={title}>
              <span className="workflow-steps__number" aria-hidden="true">
                {String(index + 1).padStart(2, '0')}
              </span>
              <div>
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}

export function EvidenceAndPrivacy() {
  return (
    <div className="layout-width landing-section protection-grid">
      <Card className="protection-card">
        <section id="evidence-protection" aria-labelledby="evidence-title">
          <span className="capability__icon"><Fingerprint size={21} aria-hidden="true" /></span>
          <h2 id="evidence-title">Digital evidence protection</h2>
          <p>The system encrypts uploaded files before storage and records their SHA-256 hashes.</p>
          <p>Custody records document actions such as uploads, downloads, and verification. A matching hash confirms consistency with the recorded upload.</p>
        </section>
      </Card>
      <Card className="protection-card">
        <section id="privacy" aria-labelledby="privacy-title">
          <span className="capability__icon"><LockKeyhole size={21} aria-hidden="true" /></span>
          <h2 id="privacy-title">Privacy and confidentiality</h2>
          <p>Complainants can access their own cases. Investigators can access cases assigned to them. Administrators manage cases and assignments.</p>
          <p>Access to original evidence downloads and forensic reports is restricted to authorized staff.</p>
        </section>
      </Card>
    </div>
  )
}
