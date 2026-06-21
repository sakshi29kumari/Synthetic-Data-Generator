import React, { useState } from 'react';
import { validateFormula } from '../api/api';

export default function FlatDynamicEditor({ onGenerate, isGenerating, isConnected }) {
  const [numRecords, setNumRecords] = useState(100);
  const [fields, setFields] = useState([
    { name: 'id', type: 'pattern', prefix: 'USR', unique: true, nullable: false, null_probability: 0.0 },
    { name: 'full_name', type: 'name', unique: false, nullable: false, null_probability: 0.0 },
    { name: 'email', type: 'email', depends_on: 'full_name', unique: true, nullable: false, null_probability: 0.0 },
    { name: 'age', type: 'int', min: 18, max: 80, unique: false, nullable: false, null_probability: 0.0 }
  ]);

  const [customFormulas, setCustomFormulas] = useState([]);
  const [formulasCollapsed, setFormulasCollapsed] = useState(true);
  const [formulaTestResults, setFormulaTestResults] = useState({}); // { idx: { loading, valid, result, error } }

  const handleAddField = () => {
    setFields([
      ...fields,
      {
        name: `field_${fields.length + 1}`,
        type: 'string',
        unique: false,
        nullable: false,
        null_probability: 0.0
      }
    ]);
  };

  const handleRemoveField = (idx) => {
    if (fields.length === 1) {
      alert('You must have at least one column configured.');
      return;
    }
    setFields(fields.filter((_, i) => i !== idx));
  };

  const handleFieldChange = (idx, key, val) => {
    const updated = [...fields];
    updated[idx] = { ...updated[idx], [key]: val };
    setFields(updated);
  };

  const handleAddFormula = () => {
    setCustomFormulas([
      ...customFormulas,
      { target_field: '', expression: '', field_type: 'float' }
    ]);
  };

  const handleRemoveFormula = (idx) => {
    setCustomFormulas(customFormulas.filter((_, i) => i !== idx));
    const newResults = { ...formulaTestResults };
    delete newResults[idx];
    setFormulaTestResults(newResults);
  };

  const handleFormulaChange = (idx, key, val) => {
    const updated = [...customFormulas];
    updated[idx] = { ...updated[idx], [key]: val };
    setCustomFormulas(updated);
  };

  const handleTestFormula = async (idx) => {
    const formula = customFormulas[idx];
    if (!formula.target_field.trim() || !formula.expression.trim()) {
      alert('Please fill in both the Target Field Name and the Formula Expression before testing.');
      return;
    }

    // Generate mock row from current column definitions
    const mockRow = {};
    fields.forEach(f => {
      if (!f.name) return;
      if (f.type === 'int' || f.type === 'float') {
        mockRow[f.name] = f.min !== undefined ? parseFloat(f.min) : 50;
      } else if (f.type === 'boolean') {
        mockRow[f.name] = true;
      } else if (f.type === 'enum') {
        const vals = (f.values || '').split(',').map(s => s.trim()).filter(Boolean);
        mockRow[f.name] = vals[0] || 'Choice A';
      } else if (f.type === 'date') {
        mockRow[f.name] = f.start_date || '2025-01-01';
      } else if (f.type === 'pattern') {
        mockRow[f.name] = `${f.prefix}-0001`;
      } else {
        mockRow[f.name] = 'sample_value';
      }
    });

    // Feed previous custom formula target fields into mock row as well
    customFormulas.slice(0, idx).forEach(prevFormula => {
      if (!prevFormula.target_field) return;
      if (prevFormula.field_type === 'bool') {
        mockRow[prevFormula.target_field] = true;
      } else if (prevFormula.field_type === 'int' || prevFormula.field_type === 'float') {
        mockRow[prevFormula.target_field] = 100;
      } else {
        mockRow[prevFormula.target_field] = 'computed_value';
      }
    });

    setFormulaTestResults(prev => ({
      ...prev,
      [idx]: { loading: true }
    }));

    try {
      const result = await validateFormula(formula.expression, mockRow);
      setFormulaTestResults(prev => ({
        ...prev,
        [idx]: {
          loading: false,
          valid: result.valid,
          result: result.result,
          error: result.error
        }
      }));
    } catch (err) {
      setFormulaTestResults(prev => ({
        ...prev,
        [idx]: {
          loading: false,
          valid: false,
          result: null,
          error: err.message || 'Validation request failed.'
        }
      }));
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (isGenerating || !isConnected) return;

    // Validate numRecords
    const records = parseInt(numRecords, 10);
    if (isNaN(records) || records <= 0) {
      alert('Record count must be a positive integer.');
      return;
    }

    // Validate fields
    const names = new Set();
    for (let i = 0; i < fields.length; i++) {
      const field = fields[i];
      if (!field.name.trim()) {
        alert(`Column #${i + 1} must have a name.`);
        return;
      }
      if (names.has(field.name.trim())) {
        alert(`Duplicate column name found: "${field.name}". Column names must be unique.`);
        return;
      }
      names.add(field.name.trim());

      // Type-specific validations
      if (field.type === 'int' || field.type === 'float') {
        const minVal = parseFloat(field.min);
        const maxVal = parseFloat(field.max);
        if (isNaN(minVal) || isNaN(maxVal)) {
          alert(`Column "${field.name}" is numeric and must have valid Min and Max values.`);
          return;
        }
        if (minVal > maxVal) {
          alert(`Column "${field.name}" has Min value greater than Max value.`);
          return;
        }
      }

      if (field.type === 'enum') {
        const vals = Array.isArray(field.values)
          ? field.values
          : (field.values || '').split(',').map(s => s.trim()).filter(Boolean);
        if (vals.length === 0) {
          alert(`Column "${field.name}" is a categorical choice and must have at least one choice value.`);
          return;
        }
      }

      if (field.type === 'pattern') {
        if (!field.prefix || !field.prefix.trim()) {
          alert(`Column "${field.name}" is pattern-based and must have a prefix.`);
          return;
        }
      }
    }

    // Validate custom formulas
    const formulaTargetFields = new Set();
    const parsedFormulas = [];
    for (let i = 0; i < customFormulas.length; i++) {
      const formula = customFormulas[i];
      const target = formula.target_field.trim();
      const expr = formula.expression.trim();

      if (!target) {
        alert(`Custom Formula #${i + 1} must specify a Target Field Name.`);
        return;
      }
      if (!expr) {
        alert(`Custom Formula #${i + 1} must specify a Formula Expression.`);
        return;
      }
      if (names.has(target)) {
        alert(`Custom formula target field "${target}" conflicts with an existing column name.`);
        return;
      }
      if (formulaTargetFields.has(target)) {
        alert(`Duplicate formula target field "${target}" configured.`);
        return;
      }
      formulaTargetFields.add(target);

      parsedFormulas.push({
        target_field: target,
        expression: expr,
        field_type: formula.field_type
      });
    }

    // Parse and prepare payload matching DynamicRequest
    const parsedFields = fields.map(f => {
      const parsed = {
        name: f.name.trim(),
        type: f.type,
        unique: !!f.unique,
        nullable: !!f.nullable,
        null_probability: f.nullable ? parseFloat(f.null_probability) || 0.0 : 0.0
      };

      if (f.type === 'int' || f.type === 'float') {
        parsed.min = parseFloat(f.min);
        parsed.max = parseFloat(f.max);
      } else if (f.type === 'enum') {
        parsed.values = Array.isArray(f.values)
          ? f.values
          : (f.values || '').split(',').map(s => s.trim()).filter(Boolean);
        if (f.weights) {
          parsed.weights = String(f.weights).split(',').map(s => parseInt(s.trim(), 10)).filter(n => !isNaN(n));
        }
      } else if (f.type === 'date') {
        if (f.start_date) parsed.start_date = f.start_date;
        if (f.end_date) parsed.end_date = f.end_date;
      } else if (f.type === 'pattern') {
        parsed.prefix = f.prefix.trim();
      } else if (f.type === 'email' && f.depends_on) {
        parsed.depends_on = f.depends_on;
      }

      return parsed;
    });

    onGenerate({
      num_records: records,
      fields: parsedFields,
      custom_formulas: parsedFormulas.length > 0 ? parsedFormulas : undefined
    });
  };

  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <h3 className="card-title">
        ⚡ Flat Dynamic Single-Table Generator
      </h3>

      <div style={{
        padding: '16px',
        borderRadius: 'var(--radius-md)',
        background: 'linear-gradient(135deg, rgba(15, 28, 63, 0.03) 0%, rgba(37, 99, 235, 0.03) 100%)',
        border: '1px solid rgba(15, 28, 63, 0.06)',
        fontSize: '0.9rem',
        color: 'var(--text-secondary)'
      }}>
        💡 <strong>Quick Flat Table Generator:</strong> Configure a flat list of columns and generate realistic mock tables instantly using Python standard random generators.
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <div className="form-group" style={{ maxWidth: '300px' }}>
          <label htmlFor="num-records" style={{ fontWeight: '600' }}>Record Count to Generate</label>
          <input
            id="num-records"
            type="number"
            value={numRecords}
            onChange={(e) => setNumRecords(e.target.value)}
            min="1"
            max="100000"
            disabled={isGenerating}
            required
          />
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <label style={{ fontWeight: '600', color: 'var(--primary)' }}>Column Definitions</label>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {fields.map((field, idx) => (
              <div
                key={idx}
                style={{
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-md)',
                  padding: '18px',
                  background: '#f8fafc',
                  position: 'relative',
                  boxShadow: 'var(--shadow-sm)'
                }}
              >
                <button
                  type="button"
                  onClick={() => handleRemoveField(idx)}
                  style={{
                    position: 'absolute',
                    top: '14px',
                    right: '14px',
                    background: 'none',
                    border: 'none',
                    color: 'var(--danger)',
                    cursor: 'pointer',
                    fontSize: '1rem',
                    fontWeight: 'bold',
                    padding: '4px'
                  }}
                  title="Remove Column"
                >
                  ✕
                </button>

                <div className="form-row-3" style={{ gap: '12px', marginBottom: '12px' }}>
                  <div className="form-group" style={{ marginBottom: 0 }}>
                    <label>Column Name</label>
                    <input
                      type="text"
                      value={field.name}
                      placeholder="e.g. status, age, user_id"
                      onChange={(e) => handleFieldChange(idx, 'name', e.target.value.replace(/\s+/g, '_').toLowerCase())}
                      required
                    />
                  </div>

                  <div className="form-group" style={{ marginBottom: 0 }}>
                    <label>Data Type</label>
                    <select
                      value={field.type}
                      onChange={(e) => handleFieldChange(idx, 'type', e.target.value)}
                    >
                      <option value="int">Integer</option>
                      <option value="float">Float</option>
                      <option value="string">String (Random alphanumeric)</option>
                      <option value="boolean">Boolean</option>
                      <option value="enum">Categorical Enum</option>
                      <option value="date">Date Range</option>
                      <option value="pattern">Pattern ID (Prefix + Seq)</option>
                      <option value="name">Full Name</option>
                      <option value="email">Email Address</option>
                      <option value="phone">Phone Number</option>
                      <option value="city">City</option>
                      <option value="country">Country</option>
                      <option value="company">Company</option>
                      <option value="address">Street Address</option>
                    </select>
                  </div>

                  {/* Contextual Options */}
                  {(field.type === 'int' || field.type === 'float') && (
                    <div style={{ display: 'flex', gap: '8px' }}>
                      <div className="form-group" style={{ marginBottom: 0, flex: 1 }}>
                        <label>Min</label>
                        <input
                          type="number"
                          step={field.type === 'float' ? '0.01' : '1'}
                          value={field.min !== undefined ? field.min : ''}
                          placeholder="0"
                          onChange={(e) => handleFieldChange(idx, 'min', e.target.value)}
                          required
                        />
                      </div>
                      <div className="form-group" style={{ marginBottom: 0, flex: 1 }}>
                        <label>Max</label>
                        <input
                          type="number"
                          step={field.type === 'float' ? '0.01' : '1'}
                          value={field.max !== undefined ? field.max : ''}
                          placeholder="100"
                          onChange={(e) => handleFieldChange(idx, 'max', e.target.value)}
                          required
                        />
                      </div>
                    </div>
                  )}

                  {field.type === 'pattern' && (
                    <div className="form-group" style={{ marginBottom: 0 }}>
                      <label>ID Prefix</label>
                      <input
                        type="text"
                        value={field.prefix || ''}
                        placeholder="e.g. PAT, TRX"
                        onChange={(e) => handleFieldChange(idx, 'prefix', e.target.value)}
                        required
                      />
                    </div>
                  )}

                  {field.type === 'email' && (
                    <div className="form-group" style={{ marginBottom: 0 }}>
                      <label>Depends On (Parent Name Column)</label>
                      <select
                        value={field.depends_on || ''}
                        onChange={(e) => handleFieldChange(idx, 'depends_on', e.target.value)}
                      >
                        <option value="">-- None (Random) --</option>
                        {fields
                          .filter((f, fIdx) => fIdx !== idx && f.name)
                          .map((f) => (
                            <option key={f.name} value={f.name}>{f.name}</option>
                          ))}
                      </select>
                    </div>
                  )}
                </div>

                {/* Categories Extra Config */}
                {field.type === 'enum' && (
                  <div className="form-row" style={{ gap: '12px', marginBottom: '12px' }}>
                    <div className="form-group" style={{ marginBottom: 0 }}>
                      <label>Categorical Choices (comma-separated)</label>
                      <input
                        type="text"
                        value={field.values || ''}
                        placeholder="e.g. Active, Pending, Inactive"
                        onChange={(e) => handleFieldChange(idx, 'values', e.target.value)}
                        required
                      />
                    </div>
                    <div className="form-group" style={{ marginBottom: 0 }}>
                      <label>Weights (comma-separated, optional)</label>
                      <input
                        type="text"
                        value={field.weights || ''}
                        placeholder="e.g. 70, 20, 10"
                        onChange={(e) => handleFieldChange(idx, 'weights', e.target.value)}
                      />
                    </div>
                  </div>
                )}

                {/* Dates Extra Config */}
                {field.type === 'date' && (
                  <div className="form-row" style={{ gap: '12px', marginBottom: '12px' }}>
                    <div className="form-group" style={{ marginBottom: 0 }}>
                      <label>Start Date</label>
                      <input
                        type="date"
                        value={field.start_date || '2020-01-01'}
                        onChange={(e) => handleFieldChange(idx, 'start_date', e.target.value)}
                        required
                      />
                    </div>
                    <div className="form-group" style={{ marginBottom: 0 }}>
                      <label>End Date</label>
                      <input
                        type="date"
                        value={field.end_date || '2025-12-31'}
                        onChange={(e) => handleFieldChange(idx, 'end_date', e.target.value)}
                        required
                      />
                    </div>
                  </div>
                )}

                {/* Constraints & Nullability Row */}
                <div style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '24px',
                  marginTop: '12px',
                  paddingTop: '12px',
                  borderTop: '1px solid var(--border)',
                  flexWrap: 'wrap'
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <input
                      type="checkbox"
                      id={`unique_${idx}`}
                      checked={field.unique || false}
                      onChange={(e) => handleFieldChange(idx, 'unique', e.target.checked)}
                      style={{ width: 'auto', cursor: 'pointer' }}
                    />
                    <label htmlFor={`unique_${idx}`} style={{ margin: 0, cursor: 'pointer', fontWeight: 600 }}>
                      Unique Constraint
                    </label>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <input
                      type="checkbox"
                      id={`nullable_${idx}`}
                      checked={field.nullable || false}
                      onChange={(e) => handleFieldChange(idx, 'nullable', e.target.checked)}
                      style={{ width: 'auto', cursor: 'pointer' }}
                    />
                    <label htmlFor={`nullable_${idx}`} style={{ margin: 0, cursor: 'pointer', fontWeight: 600 }}>
                      Allow Null Values
                    </label>
                  </div>

                  {field.nullable && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexGrow: 1, minWidth: '220px' }}>
                      <label style={{ margin: 0, fontSize: '0.8rem', whiteSpace: 'nowrap' }}>
                        Null Probability: <strong>{parseFloat(field.null_probability || 0).toFixed(2)}</strong>
                      </label>
                      <input
                        type="range"
                        min="0.0"
                        max="1.0"
                        step="0.05"
                        value={field.null_probability || 0.0}
                        onChange={(e) => handleFieldChange(idx, 'null_probability', parseFloat(e.target.value))}
                        style={{
                          flexGrow: 1,
                          accentColor: 'var(--primary-light)',
                          height: '6px',
                          borderRadius: '3px',
                          cursor: 'pointer'
                        }}
                      />
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleAddField}
            style={{ width: 'auto', alignSelf: 'flex-start', marginTop: '10px' }}
          >
            ➕ Add Column Field
          </button>
        </div>

        {/* Collapsible Custom Formulas Section */}
        <div style={{
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          background: '#ffffff',
          overflow: 'hidden',
          marginTop: '10px'
        }}>
          <div 
            onClick={() => setFormulasCollapsed(!formulasCollapsed)}
            style={{
              padding: '16px 20px',
              background: '#f8fafc',
              borderBottom: formulasCollapsed ? 'none' : '1px solid var(--border)',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              cursor: 'pointer',
              userSelect: 'none'
            }}
          >
            <span style={{ fontWeight: '600', color: 'var(--primary)', display: 'flex', alignItems: 'center', gap: '8px' }}>
              🧮 Custom Formulas (Optional)
            </span>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              {formulasCollapsed ? '▶ Expand' : '▼ Collapse'}
            </span>
          </div>

          {!formulasCollapsed && (
            <div style={{ padding: '20px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: '1.5' }}>
                Define formulas to compute new fields from other fields in each row. Supports Python-like expressions (e.g. <code>price * qty</code> or <code>"Fail" if deviation_flag else "Pass"</code>). Formulas are evaluated in order.
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {customFormulas.map((formula, idx) => (
                  <div key={idx} style={{
                    border: '1px dashed var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '16px',
                    background: '#fcfcfc',
                    position: 'relative'
                  }}>
                    <button
                      type="button"
                      onClick={() => handleRemoveFormula(idx)}
                      style={{
                        position: 'absolute',
                        top: '10px',
                        right: '10px',
                        background: 'none',
                        border: 'none',
                        color: 'var(--danger)',
                        cursor: 'pointer',
                        fontSize: '0.85rem',
                        fontWeight: 'bold'
                      }}
                    >
                      ✕ Remove
                    </button>

                    <div className="form-row" style={{ gap: '12px', marginBottom: '12px' }}>
                      <div className="form-group" style={{ marginBottom: 0 }}>
                        <label>Target Field Name</label>
                        <input
                          type="text"
                          value={formula.target_field}
                          placeholder="e.g. deviation_flag, net_amount"
                          onChange={(e) => handleFormulaChange(idx, 'target_field', e.target.value.replace(/\s+/g, '_').toLowerCase())}
                          required
                        />
                      </div>
                      <div className="form-group" style={{ marginBottom: 0 }}>
                        <label>Field Type</label>
                        <select
                          value={formula.field_type}
                          onChange={(e) => handleFormulaChange(idx, 'field_type', e.target.value)}
                        >
                          <option value="float">Float</option>
                          <option value="int">Integer</option>
                          <option value="bool">Boolean</option>
                          <option value="str">String</option>
                        </select>
                      </div>
                    </div>

                    <div className="form-group" style={{ marginBottom: '12px' }}>
                      <label>Formula Expression</label>
                      <textarea
                        rows="2"
                        value={formula.expression}
                        placeholder="e.g. age > 60 or (price * qty) > 1000"
                        onChange={(e) => handleFormulaChange(idx, 'expression', e.target.value)}
                        required
                        style={{
                          width: '100%',
                          padding: '10px 14px',
                          fontFamily: 'monospace',
                          fontSize: '0.9rem',
                          background: '#ffffff',
                          border: '1px solid var(--border)',
                          borderRadius: 'var(--radius-sm)',
                          outline: 'none',
                          resize: 'vertical'
                        }}
                      />
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => handleTestFormula(idx)}
                        style={{ width: 'auto', padding: '6px 12px', fontSize: '0.8rem' }}
                      >
                        🧪 Test Formula
                      </button>

                      {formulaTestResults[idx] && (
                        <div style={{ fontSize: '0.85rem', fontWeight: '500' }}>
                          {formulaTestResults[idx].loading ? (
                            <span style={{ color: 'var(--info)' }}>Checking...</span>
                          ) : formulaTestResults[idx].valid ? (
                            <span style={{ color: 'var(--success)' }}>
                              ✓ Valid! Mock Result: <code>{JSON.stringify(formulaTestResults[idx].result)}</code>
                            </span>
                          ) : (
                            <span style={{ color: 'var(--danger)' }}>
                              ✗ Error: {formulaTestResults[idx].error}
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleAddFormula}
                style={{ width: 'auto', alignSelf: 'flex-start' }}
              >
                ➕ Add Custom Formula
              </button>
            </div>
          )}
        </div>

        <button
          type="submit"
          className="btn btn-primary"
          disabled={isGenerating || !isConnected}
          style={{ marginTop: '10px' }}
        >
          {isGenerating ? (
            <>
              <div className="spinner"></div> Generating Dynamic Table...
            </>
          ) : (
            '🚀 Generate Flat Dataset'
          )}
        </button>
      </form>
    </div>
  );
}
