import logging
from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import Claim, Customer, Policy

logger = logging.getLogger(__name__)


class ImportService:
    def __init__(self, db: Session):
        self.db = db

    def import_datasets(self, customer_file, policy_file, claims_file) -> dict[str, Any]:
        customer_df = self._read_csv(customer_file)
        policy_df = self._read_csv(policy_file)
        claims_df = self._read_csv(claims_file)

        customer_df = self._clean_customer_df(customer_df)
        policy_df = self._clean_policy_df(policy_df)
        claims_df = self._clean_claim_df(claims_df)

        errors: list[str] = []
        inserted = 0
        rejected = 0

        existing_customer_ids = {row[0] for row in self.db.query(Customer.customer_id).all()}
        existing_policy_ids = {row[0] for row in self.db.query(Policy.policy_id).all()}
        existing_claim_ids = {row[0] for row in self.db.query(Claim.claim_id).all()}

        for _, row in customer_df.iterrows():
            if row['customer_id'] in existing_customer_ids:
                errors.append(f"Duplicate Customer ID: {row['customer_id']}")
                rejected += 1
                continue
            customer = Customer(
                customer_id=row['customer_id'],
                name=row['name'],
                age=int(row['age']),
                city=row['city'],
                state=row['state'],
            )
            self.db.add(customer)
            existing_customer_ids.add(row['customer_id'])
            inserted += 1

        for _, row in policy_df.iterrows():
            if row['policy_id'] in existing_policy_ids:
                errors.append(f"Duplicate Policy ID: {row['policy_id']}")
                rejected += 1
                continue
            if row['customer_id'] not in existing_customer_ids:
                errors.append(f"Policy references missing customer: {row['policy_id']}")
                rejected += 1
                continue
            policy = Policy(
                policy_id=row['policy_id'],
                customer_id=row['customer_id'],
                issue_date=row['issue_date'],
                coverage_limit=float(row['coverage_limit']),
            )
            self.db.add(policy)
            existing_policy_ids.add(row['policy_id'])
            inserted += 1

        for _, row in claims_df.iterrows():
            if row['claim_id'] in existing_claim_ids:
                errors.append(f"Duplicate Claim ID: {row['claim_id']}")
                rejected += 1
                continue
            if row['policy_id'] not in existing_policy_ids:
                errors.append(f"Policy not found: {row['policy_id']}")
                rejected += 1
                continue
            policy = self.db.get(Policy, row['policy_id'])
            if policy is None:
                errors.append(f"Policy not found: {row['policy_id']}")
                rejected += 1
                continue
            if row['loss_amount'] < 0:
                errors.append(f"Negative loss amount: {row['claim_id']}")
                rejected += 1
                continue
            if row['claim_date'] < policy.issue_date:
                errors.append(f"Claim date before policy issue date: {row['claim_id']}")
                rejected += 1
                continue
            if row['loss_date'] > date.today().strftime('%Y-%m-%d'):
                errors.append(f"Loss date in future: {row['claim_id']}")
                rejected += 1
                continue

            payout = self._calculate_payout(row, policy)
            customer = self.db.get(Customer, policy.customer_id)
            fraud_flag = 'Potential Fraud' if self._customer_claim_count(customer.customer_id) > 5 else 'No'

            claim = Claim(
                claim_id=row['claim_id'],
                policy_id=row['policy_id'],
                customer_id=policy.customer_id,
                claim_date=row['claim_date'],
                loss_date=row['loss_date'],
                loss_amount=float(row['loss_amount']),
                cause=row['cause'],
                final_payout=payout,
                fraud_flag=fraud_flag,
            )
            self.db.add(claim)
            existing_claim_ids.add(row['claim_id'])
            inserted += 1

        self.db.commit()
        logger.info('Upload summary', extra={'inserted': inserted, 'rejected': rejected, 'errors': errors})
        return {'total_records': len(customer_df) + len(policy_df) + len(claims_df), 'inserted': inserted, 'rejected': rejected, 'errors': errors}

    def _clean_customer_df(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = [c.strip().lower() for c in df.columns]
        required = {'customer_id', 'name', 'age', 'city', 'state'}
        missing = required.difference(df.columns)
        if missing:
            raise ValueError(f'Missing customer columns: {sorted(missing)}')
        for col in ['customer_id', 'name', 'city', 'state']:
            df[col] = df[col].astype(str).str.strip()
        df['age'] = pd.to_numeric(df['age'], errors='coerce').fillna(0).astype(int)
        df = df.drop_duplicates(subset=['customer_id'])
        return df

    def _clean_policy_df(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = [c.strip().lower() for c in df.columns]
        required = {'policy_id', 'customer_id', 'issue_date', 'coverage_limit'}
        missing = required.difference(df.columns)
        if missing:
            raise ValueError(f'Missing policy columns: {sorted(missing)}')
        for col in ['policy_id', 'customer_id']:
            df[col] = df[col].astype(str).str.strip()
        df['issue_date'] = pd.to_datetime(df['issue_date'], errors='coerce').dt.strftime('%Y-%m-%d')
        df['coverage_limit'] = pd.to_numeric(df['coverage_limit'], errors='coerce').fillna(0.0)
        df = df.drop_duplicates(subset=['policy_id'])
        return df

    def _clean_claim_df(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = [c.strip().lower() for c in df.columns]
        required = {'claim_id', 'policy_id', 'claim_date', 'loss_date', 'loss_amount', 'cause'}
        missing = required.difference(df.columns)
        if missing:
            raise ValueError(f'Missing claim columns: {sorted(missing)}')
        for col in ['claim_id', 'policy_id', 'cause']:
            df[col] = df[col].astype(str).str.strip()
        df['claim_date'] = pd.to_datetime(df['claim_date'], errors='coerce').dt.strftime('%Y-%m-%d')
        df['loss_date'] = pd.to_datetime(df['loss_date'], errors='coerce').dt.strftime('%Y-%m-%d')
        df['loss_amount'] = pd.to_numeric(df['loss_amount'], errors='coerce').fillna(0.0)
        df = df.drop_duplicates(subset=['claim_id'])
        return df

    def _calculate_payout(self, row: pd.DataFrame, policy: Policy) -> float:
        payout = float(row['loss_amount'])
        customer = self.db.get(Customer, policy.customer_id)
        if customer and customer.age < 18:
            payout *= 0.5
        if row['cause'].lower() == 'flood' and customer and customer.state.lower() == 'ca':
            payout *= 0.9
        payout = min(payout, float(policy.coverage_limit))
        return round(max(payout, 0.0), 2)

    def _customer_claim_count(self, customer_id: str) -> int:
        return self.db.query(Claim).filter(Claim.customer_id == customer_id).count()

    def _read_csv(self, file_obj) -> pd.DataFrame:
        return pd.read_csv(file_obj)

    def get_claim_details(self, claim_id: str) -> dict[str, Any] | None:
        claim = self.db.query(Claim).filter(Claim.claim_id == claim_id).first()
        if not claim:
            return None
        customer = self.db.get(Customer, claim.customer_id)
        policy = self.db.get(Policy, claim.policy_id)
        return {
            'claim': {
                'claim_id': claim.claim_id,
                'claim_date': claim.claim_date,
                'loss_date': claim.loss_date,
                'loss_amount': claim.loss_amount,
                'cause': claim.cause,
                'final_payout': claim.final_payout,
                'fraud_flag': claim.fraud_flag,
            },
            'customer': {
                'customer_id': customer.customer_id,
                'name': customer.name,
                'age': customer.age,
                'city': customer.city,
                'state': customer.state,
            },
            'policy': {
                'policy_id': policy.policy_id,
                'issue_date': policy.issue_date,
                'coverage_limit': policy.coverage_limit,
            },
        }

    def search_claims(self, filters: dict[str, Any]) -> list[dict[str, Any]]:
        query = self.db.query(Claim)
        if filters.get('city'):
            query = query.join(Customer).filter(Customer.city == filters['city'])
        if filters.get('state'):
            query = query.join(Customer).filter(Customer.state == filters['state'])
        if filters.get('cause'):
            query = query.filter(Claim.cause == filters['cause'])
        if filters.get('start_date'):
            query = query.filter(Claim.claim_date >= filters['start_date'])
        if filters.get('end_date'):
            query = query.filter(Claim.claim_date <= filters['end_date'])
        if filters.get('min_payout') is not None:
            query = query.filter(Claim.final_payout >= filters['min_payout'])
        if filters.get('max_payout') is not None:
            query = query.filter(Claim.final_payout <= filters['max_payout'])
        if filters.get('sort_by') and hasattr(Claim, filters['sort_by']):
            sort_field = getattr(Claim, filters['sort_by'])
            if filters.get('sort_order', 'asc') == 'asc':
                query = query.order_by(sort_field.asc())
            else:
                query = query.order_by(sort_field.desc())
        return [
            {
                'claim_id': claim.claim_id,
                'customer_name': self.db.get(Customer, claim.customer_id).name,
                'cause': claim.cause,
                'final_payout': claim.final_payout,
                'claim_date': claim.claim_date,
            }
            for claim in query.all()
        ]

    def top_customers(self, n: int) -> list[dict[str, Any]]:
        result = self.db.execute(
            text(
                'SELECT customer_id, SUM(final_payout) as total_payout FROM claims GROUP BY customer_id ORDER BY total_payout DESC LIMIT :limit'
            ),
            {'limit': n},
        ).all()
        return [
            {
                'customer_id': customer_id,
                'name': self.db.get(Customer, customer_id).name if self.db.get(Customer, customer_id) else None,
                'total_payout': round(float(total_payout), 2),
            }
            for customer_id, total_payout in result
        ]

    def state_report(self) -> list[dict[str, Any]]:
        result = self.db.execute(
            text(
                'SELECT state, COUNT(*) as total_claims, AVG(final_payout) as average_payout, MAX(final_payout) as max_payout, SUM(final_payout) as total_payout FROM claims JOIN customers ON claims.customer_id = customers.customer_id GROUP BY state'
            )
        ).all()
        return [
            {
                'state': state,
                'total_claims': total_claims,
                'average_payout': round(float(average_payout), 2) if average_payout is not None else 0.0,
                'max_payout': round(float(max_payout), 2) if max_payout is not None else 0.0,
                'total_payout': round(float(total_payout), 2) if total_payout is not None else 0.0,
            }
            for state, total_claims, average_payout, max_payout, total_payout in result
        ]
