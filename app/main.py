import logging
from datetime import datetime
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine, get_db
from app.services.import_service import ImportService

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('insurance_api')

app = FastAPI(title='Insurance Claims API', version='1.0.0')


@app.on_event('startup')
def startup_event() -> None:
    Base.metadata.create_all(bind=engine)


@app.get('/health')
def health() -> dict[str, Any]:
    try:
        with SessionLocal() as session:
            session.execute(text('SELECT 1'))
        return {'status': 'healthy', 'database': 'connected', 'uptime': 'online'}
    except SQLAlchemyError as exc:
        logger.exception('Health check failed')
        raise HTTPException(status_code=500, detail='Database unavailable') from exc


@app.post('/upload')
def upload_files(
    customer_file: UploadFile = File(...),
    policy_file: UploadFile = File(...),
    claims_file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        service = ImportService(db)
        result = service.import_datasets(customer_file.file, policy_file.file, claims_file.file)
        logger.info('Upload completed', extra={'result': result})
        return result
    except ValueError as exc:
        logger.exception('Validation error during upload')
        return JSONResponse(status_code=422, content={'error': 'ValidationError', 'message': str(exc)})
    except SQLAlchemyError as exc:
        logger.exception('Database error during upload')
        return JSONResponse(status_code=500, content={'error': 'DatabaseError', 'message': 'Failed to import data'})
    except Exception as exc:
        logger.exception('Unexpected upload error')
        return JSONResponse(status_code=500, content={'error': 'InternalServerError', 'message': str(exc)})


@app.get('/claims/{claim_id}')
def get_claim(claim_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    service = ImportService(db)
    result = service.get_claim_details(claim_id)
    if not result:
        raise HTTPException(status_code=404, detail='Claim not found')
    return result


@app.get('/claims')
def search_claims(
    city: str | None = None,
    state: str | None = None,
    cause: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    min_payout: float | None = None,
    max_payout: float | None = None,
    sort_by: str = 'claim_date',
    sort_order: str = 'asc',
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    service = ImportService(db)
    filters = {
        'city': city,
        'state': state,
        'cause': cause,
        'start_date': start_date,
        'end_date': end_date,
        'min_payout': min_payout,
        'max_payout': max_payout,
        'sort_by': sort_by,
        'sort_order': sort_order,
    }
    return service.search_claims(filters)


@app.get('/customers/top')
def top_customers(n: int = Query(10, ge=1), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    service = ImportService(db)
    return service.top_customers(n)


@app.get('/reports/state')
def state_report(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    service = ImportService(db)
    return service.state_report()
