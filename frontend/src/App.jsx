import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import LoginPage from "./pages/LoginPage";
import OwnerDashboardPage from "./pages/OwnerDashboardPage";
import CollaboratorDashboardPage from "./pages/CollaboratorDashboardPage";
import ProtectedRoute from "./components/ProtectedRoute";

function HomeRedirect() {
  const { user } = useAuth();

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.role === "owner") {
    return <Navigate to="/owner" replace />;
  }

  return <Navigate to="/collaborator" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/owner"
        element={
          <ProtectedRoute allowedRoles={["owner"]}>
            <OwnerDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/collaborator"
        element={
          <ProtectedRoute allowedRoles={["collaborator"]}>
            <CollaboratorDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}