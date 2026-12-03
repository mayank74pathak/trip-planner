import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { getErrorMessage, saveTokens } from "../services/api";

function Login() {
  const navigate = useNavigate();

  const [form, setForm] = useState({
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
      const response = await api.post("/auth/login", form);

      saveTokens(response.data);

      navigate("/dashboard");
    } catch (error) {
      setError(getErrorMessage(error, "Failed to create trip"));
    }
  }

  return (
    <div className="auth-container">
      <div className="auth-card">
        <h1>Trip Planner</h1>

        <h2>Login</h2>

        {error && <p className="error">{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            type="email"
            name="email"
            placeholder="Email"
            value={form.email}
            onChange={handleChange}
            required
          />

          <input
            type="password"
            name="password"
            placeholder="Password"
            value={form.password}
            onChange={handleChange}
            required
          />

          <button type="submit">Login</button>
        </form>

        <p>
          Don't have an account? <Link to="/register">Register</Link>
        </p>
      </div>
    </div>
  );
}

export default Login;
