# Insurance Claims REST API

A production-quality REST API for ingesting and processing insurance claim data from CSV files.

## Features
- **CSV Upload & Validation**: Import customer, policy, and claims CSV files with row-level validation
- **Business Logic**: Enforce claim payout rules (50% reduction for under 18, -10% for flood in CA, cap at coverage limit)
- **SQLite Storage**: Persistent data store with SQLAlchemy ORM models
- **Comprehensive Endpoints**: Query claims, customers, generate state-level reports
- **Data Cleaning**: Pandas-based CSV normalization and validation
- **Structured Logging**: Python logging for debugging and monitoring
- **Test Coverage**: Pytest unit tests for health check and CSV upload workflow

## Setup

### Using Python 3.11+ (Recommended)

```bash
# Clone/navigate to project directory
cd Insurance Project

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Run the API Server
```bash
uvicorn app.main:app --reload
```
Server will be available at: `http://127.0.0.1:8000`

### Run Tests
```bash
pytest -v
```

## API Endpoints

### Health & System
- `GET /health` - Server health status and database connectivity

### Claims Management
- `POST /upload` - Import customer, policy, and claims CSV files
  - **Files**: `customer_file`, `policy_file`, `claims_file` (multipart form-data)
  - **Returns**: Import summary with row counts and rejected records
  
- `GET /claims/{claim_id}` - Retrieve claim details by ID
  
- `GET /claims?customer_id=C1` - Search claims by customer ID

### Customer Analytics
- `GET /customers/top?n=10` - Top N customers by total claims

### Reports
- `GET /reports/state` - Claim summary by state

## Business Rules

**Claim Payout Calculation**:
1. Base payout = loss_amount
2. If customer age < 18: apply 50% reduction
3. If cause = 'Flood' AND state = 'CA': apply -10% adjustment
4. Cap final payout at policy coverage_limit

## Data Models

### Customer
- `customer_id`: Unique identifier
- `name`: Customer name
- `age`: Age in years
- `city`, `state`: Location

### Policy
- `policy_id`: Unique identifier
- `customer_id`: Foreign key to Customer
- `issue_date`: Policy effective date
- `coverage_limit`: Maximum payout amount

### Claim
- `claim_id`: Unique identifier
- `policy_id`: Foreign key to Policy
- `customer_id`: Foreign key to Customer
- `claim_date`, `loss_date`: Dates
- `loss_amount`: Reported loss value
- `cause`: Cause of loss (Fire, Flood, Theft, etc.)
- `final_payout`: Calculated payout (after rules applied)
- `fraud_flag`: Boolean fraud indicator

## Project Structure
```
Insurance Project/
├── app/
│   ├── main.py                 # FastAPI app & endpoints
│   ├── database.py             # SQLAlchemy engine & session
│   ├── models.py               # ORM models (Customer, Policy, Claim)
│   └── services/
│       └── import_service.py   # CSV import & business logic
├── tests/
│   └── test_api.py             # Pytest test suite
├── requirements.txt            # Python dependencies
└── README.md                   # This file
```

## Dependencies
- **FastAPI** 0.110.0 - Web framework
- **SQLAlchemy** 2.0.31 - ORM
- **Pandas** 3.0.1 - Data processing
- **Pydantic** 1.10.13 - Data validation
- **SQLite3** - Database (built-in)
- **Pytest** 8.3.3 - Testing

## Assumptions & Notes
- CSV files must contain exact column names (customer_id, name, age, city, state, etc.)
- Invalid/missing rows are rejected with reason codes in upload response
- Database file (`insurance.db`) is created automatically on first run
- All timestamps are stored in UTC
- Fraud flagging is based on configurable rules in `import_service.py`

## Sample Request

```bash
# Upload CSV files
curl -X POST http://localhost:8000/upload \
  -F "customer_file=@customer.csv" \
  -F "policy_file=@policy.csv" \
  -F "claims_file=@claims.csv"

# Get claim details
curl http://localhost:8000/claims/CL1

# Get top 5 customers
curl "http://localhost:8000/customers/top?n=5"

# Get state report
curl http://localhost:8000/reports/state
```

## Development Status
✅ Core API complete with all endpoints implemented  
✅ Business logic and payout calculations implemented  
✅ Tests passing (health check & CSV import workflow)  
✅ Database schema creation on startup  
✅ Error handling and logging configured  

## License
Internal Use Only
