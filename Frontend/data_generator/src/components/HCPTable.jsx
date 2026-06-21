import React from 'react';

/**
 * HCPTable Component
 * Renders the HCP Preview table
 * @param {Array} data - List of HCP objects
 */
export default function HCPTable({ data }) {
  if (!data || data.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-secondary)' }}>
        No HCP data preview available.
      </div>
    );
  }

  // Display only the first 10 records
  const records = data.slice(0, 10);

  return (
    <div className="table-container">
      <table className="preview-table">
        <thead>
          <tr>
            <th>HCP ID</th>
            <th>First Name</th>
            <th>Last Name</th>
            <th>Specialty</th>
            <th>Segment</th>
            <th>Region</th>
          </tr>
        </thead>
        <tbody>
          {records.map((hcp, idx) => (
            <tr key={hcp.hcp_id || idx}>
              <td style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--primary)' }}>
                {hcp.hcp_id}
              </td>
              <td>{hcp.first_name}</td>
              <td>{hcp.last_name}</td>
              <td>
                <span className="badge" style={{ backgroundColor: 'rgba(2, 132, 199, 0.08)', color: 'var(--info)' }}>
                  {hcp.specialty}
                </span>
              </td>
              <td>
                <span className="badge" style={{ backgroundColor: '#f1f5f9', color: 'var(--text-secondary)' }}>
                  {hcp.segment || 'N/A'}
                </span>
              </td>
              <td>{hcp.region}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
