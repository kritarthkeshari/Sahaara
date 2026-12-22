import type { HomeRemedies } from "../types";

// Synthetic answers of GET /parents/{id}/remedies for the component tests.

export const NO_REMEDIES: HomeRemedies = {
  suggestions: [], see_doctor: [], no_remedies_for: [], medicines_without_rules: [],
  pages_read_on: "2026-12-22",
};

const nhs = { name: "NHS: type 2 diabetes", url: "https://www.nhs.uk/diabetes" };

export const REMEDIES: HomeRemedies = {
  suggestions: [
    { remedy: { key: "walk", icon: "🚶", title: "A 30-minute walk", how: "Brisk enough.",
                why: "The NHS advises it.", sources: [nhs] },
      helps: ["Type 2 diabetes", "High BP"], status: "good", notes: [] },
    { remedy: { key: "salt", icon: "🧂", title: "Less salt", how: "Count the pickle.",
                why: "Too much salt raises blood pressure.", sources: [nhs] },
      helps: ["High BP"], status: "good", notes: [] },
    { remedy: { key: "mulethi", icon: "🍵", title: "Mulethi", how: "Look for it on labels.",
                why: "Often taken for a cough.", sources: [nhs] },
      helps: [], status: "avoid",
      notes: [{ because: "High BP", reason: "even small amounts can do harm.",
                source: { name: "NIH: licorice root", url: "https://www.nccih.nih.gov/x" } }] },
    { remedy: { key: "karela", icon: "🥒", title: "Karela juice", how: "Never in place of a medicine.",
                why: "The evidence is limited.", sources: [nhs] },
      helps: ["Type 2 diabetes"], status: "ask",
      notes: [{ because: "Glimepiride", reason: "blood sugar could drop too low.",
                source: { name: "MSKCC: bitter melon", url: "https://www.mskcc.org/x" } }] },
    { remedy: { key: "garlic", icon: "🧄", title: "Garlic", how: "Fine in cooking.",
                why: "It may help a little.", sources: [nhs] },
      helps: ["High BP"], status: "weak", notes: [] },
  ],
  see_doctor: [{ condition: "High BP", when: "Blurred vision.", source: nhs }],
  no_remedies_for: ["Asthma"],
  medicines_without_rules: ["Omeprazole"],
  pages_read_on: "2026-12-22",
};
