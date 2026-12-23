import { Navigate, useNavigate, useParams } from "react-router";
import LabReviewScreen from "../../components/LabReviewScreen";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

// Only the earner approves what the AI read; the API refuses anyone else.
export default function LabReviewPage() {
  usePageTitle("Check the lab report");
  const { parent, isOwner, base } = useRecord();
  const { reportId } = useParams();
  const navigate = useNavigate();
  const labs = `${base}/labs`;

  if (!isOwner) return <Navigate to={labs} replace />;
  return (
    <LabReviewScreen key={reportId} reportId={reportId!} parentId={parent.id}
                     onDone={() => navigate(labs)} />
  );
}
