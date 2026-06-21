import React from 'react';

/**
 * DownloadSection Component
 * Provides action buttons for downloading the active batch data
 */
export default function DownloadSection({ batchId, onDownload, isGenerating }) {
  const isDisabled = !batchId || isGenerating;

  return (
    <div className="card">
      <h3 className="card-title">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4C9.11 4 6.6 5.64 5.35 8.04C2.34 8.36 0 10.91 0 14C0 17.31 2.69 20 6 20H19C21.76 20 24 17.76 24 15C24 12.36 21.95 10.22 19.35 10.04ZM19 18H6C3.79 18 2 16.21 2 14C2 11.95 3.53 10.24 5.56 10.03L6.63 9.92L7.13 8.97C8.08 7.14 9.94 6 12 6C14.89 6 17.39 8.01 17.85 10.82L18.06 12.12L19.37 12.21C20.89 12.31 22 13.54 22 15C22 16.65 20.65 18 19 18ZM17 13H14V9H10V13H7L12 18L17 13Z" fill="var(--primary)"/>
        </svg>
        Export Options
      </h3>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
          Once datasets are successfully compiled, they can be exported to your system as a structured CSV format.
        </p>

        <button
          onClick={onDownload}
          className="btn btn-primary"
          disabled={isDisabled}
          style={{
            background: isDisabled 
              ? 'var(--text-muted)' 
              : 'linear-gradient(135deg, var(--accent) 0%, var(--accent-light) 100%)',
            boxShadow: isDisabled ? 'none' : '0 4px 12px rgba(13, 148, 136, 0.15)',
          }}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M5 20H19V18H5V20ZM19 9H15V3H9V9H5L12 16L19 9Z" fill="white"/>
          </svg>
          Download CSV
        </button>

        {!batchId && (
          <span style={{ 
            fontSize: '0.75rem', 
            color: 'var(--text-muted)', 
            textAlign: 'center', 
            display: 'block',
            marginTop: '4px'
          }}>
            * Please configure and generate a dataset first to enable download.
          </span>
        )}
      </div>
    </div>
  );
}
