# ISC2 CISSP blueprint — exam outline effective 15 April 2027 (state as of 30 November 2026)

Researcher notes for the planned `cissp` course: the syllabus its authors work from. The
objective lists below are **paraphrased and regrouped** from ISC2's public exam outlines; they
are not a copy of them. ISC2's numbering (1.1, 3.5 ...) is kept so an item can be traced to an
objective. Text in *[italic brackets]* is the researcher's gloss, not ISC2's. Lines headed
"Customary scope" say what CISSP study material usually teaches under an objective; they are
the researcher's own knowledge, not ISC2's text, and are marked [RECALL].

Source-quality legend (same as `cert_blueprints.md`):
- **[VENDOR]** = read this session (30 November 2026) on ISC2's own page or an ISC2 PDF.
- **[3P]** = third-party source only.
- **[RECALL]** = researcher's own knowledge, not opened this session. Spot-check before relying on it.

Every date "read" below is 30 November 2026 unless another is given.

## The one thing to know first: the outline changes on 15 April 2027

ISC2 has published the 2027 outline in full. It was read this session from ISC2's PDF, linked
from ISC2's CISSP exam-outline page [VENDOR].

| | Outline of 15 April 2024 | Outline of 15 April 2027 |
|---|---|---|
| Status today | **In force**: the exam a candidate sits until 14 April 2027 | Published; in force from 15 April 2027 |
| Domain 1 name | Security and Risk Management | **Security Governance and Risk Management** |
| Domains | 8 | 8 (same order; only domain 1 is renamed) |
| Objectives | 62 | 62 (same numbering, 1.1-8.5) |
| Named sub-topics (» bullets) | 277 | about 297 |
| Weights | 16 / 10 / 13 / 13 / 13 / 12 / 13 / 10 | **13.6 / 12 / 12.8 / 12.8 / 13.6 / 11.2 / 12.8 / 11.2** |
| Document | footer "v9/2024" | footer "09/26"; file name "...Revised-1016..."; PDF modified 16 Oct 2026 |

ISC2's explainer of 24 November 2026 says candidates sitting before 15 April 2027 should keep
using the current outline, and those sitting on or after it should use the new one [VENDOR].

**Recommendation: write the course to the 2027 outline only.** A learner who starts once the
course exists and studies for the four to twelve months that passers report (see
`reports/Top paying certs and study methods.md`) sits after 15 April 2027. The 2024 content the
2027 outline no longer names is a handful of examples, not topics (section 2), so no weight-0
background unit is needed (see open question 9).

A researcher's observation, not ISC2's statement: the 2027 weights are exactly 17, 15, 16, 16,
17, 14, 16 and 14 out of 125, and 125 is the number of scored items in a maximum-length CISSP
(150 items less 25 unscored pretest items, from ISC2's CAT page). The 2024 weights do not divide
that way.

## 1. Exam facts

| Fact | Value | Source |
|---|---|---|
| Certification | Certified Information Systems Security Professional (CISSP), awarded by ISC2 | [VENDOR] outline PDF |
| Accreditation | ANAB, ISO/IEC 17024 | [VENDOR] outline PDF; CISSP page |
| Outline in force | effective 15 April 2024; next effective 15 April 2027 | [VENDOR] outline page; both PDFs |
| Delivery | Computerized adaptive testing (CAT) for every language (English, German, Spanish, Japanese, Simplified Chinese). "Once an exam is available in the CAT format, it is no longer offered in linear format", so there is **no linear CISSP** any more | [VENDOR] outline PDF; CAT FAQ |
| Number of items | 100 minimum, 150 maximum | [VENDOR] outline PDF; CAT FAQ; candidate bulletin |
| Unscored items | 25 pretest items within the minimum 100; the candidate cannot tell them apart from scored items | [VENDOR] CAT FAQ |
| Time | 3 hours maximum; no minimum; breaks are unlimited in number but count against the time | [VENDOR] CAT FAQ; candidate bulletin |
| Order of items | No sections and no fixed order: the algorithm picks items to fit the domain weights "regardless of exam length" | [VENDOR] CAT FAQ |
| Item types | Outline: "multiple choice and advanced item types" (the 2024 outline said "advanced innovative items"). ISC2's exam pages: besides multiple choice, items "written in alternate formats" that "may include, but are not limited to: calculation, ordered response, drag and drop and/or hot spots"; any item may carry multimedia such as charts and tables; scenario-based and even video-based questions are mentioned as possibilities | [VENDOR] outline PDF; "Before your exam" page; candidate bulletin (dated 1 Oct 2025) |
| Share of advanced items | **Not published** | — |
| Going back | **Not allowed.** "ISC2 does not allow candidates to skip a question and return to it later"; once an answer is finalized it "may not be reviewed or changed" | [VENDOR] candidate bulletin; CAT FAQ |
| Difficulty | The first item is "well below the passing standard"; after each answer the next item is chosen so the candidate has about a 50% chance of answering it right; everyone is expected to get about half right | [VENDOR] CAT FAQ |
| How it ends | (1) Confidence-interval rule: after 100 items, it ends when the ability estimate is above or below the pass point with 95% confidence; (2) maximum-length rule: at 150 items the estimate is compared with the standard; (3) run-out-of-time rule: the same comparison at 3 hours. A candidate who has not answered 75 scored plus 25 pretest items when time runs out fails automatically | [VENDOR] CAT FAQ |
| Passing standard | 700 out of 1000 (a scaled score). ISC2's 2024 "CISSP Study Pack" paraphrases this as "at least a 70% passing score"; the outline's 700 of 1000 is the standard, and under CAT it is not a percentage of items | [VENDOR] outline PDF; study pack (Sept 2024) |
| Scoring | Compensatory: one pass/fail result over all scored items; a candidate need not be above proficiency in every domain | [VENDOR] CAT FAQ |
| Result | Shown at once; pass/fail only, **no numerical score**; a failing candidate gets each domain's level (below, near or above proficiency) | [VENDOR] CAT FAQ |
| Similar items | An item may resemble an earlier one (another phase of the same process, or a pretest item); ISC2 says this does not mean the first answer was wrong | [VENDOR] candidate bulletin |
| Retakes | 30 test-free days after a first attempt, 60 after a second, 90 after a third and later; at most 4 attempts in 12 months | [VENDOR] CAT FAQ |
| Languages | Chinese, English, German, Japanese, Spanish. Chinese only in the windows 1-31 March, 1-30 June, 1-30 September, 1-31 December | [VENDOR] outline page; "Before your exam" page |
| Test centres | Pearson Professional Centers and ISC2-authorized Pearson VUE Select centres only (not at training events). The bulletin mentions note boards the test administrator replaces; no calculator rule was found in the pages read | [VENDOR] CAT FAQ; candidate bulletin |
| Price (standard registration) | US$749 (Americas, Asia Pacific, Middle East, Africa); EUR 719.04 (EMEA); GBP 606.69 (UK); taxes by test location. Rescheduling US$50, cancelling US$100 | [VENDOR] ISC2 exam pricing page |
| Experience | At least five years of cumulative **full-time** experience in two or more of the eight domains. Full time = 35 hours a week for four weeks per month accrued; part time 20-34 hours a week counts (1,040 hours = 6 months, 2,080 hours = 12 months); internships, **paid or unpaid**, count with a letter on the organisation's letterhead. (The research brief said "paid work"; ISC2's pages read say "full-time" and accept unpaid internships.) | [VENDOR] experience-requirements page; 2027 outline |
| Waiver | At most **one** year in total, by a bachelor's or master's degree in computer science, IT or a related field, **or** by a credential on ISC2's approved list. The list read includes CompTIA Security+, CySA+, SecurityX (and CASP+), Cisco CCNA, CCNP Security, CCIE Security, SSCP, CCSP, CISM and AWS Security Specialty, among 25; **ISC2 CC is not on it** | [VENDOR] experience-requirements page; endorsement page |
| Associate of ISC2 | Passing without the experience makes the candidate an Associate of ISC2, with **up to six years** to earn the five. Associates pay a US$50 annual fee and earn 15 CPE credits a year; moving up costs US$85; the Associate badge does not name the exam passed | [VENDOR] outline PDF; Associate page; maintenance handbook |
| Endorsement | Apply within **nine months** of the exam date. Another ISC2-certified member in good standing attests to the experience, or ISC2 endorses the candidate on proof of employment. A share of applications is audited at random | [VENDOR] endorsement page |
| Maintenance | 120 CPE credits per three-year cycle (90 Group A, 30 Group A or B; a suggested 40 a year, no annual requirement except for Associates) and an annual fee of US$135 (one fee however many ISC2 certifications are held) | [VENDOR] certification maintenance handbook (PDF modified 10 Nov 2026). The handbook's table rows are images; the 90/30 split is read from the row totalling 120, and the "120" is confirmed by the handbook's own text |
| Exam access options | "Exam Only": 365-day window, 1 attempt; "Exam Only with Peace of Mind Protection": 180-day window, 2 attempts (no prices given) | [VENDOR] CISSP page |
| DoD 8140 | Approved (DoDM 8140.03) | [VENDOR] CISSP page |
| AI in the exam | ISC2's "Exam Guidance for Artificial Intelligence" (dated 1 September 2026) says AI topics are woven through all eight CISSP domains; its CISSP section is written against the **2024** outline (see the per-domain notes below) | [VENDOR] AI exam guidance PDF; ISC2 press release of 2 April 2026 |

Average seconds per item at the maximum: 180 minutes / 150 items = 72 seconds (arithmetic).

### Sources (all read 30 November 2026)

- ISC2, CISSP exam outline page (format, languages, Chinese windows, both PDF links, experience text): https://www.isc2.org/certifications/cissp/cissp-certification-exam-outline [VENDOR]
- ISC2, CISSP Certification Exam Outline, **effective 15 April 2027**, English, 15 pages, read in full:
  https://edge.sitecorecloud.io/internationf173-xmc4e73-prodbc0f-9660/media/Project/ISC2/Main/Media/documents/exam-outlines/2027/EXAMS-CISSP-Exam-Outline-English-RB-Revised-1016-ENU-2.pdf [VENDOR]
- ISC2, CISSP Certification Exam Outline, effective 15 April 2024, English, 15 pages, read in full and compared word by word with the 2027 one:
  https://edge.sitecorecloud.io/internationf173-xmc4e73-prodbc0f-9660/media/Project/ISC2/Main/Media/documents/exam-outlines/CISSP-Exam-Outline-April-2024-English.pdf [VENDOR]
- ISC2 Insights, "2027 CISSP Exam Outline Update: What Candidates and CISSP Holders Need to Know", 24 November 2026 (no author named): https://www.isc2.org/insights/2026/11/cissp-exam-outline-update [VENDOR]
- ISC2, CISSP certification page (2027 notice, access options, DoD approval): https://www.isc2.org/certifications/cissp [VENDOR]
- ISC2, Computerized Adaptive Testing page and FAQ: https://www.isc2.org/certifications/computerized-adaptive-testing [VENDOR]
- ISC2, "Before your exam" page (item formats, Chinese windows): https://www.isc2.org/exams/before-your-exam [VENDOR]
- ISC2, Candidate Information Bulletin (file dated 1 Oct 2025; pages 1-2, 8-13 and 17-22 extracted; item review, advanced item types, breaks): https://edge.sitecorecloud.io/internationf173-xmc4e73-prodbc0f-9660/media/Project/ISC2/Main/Media/documents/exams/Candidate-Information-Bulletin-10012025-ENU502628.pdf [VENDOR]
- ISC2, exam pricing: https://www.isc2.org/register-for-exam/isc2-exam-pricing [VENDOR]
- ISC2, CISSP experience requirements (hours, internships, approved-credential list): https://www.isc2.org/certifications/cissp/cissp-experience-requirements [VENDOR]
- ISC2, apply for certification / endorsement: https://www.isc2.org/endorsement [VENDOR]
- ISC2, Become an Associate of ISC2: https://www.isc2.org/certifications/associate [VENDOR]
- ISC2, Certification Maintenance Handbook (PDF): https://edge.sitecorecloud.io/internationf173-xmc4e73-prodbc0f-9660/media/Project/ISC2/Main/Media/documents/members/MEM-Certification-Maintenance-Handbook-Digital.pdf [VENDOR]
- ISC2 Insights, "What's new in ISC2 CPE credits", June 2026: https://www.isc2.org/insights/2026/06/whats-new-in-isc2-cpe-credits [VENDOR]
- ISC2, Exam Guidance for Artificial Intelligence (PDF, 1 Sept 2026; CISSP section pp. 8-10): https://edge.sitecorecloud.io/internationf173-xmc4e73-prodbc0f-9660/media/Project/ISC2/Main/Media/exam-guidance/ISC2-Exam-Guidance.pdf and the press release https://www.isc2.org/insights/2026/04/isc2-publishes-exam-guidance-ai [VENDOR]
- ISC2, CISSP Study Pack (PDF, Sept 2024): https://edge.sitecorecloud.io/internationf173-xmc4e73-prodbc0f-9660/media/Project/ISC2/Main/Media/certification-hub/MAR-CISSP-Study-Pack.pdf [VENDOR]
- ISC2, Code of Ethics: https://www.isc2.org/ethics [VENDOR]

### Could not read, and why

- ISC2's list of supplementary references (www.isc2.org/certifications/References): not opened; it would name the standards ISC2 expects candidates to know.
- The ISC2 / Sybex *Official Study Guide*'s own exam advice: O'Reilly returned 403. A search found only the 10th edition (July 2024, written to the 2024 outline) [3P]; no edition for the 2027 outline was found, and ISC2 said nothing about when its official training and books move to 2027.
- The candidate bulletin's text extraction is very slow (scanned-style PDF); pages 3-7 and 14-16 and 23-41 were not extracted.
- Third-party articles on item types at Infosec Institute (403) and Udemy course pages (403).

### Unverified / caveats

- How many advanced items a sitting holds, and how they are scored, is not published. A 2016 third-party page (pre-CAT) said all three item types "are weighted equally" and a drag-and-drop item needs every right answer placed [3P, Dummies, Gregory and Miller]; whether that still holds is unknown.
- Whether an on-screen calculator is offered for calculation items was not found.
- The 2027 PDF has layout faults: typos ("Artifical", "poisioning"), a stray bracket after CNAPP (2.6), "Parallel" and "Full interruption" printed as one bullet (7.12), and "(MTTR)" spilt onto a bullet of its own (7.11). They are read here as two test types and as part of the metrics bullet. ISC2 may reissue the PDF before April; re-check it before writing starts.

## 2. What changed from the 2024 outline

**Unchanged**: eight domains in the same order, 62 objectives with the same numbers, 3 hours,
100-150 items, 700/1000, CAT, five languages, five years' experience with one waivable, the
Associate route. **Changed in the front matter**: "Exam Outline" replaces "body of knowledge"
(CBK); "Only one year of experience can be waived" is now stated outright; "advanced
innovative items" becomes "advanced item types"; the accreditation names ANAB.

ISC2 itself calls the update refinement: "refining task descriptions, modernizing terminology
and clarifying the technologies" [VENDOR, explainer]. It does not itemise additions or removals;
the lists below come from a word-by-word comparison of the two PDFs by the researcher.

**Weights** [VENDOR, both PDFs]

| Domain | 2024 | 2027 | Change |
|---|---|---|---|
| 1. Security (Governance and) Risk Management | 16% | 13.6% | -2.4 |
| 2. Asset Security | 10% | 12% | +2.0 |
| 3. Security Architecture and Engineering | 13% | 12.8% | -0.2 |
| 4. Communication and Network Security | 13% | 12.8% | -0.2 |
| 5. Identity and Access Management (IAM) | 13% | 13.6% | +0.6 |
| 6. Security Assessment and Testing | 12% | 11.2% | -0.8 |
| 7. Security Operations | 13% | 12.8% | -0.2 |
| 8. Software Development Security | 10% | 11.2% | +1.2 |

**By domain** (A = added, R = removed, M = moved, W = reworded)

| Domain | Changes |
|---|---|
| 1 | Domain renamed (adds "Governance"). A: ethics in AI (1.1); HIPAA among privacy laws (1.4) and among risk frameworks (1.9); "reputational" among supply-chain risks (1.11); "risk mitigation strategies" under risk response (1.9); "stakeholder engagement" under awareness-programme evaluation (1.12). M: service-level agreements now an example of vendor agreements (1.8), moved from 7.4. R: "industry standards" as an investigation type (1.5); social engineering and phishing as examples of awareness methods (1.12); the label "5 Pillars of Information Security" (1.2, same five properties). W: 1.3 "evaluate and apply" becomes "evaluate, apply, and sustain"; 1.12 "establish and maintain" becomes "establish, maintain, and measure"; PCI becomes PCI DSS (1.3); "risk maturity modeling" becomes "maturity modeling" (1.9). |
| 2 | A: 2.2 gets sub-topics for the first time (physical and digital handling, encryption at rest and in transit, secure media destruction); data management policy (2.4); 2.5 widens from asset *retention* to asset *management* with three sub-topics (policy, retention, retirement) and names EOS beside EOL; CNAPP among data protection methods (2.6). W: "standards selection" becomes "standards and controls selection" (2.6). |
| 3 | A: well-architected framework, rotation of duties, two-person integrity, privacy-enhancing technologies as the example of privacy by design (3.1); HSM (3.4); operational technology beside ICS, supply chain risk, autonomous systems, quantum computing, FaaS (3.5); access management under key management (3.6); zero-day attacks and AI threats (adversarial AI, model poisoning, deepfakes) (3.7); continuous security review (3.10). W: "zero trust or trust but verify" becomes "Zero Trust"; "segregation" becomes "separation" of duties; "Star Model" becomes "Star" (3.2); microservices and containerization merged into one bullet and serverless folded under cloud (3.5); "elliptic curves, quantum" becomes "elliptic curve, post-quantum", and the PKI example "quantum key distribution" becomes "key distribution" (3.6); "Man-in-the-Middle" becomes "Adversary-in-the-Middle" (3.7); "intermediate distribution facilities" becomes "frame" (3.9); "architectural design" becomes "secure architectural design" and "retirement/disposal" becomes "retirement/secure disposal" (3.10). |
| 4 | M: software-defined security now under 4.1 (moved from 8.5). A: "remote working" under remote access (4.3). W: "content distribution networks" becomes "content delivery networks"; "Zoom rooms" becomes "video meeting rooms". |
| 5 | W: 5.1 "control" becomes "manage" access, with the cycle provision, control, review, revoke; 5.6 becomes "implement authentication **and authorization** systems"; rule-based access control gets the abbreviation RuBAC; "risk-based access control" becomes "Risk-Adaptable Access Control (RAdAC)". A: identities among the assets (5.1); passwordless authentication as its own bullet with FIDO, WebAuthn, passkeys and biometrics (5.2); administrator groups and least privilege under privilege escalation (5.5). R: **MFA is no longer named anywhere in the outline** (it was an example under AAA in 2024). |
| 6 | W: "breach attack simulations" becomes "attack simulations"; "ethical disclosure" becomes "responsible disclosure"; 6.4 "test output" becomes "test/audit output". R: red, blue and purple team exercises as examples of penetration testing. |
| 7 | A: SOAR (7.2); defence in depth as the example of foundational concepts (7.4); data in use, and media protection examples archiving, encryption, disposal and reuse (7.5); EDR and XDR under endpoint protection, DDoS scrubbing and MSSPs as third-party services (7.7); immutable and encrypted backups, warm sites (7.10); prioritisation of communications, and metrics (baseline, MTTR expanded as mean time to *resolve*, MTBF) (7.11). M: SLAs out of 7.4 (to 1.8). R: insider threat, social media impacts and 2FA fatigue as examples under awareness (7.15). W: "whitelisting/blacklisting" becomes "allowlist/denylist", "anti-malware" becomes "endpoint protection" (7.7); "patch and vulnerability management" becomes "patch and vulnerability based management" (7.8); DR test communications examples become "internal/external" (7.12); "perimeter" becomes "external" security controls (7.14). |
| 8 | A: SSDF and SBOM requirements, shift left (8.1); memory-safe and object-oriented languages as examples (8.2); FaaS under cloud services (8.4). M: software composition analysis from 8.2 to 8.4 (under open source); software-defined security out (to 4.1). R: IAST among application-security testing examples (8.2). |

ISC2's explainer adds no topics beyond these; it highlights AI ethics, privacy regulations,
supply-chain reputational risk (D1), CNAPP and asset retirement (D2), OT, autonomous systems,
post-quantum, HSMs, rotation of duties, two-person integrity and AI threats (D3), software-defined
security (D4), the provision-control-review-revoke cycle (D5), SOAR, EDR, XDR, immutable backups,
warm sites and recovery metrics (D7), SSDF, shift left, memory-safe languages and FaaS (D8)
[VENDOR]. It also says the named technologies "illustrate the breadth" of a domain "rather than
an exhaustive list of potential examination content" [VENDOR]: examples are not a boundary.

## 3. Domain 1 — Security Governance and Risk Management (13.6%)

- **1.1 Professional ethics: understand, keep and promote them.** The ISC2 Code of Ethics; an organisation's own code; **[2027]** ethics in AI. *[The Code has a preamble and four canons; ISC2's page also obliges members to report a member's breach through the complaint procedure, and sets who may complain under which canon.]*
- **1.2 Security concepts.** Confidentiality, integrity, availability, authenticity, non-repudiation.
- **1.3 Governance principles: evaluate, apply and sustain them.** Fitting security to business strategy, goals, mission and objectives; organisational processes (acquisitions, divestitures, governance committees); roles and responsibilities; control frameworks (ISO, NIST, COBIT, SABSA, PCI DSS, FedRAMP); due care and due diligence.
- **1.4 Law, regulation and compliance, seen as a whole.** Cybercrime and breaches; licensing and intellectual property; import and export controls; transborder data flow; privacy (GDPR, the California Consumer Privacy Act, China's Personal Information Protection Law, South Africa's Protection of Personal Information Act, **[2027]** HIPAA); contractual, legal, industry and regulatory requirements.
- **1.5 Investigation types and what each requires**: administrative, criminal, civil, regulatory. *[2027 drops "industry standards".]*
- **1.6 Policy, standards, procedures and guidelines**: write, document and put in place.
- **1.7 Business continuity requirements**: identify, analyse, assess, prioritise and implement them; business impact analysis; external dependencies.
- **1.8 Personnel security**: screening and hiring; employment agreements and policy-driven requirements; onboarding, transfers and termination; agreements and controls for vendors, consultants and contractors (e.g. SLAs).
- **1.9 Risk management.** Identifying threats and vulnerabilities; analysis, assessment and scope; response and treatment (cyber insurance, mitigation strategies); types of control (preventive, detective, corrective); control assessments (security and privacy); continuous monitoring and measurement; internal and external reporting; continuous improvement (maturity models); risk frameworks (ISO, NIST, COBIT, SABSA, PCI, HIPAA).
- **1.10 Threat modelling** concepts and methods (no sub-topics named).
- **1.11 Supply chain risk management.** Risks of buying from suppliers and providers (tampering, counterfeits, implants, **[2027]** reputational); mitigations (third-party assessment and monitoring, minimum security requirements, service-level requirements, silicon root of trust, physically unclonable functions, SBOMs).
- **1.12 Awareness, education and training: establish, maintain and measure.** Methods (security champions, gamification); periodic content review for new technology (cryptocurrency, AI, blockchain); evaluating effectiveness and **[2027]** engaging stakeholders.

Customary scope [RECALL]: the four canons in their published order; governance roles (board,
senior management, CISO, data owners, custodians, auditors); NIST RMF steps (SP 800-37 Rev. 2:
prepare, categorize, select, implement, assess, authorize, monitor) and SP 800-53 control
families; ISO/IEC 27001/27002/31000; COBIT as IT governance; SABSA as a layered architecture
method; the four kinds of IP and licence types; ITAR, EAR, the Wassenaar Arrangement; the
standard of proof per investigation type (criminal: beyond reasonable doubt; civil:
preponderance of the evidence); BIA steps and MTD, RTO, RPO, WRT; quantitative risk (AV, EF, SLE,
ARO, ALE, the value of a safeguard); control categories and functions (deterrent, recovery,
compensating, directive as well as the three named); STRIDE, PASTA, VAST, attack trees, DREAD and
LINDDUN for privacy. ISC2's AI guidance (2024-based) adds AI governance, algorithmic bias and the
security of AI suppliers under this domain [VENDOR].

## 4. Domain 2 — Asset Security (12%)

- **2.1 Identify and classify** information and assets: data classification, asset classification.
- **2.2 Handling requirements** for information and assets: **[2027]** physical; digital/electronic; encryption at rest and in transit; secure media destruction.
- **2.3 Provision information and assets securely**: ownership; inventory (tangible and intangible); asset management.
- **2.4 The data lifecycle**: **[2027]** data management policy; data roles (owners, controllers, custodians, processors, users and subjects); collection; location; maintenance; retention; remanence; destruction.
- **2.5 Asset management through end of life and end of support** **[2027, widened]**: asset management policy, retention, retirement.
- **2.6 Data security controls and compliance requirements**: data states (in use, in transit, at rest); scoping and tailoring; selecting standards and controls; protection methods (DRM, DLP, CASB, **[2027]** CNAPP *[cloud-native application protection platform: posture management, workload protection and related checks in one product class]*).

Customary scope [RECALL]: government and commercial classification schemes; who sets
classification (the owner) and who applies controls (the custodian); GDPR's controller/processor
split; NIST SP 800-88 clear, purge, destroy and which suits which media (cryptographic erase for
SSDs); baselines and tailoring them; DRM and data-centric protection. ISC2's AI guidance adds
training data, models and weights as assets, and differential privacy and masking for AI [VENDOR].

## 5. Domain 3 — Security Architecture and Engineering (12.8%)

- **3.1 Engineering with secure design principles** (research, implement, manage): threat modelling; least privilege; defence in depth; secure defaults; fail securely; separation of duties; keep it simple and small; Zero Trust; privacy by design (**[2027]** privacy-enhancing technologies); shared responsibility; SASE; **[2027]** well-architected framework; **[2027]** rotation of duties; **[2027]** two-person integrity.
- **3.2 Security models**: the fundamentals (Biba, "Star", Bell-LaPadula named as examples). *[See open question 2 on "Star".]*
- **3.3 Choosing controls from a system's security requirements.**
- **3.4 Security capabilities of information systems**: memory protection, TPM, **[2027]** HSM, encryption and decryption.
- **3.5 Weaknesses of architectures, designs and components: assess and reduce them**, for client-based, server-based, database, cryptographic, OT and ICS, cloud (SaaS, IaaS, PaaS, serverless, FaaS), distributed, IoT, microservices and containers, embedded, high-performance computing, edge computing and virtualised systems; **[2027]** supply chain risk, autonomous systems, quantum computing.
- **3.6 Cryptographic solutions**: the cryptographic lifecycle (keys, algorithm choice); methods (symmetric, asymmetric, elliptic curve, **[2027]** post-quantum); PKI and key distribution; key management (rotation, access management); digital signatures and certificates (non-repudiation, integrity).
- **3.7 Cryptanalytic and related attacks**: brute force; ciphertext-only; known-plaintext; frequency analysis; chosen-ciphertext; implementation attacks; side-channel; fault injection; timing; adversary-in-the-middle; pass the hash; Kerberos exploitation; ransomware; **[2027]** zero-day attacks; **[2027]** AI threats (adversarial AI, model poisoning, deepfakes).
- **3.8 Security principles in site and facility design.**
- **3.9 Site and facility controls**: wiring closets and intermediate distribution frames; server rooms and data centres; media storage; evidence storage; restricted and work areas; utilities and HVAC; environmental threats (natural and man-made); fire prevention, detection and suppression; power (redundant, backup).
- **3.10 The information system lifecycle**: stakeholder needs and requirements; requirements analysis; secure architectural design; development and implementation; integration; verification and validation; transition and deployment; operations and maintenance; **[2027]** continuous security review; retirement and secure disposal.

Customary scope [RECALL]: Bell-LaPadula (no read up, no write down, strong star), Biba (no read
down, no write up), Clark-Wilson (well-formed transactions, separation of duties, the access
triple), Brewer-Nash, Graham-Denning, Harrison-Ruzzo-Ullman, Take-Grant, lattice, state-machine,
information-flow and non-interference models; Common Criteria (ISO/IEC 15408: PP, ST, TOE,
EAL 1-7) and authorisation of systems; the trusted computing base, reference monitor, security
kernel, protection rings, process isolation, trusted execution environments; database
aggregation, inference and polyinstantiation; covert channels; emanation security (TEMPEST);
algorithm families (AES, RSA, ECC, Diffie-Hellman, SHA-2/3) and the NIST post-quantum standards
FIPS 203/204/205 (ML-KEM, ML-DSA, SLH-DSA, August 2024); CPTED; fire classes A, B, C, D, K and
suppression types (wet, dry, pre-action, deluge, gaseous); power faults (sag, brownout, spike,
surge, blackout); HVAC humidity and positive pressure. ISC2's AI guidance adds secure enclaves for
AI compute, input validation against prompt injection, shared responsibility for cloud AI and
explainable AI as a requirement [VENDOR].

## 6. Domain 4 — Communication and Network Security (12.8%)

- **4.1 Secure design principles in network architecture**: OSI and TCP/IP models; IPv4 and IPv6 (unicast, broadcast, multicast, anycast); secure protocols (IPsec, SSH, SSL/TLS); what multilayer protocols imply *[e.g. an industrial protocol carried over TCP/IP]*; converged protocols (iSCSI, VoIP, InfiniBand over Ethernet *[RDMA over Ethernet]*, Compute Express Link); transport architecture (topology; data, control and management planes; cut-through and store-and-forward switching); performance metrics (bandwidth, latency, jitter, throughput, signal-to-noise ratio); traffic flows (north-south, east-west); physical segmentation (in-band, out-of-band, air-gapped); logical segmentation (VLAN, VPN, virtual routing and forwarding, "virtual domain" *[a security appliance split into separate logical instances]*); micro-segmentation (overlays and encapsulation, distributed firewalls, routers, IDS/IPS, Zero Trust); edge networks (ingress and egress, peering); wireless (Bluetooth, Wi-Fi, Zigbee, satellite); cellular (4G, 5G); content delivery networks; software-defined networking (APIs, SD-WAN, network functions virtualization); virtual private cloud; monitoring and management (observability, traffic flow and shaping, capacity, fault detection and handling); **[2027]** software-defined security.
- **4.2 Securing network components**: running the infrastructure (redundant power, warranty, support); transmission media (physical security, signal propagation quality); network access control (physical and virtual); endpoint (host-based) security.
- **4.3 Secure channels built to the design**: voice, video and collaboration (conferencing, video meeting rooms); remote access (network administration, **[2027]** remote working); data communications (backhaul, satellite); third-party connectivity (telecom providers, hardware support).

Customary scope [RECALL]: which protocols and devices sit at which layer; IPsec AH/ESP and modes;
TLS handshake in outline; Wi-Fi security generations and EAP methods; Bluetooth attacks; DNS and
email security protocols; network attacks and the control for each; VoIP threats. CISSP asks
design and judgement, not configuration. ISC2's AI guidance adds isolating AI training
environments and AI-driven network detection and response [VENDOR].

## 7. Domain 5 — Identity and Access Management (13.6%)

- **5.1 Manage physical and logical access to assets** **[2027]** through provision, control, review and revocation: information, systems, devices, facilities, applications, services, **[2027]** identities.
- **5.2 The identification and authentication strategy** for people, devices and services: groups and roles; AAA; session management; registration, proofing and establishing identity; federated identity management; credential management systems (password vaults); single sign-on; just-in-time access; **[2027]** passwordless authentication (FIDO, WebAuthn, passkeys, biometrics).
- **5.3 Federated identity with a third party**: on-premises, cloud, hybrid.
- **5.4 Authorization mechanisms**: RBAC; rule-based (RuBAC); MAC; DAC; ABAC; **[2027]** risk-adaptable (RAdAC); enforcing access policy (policy decision point, policy enforcement point).
- **5.5 The identity and access provisioning lifecycle**: access reviews (user, system, service accounts); provisioning and deprovisioning (on- and off-boarding, transfers); defining roles and moving people between them; privilege escalation (administrator groups, sudo, auditing their use, least privilege); managing service accounts.
- **5.6 Implement authentication and authorization systems** (no sub-topics named).

Customary scope [RECALL]: factor types; biometric error rates (false rejection = type I, false
acceptance = type II, crossover error rate); NIST SP 800-63 assurance levels; Kerberos (KDC,
authentication service, ticket-granting service, tickets, clock dependence); SAML roles,
OAuth 2.0 as authorization and OpenID Connect as authentication on top of it; RADIUS, TACACS+,
Diameter; LDAP and directories; access control matrices, capability tables and ACLs. ISC2's AI
guidance adds identities for AI agents and least privilege for them, and behavioural biometrics
and adaptive authentication [VENDOR].

## 8. Domain 6 — Security Assessment and Testing (11.2%)

- **6.1 Assessment, test and audit strategies: design and validate them**: internal, external and third-party; by location (on-premises, cloud, hybrid).
- **6.2 Test security controls**: vulnerability assessment; penetration testing; log reviews; synthetic transactions and benchmarks; code review and testing; misuse case testing; coverage analysis; interface testing (user, network, API); attack simulations; compliance checks.
- **6.3 Collect security process data** (technical and administrative): account management; management review and approval; key performance and risk indicators; backup verification data; training and awareness; disaster recovery and business continuity.
- **6.4 Analyse test and audit output and report**: remediation; exception handling; responsible disclosure.
- **6.5 Conduct or facilitate audits**: internal, external, third-party; by location.

Customary scope [RECALL]: the assessor's independence; SOC 1, SOC 2, SOC 3 and Type I/II reports
(SSAE 18, ISAE 3402); penetration-test phases and rules of engagement; known, partially known and
unknown environment tests; real-user monitoring beside synthetic transactions; static and dynamic
testing, fuzzing (mutation and generation), Fagan inspection; test coverage measures. ISC2's AI
guidance adds red-teaming AI models and testing them against evasion and extraction [VENDOR].

## 9. Domain 7 — Security Operations (12.8%)

- **7.1 Investigations**: evidence collection and handling; reporting and documentation; investigative techniques; digital forensics tools, tactics and procedures; artifacts (data, computer, network, mobile device).
- **7.2 Logging and monitoring**: IDPS; SIEM; **[2027]** SOAR; continuous monitoring and tuning; egress monitoring (e.g. DLP); log management; threat intelligence (feeds, hunting); UEBA.
- **7.3 Configuration management** (provisioning, baselining, automation).
- **7.4 Foundational operations concepts** (e.g. defence in depth): need to know and least privilege; separation of duties; privileged account management; job rotation.
- **7.5 Resource protection**: media management; media protection (archiving, encryption, disposal and reuse); data states (in use, in transit, at rest).
- **7.6 Incident management**: detection, response, mitigation, reporting, recovery, remediation, lessons learned.
- **7.7 Detective and preventive measures, run and maintained**: firewalls (next-generation, web application, network); IDS and IPS; allowlists and denylists; third-party security services (DDoS scrubbing, MSSPs); sandboxing; honeypots and honeynets; endpoint protection (anti-malware, **[2027]** EDR, XDR); ML- and AI-based tools.
- **7.8 Patch and vulnerability management.**
- **7.9 Change management.**
- **7.10 Recovery strategies**: backup storage (cloud, onsite, offsite, **[2027]** immutable, encrypted); recovery sites (cold, **[2027]** warm, hot; resource capacity agreements); multiple processing sites; resilience, high availability, QoS, fault tolerance.
- **7.11 Disaster recovery processes**: response; personnel; communications (methods, **[2027]** prioritisation); assessment; restoration; training and awareness; lessons learned; **[2027]** metrics (baseline, MTTR as mean time to resolve, MTBF).
- **7.12 Testing DR plans**: read-through/tabletop; walkthrough; simulation; parallel; full interruption; communications (internal and external).
- **7.13 Business continuity exercises**: take part in them.
- **7.14 Physical security**: external and internal controls.
- **7.15 Personnel safety and security**: travel; security training and awareness; emergency management; duress.

Customary scope [RECALL]: evidence types and admissibility (relevant, material, competent), the
best-evidence and hearsay rules, chain of custody, order of volatility, Locard's exchange
principle, eDiscovery (the EDRM model); RAID levels and clustering; full, incremental and
differential backups; reciprocal agreements and mobile sites; DR test types from least to most
disruptive; lighting, fences, guards, CCTV, access control vestibules; duress codes; insider
threat. ISC2's AI guidance adds AI in SOAR against alert fatigue and watching models for drift
[VENDOR].

## 10. Domain 8 — Software Development Security (11.2%)

- **8.1 Security in the SDLC**: methods (Agile, Waterfall, DevOps, DevSecOps, the Scaled Agile Framework); maturity models (CMM, SAMM); operation and maintenance; change management; the integrated product team; **[2027]** SSDF and SBOM requirements; **[2027]** shift left.
- **8.2 Controls in the development ecosystem**: programming languages (**[2027]** memory-safe, object-oriented); libraries; tool sets; the IDE; runtime; CI/CD; software configuration management; code repositories; application security testing (SAST, DAST).
- **8.3 How effective software security is**: auditing and logging of changes; risk analysis and mitigation.
- **8.4 Security impact of acquired software**: COTS; open source (software composition analysis); third-party; managed services (enterprise applications); cloud services (SaaS, IaaS, PaaS, **[2027]** FaaS).
- **8.5 Secure coding guidelines and standards**: weaknesses and vulnerabilities at source-code level; API security; secure coding practices.

Customary scope [RECALL]: spiral and other lifecycle models beside the named ones; CMM/CMMI levels;
SAMM's five business functions; NIST SP 800-218 (SSDF) practice groups (prepare the organisation,
protect the software, produce well-secured software, respond to vulnerabilities); OWASP Top 10
and CWE classes (injection, cross-site scripting, deserialisation, race conditions, buffer
overflows); object-oriented terms (encapsulation, inheritance, polymorphism, cohesion and
coupling); code signing; software escrow; API authentication and rate limiting. ISC2's AI
guidance adds AI-assisted coding risks and the ML supply chain [VENDOR].

## 11. What the app's existing courses already teach

Read on 30 November 2026 from the pack headers, unit titles and concept terms in `nereid/packs/`
(Security+ `security_plus*.yaml`, SY0-801, 1,066 items; ISC2 CC `isc2_cc*.yaml`, 636; CySA+
`cysa_plus*.yaml`, CS0-004, 722; CCNA `ccna*.yaml`, v2.0, 986), with a keyword probe over every
item. Unit ids in brackets. "Same" = the learner has it at the depth CISSP asks; "deeper" = taught,
but CISSP asks more (design, governance or judgement); "new" = no course teaches it.

| CISSP domain | Same (lean on prior courses) | Deeper | New (teach from the ground) |
|---|---|---|---|
| 1 Governance and risk | CIA, non-repudiation, AAA (CC cc-1, Sec+ sp-1a); policy / standard / procedure / guideline (cc-1, sp-5a); risk register, appetite, inherent and residual risk, the four responses (cc-1b, cc-2, sp-5a, cy-2d); SLE, ALE, ARO, EF (sp-5a, sp-5c); BIA, RTO, RPO, MTD (cc-2, cc-2b, sp-3b); the four canons and the Code of Professional Conduct (cc-1b); due care, due diligence (cc-1b, sp-5c); GDPR, PII (cc-1b); NDA, SLA, MOU, MSA, right to audit (sp-5c); ISO 27001, NIST CSF, CIS (cc-1b, cy-2x) | governance itself (strategy alignment, committees, acquisitions and divestitures, roles); frameworks as a set and choosing among them; quantitative risk with safeguard value; control assessment, continuous monitoring, maturity models; supply-chain risk (Sec+ supply chain attack, CySA+ SBOM) up to silicon root of trust, PUF, counterfeits, implants, reputational risk; personnel lifecycle; measuring an awareness programme; threat modelling (CySA+ teaches STRIDE only) | AI ethics; intellectual property and licensing; import/export controls; transborder data flow in law; CCPA, PIPL, POPIA by name (HIPAA appears only in passing); cybercrime law; investigation types and their standards of proof; COBIT, SABSA, FedRAMP, NIST RMF (no hits in any course); PASTA, attack trees and other methods; security champions, gamification |
| 2 Asset security | classification and labelling (cc-5, cc-5b, sp-3c); owner, custodian, steward, controller, processor (sp-3b, sp-3c, sp-5b); data states including in use (sp-3b); DLP (sp-4a); retention and legal hold (cc-5b, sp-5c, cy-3c); sanitisation, purging, degaussing (cc-5, cc-5b); EOL (cc-5, sp-2c); asset inventory (cc-5b, cy-2a); tokenisation, masking (sp-3b) | the data lifecycle as a managed, policy-driven process; remanence and destruction by media type; scoping and tailoring of baselines; standards and controls selection; asset management policy, retention and retirement (EOS); CASB (cy-1x); data location and sovereignty | DRM; CNAPP; data roles of the subject and the user; collection limits; tangible versus intangible assets; government and commercial classification schemes; handling requirements as a matrix by class |
| 3 Architecture and engineering | least privilege, defence in depth, Zero Trust, fail open/closed, separation of duties, shared responsibility (cc-4, sp-1a, sp-3a, sp-3c); SASE / SSE (cy-1a, sp-3a); TPM, HSM (sp-1c); symmetric, asymmetric, hashing, salting, signatures, PKI, CRL, OCSP, key escrow, Diffie-Hellman (sp-1b, sp-1c, cc-5); OT, ICS, SCADA, IoT, embedded (sp-3a, cy-1x, cc-4b); serverless, microservices, containers, VM escape (sp-3a, cy-1a, cy-1x); ransomware, zero-day, on-path, pass the hash, Kerberos attacks, deepfakes, model poisoning (sp-2a, sp-2b, sp-2c, cy-1x, cy-1y, cc-1b); hot, warm, cold sites, UPS (sp-3b, sp-3c) | the cryptographic lifecycle and key management; post-quantum (CC has one "quantum-resistant" concept); weaknesses per system type (database, distributed, HPC, edge, virtualised, autonomous, quantum); secure defaults, keep it simple, privacy by design with PETs; two-person integrity and rotation of duties as design principles (CC teaches dual control and job rotation as concepts) | **security models** (Bell-LaPadula, Biba, Clark-Wilson and the rest: no hits in any course); evaluation criteria (Common Criteria) and choosing controls from requirements; TCB, reference monitor, memory protection; **cryptanalytic attack classes** (ciphertext-only, known- and chosen-plaintext/ciphertext, frequency analysis, side-channel, timing: no hits); site and facility design (CPTED: no hits), fire classes and suppression, evidence and media storage; the **information system lifecycle** (no hits); well-architected framework; HPC, edge, autonomous systems |
| 4 Communication and network | OSI and TCP/IP (cc-4, cc-4b; CCNA throughout); IPv4/IPv6 (CCNA cn-1b, cn-1c, cn-1x, cn-v2c); IPsec, tunnel/transport, IKE (cn-5x, cn-v2d); TLS, SSH (Sec+); VLANs, VPNs, VRF (cc-4, cn-2a, cn-bg-1); micro-segmentation (cc-4); air gap, out-of-band (sp-3a); control/data/management planes, SDN, SD-WAN (cn-6a, cn-6x, cn-bg-1, cn-bg-3); 802.1X / NAC (sp-4a, cn-1x); WPA2/WPA3, Bluetooth (cn-1d, cn-1x, cc-4b); firewalls, IDS/IPS, NGFW, WAF (cc-4b, sp-4a); remote-access VPN, split tunnelling (cn-5x, cn-v2d) | multilayer-protocol implications; converged protocols (the app's Network+ course has iSCSI/FCoE; InfiniBand over Ethernet and CXL are in no course); transport architecture; performance metrics; east-west flows; edge networks and peering; CDN, VPC, 4G/5G, satellite (Network+ only); observability, traffic shaping, capacity | software-defined security; cut-through versus store-and-forward; collaboration and conferencing security; backhaul and satellite data links; third-party connectivity; physical security and signal quality of media; operating the infrastructure (redundant power, warranty, support) |
| 5 IAM | identification, MFA, biometrics with error rates, SSO, federation, SAML, OAuth 2.0, OIDC, IdP, JIT, PAM, service accounts, provisioning, JML, access review, privilege creep, need to know, DAC/MAC/RBAC/ABAC/rule-based, break-glass, TOTP, NIST SP 800-63 (cc-3, cc-3b, sp-4b, sp-4c); passkeys, passwordless (sp-4b, sp-4c); PEP and policy engine (sp-1c); Kerberos (cy-1x); RADIUS, TACACS+ (cn-v2d, sp); impossible travel | designing the strategy for people, devices and services; session management; proofing and registration; federation on-premises, cloud and hybrid; PDP versus PEP; privilege escalation controls; role transitions | RAdAC; Kerberos internals as an authentication system; FIDO/WebAuthn in depth; physical access to facilities as part of IAM. **This domain is mostly "deeper": lean on CC and Security+ and spend the items on judgement.** |
| 6 Assessment and testing | vulnerability scanning (cc-5b, CySA+ domain 2); penetration testing, environments, rules of engagement (sp-5b, sp-5c); red, blue, purple teams (cc-5, cc-5b); log review, SIEM; SAST, DAST, SCA (sp-4c, cy-2d); BAS (cy-2b); KPIs, KRIs, metrics (cc-2, cy-4c); audits, attestation, gap analysis (sp-5b, sp-5c); responsible disclosure (sp-4c); exceptions (cy-2c) | designing an assessment strategy by party and location; audit standards and SOC reports (barely touched in Sec+); management review data, backup verification, training and DR data as evidence; exception handling and remediation tracking | synthetic transactions versus real-user monitoring; code review and fuzzing; misuse case testing; test coverage analysis; interface testing; compliance checks |
| 7 Security operations | incident response lifecycle (cc-5b, sp-4b, cy-3b, cy-3c, cy-3x); SIEM, SOAR, UEBA, threat hunting (cy-1c, cy-1d, cy-1x, sp-4c); EDR, XDR, honeypots, sandboxing, allow/deny lists (sp-4a, sp-4c, sp-1c); chain of custody, order of volatility, legal hold, eDiscovery, memory dump (sp-4b, sp-4c, cy-3c, cy-3x); patch, change and configuration management, CAB (sp-1c, cc-5b); full/incremental/differential and immutable backups (cc-2b, sp-3b); recovery sites, MTBF, MTTR; tabletop, simulation, parallel and failover tests (sp-3c, cy-3b); BCP, DRP (sp-5c); tailgating, badge cloning; dual control, job rotation (cc-3b) | investigations end to end; artifacts by source; resource and media protection; the DR process (personnel, communications priority, assessment, restoration, metrics); the full DR test ladder; BC exercises; resource capacity and reciprocal agreements; QoS and fault tolerance; DDoS scrubbing, MSSPs; ML/AI tools | evidence admissibility and evidence types; investigative techniques; **duress** and emergency management (no hits); travel security as a programme; external physical controls in depth |
| 8 Software development | SAST, DAST, SCA, SBOM, SAMM (cy-2d, cy-2x); CI/CD and IaC (sp-4c, cy-1y); input validation, code signing, secrets scanning, secure cookies (sp-4c); injection, XSS, CSRF, SSRF, buffer overflow, race conditions (sp-2a, sp-2b, sp-2c); LFI, RFI, parameterised queries (cy-2x); supply-chain and open-source risk; version control (sp-1c) | source-level weaknesses as CWE classes; API security; assessing acquired software (COTS, open source, third-party, managed and cloud services); software configuration management and repository security; runtime protection; auditing changes | **the SDLC and its methods** (Waterfall, Agile, DevOps/DevSecOps, SAFe: no hits for "agile" or "waterfall"); CMM; the integrated product team; SSDF; shift left; memory-safe and object-oriented languages; IDE and tool-set security; libraries |

**In short**: a learner who has done CC, Security+ and CySA+ already has most of domains 5 and 7
and much of 6; CCNA (and the app's Network+) give the mechanics behind domain 4. The big blocks
to teach from the ground are **security models, evaluation and system internals, cryptanalysis,
facility design and the system lifecycle (D3)**, **law, investigations, frameworks and threat
modelling (D1)**, and **the SDLC and development ecosystem (D8)**. Across all eight the new skill
is the same: choosing the best of several sound actions from a governance seat.

## 12. The "manager's mindset": how instructors teach choosing the best answer

ISC2 itself frames the CISSP as testing "deep technical and managerial knowledge and experience
to effectively design, engineer, and manage" an organisation's security [VENDOR, outline] and
its 2024 study pack sells it as the step to "a more managerial role" [VENDOR]. ISC2's only advice
on answering is to "consider each item carefully and provide the best possible response based on
the information presented", to manage time so as to reach at least the minimum number of items,
and to expect every item to feel hard [VENDOR, CAT FAQ]. ISC2 publishes no rule such as "safety
first" or "policy before technology"; those come from instructors.

Sources read this session [3P]:
- Destination Certification, Rob Witcher, "Think Like a Manager" (updated 4 August 2026): https://destcert.com/resources/cissp-think-like-a-manager/
- Destination Certification, John Berti, "Knowing the Material Is Not Enough to Pass the CISSP" (updated 18 September 2026): https://destcert.com/resources/cissp-exam-questions/
- Cybrary, "The CISSP Mindset: Part 2" (transcript; **the page names no instructor**; Cybrary's CISSP course has long been Kelly Handerhan's [RECALL], so the attribution is unconfirmed): https://www.cybrary.it/video/the-cissp-mindset-part-2-cissp
- Jeffery Moore, "Strategy Guide for Answering Difficult CISSP Questions" (12 September 2025): https://blog.balancedsec.com/p/strategy-guide-for-answering-difficult
- A passer's guide quoting Kelly Handerhan: "Think like a Manager, not a techie. Follow the process!"; worked "over 3,000 exam questions" (no date): https://tpower2112.github.io/CISSP-Study-Guide
- Pete Zerger, Strategies.md (study strategy; his mindset section is cut off mid-sentence and points to videos, not watched): https://github.com/pzerger/cisspexamcram/blob/main/Strategies.md; his book *CISSP: The Last Mile* (Leanpub, updated 6 December 2025) has preface sections "Exam Mindset" and "Evaluating Exam Answers (The READ Strategy)", text not visible: https://leanpub.com/cissplastmile

Not read this session: Thor Pedersen's Udemy pages (403; the repository's earlier notes report
his "80%+ ... on all CISSP domains" bar and that "many students do 3,000 – 5,000" practice
questions); Mike Chapple (no written mindset advice of his was found); the Official Study Guide's
introduction (403); Luke Ahmed's book *How to Think Like a Manager for the CISSP Exam* (exists;
not opened); Kelly Handerhan's "Why you will pass the CISSP" video (no transcript found).

**What several agree on**

| Rule | Who says it |
|---|---|
| Answer from the seat of a senior security leader or adviser, not the technician who would make the change | Witcher (assume the most senior role the scenario allows); Berti ("what a security manager or advisor would recommend"); Cybrary ("think like a manager, don't touch things, collect information, advise"); Moore ("a management-level exam"); Handerhan as quoted by passers |
| The organisation's risk and business impact decide BEST, not technical correctness | Witcher ("what reduces the most risk to the organization?"); Berti ("A technically accurate answer that ignores business impact is wrong"); Moore (BEST = "business-first") |
| Governance and process before technology; assess before acting | Witcher ("policy always comes before technology", which he himself calls "not a universal rule"); Cybrary (principles first, then technology); Moore (assess, plan, implement, monitor, improve; FIRST is "often assessment"); "Follow the process!" (Handerhan, quoted) |
| Read the qualifier: BEST, FIRST, MOST, LEAST change the question; FIRST is about sequence | Berti; Moore; Destination Certification's exam-strategy page (repository's earlier notes) |
| Preventive over reactive; root cause over symptom | Witcher; Moore |
| People's safety first | Cybrary ("Always choose to protect your people first"); Moore (life and safety, then continuity, then assets and data). Not in either Destination Certification article read. The outline supports the value (canon I; objective 7.15) without stating it as a rule |

**One instructor's claim, or disputed**
- "Pick the most complete answer" is **contested**: Moore says MOST usually means the broadest
  true option, and the Cybrary transcript says "think end game" (the answer that carries through
  to the objective); Berti warns against "the most technically complete option" and wants the one
  that meets the scenario's constraint. Authors should let a broader answer win only when the stem
  makes the whole outcome the goal.
- Law and regulation outrank internal policy (Moore only).
- LEAST: "eliminate extremes" (Moore only).
- READ = review, eliminate, analyse, decide (Zerger, known only from a third-party summary).
- Write "CEO" on the note board (Destination Certification's final-week article, repository notes).
- "Technical questions are for managers, management questions are for technicians" (Cybrary; meaning unclear).

**How the course should use this**
1. Every best-answer stem carries the **deciding constraint** (who decides, what the business
   priority is, what has already been done, a legal duty, a person at risk). The key must follow
   from that constraint, never from a slogan. An item whose only defence is "the policy answer
   always wins" is not written.
2. Some items must make the default lose: a technical control is BEST because the policy exists
   and the gap is enforcement; acting at once is FIRST because a person is in danger. That teaches
   judgement, not a reflex.
3. The `whys` name the principle when it decides ("people's safety comes before the data centre";
   "approval comes before the change"), so the rules are learnt from cases.
4. A short first unit (`cs-0`, below) teaches the reading routine in its notes: find your role,
   find the goal and the qualifier, form an answer before reading the options, then choose.

## 13. Suggested unit plan

### Shape

- Pack `cissp`, prefix **`cs-`** (unused in the repository today). Files, following the existing
  courses: `cissp.yaml` (header, `cs-0`, and the "a" unit of every domain, so all eight domains
  open early), `cissp_d12.yaml`, `cissp_d34.yaml`, `cissp_d56.yaml`, `cissp_d78.yaml` (the rest of
  the teaching units), `cissp_hands.yaml` (`cs-h`), `cissp_z_best.yaml` (`cs-1z` ... `cs-8z`).
  Parts load in file-name order, so this order holds.
- Header sketch (the coordinator decides; weights must sum to 100, the validator allows ±0.5):
  name "ISC2 CISSP", code "CISSP (2027 outline)", quick test 25 questions in 30 minutes (72 s an
  item), `pass_pct: 85` (house rule), full mock **150 questions in 180 minutes** (the longest real
  sitting), domains `"1"`-`"8"` with weights 13.6, 12, 12.8, 12.8, 13.6, 11.2, 12.8, 11.2. No
  domain `x`.
- The course card should say plainly: "Exam now; the title after five years of work (Associate
  of ISC2 until then)" (the report's recommendation), and that Security+, CySA+ or CCNA waives one
  of the five years (ISC2 CC does not).

### Sizing: 1,600 items

Passers report working through 3,000 or more practice questions (TPower2112, read this session;
Pedersen's "3,000 – 5,000", earlier notes). This app should hold **about 1,600 items**
(1,545 in units by domain plus 56 hands-on), half again as many as its largest course
(Security+, 1,066), because:
- **Breadth.** The 2027 outline names 62 objectives and about 297 sub-topics, several of them
  untaught anywhere in the app (section 11).
- **Repetition is built in.** Each item is answered several times on the FSRS schedule, so
  about 1,180 test-type items answered four to six times each give 5,000-7,000 answered
  questions, above what passers report, with the retrieval and spacing that make it stick.
- **Mocks without repeats.** A 150-item mock draws about 17-20 items per domain; every domain
  below has 124-152 test-type items, enough for about seven full mocks before a domain's items
  recur.
- **Quality caps quantity.** CISSP items are mostly best-answer judgement: four sound options and
  a `why` for each. CLAUDE.md demands a validator pass and an independent second check, and a
  wrong key "teaches an error". 3,000 such items would not get that check.
- Write in three waves: the base sweep (`cissp.yaml`, about 290 items), the domain parts (about
  1,030), then hands-on and the best-answer units (about 280). Add more best-answer items only if
  learners' mocks show repeats.

### Mix

| Type | Items | Share | Use |
|---|---|---|---|
| `concept` | 419 | 26% | vocabulary: models, laws, attack classes, lifecycle terms; never in mocks |
| `mcq` (one right answer) | 412 | 26% | scenario stems of 2-4 sentences: identify, then apply |
| `mcq` with `best: true` | 532 | 33% | the core of the course: four sound actions, one best by the stem's constraint |
| `multi` | 109 | 7% | choose TWO / THREE |
| `order` | 73 | 5% | only where one sequence is defensible (ISC2's "ordered response") |
| hands-on (`match`, `table`, `lines`) | 56 | 3.5% | ISC2's drag and drop, calculation and hot spot, as far as the app can show them |

For comparison: Security+ has 116 best-answer items (11%), CySA+ 119 (16%), CC 99 (16%). CISSP
needs twice that share or more. Plain recall belongs in `concept`; every `mcq` and `multi` should
have a scenario stem.

### Units (c = concept, q = mcq, b = best-answer mcq, m = multi, o = order)

**Domain 1 — Security Governance and Risk Management (13.6%): 210 items, 7 units**

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-0 | Reading a CISSP question | judgement over 1.3, 1.9 | 16 | b16 (notes: the routine of section 12) |
| cs-1a | Ethics, security concepts and governance | 1.1-1.3 | 36 | c12 q11 b8 m3 o2 |
| cs-1b | Law, privacy and investigations | 1.4-1.5 | 38 | c14 q12 b7 m4 o1 |
| cs-1c | Policy, continuity requirements and people | 1.6-1.8 | 32 | c10 q10 b7 m3 o2 |
| cs-1d | Managing risk | 1.9 | 38 | c12 q12 b8 m3 o3 |
| cs-1e | Threat modelling, the supply chain and awareness | 1.10-1.12 | 30 | c10 q9 b6 m3 o2 |
| cs-1z | Best-answer practice: governance and risk | all | 20 | b20 |

**Domain 2 — Asset Security (12%): 185 items, 5 units**

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-2a | Classifying and owning information and assets | 2.1, 2.3 | 38 | c13 q12 b8 m3 o2 |
| cs-2b | Handling requirements and data roles | 2.2, 2.4 (roles, collection, location) | 40 | c13 q13 b9 m3 o2 |
| cs-2c | Retention, remanence, destruction and retirement | 2.4 (rest), 2.5 | 38 | c12 q12 b8 m3 o3 |
| cs-2d | Data states, scoping and tailoring, protection methods | 2.6 | 41 | c13 q14 b9 m4 o1 |
| cs-2z | Best-answer practice: asset security | all | 28 | b28 |

**Domain 3 — Security Architecture and Engineering (12.8%): 220 items, 8 units** (more than its
weight, because most of it is new to the learner)

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-3a | Secure design principles | 3.1 | 30 | c11 q9 b7 m2 o1 |
| cs-3b | Security models, evaluation and system capabilities | 3.2-3.4 | 34 | c14 q11 b4 m3 o2 |
| cs-3c | Weak points of architectures and systems | 3.5 | 32 | c11 q11 b6 m3 o1 |
| cs-3d | Cryptographic solutions and key management | 3.6 | 32 | c11 q11 b5 m3 o2 |
| cs-3e | Cryptanalytic and other attacks | 3.7 | 26 | c10 q10 b3 m2 o1 |
| cs-3f | Site and facility security | 3.8-3.9 | 28 | c10 q9 b5 m2 o2 |
| cs-3g | The information system lifecycle | 3.10 | 18 | c5 q5 b4 m1 o3 |
| cs-3z | Best-answer practice: architecture and engineering | all | 20 | b20 |

**Domain 4 — Communication and Network Security (12.8%): 198 items, 6 units**

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-4a | Models, addressing and protocols | 4.1 (models, IP, secure, multilayer, converged) | 38 | c14 q12 b6 m4 o2 |
| cs-4b | Network architecture and segmentation | 4.1 (transport, metrics, flows, segmentation, edge) | 38 | c12 q12 b9 m3 o2 |
| cs-4c | Wireless, cellular, cloud and software-defined networks | 4.1 (the rest) | 38 | c13 q13 b8 m3 o1 |
| cs-4d | Securing network components | 4.2 | 26 | c8 q8 b7 m2 o1 |
| cs-4e | Secure communication channels | 4.3 | 26 | c7 q8 b8 m2 o1 |
| cs-4z | Best-answer practice: communication and network security | all | 32 | b32 |

**Domain 5 — Identity and Access Management (13.6%): 200 items, 6 units** (the highest
best-answer share: the learner knows the mechanics)

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-5a | Access to assets and the authentication strategy | 5.1, 5.2 (part) | 38 | c12 q11 b10 m3 o2 |
| cs-5b | Federation, single sign-on and just-in-time access | 5.2 (FIM, SSO, JIT), 5.3 | 32 | c10 q10 b8 m2 o2 |
| cs-5c | Authorization mechanisms | 5.4 | 32 | c10 q10 b8 m3 o1 |
| cs-5d | The identity and access lifecycle | 5.5 | 30 | c7 q9 b9 m2 o3 |
| cs-5e | Authentication and authorization systems at work | 5.6 | 30 | c9 q10 b6 m2 o3 |
| cs-5z | Best-answer practice: identity and access | all | 38 | b38 |

**Domain 6 — Security Assessment and Testing (11.2%): 166 items, 5 units**

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-6a | Assessment strategies and audits | 6.1, 6.5 | 36 | c12 q10 b9 m3 o2 |
| cs-6b | Testing security controls | 6.2 | 46 | c16 q15 b9 m4 o2 |
| cs-6c | Security process data | 6.3 | 28 | c8 q8 b8 m3 o1 |
| cs-6d | Analysing results and reporting | 6.4 | 24 | c6 q7 b8 m2 o1 |
| cs-6z | Best-answer practice: assessment and testing | all | 32 | b32 |

**Domain 7 — Security Operations (12.8%): 186 items, 7 units** (fewer than its weight: much of it
is taught in CySA+ and Security+)

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-7a | Investigations and digital forensics | 7.1 | 30 | c10 q9 b6 m2 o3 |
| cs-7b | Logging, monitoring, detection and prevention | 7.2, 7.7 | 28 | c7 q9 b8 m3 o1 |
| cs-7c | Configuration, privilege and resource protection | 7.3-7.5 | 24 | c7 q7 b7 m2 o1 |
| cs-7d | Incidents, patches and changes | 7.6, 7.8, 7.9 | 26 | c5 q8 b8 m2 o3 |
| cs-7e | Recovery, disaster recovery and continuity exercises | 7.10-7.13 | 34 | c10 q10 b8 m3 o3 |
| cs-7f | Physical security and personnel safety | 7.14-7.15 | 20 | c6 q6 b6 m1 o1 |
| cs-7z | Best-answer practice: security operations | all | 24 | b24 |

**Domain 8 — Software Development Security (11.2%): 180 items, 5 units**

| Unit | Title (working) | Objectives | Items | Mix |
|---|---|---|---|---|
| cs-8a | The SDLC, its methods and maturity | 8.1 | 42 | c16 q12 b8 m3 o3 |
| cs-8b | Controls in the development ecosystem | 8.2 | 36 | c12 q11 b8 m3 o2 |
| cs-8c | Assessing software and acquired software | 8.3, 8.4 | 34 | c9 q10 b11 m3 o1 |
| cs-8d | Secure coding and APIs | 8.5 | 40 | c12 q16 b7 m4 o1 |
| cs-8z | Best-answer practice: software development security | all | 28 | b28 |

**Hands-on: `cs-h`, 56 items, 7 per domain** (each with `domain`)

| Totals by domain | D1 | D2 | D3 | D4 | D5 | D6 | D7 | D8 | All |
|---|---|---|---|---|---|---|---|---|---|
| Items in units | 210 | 185 | 220 | 198 | 200 | 166 | 186 | 180 | 1,545 |
| of which test-type (q, b, m, o) | 152 | 134 | 148 | 144 | 152 | 124 | 141 | 131 | 1,126 |
| Hands-on | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 56 |

### Where the hands-on types fit

ISC2 names calculation, ordered response, drag and drop, and hot spots, with charts and tables
in any item [VENDOR]. The app's stand-ins: `order` (ordered response; a normal item type), `match`
(drag and drop into pairs), `table` (drag and drop into cells; calculation), `lines` (a text
"hot spot": pick the lines of an exhibit). There is no diagram hot spot. **No `cli`**: the CISSP
has no command line.

- `match`: control to category and function; security model to the rule it enforces; attack to
  cryptanalytic class; investigation type to its standard of proof; data role to its duty; access
  model to its description; test type to what it verifies; recovery site to its trade-off; fire
  class to suppressant; SDLC method to its trait; protocol to OSI layer.
- `table`: a risk worksheet (asset value, EF, SLE, ARO, ALE, safeguard value), computable by hand;
  handling rules per classification; read/write allowed per subject and object under Bell-LaPadula
  or Biba; a recovery strategy per system from its MTD, RTO and RPO; flows allowed between zones;
  SOC report type per need.
- `lines`: an access-review export (orphaned and over-privileged accounts); a sudo or admin-group
  log; a change ticket's history; contract clauses (which ones meet a stated requirement); a policy
  excerpt (which sentences are standards, which guidelines); a DR test report; an architecture
  inventory (which components break a stated principle); a short code listing in neutral
  pseudo-code (which lines hold a source-level weakness).
- `order` (in the teaching units): NIST RMF steps; BIA steps (NIST SP 800-34); sanitisation
  strength (clear, purge, destroy); a forensic process; DR tests from least to most disruptive
  (see open question 6); waterfall phases; a Kerberos exchange; system lifecycle phases as 3.10
  lists them; CMM levels.

The app's full mock opens with 3-5 hands-on items (CompTIA's habit); ISC2 mixes item types at
random. See open question 4.

### Never write

- **Vendor product trivia**: cloud service names (AWS, Azure, Google), consoles, product SKUs,
  vendor well-architected pillar lists, Cisco or other commands, SIEM query syntax, tool flags and
  output. CISSP is vendor-neutral: write "a cloud provider's object storage", not a product name.
- **Anything outside the 62 objectives.** "Customary scope" above is inside an objective's
  "for example"; a topic tied to no objective is out (e.g. CySA+-style tool-output reading, CCNA
  configuration, CVSS arithmetic).
- **Facts that date or vary by place**: fine amounts, statute section numbers, amendment dates,
  prices, CPE numbers, the exam's own fees and rules (those go in unit notes at most).
- **Items keyed on a slogan** rather than a constraint in the stem (section 12).
- **Real exam items or brain dumps**, and nothing paraphrased from ISC2's or Wiley's practice
  questions.
- "Star" as a separately authored model with its own inventor (open question 2), and "Parallel
  Full interruption" as one test type (a PDF layout fault).
- ISC2's outline wording copied into `concept.def` or stems.

## 14. Open questions the authors must not guess at

1. **Ethics canons in order of precedence.** ISC2's Code of Ethics page (read 30 Nov 2026) lists
   the four canons I-IV but does not say conflicts are resolved in that order. The CC course
   (`isc2_cc_d1.yaml`) teaches it as long-standing ISC2 guidance and asks it as an `order` item.
   Find ISC2 wording before a CISSP item asks for "highest priority first".
2. **"Star" in 3.2** (2024: "Star Model"). ISC2 does not define it. It may mean the star
   properties of Bell-LaPadula and Biba; do not invent a "Star model".
3. **Advanced item types**: their share of a sitting and their scoring are unpublished; whether a
   calculator is on screen was not found; the app has no diagram hot spot.
4. **Mock design** (for the coordinator, not authors): the real exam forbids going back, while the
   app's mock has Back and "flag for review"; the app opens a full mock with hands-on items, ISC2
   mixes them; whether the full mock is 150 or 100 items; the app cannot be adaptive, so its
   percentage is not comparable with ISC2's 50%-at-your-level design. Is a forward-only mode
   wanted (the report's feature 11)?
5. **MTTR**: the 2027 outline expands it as "mean time to resolve"; the Security+ course teaches
   "mean time to repair". Decide which the CISSP course uses in concept terms.
6. **DR test names**: the outline pairs "read-through" with "tabletop" and lists "walkthrough"
   apart; many study guides pair "tabletop" with the structured walk-through [RECALL]. An `order`
   or `match` item on DR tests must wait for ISC2's own definitions.
7. **Incident management order (7.6)**: the outline lists seven steps in two columns. Whether ISC2
   means a sequence (reading down each column gives the order many study guides teach [RECALL]),
   and how it relates to NIST SP 800-61 Rev. 3 (which replaced the four-phase model the app's other
   courses mention), must be settled before an `order` item.
8. **Which laws.** The 2027 outline names GDPR, CCPA, PIPL, POPIA and HIPAA. CISSP study guides
   also teach other US laws (computer fraud, communications privacy, financial and public-company
   reporting, federal information security) and EU instruments [RECALL]. How far beyond the named
   ones to go, and for which countries, is a decision, not a guess.
9. **A weight-0 background unit for the 2024 outline**: only needed if the course must serve
   someone sitting before 15 April 2027. What 2024 named and 2027 does not: MFA (as an example),
   red/blue/purple teams, IAST, quantum key distribution, "trust but verify", "industry standards"
   investigations, insider threat / social media / 2FA fatigue, phishing and social engineering as
   awareness methods. The researcher recommends none.
10. **ISC2's supplementary references** were not read; they may name the standards (NIST SPs, ISO)
    the exam assumes.
11. **Terms ISC2 does not define**: "well-architected framework" (vendor-neutral meaning only),
    "virtual domain", "InfiniBand over Ethernet", "Integrated Product Team", "software-defined
    security". Write the generic idea, or leave the item out.
12. **AI depth.** ISC2's AI guidance (1 Sept 2026) maps AI into all eight domains, but against the
    2024 outline; topics it adds that the 2027 outline does not name (model drift, explainable AI,
    AI agent identities, AI-driven NDR) need a decision on whether to teach them.
13. **Post-quantum detail**: the outline says only "post-quantum". Whether to name FIPS 203-205
    algorithms [RECALL] is open.
14. **Official material for 2027**: ISC2 has said nothing on when its official training, CBK or
    the Sybex guide move to the 2027 outline. Re-check the 2027 PDF (and ISC2's CISSP pages)
    before writing starts and again before 15 April 2027.
15. **In-app pass mark**: 85% is the house rule for certificate courses; instructors report that
    passers score in the high 60s to low 70s on realistic third-party CISSP banks
    (Destination Certification, earlier notes). Keep 85%, or set a CISSP-specific bar?
