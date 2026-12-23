import { Pill } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../../api";
import MedicineList from "../../components/MedicineList";
import PrescriptionsPanel from "../../components/PrescriptionsPanel";
import { useRecord } from "../../layouts/RecordLayout";
import type { Medicine } from "../../types";
import { Card, ErrorNote, Loading, usePageTitle } from "../../ui";

export default function MedicinesPage() {
  const { parent, isOwner, base } = useRecord();
  usePageTitle(`Medicines: ${parent.name}`);
  const [medicines, setMedicines] = useState<Medicine[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Loaded when the page opens: an approval happens on a page of its own and comes back here.
  useEffect(() => {
    api<Medicine[]>(`/parents/${parent.id}/medicines`)
      .then(setMedicines)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the medicines"));
  }, [parent.id]);

  return (
    <div className="stack">
      <Card title="Medicines" hint="Approved by the earner. These are the ones that send reminders." icon={Pill}>
        <ErrorNote>{error}</ErrorNote>
        {medicines ? <MedicineList medicines={medicines} /> : !error && <Loading />}
      </Card>
      <PrescriptionsPanel parentId={parent.id} isOwner={isOwner}
                          reviewPath={`${base}/medicines/prescriptions`} />
    </div>
  );
}
