import { useEffect } from "react";
import { Route, Routes, useLocation } from "react-router";
import FamilyLayout from "./layouts/FamilyLayout";
import ParentLayout from "./layouts/ParentLayout";
import PublicLayout from "./layouts/PublicLayout";
import RecordLayout from "./layouts/RecordLayout";
import RequireSignIn from "./layouts/RequireSignIn";
import ChooseRolePage from "./pages/ChooseRolePage";
import AlertsPage from "./pages/family/AlertsPage";
import ChatPage from "./pages/family/ChatPage";
import OpsPage from "./pages/family/OpsPage";
import OverviewPage from "./pages/family/OverviewPage";
import PeoplePage from "./pages/family/PeoplePage";
import NewFamilyPage from "./pages/NewFamilyPage";
import NotFoundPage from "./pages/NotFoundPage";
import ParentHealthPage from "./pages/parent/ParentHealthPage";
import ParentHomePage from "./pages/parent/ParentHomePage";
import FeaturesPage from "./pages/public/FeaturesPage";
import HomePage from "./pages/public/HomePage";
import HowItWorksPage from "./pages/public/HowItWorksPage";
import SafetyPage from "./pages/public/SafetyPage";
import DoctorSheetPage from "./pages/record/DoctorSheetPage";
import HistoryPage from "./pages/record/HistoryPage";
import LabReviewPage from "./pages/record/LabReviewPage";
import LabsPage from "./pages/record/LabsPage";
import MedicinesPage from "./pages/record/MedicinesPage";
import MessagesPage from "./pages/record/MessagesPage";
import PrescriptionReviewPage from "./pages/record/PrescriptionReviewPage";
import RemediesPage from "./pages/record/RemediesPage";
import StockPage from "./pages/record/StockPage";
import TodayPage from "./pages/record/TodayPage";
import SignInPage from "./pages/SignInPage";
import StartPage from "./pages/StartPage";
import { SessionProvider } from "./session";
import { ErrorBoundary } from "./ui";

// Every page of the web app and its address. A layout is the frame around its pages: the
// menu stays while the page inside it changes. Each layout catches its pages' errors; the
// boundary here is for the layouts themselves.
export default function App() {
  const { pathname } = useLocation();
  return (
    <SessionProvider>
      <ScrollToTop />
      <ErrorBoundary at={pathname}>
        <Routes>
          {/* The public site: anyone can read it. */}
          <Route element={<PublicLayout />}>
            <Route index element={<HomePage />} />
            <Route path="features" element={<FeaturesPage />} />
            <Route path="how-it-works" element={<HowItWorksPage />} />
            <Route path="safety" element={<SafetyPage />} />
            <Route path="signin" element={<SignInPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>

          {/* From here on, only with a login. */}
          <Route element={<RequireSignIn />}>
            <Route path="start" element={<StartPage />} />
            <Route path="choose" element={<ChooseRolePage />} />
            <Route path="new-family" element={<NewFamilyPage />} />

            {/* The earner and the caregivers. */}
            <Route path="family/:familyId" element={<FamilyLayout />}>
              <Route index element={<OverviewPage />} />
              <Route path="alerts" element={<AlertsPage />} />
              <Route path="chat" element={<ChatPage />} />
              <Route path="people" element={<PeoplePage />} />
              <Route path="ops" element={<OpsPage />} />

              {/* One parent's records. */}
              <Route path="parents/:parentId" element={<RecordLayout />}>
                <Route index element={<TodayPage />} />
                <Route path="medicines" element={<MedicinesPage />} />
                <Route path="medicines/prescriptions/:prescriptionId" element={<PrescriptionReviewPage />} />
                <Route path="history" element={<HistoryPage />} />
                <Route path="labs" element={<LabsPage />} />
                <Route path="labs/reports/:reportId" element={<LabReviewPage />} />
                <Route path="stock" element={<StockPage />} />
                <Route path="remedies" element={<RemediesPage />} />
                <Route path="messages" element={<MessagesPage />} />
                <Route path="doctor-sheet" element={<DoctorSheetPage />} />
              </Route>
            </Route>

            {/* The parent's own screens. */}
            <Route path="parent/:parentId" element={<ParentLayout />}>
              <Route index element={<ParentHomePage />} />
              <Route path="health" element={<ParentHealthPage />} />
            </Route>
          </Route>
        </Routes>
      </ErrorBoundary>
    </SessionProvider>
  );
}

// A new page starts at its top, like a page load would.
function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    document.documentElement.scrollTop = 0;
  }, [pathname]);
  return null;
}
