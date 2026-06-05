import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { RequirePermission } from "./components/RequirePermission";
import { AppealsPage } from "./pages/Appeals";
import { AppsPage } from "./pages/Apps";
import { AuditLogsPage } from "./pages/AuditLogs";
import { ContentDrilldownPage } from "./pages/ContentDrilldown";
import { DashboardPage } from "./pages/Dashboard";
import { QueuesPage } from "./pages/Queues";
import { UsersPage } from "./pages/Users";
import { RegistrationEventsPage } from "./pages/RegistrationEvents";
import { ReviewsPage } from "./pages/Reviews";
import { ReviewTaskPage } from "./pages/ReviewTask";
import { StandardsPage } from "./pages/Standards";
import { StrategiesPage } from "./pages/Strategies";
import { WebhookDeliveriesPage } from "./pages/WebhookDeliveries";
import { WordlistsPage } from "./pages/Wordlists";
import { ModelConfigPage } from "./pages/ModelConfig";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route
          index
          element={
            <RequirePermission flag="view_dashboard">
              <DashboardPage />
            </RequirePermission>
          }
        />
        <Route
          path="content"
          element={
            <RequirePermission flag="view_content">
              <ContentDrilldownPage />
            </RequirePermission>
          }
        />
        <Route
          path="reviews/:reviewId"
          element={
            <RequirePermission flag="manage_reviews">
              <ReviewTaskPage />
            </RequirePermission>
          }
        />
        <Route
          path="reviews"
          element={
            <RequirePermission flag="manage_reviews">
              <ReviewsPage />
            </RequirePermission>
          }
        />
        <Route
          path="appeals"
          element={
            <RequirePermission flag="manage_appeals">
              <AppealsPage />
            </RequirePermission>
          }
        />
        <Route
          path="standards"
          element={
            <RequirePermission flag="view_standards">
              <StandardsPage />
            </RequirePermission>
          }
        />
        <Route
          path="strategies"
          element={
            <RequirePermission flag="manage_strategies">
              <StrategiesPage />
            </RequirePermission>
          }
        />
        <Route
          path="wordlists"
          element={
            <RequirePermission flag="manage_strategies">
              <WordlistsPage />
            </RequirePermission>
          }
        />
        <Route
          path="apps"
          element={
            <RequirePermission flag="manage_apps">
              <AppsPage />
            </RequirePermission>
          }
        />
        <Route
          path="models"
          element={
            <RequirePermission flag="manage_apps">
              <ModelConfigPage />
            </RequirePermission>
          }
        />
        <Route
          path="users"
          element={
            <RequirePermission flag="manage_users">
              <UsersPage />
            </RequirePermission>
          }
        />
        <Route
          path="audit-logs"
          element={
            <RequirePermission flag="view_audit_logs">
              <AuditLogsPage />
            </RequirePermission>
          }
        />
        <Route
          path="queues"
          element={
            <RequirePermission flag="manage_queues">
              <QueuesPage />
            </RequirePermission>
          }
        />
        <Route
          path="webhooks"
          element={
            <RequirePermission flag="view_dashboard">
              <WebhookDeliveriesPage />
            </RequirePermission>
          }
        />
        <Route
          path="registrations"
          element={
            <RequirePermission flag="view_dashboard">
              <RegistrationEventsPage />
            </RequirePermission>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
