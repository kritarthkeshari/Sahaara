import { Navigate, useNavigate, useParams } from "react-router";
import ReviewScreen from "../../components/ReviewScreen";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

// Only the earner approves what the AI read; the API refuses anyone else.
export default function PrescriptionReviewPage() {
  usePageTitle("Check the prescription");
  const { parent, isOwner, base } = useRecord();
  const { prescriptionId } = useParams();
  const navigate = useNavigate();
  const medicines = `${base}/medicines`;

  if (!isOwner) return <Navigate to={medicines} replace />;
  return (
    <ReviewScreen key={prescriptionId} prescriptionId={prescriptionId!} parentId={parent.id}
                  onDone={() => navigate(medicines)} />
  );
}
