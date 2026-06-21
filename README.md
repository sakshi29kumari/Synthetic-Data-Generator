# Synthetic Pharma Data Generator

## Project Documentation & Setup Guide

This project generates realistic, synthetic pharmaceutical datasets using an AI state-graph pipeline. It simulates data for Healthcare Professionals (HCPs), Prescription/Rx Sales (RX), and Sales Representative Activities (Rep Activity). It also provides a **Dynamic Custom Pipeline** that lets you import excel spreadsheets, profile them using a semantic engine, and generate complex custom datasets.

The project consists of a FastAPI backend and a Vite + React frontend dashboard.

---

## Key Features

- **Standard Pharma Mode**: Choose dataset counts, target regions, therapeutic specialties, and simulation dates for HCP, RX, and Rep activity.
- **Dynamic Custom Schema Mode**: Import data dictionaries, configure custom schemas, and generate any dataset structure.
- **Semantic Resolution Engine**: Automatic profiling of column semantic types (e.g. `PERSON_NAME`, `EMAIL`, `DATE`, `AMOUNT`) using normalized aliases, fuzzy similarity matching, spelling correction, relationship contexts, description overrides, and fallbacks.
- **Robust Date Range Generator**: Binds date columns to generators, enforces start/end date logic (with auto-swapping of reversed boundaries), and automatically filters out invalid categories/enum constraints.
- **Interactive Previews**: View standard tabbed records or custom dynamic tables mapped to column headers.
- **Consolidated Exports**: Download compiled CSVs (or ZIPs for standard pharma) of generated datasets directly.
- **Live Indicator Panel**: Live status panel showing whether the React frontend is connected to the FastAPI backend.

---

## Directory Structure

```text
Synthetic_Pharma_Data_Generator/
├── Backend/
│   ├── main.py
│   ├── database/
│   ├── generator/
│   │   └── dynamic_generator.py
│   ├── dynamic/
│   │   ├── blueprint_generator.py
│   │   ├── column_intelligence.py
│   │   ├── synthetic_data_generator.py
│   │   ├── generators/
│   │   │   └── date_generator.py
│   │   ├── test_column_intelligence.py
│   │   └── test_synthetic_data_generator.py
│   ├── graph/
│   └── models/
├── Frontend/
│   └── data_generator/
│       ├── src/
│       │   ├── api/
│       │   ├── components/
│       │   │   └── DynamicSchemaEditor.jsx
│       │   ├── App.jsx
│       │   └── index.css
│       └── vite.config.js
└── README.md
```

---

## Setup & Running the Project

Follow these steps to run both the backend and frontend servers on your local machine.

### Step 1: Set Up & Start the Backend

1. Navigate to the `Backend` directory:
   ```bash
   cd Backend
   ```
2. Activate the Python virtual environment:
   - If you haven't created one yet, run:
     ```bash
     python -m venv venv
     ```
   - Activate it:
     ```bash
     venv\Scripts\activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Create database tables:
   ```bash
   python create_tables.py
   ```
5. Launch the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```
   The backend will run on `http://127.0.0.1:8000`.

### Step 2: Set Up & Start the Frontend

1. Open a new terminal and navigate to the frontend:
   ```bash
   cd Frontend/data_generator
   ```
2. Install Node dependencies:
   ```bash
   npm install
   ```
3. Launch the React development server:
   ```bash
   npm run dev
   ```
   The frontend will run on `http://localhost:5173`. Open this in your browser to access the dashboard.

---

## Running Automated Tests

To run the unit tests for the Dynamic Custom Pipeline and Semantic Resolution Engine, run the following commands in the `Backend` directory:

```bash
# Run column intelligence tests
python -m unittest dynamic.test_column_intelligence

# Run synthetic data generator tests
python -m unittest dynamic.test_synthetic_data_generator

# Discover and run all dynamic package tests
python -m unittest discover -s dynamic -p "test_*.py"
```

---

## API Endpoints Summary

- `POST /generate`: Starts the LangGraph generation pipeline using your configuration payload (standard or custom schema).
- `GET /preview/{batch_id}`: Retrieves preview records (custom dynamic columns or standard tabbed pharma) for a specific batch.
- `GET /download/{batch_id}`: Exports the batch dataset as CSV (custom) or combined ZIP (standard pharma).
- `GET /`: Home test route to check server availability.
