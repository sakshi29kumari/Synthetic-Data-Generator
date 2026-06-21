import React, { useState } from 'react';

/**
 * Helper to format a Date object as YYYY-MM-DD in local time
 */
const formatLocalDate = (date) => {
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const dd = String(date.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
};

export default function GenerationForm({ onSubmit, isGenerating, isConnected }) {
  // Setup defaults
  const today = new Date();
  const thirtyDaysAgo = new Date();
  thirtyDaysAgo.setDate(today.getDate() - 30);

  const [hcpCount, setHcpCount] = useState(100);
  const [rxCount, setRxCount] = useState(100);
  const [repCount, setRepCount] = useState(100);
  const [region, setRegion] = useState('Northeast');
  const [therapeuticArea, setTherapeuticArea] = useState('Oncology');
  const [startDate, setStartDate] = useState(formatLocalDate(thirtyDaysAgo));
  const [endDate, setEndDate] = useState(formatLocalDate(today));

  const handleSubmit = (e) => {
    e.preventDefault();
    if (isGenerating) return;

    // Validate inputs
    if (hcpCount <= 0 || rxCount <= 0 || repCount <= 0) {
      alert('Counts must be positive numbers');
      return;
    }

    if (new Date(startDate) > new Date(endDate)) {
      alert('Start Date cannot be after End Date');
      return;
    }

    onSubmit({
      datasets: ['hcp', 'rx', 'rep_activity'],
      counts: {
        hcp: parseInt(hcpCount, 10),
        rx: parseInt(rxCount, 10),
        rep_activity: parseInt(repCount, 10),
      },
      region,
      therapeutic_area: therapeuticArea,
      date_range: {
        start: startDate,
        end: endDate,
      },
    });
  };

  return (
    <div className="card">
      <h3 className="card-title">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M19.14 12.94C19.18 12.63 19.2 12.32 19.2 12C19.2 11.68 19.18 11.37 19.14 11.06L21.42 9.28C21.63 9.12 21.69 8.82 21.55 8.58L19.4 4.85C19.26 4.6 18.96 4.5 18.72 4.6L16.03 5.68C15.47 5.25 14.86 4.89 14.2 4.62L13.8 1.76C13.76 1.5 13.53 1.3 13.26 1.3H8.97C8.7 1.3 8.48 1.5 8.44 1.76L8.04 4.62C7.38 4.89 6.77 5.25 6.21 5.68L3.52 4.6C3.28 4.5 2.98 4.6 2.84 4.85L0.69 8.58C0.55 8.82 0.61 9.12 0.82 9.28L3.1 11.06C3.06 11.37 3.04 11.68 3.04 12C3.04 12.32 3.06 12.63 3.1 12.94L0.82 14.72C0.61 14.88 0.55 15.18 0.69 15.42L2.84 19.15C2.98 19.4 3.28 19.5 3.52 19.4L6.21 18.32C6.77 18.75 7.38 19.11 8.04 19.38L8.44 22.24C8.48 22.5 8.7 22.7 8.97 22.7H13.26C13.53 22.7 13.76 22.5 13.8 22.24L14.2 19.38C14.86 19.11 15.47 18.75 16.03 18.32L18.72 19.4C18.96 19.5 19.26 19.4 19.4 19.15L21.55 15.42C21.69 15.18 21.63 14.88 21.42 14.72L19.14 12.94ZM12.12 15.5C10.19 15.5 8.62 13.93 8.62 12C8.62 10.07 10.19 8.5 12.12 8.5C14.05 8.5 15.62 10.07 15.62 12C15.62 13.93 14.05 15.5 12.12 15.5Z" fill="var(--primary)"/>
        </svg>
        Dataset Configuration
      </h3>

      <form onSubmit={handleSubmit}>
        {/* Row 1: Counts */}
        <h4 style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', marginBottom: '12px', borderBottom: '1px solid #f1f5f9', paddingBottom: '6px' }}>
          Dataset Counts
        </h4>
        <div className="form-row-3" style={{ display: 'grid', gap: '16px', marginBottom: '20px' }}>
          <div className="form-group">
            <label htmlFor="hcp-count">HCP Count</label>
            <input
              id="hcp-count"
              type="number"
              min="1"
              value={hcpCount}
              onChange={(e) => setHcpCount(e.target.value)}
              disabled={isGenerating}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="rx-count">RX Count</label>
            <input
              id="rx-count"
              type="number"
              min="1"
              value={rxCount}
              onChange={(e) => setRxCount(e.target.value)}
              disabled={isGenerating}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="rep-count">Rep Activity Count</label>
            <input
              id="rep-count"
              type="number"
              min="1"
              value={repCount}
              onChange={(e) => setRepCount(e.target.value)}
              disabled={isGenerating}
              required
            />
          </div>
        </div>

        {/* Row 2: Selections */}
        <h4 style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', marginBottom: '12px', borderBottom: '1px solid #f1f5f9', paddingBottom: '6px' }}>
          Categorical Settings
        </h4>
        <div className="form-row" style={{ marginBottom: '20px' }}>
          <div className="form-group">
            <label htmlFor="region-select">Region</label>
            <select
              id="region-select"
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              disabled={isGenerating}
            >
              <option value="Northeast">Northeast</option>
              <option value="Southeast">Southeast</option>
              <option value="Midwest">Midwest</option>
              <option value="West">West</option>
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="ta-select">Therapeutic Area</label>
            <select
              id="ta-select"
              value={therapeuticArea}
              onChange={(e) => setTherapeuticArea(e.target.value)}
              disabled={isGenerating}
            >
              <option value="Oncology">Oncology</option>
              <option value="Cardiology">Cardiology</option>
              <option value="Neurology">Neurology</option>
              <option value="Endocrinology">Endocrinology</option>
              <option value="Primary Care">Primary Care</option>
              <option value="Rheumatology">Rheumatology</option>
            </select>
          </div>
        </div>

        {/* Row 3: Date Range */}
        <h4 style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', marginBottom: '12px', borderBottom: '1px solid #f1f5f9', paddingBottom: '6px' }}>
          Simulation Timeline
        </h4>
        <div className="form-row" style={{ marginBottom: '28px' }}>
          <div className="form-group">
            <label htmlFor="start-date">Start Date</label>
            <input
              id="start-date"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              disabled={isGenerating}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="end-date">End Date</label>
            <input
              id="end-date"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              disabled={isGenerating}
              required
            />
          </div>
        </div>

        {/* Submit Action */}
        <button
          type="submit"
          className="btn btn-primary"
          disabled={isGenerating || !isConnected}
        >
          {isGenerating ? (
            <>
              <div className="spinner"></div>
              Generating synthetic pharma datasets...
            </>
          ) : (
            <>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM11 16H13V18H11V16ZM11 6H13V14H11V6Z" fill="none"/>
                <path d="M12 6V14M12 16.01L12.01 16M19 12C19 15.866 15.866 19 12 19C8.13401 19 5 15.866 5 12C5 8.13401 8.13401 5 12 5C15.866 5 19 8.13401 19 12Z" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
              Generate Synthetic Data
            </>
          )}
        </button>
      </form>
    </div>
  );
}
