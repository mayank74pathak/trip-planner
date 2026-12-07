import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import api, { getErrorMessage } from "../services/api"; // CHANGED: import the helper

function EditTrip() {
  const { id } = useParams();

  const navigate = useNavigate();

  const [form, setForm] = useState(null);

  useEffect(() => {
    async function fetchTrip() {
      try {
        const response = await api.get(`/trips/${id}`);

        const trip = response.data;

        setForm({
          destination: trip.destination,
          start_date: trip.start_date,
          end_date: trip.end_date,
          travelers: trip.travelers,
          budget: trip.budget,
        });
      } catch (error) {
        // CHANGED: show the real reason (e.g. "Trip not found"), and `error` is now used
        alert(getErrorMessage(error, "Failed to load trip"));

        navigate("/dashboard");
      }
    }

    fetchTrip();
  }, [id, navigate]);

  if (!form) {
    return <p>Loading...</p>;
  }

  function handleChange(e) {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
  }

  async function handleSubmit(e) {
    e.preventDefault();

    try {
      await api.put(`/trips/${id}`, {
        destination: form.destination,
        start_date: form.start_date,
        end_date: form.end_date,
        travelers: Number(form.travelers),
        budget: Number(form.budget),
      });

      navigate("/dashboard");
    } catch (error) {
      alert(getErrorMessage(error, "Failed to update trip")); // CHANGED: readable errors
    }
  }

  return (
    <div className="form-page">
      <div className="form-card">
        <h1>Edit Trip</h1>

        <form onSubmit={handleSubmit}>
          <label>Destination</label>

          <input
            name="destination"
            maxLength={100} // CHANGED
            value={form.destination}
            onChange={handleChange}
            required // CHANGED
          />

          <label>Start Date</label>

          <input
            type="date"
            name="start_date"
            value={form.start_date}
            onChange={handleChange}
            required // CHANGED
          />

          <label>End Date</label>

          <input
            type="date"
            name="end_date"
            min={form.start_date} // CHANGED: can't pick a date before the start
            value={form.end_date}
            onChange={handleChange}
            required // CHANGED
          />

          <label>Travelers</label>

          <input
            type="number"
            name="travelers"
            min={1}
            max={50} // CHANGED
            value={form.travelers}
            onChange={handleChange}
            required // CHANGED
          />

          <label>Budget (INR)</label>

          <input
            type="number"
            name="budget"
            min={1} // CHANGED
            step="0.01" // CHANGED
            value={form.budget}
            onChange={handleChange}
            required // CHANGED
          />

          <button type="submit">Update Trip</button>
        </form>
      </div>
    </div>
  );
}

export default EditTrip;
