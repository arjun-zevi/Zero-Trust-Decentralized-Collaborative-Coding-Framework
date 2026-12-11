import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { login, register } from "../services/api";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const navigate = useNavigate();
  const { saveAuth } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "collaborator"
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const title = useMemo(
    () => (mode === "login" ? "Sign in to collaborate" : "Create your account"),
    [mode]
  );

  function updateField(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");

    try {
      const payload =
        mode === "login"
          ? { email: form.email, password: form.password }
          : {
              name: form.name,
              email: form.email,
              password: form.password,
              role: form.role
            };

      const response = mode === "login" ? await login(payload) : await register(payload);
      saveAuth(response.token, response.user);

      const nextPath = response.user.role === "owner" ? "/owner" : "/collaborator";
      navigate(nextPath, { replace: true });
    } catch (requestError) {
      setError(requestError?.response?.data?.message || requestError.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <p className="eyebrow">Zero-trust collaborative coding</p>
        <h1>TrustFlow</h1>
        <p className="auth-subtitle">{title}</p>

        <div className="mode-toggle">
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => setMode("login")}
          >
            Login
          </button>
          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => setMode("register")}
          >
            Register
          </button>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          {mode === "register" ? (
            <label>
              Name
              <input
                value={form.name}
                onChange={(event) => updateField("name", event.target.value)}
                required
              />
            </label>
          ) : null}

          <label>
            Email
            <input
              type="email"
              value={form.email}
              onChange={(event) => updateField("email", event.target.value)}
              required
            />
          </label>

          <label>
            Password
            <input
              type="password"
              value={form.password}
              onChange={(event) => updateField("password", event.target.value)}
              required
            />
          </label>

          {mode === "register" ? (
            <label>
              Role
              <select value={form.role} onChange={(event) => updateField("role", event.target.value)}>
                <option value="owner">Owner</option>
                <option value="collaborator">Collaborator</option>
              </select>
            </label>
          ) : null}

          <button type="submit" className="button-primary" disabled={loading}>
            {loading ? "Please wait..." : mode === "login" ? "Login" : "Register"}
          </button>
        </form>

        {error ? <p className="status error">{error}</p> : null}
      </section>
    </main>
  );
}
