import type { MedicalHistory } from "../types";

// Synthetic medical histories for the component tests.

export const EMPTY_HISTORY: MedicalHistory = {
  profile: { blood_group: null, birth_year: null, doctor_name: null, doctor_phone: null,
             hospital: null, care_notes: null },
  entries: [],
  medicines: [],
};

export const HISTORY: MedicalHistory = {
  profile: { blood_group: "B+", birth_year: 1955, doctor_name: "Dr. Example",
             doctor_phone: "0571-2400000", hospital: null, care_notes: "Hard of hearing" },
  entries: [
    { id: "c1", kind: "condition", title: "Type 2 diabetes", since: "2015", until: null, details: null },
    { id: "a1", kind: "allergy", title: "Penicillin", since: null, until: null, details: "Rash" },
    { id: "s1", kind: "surgery", title: "Cataract operation", since: "2021-03", until: "2021-03", details: "Left eye" },
    { id: "o1", kind: "past_medicine", title: "Ramipril", since: "2018", until: "2019", details: "Dry cough" },
  ],
  medicines: [
    { id: "m1", name: "Metformin", strength: "500 mg", instructions: null, active: true,
      start_date: "2026-12-01", end_date: null, taking_since: "2015-06", condition_id: "c1" },
    { id: "m2", name: "Omeprazole", strength: null, instructions: null, active: true,
      start_date: "2026-12-05", end_date: null, taking_since: null, condition_id: null },
  ],
};
