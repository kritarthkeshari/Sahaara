# Desk research (secondary research)

_Done 16 Dec 2026 with web search. This is **background research, not discovery**: the guidelines' discovery requirement needs sessions with a real person (or a mentor playing the customer). Nothing here replaces those._

**How to use these numbers:** they come from published studies and reports, read through search results. **Open the full source and check the figure before quoting it** in the case study or README. Never present any of them as CareBridge's own measured results.

---

## 1. Is the problem real?

### Older adults in India have a heavy chronic-disease load
- LASI Wave 1 (2017–18, adults 60+, N = 31,464): **32.1% have multimorbidity** (two or more chronic conditions) and another 30.3% have one condition. Multimorbidity rises with age and is higher among those living alone. ([BMC Geriatrics, LASI analysis](https://link.springer.com/content/pdf/10.1186/s12877-023-03728-1.pdf), [PMC9885687](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9885687/))
- **Implication:** many parents take several daily medicines, which means several dose times a day to track.

### Many take their medicines inconsistently
- Rural Udupi, Karnataka (elderly with both hypertension and type 2 diabetes, n = 360): **55.6% non-adherent**. ([Patient Preference and Adherence, 2023](https://www.dovepress.com/determinants-of-medication-non-adherence-among-the-elderly-with-co-exi-peer-reviewed-fulltext-article-PPA), [PubMed 37465058](https://www.pubmed.gov/37465058/))
- Rural Puducherry (all NCD patients): **about one-third non-adherent**. Older age and female gender were associated with non-adherence. ([PMC6967230](https://pmc.ncbi.nlm.nih.gov/articles/PMC6967230))
- **Implication:** missed doses are common, not a rare edge case. Published Indian estimates range from about one-third to over half, depending on setting and tool.

### Children often live away
- About **3.4% of adults 45+ live alone** (LASI first report); Tamil Nadu and Nagaland are highest, and Nagaland's rate is linked to out-migration. ([Down to Earth on LASI](https://www.downtoearth.org.in/blog/lonely-twilight-highest-rate-of-seniors-living-alone-in-tamil-nadu-nagaland-75346))
- A separate national survey found **47.3% of older adults had their children living away** (this covers those living alone or with a spouse; it's a different survey from LASI). ([Springer, 2021](https://link.springer.com/article/10.1007/s12126-021-09413-1))
- **Implication:** the "earner in another city" situation is common, but the exact size of the target group isn't established. Don't quote a market size.

### Caring from a distance is stressful, and medicines are a core task
- Distance caregivers report **higher stress, anxiety and burden** than local ones. In one national survey, **47%** of the farthest-away caregivers reported emotional stress, against **28%** of those living nearby. ([PMC6841015](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6841015/), [PMC7174753](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7174753/))
- About **three-quarters of long-distance caregivers help with tasks such as medication management**. ([PMC7174753](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7174753/))
- **Caveat:** this research is mostly from the US, is small, and has no agreed definition of "distance". Indian evidence on long-distance caregiving is thin, which makes discovery with a real family more important.

## 2. Will parents use WhatsApp?
- WhatsApp is India's most used social platform: **83% of internet users** use it, including older adults. ([Springer, 2025](https://link.springer.com/article/10.1007/s44192-025-00277-4))
- Smartphone access falls with age: **57.9% (50–59), 44.7% (60–69), 42% (70+)** (analysis of NSS Comprehensive Modular Survey: Telecom 2025, as reported). ([IDEAS/RePEc](https://ideas.repec.org/a/bcp/journl/v9y2025issue-5p6484-6494.html))
- In a rural Karnataka sample of 150 older adults, half owned a mobile phone but very few used a smartphone. ([PMC8938771](https://pmc.ncbi.nlm.nih.gov/articles/PMC8938771))
- **Implication:** CareBridge fits urban or semi-urban parents who already use WhatsApp. Parents without a smartphone are out of scope (a known limitation; voice calls were cut). **Discovery must check that the actual parent can tap buttons and send messages.**

## 3. Is the prescription data really messy?
- Rural Maharashtra: **17.6% of prescriptions illegible** (n = 88 of 500). ([PMC4017179](https://pmc.ncbi.nlm.nih.gov/articles/PMC4017179))
- North Indian government medical college: **2.3% illegible and 30% legible only with effort**. ([PMC3562966](https://pmc.ncbi.nlm.nih.gov/articles/PMC3562966))
- Indian studies report **15–21% of prescriptions contain at least one prescribing error**, mostly measured on inpatients. ([PMC4963665](https://pmc.ncbi.nlm.nih.gov/articles/PMC4963665))
- NMC's 2023 guidelines ask for legible prescriptions, preferably in capital letters or printed, and some High Courts have ordered the same. Doctors' groups push back on the practicality. ([Medical Dialogues](https://medicaldialogues.in/news/health/doctors/hyderabad-doctors-associations-demand-legible-prescriptions-for-patient-safety-157350), [Open magazine](https://openthemagazine.com/feature/a-doctors-malady), [NMJI](https://nmji.in/whats-wrong-with-doctors-handwriting/))
- **Implication:** handwriting, abbreviations (OD, BD, TDS, HS, 1-0-1) and mixed formats are real. This supports both **"messy data"** and **"AI is necessary"**, and the **human approval step** is clearly needed.
- **Gap worth noting:** no independent accuracy benchmark for reading Indian prescriptions came up in the search. CareBridge's own 50+ case eval is a small but honest contribution.

## 4. Existing solutions (important)

| Product | What it does | Overlap with CareBridge |
|---|---|---|
| **TextMyPill ("Pillo")** | WhatsApp reminders to parents (English, Hindi, Marathi), follow-ups, caregiver alert on a missed dose. **Photo or PDF of a prescription → draft schedule the caregiver confirms.** Priced from about $1/month according to a review. Claims are from the vendor site and one review, not verified. | **Very high.** Almost the same core loop, including prescription-to-schedule with confirmation. ([vendor site](https://textmypill.pages.dev/), [review](https://www.gappsy.com/tools/textmypill/), [Indie Hackers](https://www.indiehackers.com/product/textmypill)) |
| **Hi Mom Hi Dad** | WhatsApp reminders with Yes/No buttons; replies summarised for children. No pricing found. | High: the reminder and button loop ([Product Hunt](https://www.producthunt.com/posts/hi-mom-hi-dad)) |
| SecureMitra, MediScan, Ai Prescription Saathi, SnapRx, RxAlarms | Phone apps that read a prescription or label photo into reminders, some with Hindi | Medium: extraction, but the patient needs an app ([SecureMitra](https://apps.apple.com/in/app/securemitra/id6753800360), [MediScan](https://mediscanprescription.netlify.app/), [Ai Prescription Saathi](https://www.producthunt.com/posts/1006850)) |
| NanaGPT (hackathon project) | Conversational WhatsApp health companion for seniors | Low to medium ([Devpost](https://devpost.com/software/nanagpt)) |
| Emoha, Evercare and similar | Human eldercare services, helpers, emergency response | Low: services, not software ([NITI Aayog story](https://frontiertech.niti.gov.in/story/facilitating-aging-with-grace-how-a-tech-platform-is-supporting-senior-citizens-in-indian-cities/)) |

### What this means for the guidelines
The guidelines say **"do not pick … a clone of an existing app"**. The core reminder loop, and even prescription-to-schedule, already exist. This doesn't automatically disqualify CareBridge: FDE-style work is about solving **one real user's** problem in their messy reality, and the guideline's clone rule is mainly about copying a known product. But a reviewer **will** ask "how is this different from TextMyPill?", so the project needs an honest answer:

1. **Built around one real family's workflow** from discovery, not a generic product. The case study must show what *their* discovery changed.
2. **Free-text and Hinglish reply understanding**, with a **keyword safety net and SOS escalation to a local helper**. The products found mostly rely on buttons or confirmations.
3. **A measured, published eval** of prescription extraction and reply intent on messy Indian-style data. No public benchmark was found, while competitors only make claims.
4. **Rules decide alerts; AI only interprets.** An auditable safety design.

**Action:** cite TextMyPill and Hi Mom Hi Dad as prior work in the case study. Never hide them.

## 5. Feasibility notes
- **WhatsApp pricing:** Meta switched to **per-message pricing on 1 July 2025**. Utility templates in India cost roughly ₹0.11–0.25 per message according to third-party guides; the guides disagree. Utility templates inside an open 24-hour window have been free, but one provider says this changes on **1 Oct 2026**. **Check Meta's official rate card** before the pilot. ([Meta pricing](https://developers.facebook.com/docs/whatsapp/pricing), [MyOperator 2026](https://myoperator.com/blog/whatsapp-business-api-pricing-india-2026), [AiSensy](https://m.aisensy.com/blog/whatsapp-per-message-pricing-update-effective-january-1-2026/))
  - Pilot impact: about 3 doses a day × (reminder + occasional follow-up) × about 5 days ≈ 20–30 templates, which is a few tens of rupees at most.
- **Data rules:** health data needs explicit, revocable consent (already in the design). The repo and demo must use synthetic data only.

## 6. What desk research can't answer (only discovery can)
1. How many check-in calls a real earner makes a day, which is the baseline metric
2. Whether the specific parent will tap buttons or prefer typing, voice or calls
3. Which pain matters most to them: missed doses, refills, emergencies, or the worry itself
4. What their real prescriptions look like (handwritten or printed, abbreviations)
5. Whether they'd do the approval step, and who the local helper would be
6. Whether existing tools like TextMyPill would already solve it for them, and if not, why not

## Sources
- [BMC Geriatrics LASI multimorbidity (PDF)](https://link.springer.com/content/pdf/10.1186/s12877-023-03728-1.pdf) · [PMC9885687](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9885687/) · [PMC9332385](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9332385/) · [PMC12337515](https://pmc.ncbi.nlm.nih.gov/articles/PMC12337515)
- [Dovepress PPA 2023](https://www.dovepress.com/determinants-of-medication-non-adherence-among-the-elderly-with-co-exi-peer-reviewed-fulltext-article-PPA) · [PubMed 37465058](https://www.pubmed.gov/37465058/) · [PMC6967230](https://pmc.ncbi.nlm.nih.gov/articles/PMC6967230) · [PMC10483026](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10483026/)
- [Down to Earth (LASI)](https://www.downtoearth.org.in/blog/lonely-twilight-highest-rate-of-seniors-living-alone-in-tamil-nadu-nagaland-75346) · [LASI Wave 1 report (IIPS)](https://www.iipsindia.ac.in/sites/default/files/other_files/LASI_W1_Elderly_India.pdf) · [Springer 2021](https://link.springer.com/article/10.1007/s12126-021-09413-1)
- [PMC6841015](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6841015/) · [PMC7174753](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7174753/)
- [Springer 2025 (WhatsApp)](https://link.springer.com/article/10.1007/s44192-025-00277-4) · [IDEAS/RePEc 2025](https://ideas.repec.org/a/bcp/journl/v9y2025issue-5p6484-6494.html) · [PMC8938771](https://pmc.ncbi.nlm.nih.gov/articles/PMC8938771)
- [PMC4017179](https://pmc.ncbi.nlm.nih.gov/articles/PMC4017179) · [PMC3562966](https://pmc.ncbi.nlm.nih.gov/articles/PMC3562966) · [PMC4963665](https://pmc.ncbi.nlm.nih.gov/articles/PMC4963665) · [Medical Dialogues](https://medicaldialogues.in/news/health/doctors/hyderabad-doctors-associations-demand-legible-prescriptions-for-patient-safety-157350) · [Open magazine](https://openthemagazine.com/feature/a-doctors-malady) · [NMJI](https://nmji.in/whats-wrong-with-doctors-handwriting/)
- [TextMyPill](https://textmypill.pages.dev/) · [TextMyPill review](https://www.gappsy.com/tools/textmypill/) · [Indie Hackers](https://www.indiehackers.com/product/textmypill) · [Hi Mom Hi Dad](https://www.producthunt.com/posts/hi-mom-hi-dad) · [SecureMitra](https://apps.apple.com/in/app/securemitra/id6753800360) · [MediScan](https://mediscanprescription.netlify.app/) · [Ai Prescription Saathi](https://www.producthunt.com/posts/1006850) · [NanaGPT](https://devpost.com/software/nanagpt) · [NITI Aayog](https://frontiertech.niti.gov.in/story/facilitating-aging-with-grace-how-a-tech-platform-is-supporting-senior-citizens-in-indian-cities/)
- [Meta WhatsApp pricing](https://developers.facebook.com/docs/whatsapp/pricing) · [MyOperator](https://myoperator.com/blog/whatsapp-business-api-pricing-india-2026) · [AiSensy](https://m.aisensy.com/blog/whatsapp-per-message-pricing-update-effective-january-1-2026/)
