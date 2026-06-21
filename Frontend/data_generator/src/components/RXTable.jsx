import React from 'react';

/**
 * RXTable Component
 * Renders the RX Preview table
 * @param {Array} data - List of RX objects
 */
export default function RXTable({ data }) {
  if (!data || data.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-secondary)' }}>
        No RX data preview available.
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
            <th>RX ID</th>
            <th>HCP ID</th>
            <th>Product</th>
            <th>Period</th>
            <th>TRx</th>
            <th>NRx</th>
          </tr>
        </thead>
        <tbody>
          {records.map((rx, idx) => (
            <tr key={rx.rx_id || idx}>
              <td style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--primary)' }}>
                {rx.rx_id}
              </td>
              <td style={{ fontFamily: 'monospace', color: 'var(--text-secondary)' }}>
                {rx.hcp_id}
              </td>
              <td>
                <span className="badge" style={{ backgroundColor: 'rgba(13, 148, 136, 0.08)', color: 'var(--accent)' }}>
                  {rx.product}
                </span>
              </td>
              <td>{rx.period}</td>
              <td style={{ fontWeight: 600 }}>{rx.trx}</td>
              <td style={{ color: 'var(--text-secondary)' }}>{rx.nrx}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
