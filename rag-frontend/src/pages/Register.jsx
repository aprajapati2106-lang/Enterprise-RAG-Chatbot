import { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../AuthContext";

const EMPTY = { first_name: "", last_name: "", username: "", email: "", password: "" };

export default function Register() {
  const { user, register } = useAuth();
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/documents" replace />;

  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(form);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={handleSubmit}>
      <h2>Register</h2>
      <input name="first_name" placeholder="First name" value={form.first_name} onChange={change} required />
      <input name="last_name" placeholder="Last name" value={form.last_name} onChange={change} required />
      <input name="username" placeholder="Username (3+ character)" minLength={3} value={form.username} onChange={change} required />
      <input name="email" type="email" placeholder="Email" value={form.email} onChange={change} required />
      <input name="password" type="password" placeholder="Password (8+ character)" minLength={8} value={form.password} onChange={change} required />
      {error && <p className="error">{error}</p>}
      <button disabled={busy}>{busy ? "Creating..." : "Create account"}</button>
      <p>Already have an account? <Link to="/login">Login</Link></p>
    </form>
  );
}