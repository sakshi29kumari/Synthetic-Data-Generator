import React from 'react';

/**
 * StatusCard Component
 * Displays the current status of backend connectivity, dataset creation progress, and errors.
 * 
 * Props:
 * - isConnected: boolean representing backend connectivity
 * - generationStatus: 'idle' | 'generating' | 'success' | 'failed'
 * - batchId: string representing the current batch UUID
 * - totalRecords: number representing total records requested or generated
 * - errorMessage: string containing error details (if any)
 * - successMessage: string containing success details (if any)
 */
export default function StatusCard({
  isConnected,
  generationStatus,
  batchId,
  totalRecords,
  errorMessage,
  successMessage
}) {
  const getStatusBadge = () => {
    switch (generationStatus) {
      case 'generating':
        return <span className="badge" style={{ backgroundColor: 'var(--primary-glow)', color: 'var(--primary-light)' }}>Generating</span>;
      case 'success':
        return <span className="badge badge-success">Success</span>;
      case 'failed':
        return <span className="badge badge-danger">Failed</span>;
      default:
        return <span className="badge" style={{ backgroundColor: '#f1f5f9', color: 'var(--text-secondary)' }}>Idle</span>;
    }
  };

  return (
    <div className="card" style={{ height: '100%' }}>
      <h3 className="card-title">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M19 3H5C3.9 3 3 3.9 3 5V19C3 20.1 3.9 21 5 21H19C20.1 21 21 20.1 21 19V5C21 3.9 20.1 3 19 3ZM19 19H5V5H19V19ZM12 6C9.79 6 8 7.79 8 10C8 11.29 8.62 12.43 9.58 13.15L8.16 17H9.91L10.64 15H13.36L14.09 17H15.84L14.42 13.15C15.38 12.43 16 11.29 16 10C16 7.79 14.21 6 12 6ZM12 13.5C10.07 13.5 8.5 11.93 8.5 10C8.5 8.07 10.07 6.5 12 6.5C13.93 6.5 15.5 8.07 15.5 10C15.5 11.93 13.93 13.5 12 13.5Z" fill="var(--primary)"/>
        </svg>
        Status & Logs
      </h3>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {/* Connection Status */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontWeight: 500, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>Backend Connection</span>
          {isConnected ? (
            <span className="badge badge-success" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
              <span style={{ width: '6px', height: '6px', backgroundColor: 'var(--success)', borderRadius: '50%' }}></span>
              Connected
            </span>
          ) : (
            <span className="badge badge-danger" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
              <span style={{ width: '6px', height: '6px', backgroundColor: 'var(--danger)', borderRadius: '50%' }}></span>
              Disconnected
            </span>
          )}
        </div>

        {/* Generation Status */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontWeight: 500, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>Generation Status</span>
          {getStatusBadge()}
        </div>

        {/* Total Records */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontWeight: 500, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>Records Generated</span>
          <span style={{ fontFamily: 'monospace', fontWeight: 600, fontSize: '1rem', color: 'var(--text-primary)' }}>
            {totalRecords || 0}
          </span>
        </div>

        {/* Batch ID */}
        <div style={{ 
          borderTop: '1px solid var(--border)',
          paddingTop: '14px',
          marginTop: '6px'
        }}>
          <span style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, color: 'var(--text-secondary)', marginBottom: '4px' }}>
            Active Batch ID
          </span>
          <span style={{ 
            display: 'block', 
            fontFamily: 'monospace', 
            fontSize: '0.85rem', 
            background: '#f8fafc', 
            padding: '8px 12px', 
            borderRadius: 'var(--radius-sm)', 
            border: '1px dashed var(--border)',
            wordBreak: 'break-all',
            color: batchId ? 'var(--text-primary)' : 'var(--text-muted)'
          }}>
            {batchId || 'No active batch generated'}
          </span>
        </div>
      </div>

      {/* Success Alert */}
      {successMessage && (
        <div className="alert alert-success">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style={{ flexShrink: 0, marginTop: '2px' }}>
            <path d="M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM10 17L5 12L6.41 10.59L10 14.17L17.59 6.58L19 8L10 17Z" fill="var(--success)"/>
          </svg>
          <div>
            <strong>Generation Successful!</strong>
            <div style={{ fontSize: '0.825rem', marginTop: '2px' }}>{successMessage}</div>
          </div>
        </div>
      )}

      {/* Error Alert */}
      {errorMessage && (
        <div className="alert alert-danger">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style={{ flexShrink: 0, marginTop: '2px' }}>
            <path d="M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM13 17H11V15H13V17ZM13 13H11V7H13V13Z" fill="var(--danger)"/>
          </svg>
          <div>
            <strong>Notice</strong>
            <div style={{ fontSize: '0.825rem', marginTop: '2px' }}>{errorMessage}</div>
          </div>
        </div>
      )}
    </div>
  );
}
