import { Navigate, Route, Routes } from "react-router-dom";

import { RoleGuard } from "./lib/roleGuard";
import { ConsentPage } from "./routes/public/ConsentPage";
import { IntakeChatPage } from "./routes/public/IntakeChatPage";
import { IntakeManualFormPage } from "./routes/public/IntakeManualFormPage";
import { IntakeStartPage } from "./routes/public/IntakeStartPage";
import { LandingPage } from "./routes/public/LandingPage";
import { LoginPage } from "./routes/public/LoginPage";
import { RegisterPage } from "./routes/public/RegisterPage";
import { SubmittedConfirmationPage } from "./routes/public/SubmittedConfirmationPage";
import { SummaryPage } from "./routes/public/SummaryPage";
import { DashboardLayout } from "./routes/reviewer/DashboardLayout";
import { QueuePage } from "./routes/reviewer/QueuePage";
import { ReportDetailPage } from "./routes/reviewer/ReportDetailPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route path="/intake" element={<IntakeStartPage />} />
      <Route path="/intake/manual" element={<IntakeManualFormPage />} />
      <Route path="/intake/manual/:reportId/confirmation" element={<SubmittedConfirmationPage />} />
      <Route path="/intake/:sessionId/consent" element={<ConsentPage />} />
      <Route path="/intake/:sessionId/summary" element={<SummaryPage />} />
      <Route path="/intake/:sessionId" element={<IntakeChatPage />} />

      <Route element={<RoleGuard allowedRoles={["reviewer", "admin"]} />}>
        <Route path="/reviewer" element={<DashboardLayout />}>
          <Route index element={<QueuePage />} />
          <Route path="reports/:reportId" element={<ReportDetailPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
