import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import api, { getErrorMessage } from "../services/api"; // CHANGED: import the helper

function Register() {
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
  });

  const [error, setError] = useState("");

  function handleChange(e) {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
  }

  async function handleSubmit(e) {
    e.preventDefault();

    setError("");

    try {
      await api.post("/auth/register", form);

      navigate("/login");
    } catch (error) {
      setError(getErrorMessage(error, "Registration failed")); // CHANGED: always a string
    }
  }

  return (
    <div className="auth-container">
      <div className="auth-card">
        <h1>Trip Planner</h1>

        <h2>Create Account</h2>

        {error && <p className="error">{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            type="text"
            name="name"
            placeholder="Name"
            maxLength={100} // CHANGED: matches the database column
            autoComplete="name" // CHANGED: lets the browser autofill
            value={form.name}
            onChange={handleChange}
            required
          />

          <input
            type="email"
            name="email"
            placeholder="Email"
            autoComplete="email" // CHANGED
            value={form.email}
            onChange={handleChange}
            required
          />

          <input
            type="password"
            name="password"
            placeholder="Password (at least 8 characters)" // CHANGED: tell users the rule
            minLength={8} // CHANGED: same rule as the backend
            maxLength={128} // CHANGED
            autoComplete="new-password" // CHANGED: browser offers a strong password
            value={form.password}
            onChange={handleChange}
            required
          />

          <button type="submit">Register</button>
        </form>

        <p>
          Already have an account? <Link to="/login">Login</Link>
        </p>
      </div>
    </div>
  );
}

export default Register;
