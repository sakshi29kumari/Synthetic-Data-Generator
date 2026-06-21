// API Layer for Synthetic Pharma Data Generator

// Retrieve configurable base URL or fallback to relative path (Vite dev proxy handles this)
const API_BASE_URL = import.meta.env.VITE_API_URL || '';

/**
 * Generate synthetic pharma dataset
 * @param {Object} data - Generation request payload matching GenerateRequest schema
 * @returns {Promise<Object>} The response JSON state
 */
export async function generateData(data) {
  const response = await fetch(`${API_BASE_URL}/generate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Data generation failed. Please check inputs.');
  }

  return response.json();
}

/**
 * Fetch preview records for a specific batch ID
 * @param {string} batchId - The batch UUID
 * @returns {Promise<Object>} Object containing hcp, rx, and rep_activity lists
 */
export async function getPreview(batchId) {
  const response = await fetch(`${API_BASE_URL}/preview/${batchId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch preview data.');
  }

  return response.json();
}

/**
 * Trigger download of the batch dataset as a consolidated CSV
 * @param {string} batchId - The batch UUID
 */
export function downloadCSV(batchId) {
  const url = `${API_BASE_URL}/download/${batchId}`;
  
  // Create an anchor tag and trigger a programmatic click to trigger native browser download
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', `synthetic_pharma_data_${batchId}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}



/**
 * Fetch list of previously generated datasets from database
 * @returns {Promise<Array>} List of dataset records
 */
export async function getDatasets() {
  const response = await fetch(`${API_BASE_URL}/datasets`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch datasets list.');
  }

  return response.json();
}


/**
 * Generate synthetic dynamic single-table dataset
 * @param {Object} data - DynamicRequest payload containing num_records and fields
 * @returns {Promise<Object>} The response JSON state
 */
export async function generateDynamicData(data) {
  const response = await fetch(`${API_BASE_URL}/generate/dynamic`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Dynamic single-table generation failed.');
  }

  return response.json();
}

/**
 * Validate a custom formula expression against a mock sample row
 * @param {string} expression - The custom formula expression string
 * @param {Object} sampleRow - Mock values for each column field
 * @returns {Promise<Object>} The validation response containing { valid, result, error }
 */
export async function validateFormula(expression, sampleRow) {
  const response = await fetch(`${API_BASE_URL}/validate-formula`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ expression, sample_row: sampleRow }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Formula validation failed.');
  }

  return response.json();
}

/**
 * Upload any Excel, CSV, JSON, or PDF file to extract its schema.
 * @param {File} file - The file to upload.
 * @returns {Promise<Object>} Response containing {status, schema_id, schema}.
 */
export async function extractSchema(file) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/schema/extract`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Universal schema extraction failed.');
  }

  return response.json();
}

/**
 * Retrieve the list of all extracted and stored schemas.
 * @returns {Promise<Array>} List of schemas metadata.
 */
export async function listSchemas() {
  const response = await fetch(`${API_BASE_URL}/schema/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch schemas list.');
  }

  return response.json();
}

/**
 * Get a specific schema by ID.
 * @param {string} schemaId - The UUID of the schema.
 * @returns {Promise<Object>} The schema configuration JSON.
 */
export async function getSchema(schemaId) {
  const response = await fetch(`${API_BASE_URL}/schema/${schemaId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch schema.');
  }

  return response.json();
}

/**
 * Delete a specific schema by ID.
 * @param {string} schemaId - The UUID of the schema.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deleteSchema(schemaId) {
  const response = await fetch(`${API_BASE_URL}/schema/${schemaId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete schema.');
  }

  return response.json();
}


// ============================================================
// Blueprint Generator API
// ============================================================

/**
 * Generate a blueprint from an existing enriched schema.
 * @param {string} schemaId - The UUID of the enriched schema.
 * @returns {Promise<Object>} Response containing {status, blueprint_id, blueprint}.
 */
export async function generateBlueprint(schemaId) {
  const response = await fetch(`${API_BASE_URL}/blueprint/generate/${schemaId}`, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Blueprint generation failed.');
  }

  return response.json();
}

/**
 * Retrieve the list of all stored blueprints.
 * @returns {Promise<Array>} List of blueprint metadata.
 */
export async function listBlueprints() {
  const response = await fetch(`${API_BASE_URL}/blueprint/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch blueprints list.');
  }

  return response.json();
}

/**
 * Get a specific blueprint by ID.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Object>} The blueprint JSON.
 */
export async function getBlueprint(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/blueprint/${blueprintId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch blueprint.');
  }

  return response.json();
}

/**
 * Delete a specific blueprint by ID.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deleteBlueprint(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/blueprint/${blueprintId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete blueprint.');
  }

  return response.json();
}


// ============================================================
// Generation Planning API
// ============================================================

/**
 * Generate a generation plan from an existing blueprint.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Object>} Response containing {status, plan_id, plan}.
 */
export async function generatePlan(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/planning/generate/${blueprintId}`, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Generation planning failed.');
  }

  return response.json();
}

/**
 * Retrieve the list of all stored generation plans.
 * @returns {Promise<Array>} List of plan metadata.
 */
export async function listPlans() {
  const response = await fetch(`${API_BASE_URL}/planning/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch plans list.');
  }

  return response.json();
}

/**
 * Get a specific generation plan by ID.
 * @param {string} planId - The UUID of the plan.
 * @returns {Promise<Object>} The plan JSON.
 */
export async function getPlan(planId) {
  const response = await fetch(`${API_BASE_URL}/planning/${planId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch plan.');
  }

  return response.json();
}

/**
 * Delete a specific generation plan by ID.
 * @param {string} planId - The UUID of the plan.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deletePlan(planId) {
  const response = await fetch(`${API_BASE_URL}/planning/${planId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete plan.');
  }

  return response.json();
}


// ============================================================
// Relationship Discovery API
// ============================================================

/**
 * Discover relationships for a blueprint.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Object>} Response containing {status, graph_id, graph}.
 */
export async function discoverRelationships(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/relationships/discover/${blueprintId}`, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Relationship discovery failed.');
  }

  return response.json();
}

/**
 * List stored relationship graphs.
 * @returns {Promise<Array>} List of graph metadata.
 */
export async function listRelationshipGraphs() {
  const response = await fetch(`${API_BASE_URL}/relationships/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to list relationship graphs.');
  }

  return response.json();
}

/**
 * Get a specific relationship graph by ID.
 * @param {string} graphId - The UUID of the graph.
 * @returns {Promise<Object>} The graph JSON.
 */
export async function getRelationshipGraph(graphId) {
  const response = await fetch(`${API_BASE_URL}/relationships/${graphId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch relationship graph.');
  }

  return response.json();
}

/**
 * Delete a specific relationship graph by ID.
 * @param {string} graphId - The UUID of the graph.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deleteRelationshipGraph(graphId) {
  const response = await fetch(`${API_BASE_URL}/relationships/${graphId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete relationship graph.');
  }

  return response.json();
}


// ============================================================
// Data Modeling API
// ============================================================

/**
 * Generate a data model from a blueprint.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Object>} Response containing {status, model_id, model}.
 */
export async function generateDataModel(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/models/generate/${blueprintId}`, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Data model generation failed.');
  }

  return response.json();
}

/**
 * List stored data models.
 * @returns {Promise<Array>} List of model metadata.
 */
export async function listDataModels() {
  const response = await fetch(`${API_BASE_URL}/models/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to list data models.');
  }

  return response.json();
}

/**
 * Get a specific data model by ID.
 * @param {string} modelId - The UUID of the model.
 * @returns {Promise<Object>} The data model JSON.
 */
export async function getDataModel(modelId) {
  const response = await fetch(`${API_BASE_URL}/models/${modelId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch data model.');
  }

  return response.json();
}

/**
 * Delete a specific data model by ID.
 * @param {string} modelId - The UUID of the model.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deleteDataModel(modelId) {
  const response = await fetch(`${API_BASE_URL}/models/${modelId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete data model.');
  }

  return response.json();
}


// ============================================================
// Instance Planning API
// ============================================================

/**
 * Generate an instance plan from a blueprint.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @param {string} [strategy="Uniform"] - The allocation strategy.
 * @returns {Promise<Object>} Response containing {status, plan_id, plan}.
 */
export async function generateInstancePlan(blueprintId, strategy = 'Uniform') {
  const response = await fetch(`${API_BASE_URL}/instance-planning/generate/${blueprintId}?strategy=${strategy}`, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Instance planning failed.');
  }

  return response.json();
}

/**
 * List stored instance plans.
 * @returns {Promise<Array>} List of plan metadata.
 */
export async function listInstancePlans() {
  const response = await fetch(`${API_BASE_URL}/instance-planning/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to list instance plans.');
  }

  return response.json();
}

/**
 * Get a specific instance plan by ID.
 * @param {string} planId - The UUID of the plan.
 * @returns {Promise<Object>} The instance plan JSON.
 */
export async function getInstancePlan(planId) {
  const response = await fetch(`${API_BASE_URL}/instance-planning/${planId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch instance plan.');
  }

  return response.json();
}

/**
 * Delete a specific instance plan by ID.
 * @param {string} planId - The UUID of the plan.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deleteInstancePlan(planId) {
  const response = await fetch(`${API_BASE_URL}/instance-planning/${planId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete instance plan.');
  }

  return response.json();
}


// ============================================================
// Synthetic Data Generation API
// ============================================================

/**
 * Generate synthetic dataset from a blueprint.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @param {number} [batchSize=null] - Optional batch size.
 * @returns {Promise<Object>} Response containing {status, dataset_id, dataset, metadata}.
 */
export async function generateDataset(blueprintId, batchSize = null) {
  let url = `${API_BASE_URL}/generation/generate/${blueprintId}`;
  if (batchSize !== null) {
    url += `?batch_size=${batchSize}`;
  }
  
  const response = await fetch(url, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Synthetic data generation failed.');
  }

  return response.json();
}

/**
 * List stored generated datasets.
 * @returns {Promise<Array>} List of dataset metadata.
 */
export async function listDatasets() {
  const response = await fetch(`${API_BASE_URL}/generation/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to list datasets.');
  }

  return response.json();
}

/**
 * Get a specific dataset by ID.
 * @param {string} datasetId - The UUID of the dataset.
 * @returns {Promise<Object>} The dataset JSON.
 */
export async function getDataset(datasetId) {
  const response = await fetch(`${API_BASE_URL}/generation/${datasetId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch dataset.');
  }

  return response.json();
}

/**
 * Delete a specific dataset by ID.
 * @param {string} datasetId - The UUID of the dataset.
 * @returns {Promise<Object>} Deletion status.
 */
export async function deleteDataset(datasetId) {
  const response = await fetch(`${API_BASE_URL}/generation/${datasetId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to delete dataset.');
  }

  return response.json();
}

// ============================================================
// Constraint Engine APIs
// ============================================================

/**
 * Apply constraints to a dataset and resolve violations.
 * @param {string} datasetId - The UUID of the dataset.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @param {Array} [customConstraints=null] - Optional overrides.
 * @returns {Promise<Object>} Response containing {status, dataset_id, dataset, logs}.
 */
export async function applyConstraints(datasetId, blueprintId, customConstraints = null) {
  const response = await fetch(`${API_BASE_URL}/constraints/apply/${datasetId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      blueprint_id: blueprintId,
      custom_constraints: customConstraints,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to resolve constraints.');
  }

  return response.json();
}

/**
 * Extract default constraints from a blueprint.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Array>} List of extracted constraints.
 */
export async function getBlueprintConstraints(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/constraints/blueprints/${blueprintId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch blueprint constraints.');
  }

  return response.json();
}

/**
 * Save custom constraints configuration.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @param {Array} constraints - List of constraints.
 * @returns {Promise<Object>} Success status.
 */
export async function saveConstraints(blueprintId, constraints) {
  const response = await fetch(`${API_BASE_URL}/constraints/save/${blueprintId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ constraints }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to save constraints.');
  }

  return response.json();
}

/**
 * Load saved custom constraints configuration.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @returns {Promise<Array>} Custom constraints.
 */
export async function loadConstraints(blueprintId) {
  const response = await fetch(`${API_BASE_URL}/constraints/load/${blueprintId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to load custom constraints.');
  }

  return response.json();
}

// ============================================================
// Data Quality Pipeline APIs
// ============================================================

/**
 * Execute the data quality validation & repair pipeline.
 * @param {string} datasetId - The UUID of the dataset.
 * @param {string} blueprintId - The UUID of the blueprint.
 * @param {Array} [customRules=null] - List of custom business rules.
 * @param {Array} [customConstraints=null] - List of custom constraints.
 * @returns {Promise<Object>} The report data containing metrics, validation_errors, repairs, and dataset.
 */
export async function runQualityPipeline(datasetId, blueprintId, customRules = null, customConstraints = null) {
  const response = await fetch(`${API_BASE_URL}/quality/run/${datasetId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      blueprint_id: blueprintId,
      custom_rules: customRules,
      custom_constraints: customConstraints,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to run quality pipeline.');
  }

  return response.json();
}

/**
 * List all saved quality pipeline validation reports.
 * @returns {Promise<Array>} List of report metadata objects.
 */
export async function listQualityReports() {
  const response = await fetch(`${API_BASE_URL}/quality/reports/list`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to list quality reports.');
  }

  return response.json();
}

/**
 * Fetch a specific saved quality report.
 * @param {string} reportId - The UUID of the report.
 * @returns {Promise<Object>} The full report data.
 */
export async function getQualityReport(reportId) {
  const response = await fetch(`${API_BASE_URL}/quality/reports/${reportId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to fetch quality report.');
  }

  return response.json();
}



