import React, { useState, useRef } from 'react';

export default function DynamicSchemaEditor({ onGenerate, isGenerating, isConnected }) {
  const [file, setFile] = useState(null);
  const [fileName, setFileName] = useState('');
  const [schema, setSchema] = useState(null);
  const [blueprint, setBlueprint] = useState(null);
  const [activeView, setActiveView] = useState('tables'); // 'tables' or 'blueprint'
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');
  const [isParsing, setIsParsing] = useState(false);
  const [customRowCounts, setCustomRowCounts] = useState({});
  const [expandedTables, setExpandedTables] = useState({});
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);

  const handleCopyBlueprint = () => {
    if (blueprint) {
      navigator.clipboard.writeText(JSON.stringify(blueprint, null, 2));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  /* ─────── File Selection ─────── */
  const handleFileChange = (e) => {
    const selected = e.target.files[0];
    if (selected) {
      setFile(selected);
      setFileName(selected.name);
      setError('');
      setSchema(null);
      setBlueprint(null);
      setActiveView('tables');
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') setDragActive(true);
    else if (e.type === 'dragleave') setDragActive(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    const dropped = e.dataTransfer.files[0];
    if (dropped && (dropped.name.endsWith('.xlsx') || dropped.name.endsWith('.xls'))) {
      setFile(dropped);
      setFileName(dropped.name);
      setError('');
      setSchema(null);
      setBlueprint(null);
      setActiveView('tables');
    } else {
      setError('Please drop a valid Excel file (.xlsx or .xls).');
    }
  };

  const handleRemoveFile = () => {
    setFile(null);
    setFileName('');
    setSchema(null);
    setBlueprint(null);
    setActiveView('tables');
    setError('');
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  /* ─────── Analyze Schema ─────── */
  const handleAnalyze = async () => {
    if (!file) {
      setError('Please select an Excel Data Dictionary file first.');
      return;
    }

    setIsParsing(true);
    setError('');
    setSchema(null);
    setBlueprint(null);
    setActiveView('tables');

    const formData = new FormData();
    formData.append('file', file);

    try {
      const base = import.meta.env.VITE_API_URL || '';
      const response = await fetch(`${base}/schema/extract`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || 'Failed to analyze schema from file.');
      }

      const data = await response.json();
      if (data && data.schema) {
        setSchema(data.schema);

        // Initialize row counts from parsed schema
        const initialCounts = {};
        const initialExpanded = {};
        (data.schema.sheets || []).forEach((sheet) => {
          initialCounts[sheet.sheet_name] = sheet.row_count || 100;
          initialExpanded[sheet.sheet_name] = true; // default all expanded
        });
        setCustomRowCounts(initialCounts);
        setExpandedTables(initialExpanded);

        // Fetch blueprint immediately after successful schema extraction
        if (data.schema_id) {
          try {
            const bpResponse = await fetch(`${base}/blueprint/generate/${data.schema_id}`, {
              method: 'POST',
            });
            if (bpResponse.ok) {
              const bpData = await bpResponse.json();
              setBlueprint(bpData.blueprint);
            } else {
              console.warn("Failed to generate blueprint from schema ID:", data.schema_id);
            }
          } catch (bpErr) {
            console.error("Error generating blueprint:", bpErr);
          }
        }
      } else {
        throw new Error('Could not parse schema from the uploaded file.');
      }
    } catch (err) {
      console.error(err);
      setError(err.message || 'Error occurred while analyzing the file.');
    } finally {
      setIsParsing(false);
    }
  };

  /* ─────── Row Count ─────── */
  const handleRowCountChange = (sheetName, val) => {
    setCustomRowCounts((prev) => ({
      ...prev,
      [sheetName]: parseInt(val, 10) || 1,
    }));
  };

  /* ─────── Toggle Table Expand ─────── */
  const toggleTable = (sheetName) => {
    setExpandedTables((prev) => ({
      ...prev,
      [sheetName]: !prev[sheetName],
    }));
  };

  /* ─────── Generate Dataset ─────── */
  const handleGenerate = () => {
    if (!schema) {
      setError('Please upload and analyze a schema first.');
      return;
    }

    const datasetName = schema.filename
      ? schema.filename.replace(/\.[^/.]+$/, '')
      : 'Custom Dataset';

    const tables = (schema.sheets || []).map((sheet) => {
      const fields = (sheet.columns || []).map((col) => {
        const constraints = col.constraints || {};
        let type = 'faker';
        let extra = {};

        if (constraints.parent_table && constraints.parent_field) {
          type = 'foreign_key';
          extra = {
            parent_table: constraints.parent_table.toLowerCase(),
            parent_field: constraints.parent_field.toLowerCase(),
          };
        } else if (constraints.pattern_value) {
          type = 'pattern';
          extra = {
            pattern_value: constraints.pattern_value,
            seq_start: constraints.seq_start || 1001,
          };
        } else if (constraints.formula) {
          type = 'calculated';
          extra = { formula: constraints.formula };
        } else if (col.datatype === 'category' || constraints.categories) {
          type = 'category';
          extra = {
            values: constraints.categories || [],
            allow_multiple: constraints.allow_multiple || false,
            separator: constraints.separator || '|',
          };
        } else if (col.datatype === 'date') {
          type = 'date';
          extra = {
            format: constraints.date_format || 'YYYY-MM-DD',
            start_date: constraints.start_date || '2020-01-01',
            end_date: constraints.end_date || '2025-12-31',
          };
        } else if (col.datatype === 'integer' || col.datatype === 'float') {
          type = 'numeric';
          extra = {
            distribution: col.datatype === 'integer' ? 'integer' : 'uniform',
            min_value:
              constraints.min !== undefined && constraints.min !== null
                ? constraints.min
                : 1,
            max_value:
              constraints.max !== undefined && constraints.max !== null
                ? constraints.max
                : 100,
            mean: constraints.mean || 50,
            std_dev: constraints.std_dev || 10,
          };
        } else if (col.datatype === 'boolean') {
          type = 'category';
          extra = { values: ['True', 'False'], allow_multiple: false };
        } else {
          type = 'faker';
          extra = {
            faker_type: col.generator_hint || 'word',
            semantic_type: col.semantic_type || 'word',
          };
        }

        return { name: col.name, type, ...extra };
      });

      return {
        table_name: sheet.sheet_name.toLowerCase(),
        row_count: customRowCounts[sheet.sheet_name] || sheet.row_count || 100,
        anomaly_percentage: 0,
        fields,
        hierarchies: [],
        correlation_rules: [],
      };
    });

    const finalSchema = { dataset_name: datasetName, tables };
    onGenerate({ custom_schema: finalSchema });
  };

  /* ─────── Helpers ─────── */
  const structure = schema?.workbook_structure || {};
  const hasRelationships = schema?.relationships && schema.relationships.length > 0;
  const totalTables = schema?.sheets?.length || 0;
  const totalColumns = (schema?.sheets || []).reduce(
    (sum, s) => sum + (s.columns?.length || 0),
    0
  );

  /* ─────── Badge helper ─────── */
  const DTypeBadge = ({ type }) => {
    const colors = {
      string: { bg: '#dbeafe', color: '#1d4ed8' },
      integer: { bg: '#dcfce7', color: '#15803d' },
      float: { bg: '#fef9c3', color: '#a16207' },
      date: { bg: '#fce7f3', color: '#be185d' },
      boolean: { bg: '#f3e8ff', color: '#7c3aed' },
      unknown: { bg: '#f1f5f9', color: '#64748b' },
      category: { bg: '#ffedd5', color: '#c2410c' },
    };
    const c = colors[type] || colors.unknown;
    return (
      <span
        style={{
          display: 'inline-block',
          padding: '2px 10px',
          borderRadius: '999px',
          fontSize: '0.72rem',
          fontWeight: 700,
          fontFamily: 'monospace',
          background: c.bg,
          color: c.color,
          textTransform: 'uppercase',
          letterSpacing: '0.5px',
        }}
      >
        {type}
      </span>
    );
  };

  /* ─────── RENDER ─────── */
  return (
    <div
      className="card"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '24px',
        flex: '1 1 0',
      }}
    >
      {/* ── Title ── */}
      <div>
        <h3
          className="card-title"
          style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
        >
          ✨ Dynamic Custom Data Generator
        </h3>
        <p
          style={{
            color: 'var(--text-secondary)',
            fontSize: '0.875rem',
            marginTop: '4px',
          }}
        >
          Upload an Excel Data Dictionary → Analyze Schema → Generate Synthetic
          Data
        </p>
      </div>

      {/* ══════════ STEP 1 : File Upload ══════════ */}
      <div
        onDragEnter={handleDrag}
        onDragOver={handleDrag}
        onDragLeave={handleDrag}
        onDrop={handleDrop}
        style={{
          border: `2px dashed ${dragActive ? 'var(--primary)' : 'var(--border)'}`,
          borderRadius: 'var(--radius-md)',
          padding: '32px 24px',
          background: dragActive
            ? 'rgba(59, 130, 246, 0.05)'
            : '#f8fafc',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '12px',
          transition: 'all 0.2s ease',
          cursor: 'pointer',
        }}
        onClick={() => !file && fileInputRef.current?.click()}
      >
        <div style={{ fontSize: '2.5rem' }}>
          {file ? '✅' : '📂'}
        </div>

        {!file ? (
          <>
            <div style={{ textAlign: 'center' }}>
              <span
                style={{
                  fontWeight: 700,
                  color: 'var(--primary)',
                  fontSize: '1rem',
                }}
              >
                Click to browse or drag & drop
              </span>
              <span
                style={{
                  display: 'block',
                  fontSize: '0.78rem',
                  color: 'var(--text-secondary)',
                  marginTop: '4px',
                }}
              >
                Supports .xlsx and .xls files
              </span>
            </div>
          </>
        ) : (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '12px',
              flexWrap: 'wrap',
              justifyContent: 'center',
            }}
          >
            <div
              style={{
                background: 'rgba(59, 130, 246, 0.1)',
                color: 'var(--primary)',
                padding: '8px 16px',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.9rem',
                fontWeight: 700,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              📎 {fileName}
              <span
                style={{
                  fontSize: '0.72rem',
                  opacity: 0.7,
                  fontWeight: 500,
                }}
              >
                ({(file.size / 1024).toFixed(1)} KB)
              </span>
            </div>
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleRemoveFile();
              }}
              style={{
                background: '#fef2f2',
                color: '#b91c1c',
                border: '1px solid #fca5a5',
                borderRadius: 'var(--radius-sm)',
                padding: '6px 12px',
                fontSize: '0.78rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              ✕ Remove
            </button>
          </div>
        )}

        <input
          ref={fileInputRef}
          type="file"
          id="excel-file"
          accept=".xlsx,.xls"
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />
      </div>

      {/* ── Analyze Schema Button ── */}
      {file && !schema && (
        <button
          onClick={handleAnalyze}
          className="btn btn-primary"
          disabled={isParsing || isGenerating || !isConnected}
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '10px',
            padding: '14px 28px',
            fontSize: '1rem',
            fontWeight: 700,
            borderRadius: 'var(--radius-md)',
            width: '100%',
          }}
        >
          {isParsing ? (
            <>
              <div
                className="spinner"
                style={{
                  borderLeftColor: '#fff',
                  width: '16px',
                  height: '16px',
                }}
              ></div>
              Analyzing Schema…
            </>
          ) : (
            <>🔍 Analyze Schema</>
          )}
        </button>
      )}

      {/* ── Error ── */}
      {error && (
        <div
          style={{
            display: 'flex',
            gap: '8px',
            padding: '12px 16px',
            background: '#fef2f2',
            border: '1px solid #fca5a5',
            borderRadius: 'var(--radius-sm)',
            color: '#b91c1c',
            fontSize: '0.875rem',
            fontWeight: 500,
          }}
        >
          <span>⚠️</span>
          <span>{error}</span>
        </div>
      )}

      {/* ══════════ STEP 2 : Schema Analysis Results ══════════ */}
      {schema && (
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '20px',
          }}
        >
          {/* ── Summary Stats ── */}
          <div
            style={{
              borderTop: '1px solid var(--border)',
              paddingTop: '20px',
            }}
          >
            <h4
              style={{
                color: 'var(--primary)',
                fontWeight: 700,
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                marginBottom: '14px',
                fontSize: '1.05rem',
              }}
            >
              🔍 Schema Analysis Results
            </h4>

            {/* Stat Cards */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
                gap: '12px',
                marginBottom: '16px',
              }}
            >
              <div
                style={{
                  background: 'linear-gradient(135deg, #eff6ff, #dbeafe)',
                  padding: '16px',
                  borderRadius: 'var(--radius-md)',
                  textAlign: 'center',
                }}
              >
                <div
                  style={{
                    fontSize: '1.8rem',
                    fontWeight: 800,
                    color: '#1d4ed8',
                  }}
                >
                  {totalTables}
                </div>
                <div
                  style={{
                    fontSize: '0.78rem',
                    fontWeight: 600,
                    color: '#3b82f6',
                    marginTop: '4px',
                  }}
                >
                  Total Tables
                </div>
              </div>

              <div
                style={{
                  background: 'linear-gradient(135deg, #f0fdf4, #dcfce7)',
                  padding: '16px',
                  borderRadius: 'var(--radius-md)',
                  textAlign: 'center',
                }}
              >
                <div
                  style={{
                    fontSize: '1.8rem',
                    fontWeight: 800,
                    color: '#15803d',
                  }}
                >
                  {totalColumns}
                </div>
                <div
                  style={{
                    fontSize: '0.78rem',
                    fontWeight: 600,
                    color: '#16a34a',
                    marginTop: '4px',
                  }}
                >
                  Total Columns
                </div>
              </div>

              <div
                style={{
                  background: 'linear-gradient(135deg, #fdf4ff, #f3e8ff)',
                  padding: '16px',
                  borderRadius: 'var(--radius-md)',
                  textAlign: 'center',
                }}
              >
                <div
                  style={{
                    fontSize: '1.8rem',
                    fontWeight: 800,
                    color: '#7c3aed',
                  }}
                >
                  {schema.relationships?.length || 0}
                </div>
                <div
                  style={{
                    fontSize: '0.78rem',
                    fontWeight: 600,
                    color: '#8b5cf6',
                    marginTop: '4px',
                  }}
                >
                  Relationships
                </div>
              </div>
            </div>

            {/* Workbook structure badges */}
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              {structure.data_model_sheet && (
                <div
                  style={{
                    padding: '6px 12px',
                    background: 'var(--primary-glow)',
                    color: 'var(--primary)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.78rem',
                    fontWeight: 600,
                  }}
                >
                  📄 DataModel: {structure.data_model_sheet}
                </div>
              )}
              {structure.relationships_sheet && (
                <div
                  style={{
                    padding: '6px 12px',
                    background: 'rgba(16, 185, 129, 0.1)',
                    color: 'var(--success)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.78rem',
                    fontWeight: 600,
                  }}
                >
                  🔗 Relationships: {structure.relationships_sheet}
                </div>
              )}
              {structure.table_definition_sheets?.length > 0 && (
                <div
                  style={{
                    padding: '6px 12px',
                    background: '#f1f5f9',
                    color: 'var(--text-secondary)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.78rem',
                    fontWeight: 600,
                  }}
                >
                  📋 Definition Sheets: {structure.table_definition_sheets.length}
                </div>
              )}
              {structure.master_table_sheets?.length > 0 && (
                <div
                  style={{
                    padding: '6px 12px',
                    background: '#f1f5f9',
                    color: 'var(--text-secondary)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.78rem',
                    fontWeight: 600,
                  }}
                >
                  🔑 Master/Lookup: {structure.master_table_sheets.length}
                </div>
              )}
            </div>

            {/* Global Row Count Setting */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '12px',
                background: '#eff6ff',
                padding: '14px 18px',
                borderRadius: 'var(--radius-md)',
                border: '1px solid #bfdbfe',
                marginTop: '20px',
                flexWrap: 'wrap'
              }}
            >
              <span style={{ fontSize: '0.9rem', fontWeight: 800, color: '#1e3a8a', display: 'flex', alignItems: 'center', gap: '6px' }}>
                🔢 Set Global Row Count:
              </span>
              <input
                type="number"
                min="1"
                placeholder="e.g. 500"
                style={{
                  width: '120px',
                  padding: '6px 12px',
                  border: '1px solid #3b82f6',
                  borderRadius: 'var(--radius-sm)',
                  fontWeight: 700,
                  color: '#1d4ed8',
                  outline: 'none',
                }}
                onChange={(e) => {
                  const val = parseInt(e.target.value, 10);
                  if (val > 0) {
                    const updated = {};
                    (schema.sheets || []).forEach((sheet) => {
                      updated[sheet.sheet_name] = val;
                    });
                    setCustomRowCounts(updated);
                  }
                }}
              />
              <span
                style={{
                  fontSize: '0.78rem',
                  color: '#1e40af',
                  fontWeight: 500
                }}
              >
                (Quickly sets this number of rows for all tables)
              </span>
            </div>
          </div>

          {/* ── View Switcher Tabs ── */}
          <div
            style={{
              display: 'flex',
              borderBottom: '1px solid var(--border)',
              marginTop: '20px',
              marginBottom: '16px',
              gap: '4px',
            }}
          >
            <button
              type="button"
              onClick={() => setActiveView('tables')}
              style={{
                padding: '10px 20px',
                cursor: 'pointer',
                fontWeight: 700,
                fontSize: '0.88rem',
                borderRadius: 'var(--radius-sm) var(--radius-sm) 0 0',
                border: 'none',
                background: activeView === 'tables' ? '#ffffff' : 'transparent',
                color: activeView === 'tables' ? 'var(--primary)' : 'var(--text-secondary)',
                borderBottom: activeView === 'tables' ? '3px solid var(--primary)' : '3px solid transparent',
                transition: 'all var(--transition-fast)',
                outline: 'none',
              }}
            >
              📊 Tables Profile
            </button>
            {blueprint && (
              <button
                type="button"
                onClick={() => setActiveView('blueprint')}
                style={{
                  padding: '10px 20px',
                  cursor: 'pointer',
                  fontWeight: 700,
                  fontSize: '0.88rem',
                  borderRadius: 'var(--radius-sm) var(--radius-sm) 0 0',
                  border: 'none',
                  background: activeView === 'blueprint' ? '#ffffff' : 'transparent',
                  color: activeView === 'blueprint' ? 'var(--primary)' : 'var(--text-secondary)',
                  borderBottom: activeView === 'blueprint' ? '3px solid var(--primary)' : '3px solid transparent',
                  transition: 'all var(--transition-fast)',
                  outline: 'none',
                }}
              >
                ⚙️ Generation Blueprint
              </button>
            )}
          </div>

          {activeView === 'tables' ? (
            <>
              {/* ── Relationships ── */}
              {hasRelationships && (
                <div>
                  <h4
                    style={{
                      color: 'var(--primary)',
                      fontWeight: 700,
                      marginBottom: '8px',
                    }}
                  >
                    🔗 Discovered Relationships
                  </h4>
                  <div
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '6px',
                      background: '#f8fafc',
                      padding: '12px 16px',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      maxHeight: '160px',
                      overflowY: 'auto',
                    }}
                  >
                    {schema.relationships.map((rel, idx) => (
                      <div
                        key={idx}
                        style={{
                          fontSize: '0.85rem',
                          color: 'var(--text-secondary)',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '8px',
                        }}
                      >
                        <span
                          style={{ fontWeight: 700, color: 'var(--primary)' }}
                        >
                          {rel.parent_table}.{rel.parent_field}
                        </span>
                        <span
                          style={{
                            color: 'var(--accent)',
                            fontWeight: 700,
                          }}
                        >
                          ──({rel.cardinality})──▸
                        </span>
                        <span
                          style={{ fontWeight: 700, color: 'var(--primary)' }}
                        >
                          {rel.child_table}.{rel.child_field}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* ── Table Detail Cards ── */}
              <div>
                <h4
                  style={{
                    color: 'var(--primary)',
                    fontWeight: 700,
                    marginBottom: '14px',
                    fontSize: '1.05rem',
                  }}
                >
                  📊 Table Details
                </h4>

                <div
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '16px',
                  }}
                >
                  {(schema.sheets || []).map((sheet, sIdx) => {
                    const colCount = sheet.columns?.length || 0;
                    const isExpanded = expandedTables[sheet.sheet_name] ?? true;

                    return (
                      <div
                        key={sIdx}
                        style={{
                          border: '1px solid var(--border)',
                          borderRadius: 'var(--radius-md)',
                          overflow: 'hidden',
                          boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
                        }}
                      >
                        {/* Table Header */}
                        <div
                          onClick={() => toggleTable(sheet.sheet_name)}
                          style={{
                            background:
                              'linear-gradient(135deg, #f8fafc, #f1f5f9)',
                            padding: '14px 18px',
                            borderBottom: isExpanded
                              ? '1px solid var(--border)'
                              : 'none',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            cursor: 'pointer',
                            userSelect: 'none',
                          }}
                        >
                          <div
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '10px',
                            }}
                          >
                            <span
                              style={{
                                fontSize: '0.85rem',
                                transition: 'transform 0.2s',
                                transform: isExpanded
                                  ? 'rotate(90deg)'
                                  : 'rotate(0deg)',
                              }}
                            >
                              ▶
                            </span>
                            <span
                              style={{
                                fontWeight: 800,
                                color: 'var(--text-primary)',
                                fontSize: '1.05rem',
                              }}
                            >
                              📋 {sheet.sheet_name}
                            </span>
                            <span
                              style={{
                                fontSize: '0.75rem',
                                color: '#fff',
                                background: '#3b82f6',
                                padding: '2px 8px',
                                borderRadius: '999px',
                                fontWeight: 700,
                              }}
                            >
                              {colCount} columns
                            </span>
                          </div>

                          {/* Row Count Input */}
                          <div
                            onClick={(e) => e.stopPropagation()}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '8px',
                            }}
                          >
                            <label
                              style={{
                                fontSize: '0.78rem',
                                fontWeight: 600,
                                color: 'var(--text-secondary)',
                              }}
                            >
                              Rows:
                            </label>
                            <input
                              type="number"
                              min="1"
                              max="100000"
                              value={customRowCounts[sheet.sheet_name] || ''}
                              onChange={(e) =>
                                handleRowCountChange(
                                  sheet.sheet_name,
                                  e.target.value
                                )
                              }
                              style={{
                                width: '80px',
                                padding: '5px 8px',
                                fontSize: '0.85rem',
                                border: '1px solid var(--border)',
                                borderRadius: 'var(--radius-sm)',
                                fontWeight: 600,
                              }}
                            />
                          </div>
                        </div>

                        {/* Column Details Table */}
                        {isExpanded && (
                          <div
                            style={{
                              padding: '0',
                              background: '#fff',
                              overflowX: 'auto',
                            }}
                          >
                            <table
                              style={{
                                width: '100%',
                                borderCollapse: 'collapse',
                                fontSize: '0.84rem',
                              }}
                            >
                              <thead>
                                <tr
                                  style={{
                                    background: '#f8fafc',
                                    borderBottom: '2px solid var(--border)',
                                  }}
                                >
                                  <th
                                    style={{
                                      padding: '10px 16px',
                                      textAlign: 'left',
                                      fontWeight: 700,
                                      color: 'var(--text-secondary)',
                                      fontSize: '0.76rem',
                                      textTransform: 'uppercase',
                                      letterSpacing: '0.5px',
                                    }}
                                  >
                                    #
                                  </th>
                                  <th
                                    style={{
                                      padding: '10px 16px',
                                      textAlign: 'left',
                                      fontWeight: 700,
                                      color: 'var(--text-secondary)',
                                      fontSize: '0.76rem',
                                      textTransform: 'uppercase',
                                      letterSpacing: '0.5px',
                                    }}
                                  >
                                    Column Name
                                  </th>
                                  <th
                                    style={{
                                      padding: '10px 16px',
                                      textAlign: 'left',
                                      fontWeight: 700,
                                      color: 'var(--text-secondary)',
                                      fontSize: '0.76rem',
                                      textTransform: 'uppercase',
                                      letterSpacing: '0.5px',
                                    }}
                                  >
                                    Data Type
                                  </th>
                                  <th
                                    style={{
                                      padding: '10px 16px',
                                      textAlign: 'center',
                                      fontWeight: 700,
                                      color: 'var(--text-secondary)',
                                      fontSize: '0.76rem',
                                      textTransform: 'uppercase',
                                      letterSpacing: '0.5px',
                                    }}
                                  >
                                    Unique
                                  </th>
                                  <th
                                    style={{
                                      padding: '10px 16px',
                                      textAlign: 'center',
                                      fontWeight: 700,
                                      color: 'var(--text-secondary)',
                                      fontSize: '0.76rem',
                                      textTransform: 'uppercase',
                                      letterSpacing: '0.5px',
                                    }}
                                  >
                                    Nullable
                                  </th>
                                  <th
                                    style={{
                                      padding: '10px 16px',
                                      textAlign: 'left',
                                      fontWeight: 700,
                                      color: 'var(--text-secondary)',
                                      fontSize: '0.76rem',
                                      textTransform: 'uppercase',
                                      letterSpacing: '0.5px',
                                    }}
                                  >
                                    Constraints / Details
                                  </th>
                                </tr>
                              </thead>
                              <tbody>
                                {(sheet.columns || []).map((col, cIdx) => {
                                  const c = col.constraints || {};
                                  const hasFK =
                                    c.parent_table && c.parent_field;
                                  const hasPattern = c.pattern_value;
                                  const hasFormula = c.formula;
                                  const isUnique = c.unique === true;
                                  const isNullable = c.nullable === true;

                                  return (
                                    <tr
                                      key={cIdx}
                                      style={{
                                        borderBottom: '1px solid #f1f5f9',
                                        transition: 'background 0.15s',
                                      }}
                                      onMouseEnter={(e) =>
                                        (e.currentTarget.style.background =
                                          '#fafbff')
                                      }
                                      onMouseLeave={(e) =>
                                        (e.currentTarget.style.background =
                                          'transparent')
                                      }
                                    >
                                      {/* # */}
                                      <td
                                        style={{
                                          padding: '10px 16px',
                                          color: 'var(--text-muted)',
                                          fontWeight: 500,
                                          fontSize: '0.78rem',
                                        }}
                                      >
                                        {cIdx + 1}
                                      </td>

                                      {/* Column Name */}
                                      <td
                                        style={{
                                          padding: '10px 16px',
                                          fontWeight: 700,
                                          color: 'var(--text-primary)',
                                        }}
                                      >
                                        {col.name}
                                      </td>

                                      {/* Data Type */}
                                      <td
                                        style={{
                                          padding: '10px 16px',
                                        }}
                                      >
                                        <DTypeBadge type={col.datatype} />
                                      </td>

                                      {/* Unique */}
                                      <td
                                        style={{
                                          padding: '10px 16px',
                                          textAlign: 'center',
                                        }}
                                      >
                                        {isUnique ? (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              width: '22px',
                                              height: '22px',
                                              lineHeight: '22px',
                                              borderRadius: '50%',
                                              background: '#dcfce7',
                                              color: '#15803d',
                                              fontSize: '0.75rem',
                                              fontWeight: 800,
                                            }}
                                          >
                                            ✓
                                          </span>
                                        ) : (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              width: '22px',
                                              height: '22px',
                                              lineHeight: '22px',
                                              borderRadius: '50%',
                                              background: '#f1f5f9',
                                              color: '#94a3b8',
                                              fontSize: '0.75rem',
                                              fontWeight: 800,
                                            }}
                                          >
                                            ✕
                                          </span>
                                        )}
                                      </td>

                                      {/* Nullable */}
                                      <td
                                        style={{
                                          padding: '10px 16px',
                                          textAlign: 'center',
                                        }}
                                      >
                                        {isNullable ? (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              width: '22px',
                                              height: '22px',
                                              lineHeight: '22px',
                                              borderRadius: '50%',
                                              background: '#fef9c3',
                                              color: '#a16207',
                                              fontSize: '0.75rem',
                                              fontWeight: 800,
                                            }}
                                          >
                                            ✓
                                          </span>
                                        ) : (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              width: '22px',
                                              height: '22px',
                                              lineHeight: '22px',
                                              borderRadius: '50%',
                                              background: '#fee2e2',
                                              color: '#b91c1c',
                                              fontSize: '0.75rem',
                                              fontWeight: 800,
                                            }}
                                          >
                                            ✕
                                          </span>
                                        )}
                                      </td>

                                      {/* Constraints / Details */}
                                      <td
                                        style={{
                                          padding: '10px 16px',
                                          color: 'var(--text-secondary)',
                                          fontSize: '0.8rem',
                                        }}
                                      >
                                        {hasFK && (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              padding: '2px 8px',
                                              borderRadius: '4px',
                                              background:
                                                'rgba(59,130,246,0.08)',
                                              color: 'var(--primary)',
                                              fontWeight: 700,
                                              fontSize: '0.78rem',
                                              marginRight: '6px',
                                            }}
                                          >
                                            FK ➔ {c.parent_table}.
                                            {c.parent_field}
                                          </span>
                                        )}
                                        {hasPattern && (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              padding: '2px 8px',
                                              borderRadius: '4px',
                                              background:
                                                'rgba(245,158,11,0.08)',
                                              color: '#b45309',
                                              fontWeight: 700,
                                              fontSize: '0.78rem',
                                              marginRight: '6px',
                                            }}
                                          >
                                            Pattern: {c.pattern_value}
                                          </span>
                                        )}
                                        {hasFormula && (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              padding: '2px 8px',
                                              borderRadius: '4px',
                                              background:
                                                'rgba(22,163,74,0.08)',
                                              color: '#16a34a',
                                              fontWeight: 700,
                                              fontSize: '0.78rem',
                                              marginRight: '6px',
                                            }}
                                          >
                                            Formula: {c.formula}
                                          </span>
                                        )}
                                        {c.categories &&
                                          c.categories.length > 0 && (
                                            <span
                                              style={{
                                                display: 'inline-block',
                                                padding: '2px 8px',
                                                borderRadius: '4px',
                                                background:
                                                  'rgba(194,65,12,0.06)',
                                                color: '#c2410c',
                                                fontWeight: 600,
                                                fontSize: '0.76rem',
                                              }}
                                            >
                                              Enum:{' '}
                                              {c.categories
                                                .slice(0, 5)
                                                .join(', ')}
                                              {c.categories.length > 5 &&
                                                ` +${c.categories.length - 5} more`}
                                            </span>
                                          )}
                                        {col.datatype === 'date' && (c.start_date || c.end_date) && (
                                          <span
                                            style={{
                                              display: 'inline-block',
                                              padding: '2px 8px',
                                              borderRadius: '4px',
                                              background: '#fce7f3',
                                              color: '#be185d',
                                              fontWeight: 700,
                                              fontSize: '0.76rem',
                                              marginRight: '6px',
                                            }}
                                          >
                                            Range: [{(c.start_date || '2020-01-01').split('T')[0]} – {(c.end_date || '2025-12-31').split('T')[0]}]
                                          </span>
                                        )}
                                        {c.min !== undefined &&
                                          c.max !== undefined &&
                                          !hasFK &&
                                          !hasPattern &&
                                          !hasFormula && (
                                            <span
                                              style={{
                                                fontSize: '0.76rem',
                                                color: '#64748b',
                                              }}
                                            >
                                              Range: [{c.min} – {c.max}]
                                            </span>
                                          )}
                                        {!hasFK &&
                                          !hasPattern &&
                                          !hasFormula &&
                                          !c.categories?.length &&
                                          c.min === undefined &&
                                          col.datatype !== 'date' && (
                                            <span
                                              style={{
                                                fontSize: '0.76rem',
                                                color: '#94a3b8',
                                                fontStyle: 'italic',
                                              }}
                                            >
                                              —
                                            </span>
                                          )}
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          ) : (
            /* Blueprint JSON View */
            <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div>
                <h4 style={{ color: 'var(--primary)', fontWeight: 700, margin: 0, fontSize: '1.05rem' }}>
                  ⚙️ Schema Generation Blueprint
                </h4>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: '4px' }}>
                  A structured JSON defining data types, generators, parameters, and constraints loaded to configure dataset generation.
                </p>
              </div>

              <div
                style={{
                  background: '#0f172a',
                  borderRadius: 'var(--radius-md)',
                  padding: '16px 20px',
                  position: 'relative',
                  border: '1px solid #1e293b',
                  boxShadow: 'inset 0 2px 6px rgba(0,0,0,0.3)',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    marginBottom: '12px',
                    borderBottom: '1px solid #1e293b',
                    paddingBottom: '8px',
                  }}
                >
                  <span
                    style={{
                      fontFamily: 'monospace',
                      fontSize: '0.78rem',
                      color: '#94a3b8',
                      fontWeight: 600,
                    }}
                  >
                    blueprint.json
                  </span>
                  <button
                    type="button"
                    onClick={handleCopyBlueprint}
                    style={{
                      background: copied ? '#10b981' : '#1e293b',
                      color: '#ffffff',
                      border: 'none',
                      borderRadius: 'var(--radius-sm)',
                      padding: '6px 12px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '6px',
                      transition: 'all 0.2s ease',
                    }}
                  >
                    {copied ? '✓ Copied' : '📋 Copy JSON'}
                  </button>
                </div>

                <pre
                  style={{
                    margin: 0,
                    overflowX: 'auto',
                    maxHeight: '500px',
                    fontFamily: '"Fira Code", "Courier New", Courier, monospace',
                    fontSize: '0.82rem',
                    lineHeight: '1.5',
                    color: '#e2e8f0',
                    textAlign: 'left',
                  }}
                >
                  <code>{JSON.stringify(blueprint, null, 2)}</code>
                </pre>
              </div>
            </div>
          )}

          {/* ══════════ STEP 3 : Generate Dataset Button ══════════ */}
          <div
            style={{
              display: 'flex',
              justifyContent: 'center',
              borderTop: '1px solid var(--border)',
              paddingTop: '24px',
            }}
          >
            <button
              onClick={handleGenerate}
              className="btn btn-success"
              disabled={isGenerating || !isConnected}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
                padding: '16px 40px',
                width: 'auto',
                fontWeight: 800,
                fontSize: '1.05rem',
                borderRadius: 'var(--radius-md)',
                boxShadow: '0 4px 14px rgba(16, 185, 129, 0.3)',
              }}
            >
              {isGenerating ? (
                <>
                  <div
                    className="spinner"
                    style={{
                      borderLeftColor: '#fff',
                      width: '18px',
                      height: '18px',
                    }}
                  ></div>
                  Generating Synthetic Data…
                </>
              ) : (
                <>🚀 Generate Dataset</>
              )}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
