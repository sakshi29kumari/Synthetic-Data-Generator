import React from 'react';

/**
 * Reusable Loader Component
 * @param {string} message - Pulsating text displayed under the spinner
 */
export default function Loader({ message = 'Loading...' }) {
  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '40px 20px',
      textAlign: 'center'
    }}>
      <div className="spinner spinner-primary"></div>
      <p className="pulse" style={{
        marginTop: '12px',
        color: 'var(--text-secondary)',
        fontWeight: 500,
        fontSize: '0.95rem'
      }}>
        {message}
      </p>
    </div>
  );
}
