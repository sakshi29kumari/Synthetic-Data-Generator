import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import GenerationForm from './components/GenerationForm';
import DynamicSchemaEditor from './components/DynamicSchemaEditor';
import StatusCard from './components/StatusCard';
import PreviewSection from './components/PreviewSection';
import DownloadSection from './components/DownloadSection';
import { generateData, getPreview, downloadCSV, getDatasets, generateDynamicData } from './api/api';
import FlatDynamicEditor from './components/FlatDynamicEditor';

export default function App() {
  const [view, setView] = useState('standard'); // 'standard' | 'custom' | 'history'
  const [mode, setMode] = useState('standard'); // API parameter: 'standard' | 'custom'
  const [isConnected, setIsConnected] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationStatus, setGenerationStatus] = useState('idle'); // 'idle' | 'generating' | 'success' | 'failed'
  
  const [batchId, setBatchId] = useState('');
  const [totalRecords, setTotalRecords] = useState(0);
  const [errorMessage, setErrorMessage] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  // Standard preview data
  const [hcpData, setHcpData] = useState([]);
  const [rxData, setRxData] = useState([]);
  const [repData, setRepData] = useState([]);

  // Custom preview data
  const [customData, setCustomData] = useState([]);

  // Generation History data
  const [datasets, setDatasets] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [selectedDataset, setSelectedDataset] = useState(null);

  // Check Backend connection status on mount and periodically
  useEffect(() => {
    const checkConnection = async () => {
      try {
        const base = import.meta.env.VITE_API_URL || '';
        const response = await fetch(`${base}/`);
        if (response.ok) {
          setIsConnected(true);
          setErrorMessage(prev => prev.includes('Backend unavailable') ? '' : prev);
        } else {
          setIsConnected(false);
        }
      } catch (err) {
        setIsConnected(false);
        setErrorMessage('Backend unavailable. Please ensure the FastAPI server is running on http://127.0.0.1:8000');
      }
    };

    checkConnection();
    const interval = setInterval(checkConnection, 10000);
    return () => clearInterval(interval);
  }, []);

  const handleGenerate = async (formData) => {
    setIsGenerating(true);
    setGenerationStatus('generating');
    setErrorMessage('');
    setSuccessMessage('');
    setHcpData([]);
    setRxData([]);
    setRepData([]);
    setCustomData([]);
    setBatchId('');
    setTotalRecords(0);

    try {
      // 1. Submit request to FastAPI
      const result = await generateData(formData);
      
      const newBatchId = result.batch_id || result.batchId;
      if (!newBatchId) {
        throw new Error('Dataset generation returned success but no Batch ID was generated.');
      }

      setBatchId(newBatchId);
      
      // Calculate total count
      let count = 0;
      if (mode === 'custom' && formData.custom_schema) {
        count = formData.custom_schema.row_count || 100;
      } else {
        count = (formData.counts?.hcp || 0) + 
                (formData.counts?.rx || 0) + 
                (formData.counts?.rep_activity || 0);
      }
      setTotalRecords(count);

      // 2. Fetch preview records
      const previewResult = await getPreview(newBatchId);
      if (previewResult.custom) {
        setCustomData(previewResult.custom);
      } else {
        setHcpData(previewResult.hcp || []);
        setRxData(previewResult.rx || []);
        setRepData(previewResult.rep_activity || []);
      }

      setGenerationStatus('success');
      setSuccessMessage(`${newBatchId}`);
    } catch (err) {
      console.error('Generation execution error:', err);
      setGenerationStatus('failed');
      
      if (err.message?.includes('Failed to fetch') || !isConnected) {
        setErrorMessage('Generation failed: The backend server went offline or is unreachable.');
      } else {
        setErrorMessage(err.message || 'Generation failed. Please verify configurations and try again.');
      }
    } finally {
      setIsGenerating(false);
    }
  };

  const handleGenerateFlatDynamic = async (schemaConfig) => {
    setIsGenerating(true);
    setGenerationStatus('generating');
    setErrorMessage('');
    setSuccessMessage('');
    setHcpData([]);
    setRxData([]);
    setRepData([]);
    setCustomData([]);
    setBatchId('');
    setTotalRecords(0);

    try {
      const result = await generateDynamicData(schemaConfig);
      if (result.status !== 'success' || !result.data) {
        throw new Error('Dataset generation failed or returned empty data.');
      }
      
      setCustomData(result.data);
      setTotalRecords(result.data.length || schemaConfig.num_records || 100);
      setBatchId('flat_dynamic_generated'); // Dummy value to trigger preview & download display
      setGenerationStatus('success');
      setSuccessMessage('Successfully generated flat dynamic dataset!');
    } catch (err) {
      console.error('Flat dynamic generation error:', err);
      setGenerationStatus('failed');
      if (err.message?.includes('Failed to fetch') || !isConnected) {
        setErrorMessage('Generation failed: The backend server went offline or is unreachable.');
      } else {
        setErrorMessage(err.message || 'Generation failed. Please verify configurations and try again.');
      }
    } finally {
      setIsGenerating(false);
    }
  };

  const handleDownload = () => {
    if (!batchId) {
      setErrorMessage('Export failed: No valid batch ID found. Please generate data first.');
      return;
    }

    if (batchId === 'flat_dynamic_generated') {
      try {
        if (!customData || customData.length === 0) {
          setErrorMessage('Export failed: No generated records found.');
          return;
        }
        // Convert JSON records to CSV
        const headers = Object.keys(customData[0]);
        const rows = customData.map(obj => 
          headers.map(header => {
            let val = obj[header];
            if (val === null || val === undefined) val = '';
            val = String(val).replace(/"/g, '""');
            if (val.includes(',') || val.includes('"') || val.includes('\n')) {
              val = `"${val}"`;
            }
            return val;
          }).join(',')
        );
        const csvContent = [headers.join(','), ...rows].join('\n');
        
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.setAttribute('href', url);
        link.setAttribute('download', 'flat_dynamic_dataset.csv');
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      } catch (err) {
        console.error('Local CSV generation failed:', err);
        setErrorMessage('Download failed. Could not generate CSV file.');
      }
      return;
    }

    try {
      downloadCSV(batchId);
    } catch (err) {
      console.error('Download trigger failed:', err);
      setErrorMessage('Download failed. Could not retrieve CSV from backend.');
    }
  };

  const fetchHistory = async () => {
    setHistoryLoading(true);
    setErrorMessage('');
    try {
      const data = await getDatasets();
      setDatasets(data);
    } catch (err) {
      console.error(err);
      setErrorMessage('Failed to fetch dataset history from database.');
    } finally {
      setHistoryLoading(false);
    }
  };

  const handleViewChange = (newView) => {
    setView(newView);
    if (newView === 'standard' || newView === 'custom') {
      setMode(newView);
    } else if (newView === 'flat_dynamic') {
      setMode('custom');
    }
    // Reset preview states to avoid visual cross-over
    setBatchId('');
    setTotalRecords(0);
    setSuccessMessage('');
    setErrorMessage('');
    setGenerationStatus('idle');
    setHcpData([]);
    setRxData([]);
    setRepData([]);
    setCustomData([]);
    setSelectedDataset(null);

    if (newView === 'history') {
      fetchHistory();
    }
  };

  const handleSelectHistoryDataset = async (dataset) => {
    setSelectedDataset(dataset);
    setIsGenerating(true);
    setMode(dataset.dataset_type);
    setBatchId(dataset.batch_id);
    setTotalRecords(dataset.record_count);
    
    // Clear old previews
    setHcpData([]);
    setRxData([]);
    setRepData([]);
    setCustomData([]);

    try {
      const previewResult = await getPreview(dataset.batch_id);
      if (previewResult.custom) {
        setCustomData(previewResult.custom);
      } else {
        setHcpData(previewResult.hcp || []);
        setRxData(previewResult.rx || []);
        setRepData(previewResult.rep_activity || []);
      }
    } catch (err) {
      console.error(err);
      setErrorMessage(`Failed to fetch preview for Batch ID ${dataset.batch_id}`);
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="dashboard-container">
      {/* Page Header */}
      <Header />

      {/* Main Layout Row */}
      <div style={{
        display: 'flex',
        flexDirection: 'row',
        gap: '24px',
        alignItems: 'flex-start',
        flexWrap: 'wrap',
        width: '100%',
        marginTop: '8px'
      }}>
        {/* Left Navigation Sidebar */}
        <aside style={{
          width: '320px',
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
          flexShrink: 0
        }}>
          <div className="sidebar-card">
            <h4 className="sidebar-section-header">
              Generation Modes
            </h4>
            
            <button 
              className={`sidebar-nav-btn ${view === 'standard' ? 'active' : ''}`}
              onClick={() => handleViewChange('standard')}
              disabled={isGenerating && view !== 'history'}
            >
              <span style={{ fontSize: '1.25rem' }}>💊</span>
              <div style={{ display: 'flex', flexDirection: 'column' }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>Standard Pharma</span>
                <span style={{ fontSize: '0.725rem', opacity: 0.85 }}>Master Nodes</span>
              </div>
            </button>

            <button 
              className={`sidebar-nav-btn ${view === 'custom' ? 'active' : ''}`}
              onClick={() => handleViewChange('custom')}
              disabled={isGenerating && view !== 'history'}
            >
              <span style={{ fontSize: '1.25rem' }}>⚙️</span>
              <div style={{ display: 'flex', flexDirection: 'column' }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>Dynamic Custom</span>
                <span style={{ fontSize: '0.725rem', opacity: 0.85 }}>Schema Nodes</span>
              </div>
            </button>

            <button 
              className={`sidebar-nav-btn ${view === 'flat_dynamic' ? 'active' : ''}`}
              onClick={() => handleViewChange('flat_dynamic')}
              disabled={isGenerating && view !== 'history'}
            >
              <span style={{ fontSize: '1.25rem' }}>⚡</span>
              <div style={{ display: 'flex', flexDirection: 'column' }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>Flat Dynamic</span>
                <span style={{ fontSize: '0.725rem', opacity: 0.85 }}>Quick Table Generator</span>
              </div>
            </button>

            <h4 className="sidebar-section-header" style={{ marginTop: '12px' }}>
              Storage & History
            </h4>

            <button 
              className={`sidebar-nav-btn ${view === 'history' ? 'active' : ''}`}
              onClick={() => handleViewChange('history')}
              disabled={isGenerating && view !== 'history'}
            >
              <span style={{ fontSize: '1.25rem' }}>🕒</span>
              <div style={{ display: 'flex', flexDirection: 'column' }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>Previous Datasets</span>
                <span style={{ fontSize: '0.725rem', opacity: 0.85 }}>Generated Runs</span>
              </div>
            </button>
          </div>
        </aside>

        {/* Right Main workspace panel */}
        <main style={{
          flex: '1 1 0',
          minWidth: '320px',
          display: 'flex',
          flexDirection: 'column',
          gap: '24px'
        }}>
          {view === 'standard' && (
            <>
              {/* Form & Status Logs Container */}
              <div className="form-status-grid">
                <GenerationForm 
                  onSubmit={handleGenerate} 
                  isGenerating={isGenerating} 
                  isConnected={isConnected} 
                />
                
                <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                  <StatusCard 
                    isConnected={isConnected}
                    generationStatus={generationStatus}
                    batchId={batchId}
                    totalRecords={totalRecords}
                    errorMessage={errorMessage}
                    successMessage={successMessage}
                  />
                </div>
              </div>

              {/* Data Preview */}
              {(batchId || isGenerating) && (
                <PreviewSection 
                  hcpData={hcpData} 
                  rxData={rxData} 
                  repData={repData} 
                  customData={customData}
                  mode={mode}
                  isGenerating={isGenerating} 
                />
              )}

              {/* Download Option - Always below the preview table */}
              {batchId && (
                <DownloadSection 
                  batchId={batchId} 
                  onDownload={handleDownload} 
                  isGenerating={isGenerating} 
                />
              )}
            </>
          )}

          {view === 'custom' && (
            <>
              {/* Form & Status Logs Container */}
              <div className="form-status-grid">
                <DynamicSchemaEditor 
                  onGenerate={handleGenerate}
                  isGenerating={isGenerating}
                  isConnected={isConnected}
                />
                
                <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                  <StatusCard 
                    isConnected={isConnected}
                    generationStatus={generationStatus}
                    batchId={batchId}
                    totalRecords={totalRecords}
                    errorMessage={errorMessage}
                    successMessage={successMessage}
                  />
                </div>
              </div>

              {/* Data Preview */}
              {(batchId || isGenerating) && (
                <PreviewSection 
                  hcpData={hcpData} 
                  rxData={rxData} 
                  repData={repData} 
                  customData={customData}
                  mode={mode}
                  isGenerating={isGenerating} 
                />
              )}

              {/* Download Option - Always below the preview table */}
              {batchId && (
                <DownloadSection 
                  batchId={batchId} 
                  onDownload={handleDownload} 
                  isGenerating={isGenerating} 
                />
              )}
            </>
          )}

          {view === 'flat_dynamic' && (
            <>
              {/* Form & Status Logs Container */}
              <div className="form-status-grid">
                <FlatDynamicEditor 
                  onGenerate={handleGenerateFlatDynamic}
                  isGenerating={isGenerating}
                  isConnected={isConnected}
                />
                
                <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                  <StatusCard 
                    isConnected={isConnected}
                    generationStatus={generationStatus}
                    batchId={batchId}
                    totalRecords={totalRecords}
                    errorMessage={errorMessage}
                    successMessage={successMessage}
                  />
                </div>
              </div>

              {/* Data Preview */}
              {(batchId || isGenerating) && (
                <PreviewSection 
                  hcpData={hcpData} 
                  rxData={rxData} 
                  repData={repData} 
                  customData={customData}
                  mode={mode}
                  isGenerating={isGenerating} 
                />
              )}

              {/* Download Option - Always below the preview table */}
              {batchId && (
                <DownloadSection 
                  batchId={batchId} 
                  onDownload={handleDownload} 
                  isGenerating={isGenerating} 
                />
              )}
            </>
          )}

          {view === 'history' && (
            <>
              {/* History List card */}
              <div className="card">
                <h3 className="card-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                      <path d="M13 3C8.03 3 4 7.03 4 12H1L4.89 15.89L4.96 16.03L9 12H6C6 8.13 9.13 5 13 5C16.87 5 20 8.13 20 12C20 15.87 16.87 19 13 19C11.07 19 9.32 18.22 8.06 16.94L6.64 18.36C8.27 19.99 10.51 21 13 21C17.97 21 22 16.97 22 12C22 7.03 17.97 3 13 3ZM12 8V13L16.28 15.54L17 14.33L13.5 12.25V8H12Z" fill="var(--primary)"/>
                    </svg>
                    Generated Datasets History
                  </span>
                  <button 
                    onClick={fetchHistory}
                    disabled={historyLoading}
                    className="btn btn-secondary"
                    style={{ width: 'auto', padding: '6px 12px', fontSize: '0.85rem' }}
                  >
                    🔄 Refresh
                  </button>
                </h3>

                {historyLoading ? (
                  <div style={{ textAlign: 'center', padding: '48px 0' }}>
                    <div className="spinner spinner-primary"></div>
                    <p style={{ color: 'var(--text-secondary)', marginTop: '12px', fontWeight: 500 }}>Loading dataset records...</p>
                  </div>
                ) : datasets.length === 0 ? (
                  <div style={{ textAlign: 'center', padding: '48px 0', color: 'var(--text-secondary)' }}>
                    <div style={{ fontSize: '2rem', marginBottom: '8px' }}>📂</div>
                    <p style={{ fontStyle: 'italic', fontWeight: 500 }}>No previously generated datasets found.</p>
                    <p style={{ fontSize: '0.825rem', marginTop: '6px', color: 'var(--text-muted)' }}>Generate standard or custom datasets first.</p>
                  </div>
                ) : (
                  <div className="table-container">
                    <table className="preview-table">
                      <thead>
                        <tr>
                          <th>Dataset Name</th>
                          <th>Type</th>
                          <th>Record Count</th>
                          <th>Date Generated</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {datasets.map((dataset) => (
                          <tr 
                            key={dataset.batch_id} 
                            onClick={() => handleSelectHistoryDataset(dataset)}
                            style={{ 
                              cursor: 'pointer',
                              background: selectedDataset?.batch_id === dataset.batch_id ? '#eff6ff' : 'transparent',
                              transition: 'background 0.2s'
                            }}
                          >
                            <td style={{ fontWeight: 600, color: 'var(--primary)' }}>
                              {dataset.dataset_name}
                            </td>
                            <td>
                              <span className={`badge ${dataset.dataset_type === 'custom' ? 'badge-success' : 'badge-info'}`} style={{
                                textTransform: 'capitalize',
                                backgroundColor: dataset.dataset_type === 'custom' ? 'var(--success-glow)' : 'rgba(2, 132, 199, 0.1)',
                                color: dataset.dataset_type === 'custom' ? 'var(--success)' : 'var(--info)'
                              }}>
                                {dataset.dataset_type}
                              </span>
                            </td>
                            <td style={{ fontFamily: 'monospace', fontWeight: 600 }}>
                              {dataset.record_count}
                            </td>
                            <td style={{ fontSize: '0.825rem', color: 'var(--text-secondary)' }}>
                              {dataset.created_at ? new Date(dataset.created_at).toLocaleString() : 'N/A'}
                            </td>
                            <td>
                              <button 
                                className="btn btn-secondary" 
                                style={{ padding: '6px 12px', fontSize: '0.8rem', width: 'auto' }}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleSelectHistoryDataset(dataset);
                                }}
                              >
                                View Preview
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* History Preview workspace */}
              {selectedDataset && (
                <>
                  {/* Selected Dataset Summary */}
                  <div className="card">
                    <h3 className="card-title" style={{ marginBottom: '16px' }}>Active Selection</h3>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      <div>
                        <span style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase' }}>Dataset Name</span>
                        <span style={{ fontSize: '1.1rem', fontWeight: 600, color: 'var(--text-primary)' }}>{selectedDataset.dataset_name}</span>
                      </div>
                      <div>
                        <span style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase' }}>Batch ID</span>
                        <span style={{ 
                          display: 'block', 
                          fontFamily: 'monospace', 
                          fontSize: '0.8rem', 
                          background: '#f8fafc', 
                          padding: '6px 10px', 
                          borderRadius: 'var(--radius-sm)', 
                          border: '1px dashed var(--border)',
                          wordBreak: 'break-all',
                          marginTop: '2px'
                        }}>
                          {selectedDataset.batch_id}
                        </span>
                      </div>
                      <div style={{ display: 'flex', gap: '24px', flexWrap: 'wrap' }}>
                        <div>
                          <span style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase' }}>Type</span>
                          <span>{selectedDataset.dataset_type === 'custom' ? '⚙️ Custom Schema' : '💊 Standard Pharma'}</span>
                        </div>
                        <div>
                          <span style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase' }}>Records</span>
                          <span style={{ fontWeight: 600 }}>{selectedDataset.record_count}</span>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Preview Section */}
                  {(batchId || isGenerating) && (
                    <PreviewSection 
                      hcpData={hcpData} 
                      rxData={rxData} 
                      repData={repData} 
                      customData={customData}
                      mode={mode}
                      isGenerating={isGenerating} 
                    />
                  )}

                  {/* Download section always below the preview table */}
                  {batchId && (
                    <DownloadSection 
                      batchId={batchId} 
                      onDownload={handleDownload} 
                      isGenerating={isGenerating} 
                    />
                  )}
                </>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
