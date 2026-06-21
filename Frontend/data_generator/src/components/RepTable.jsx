import React from 'react';

/**
 * RepTable Component
 * Renders the Rep Activity Preview table
 * @param {Array} data - List of Rep Activity objects
 */
export default function RepTable({ data }) {
  if (!data || data.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-secondary)' }}>
        No Rep Activity data preview available.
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
            <th>Call ID</th>
            <th>Rep ID</th>
            <th>HCP ID</th>
            <th>Channel</th>
            <th>Product</th>
            <th>Duration</th>
          </tr>
        </thead>
        <tbody>
          {records.map((call, idx) => (
            <tr key={call.call_id || idx}>
              <td style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--primary)' }}>
                {call.call_id}
              </td>
              <td style={{ fontFamily: 'monospace', color: 'var(--text-secondary)' }}>
                {call.rep_id}
              </td>
              <td style={{ fontFamily: 'monospace', color: 'var(--text-secondary)' }}>
                {call.hcp_id}
              </td>
              <td>
                <span className="badge" style={{ 
                  backgroundColor: call.channel?.toLowerCase() === 'in-person' ? 'rgba(16, 185, 129, 0.08)' : 'rgba(59, 130, 246, 0.08)', 
                  color: call.channel?.toLowerCase() === 'in-person' ? 'var(--success)' : 'var(--primary-light)' 
                }}>
                  {call.channel}
                </span>
              </td>
              <td>{call.product}</td>
              <td>
                {call.duration_min !== undefined ? `${call.duration_min} mins` : `${call.duration || 'N/A'}`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
