import { useNavigate } from "react-router-dom";
import CollaboratorWorkspace from "../components/CollaboratorWorkspace";
import { useAuth } from "../context/AuthContext";

export default function CollaboratorDashboardPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  return (
    <main className="page">
      <header className="topbar">
        <div className="topbar-copy">
          <p className="eyebrow">Collaborator workspace</p>
          <h1>Collaborator Dashboard</h1>
          <p>Welcome {user?.name || "Collaborator"}. Select your project, edit the shared code, and upload updates.</p>
        </div>
        <button type="button" className="button-secondary" onClick={handleLogout}>Logout</button>
      </header>

      <CollaboratorWorkspace />
    </main>
  );
}
