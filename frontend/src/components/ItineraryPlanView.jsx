// Shows a structured itinerary (the JSON "plan" from the backend) as day cards.

const TIME_LABELS = {
  morning: "🌅 Morning",
  afternoon: "☀️ Afternoon",
  evening: "🌙 Evening",
};

function formatInr(amount) {
  const value = Number(amount);

  if (!Number.isFinite(value)) return "—";

  return `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

function formatDayDate(dateString) {
  const date = new Date(`${dateString}T00:00:00`);

  if (Number.isNaN(date.getTime())) return dateString;

  return date.toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

function ItineraryPlanView({ plan, budget }) {
  const total = Number(plan.estimated_total_cost_inr);
  // Over budget if the AI says so (fits_budget), or if the total is above the budget.
  // Older plans have no fits_budget, so they only use the second test.
  const overBudget =
    plan.fits_budget === false ||
    (Number.isFinite(Number(budget)) && total > Number(budget));

  return (
    <div className="plan">
      <p className="plan-summary">{plan.summary}</p>

      <div className="plan-days">
        {plan.days.map((day) => (
          <article className="day-card" key={day.day_number}>
            <header className="day-card-header">
              <div>
                <span className="day-number">Day {day.day_number}</span>
                <h3>{day.theme}</h3>
              </div>
              <span className="day-date">{formatDayDate(day.date)}</span>
            </header>

            <ul className="activity-list">
              {day.activities.map((activity, index) => (
                <li className="activity" key={index}>
                  <span className="activity-time">
                    {TIME_LABELS[activity.time_of_day] ?? activity.time_of_day}
                  </span>
                  <div className="activity-body">
                    <strong>{activity.title}</strong>
                    <span className="activity-place">📍 {activity.place}</span>
                    <p>{activity.description}</p>
                  </div>
                  <span className="activity-cost">
                    {formatInr(activity.estimated_cost_inr)}
                  </span>
                </li>
              ))}
            </ul>

            <footer className="day-card-footer">
              {/* Older plans don't have these two fields, so only show them when present */}
              {day.accommodation_cost_inr != null && (
                <span>🏨 Stay: {formatInr(day.accommodation_cost_inr)}</span>
              )}
              {day.transport_cost_inr != null && (
                <span>
                  🚕 Getting around: {formatInr(day.transport_cost_inr)}
                </span>
              )}
              <span>
                Day total:{" "}
                <strong>{formatInr(day.estimated_day_cost_inr)}</strong>
              </span>
            </footer>
          </article>
        ))}
      </div>

      <section className={`plan-budget ${overBudget ? "over" : ""}`}>
        <div>
          <span className="detail-label">Estimated total</span>
          <strong className="plan-total">{formatInr(total)}</strong>
          {Number.isFinite(Number(budget)) && (
            <span className="plan-budget-of">
              {" "}
              of {formatInr(budget)} budget
            </span>
          )}
        </div>
        {overBudget && (
          <p className="plan-warning">
            ⚠️ This plan costs more than your budget. Read the notes below
            before booking.
          </p>
        )}
        <p>{plan.budget_notes}</p>
      </section>

      {plan.tips.length > 0 && (
        <section className="plan-tips">
          <h3>Travel tips</h3>
          <ul>
            {plan.tips.map((tip, index) => (
              <li key={index}>{tip}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

export default ItineraryPlanView;
