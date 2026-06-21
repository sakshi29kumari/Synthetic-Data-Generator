import React, { useState } from 'react';
import HCPTable from './HCPTable';
import RXTable from './RXTable';
import RepTable from './RepTable';
import Loader from './Loader';

/**
 * PreviewSection Component
 * Dynamically switches between standard pharma datasets or a dynamic table preview.
 */
export default function PreviewSection({ hcpData, rxData, repData, customData, mode = 'standard', isGenerating }) {
  const [activeTab, setActiveTab] = useState('hcp');
  const [activeCustomTab, setActiveCustomTab] = useState('');

  const tabStyle = (tabId, isActive) => ({
    padding: '10px 20px',
    cursor: 'pointer',
    fontWeight: 600,
    fontSize: '0.9rem',
    borderRadius: 'var(--radius-sm) var(--radius-sm) 0 0',
    border: 'none',
    background: isActive ? '#ffffff' : 'transparent',
    color: isActive ? 'var(--primary)' : 'var(--text-secondary)',
    borderBottom: isActive ? '3px solid var(--primary-light)' : '3px solid transparent',
    transition: 'all var(--transition-fast)',
    outline: 'none'
  });

  const getRecordCount = (tabId) => {
    switch (tabId) {
      case 'hcp': return hcpData?.length || 0;
      case 'rx': return rxData?.length || 0;
      case 'rep': return repData?.length || 0;
      default: return 0;
    }
  };

  // Detect if customData is an array or an object (multi-table)
  const isMultiTable = customData && !Array.isArray(customData) && typeof customData === 'object';
  const customTableNames = isMultiTable ? Object.keys(customData) : [];
  const selectedCustomTab = activeCustomTab || (customTableNames.length > 0 ? customTableNames[0] : '');

  const currentTableData = isMultiTable
    ? (customData[selectedCustomTab] || [])
    : (customData || []);

  // Dynamically extract columns from custom dataset keys
  const customColumns = currentTableData.length > 0 ? Object.keys(currentTableData[0]) : [];

  return (
    <div className="card grid-full-width" style={{ marginTop: '12px' }}>
      <h3 className="card-title" style={{ marginBottom: '16px' }}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 4.5C7 4.5 2.73 7.61 1 12C2.73 16.39 7 19.5 12 19.5C17 19.5 21.27 16.39 23 12C21.27 7.61 17 4.5 12 4.5ZM12 17C9.24 17 7 14.76 7 12C7 9.24 9.24 7 12 7C14.76 7 17 9.24 17 12C17 14.76 14.76 17 12 17ZM12 9C10.34 9 9 10.34 9 12C9 13.66 10.34 15 12 15C13.66 15 15 13.66 15 12C15 10.34 13.66 9 12 9Z" fill="var(--primary)" />
        </svg>
        Data Preview
      </h3>

      {isGenerating ? (
        <div style={{ minHeight: '150px', position: 'relative' }}>
          <Loader message="Fetching generation previews..." />
        </div>
      ) : (
        <>
          {mode === 'custom' ? (
            /* Custom Dynamic Schema Table */
            <div>
              {isMultiTable && (
                <div style={{
                  display: 'flex',
                  borderBottom: '1px solid var(--border)',
                  marginBottom: '20px',
                  overflowX: 'auto',
                  gap: '4px'
                }}>
                  {customTableNames.map(tableName => (
                    <button
                      key={tableName}
                      style={tabStyle(tableName, selectedCustomTab === tableName)}
                      onClick={() => setActiveCustomTab(tableName)}
                      disabled={isGenerating}
                    >
                      {tableName.charAt(0).toUpperCase() + tableName.slice(1)} Preview ({customData[tableName]?.length || 0})
                    </button>
                  ))}
                </div>
              )}
              <div style={{
                fontWeight: 600,
                fontSize: '0.95rem',
                color: 'var(--primary)',
                borderBottom: '1px solid var(--border)',
                paddingBottom: '8px',
                marginBottom: '12px'
              }}>
                📋 Generated Custom Rows Preview ({currentTableData?.length || 0})
              </div>
              {currentTableData && currentTableData.length > 0 ? (
                <div className="table-container">
                  <table className="preview-table">
                    <thead>
                      <tr>
                        {customColumns.map(col => (
                          <th key={col}>{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {currentTableData.map((row, idx) => (
                        <tr key={idx}>
                          {customColumns.map(col => (
                            <td key={col}>
                              {row[col] !== null && row[col] !== undefined ? String(row[col]) : ''}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div style={{ color: 'var(--text-secondary)', fontStyle: 'italic', padding: '16px 0' }}>
                  No custom records generated.
                </div>
              )}
            </div>
          ) : (
            /* Standard Pharma Tabs */
            <>
              {/* Tabs list */}
              <div style={{
                display: 'flex',
                borderBottom: '1px solid var(--border)',
                marginBottom: '20px',
                overflowX: 'auto',
                gap: '4px'
              }}>
                <button
                  style={tabStyle('hcp', activeTab === 'hcp')}
                  onClick={() => setActiveTab('hcp')}
                  disabled={isGenerating}
                >
                  HCPs Preview ({getRecordCount('hcp')})
                </button>
                <button
                  style={tabStyle('rx', activeTab === 'rx')}
                  onClick={() => setActiveTab('rx')}
                  disabled={isGenerating}
                >
                  RX Transactions Preview ({getRecordCount('rx')})
                </button>
                <button
                  style={tabStyle('rep', activeTab === 'rep')}
                  onClick={() => setActiveTab('rep')}
                  disabled={isGenerating}
                >
                  Rep Activities Preview ({getRecordCount('rep')})
                </button>
              </div>

              {/* Content panel */}
              <div style={{ minHeight: '150px', position: 'relative' }}>
                {activeTab === 'hcp' && <HCPTable data={hcpData} />}
                {activeTab === 'rx' && <RXTable data={rxData} />}
                {activeTab === 'rep' && <RepTable data={repData} />}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
