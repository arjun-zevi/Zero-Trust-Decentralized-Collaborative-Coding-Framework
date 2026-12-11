import { useNavigate } from "react-router-dom";
import OwnerWorkspace from "../components/OwnerWorkspace";
import { useAuth } from "../context/AuthContext";

export default function OwnerDashboardPage() {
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
          <p className="eyebrow">Owner workspace</p>
          <h1>Owner Dashboard</h1>
          <p>Welcome {user?.name || "Owner"}. Create projects, connect collaborators, and share abstracted code.</p>
        </div>
        <button type="button" className="button-secondary" onClick={handleLogout}>Logout</button>
      </header>

      <OwnerWorkspace />
    </main>
  );
}
