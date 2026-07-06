from datetime import datetime

from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Customer(Base):
    __tablename__ = 'customers'

    customer_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)

    policies: Mapped[list['Policy']] = relationship(back_populates='customer', cascade='all, delete-orphan')
    claims: Mapped[list['Claim']] = relationship(back_populates='customer', cascade='all, delete-orphan')


class Policy(Base):
    __tablename__ = 'policies'

    policy_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey('customers.customer_id'), nullable=False)
    issue_date: Mapped[str] = mapped_column(String(20), nullable=False)
    coverage_limit: Mapped[float] = mapped_column(Float, nullable=False)

    customer: Mapped[Customer] = relationship(back_populates='policies')
    claims: Mapped[list['Claim']] = relationship(back_populates='policy', cascade='all, delete-orphan')


class Claim(Base):
    __tablename__ = 'claims'

    claim_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    policy_id: Mapped[str] = mapped_column(ForeignKey('policies.policy_id'), nullable=False)
    customer_id: Mapped[str] = mapped_column(ForeignKey('customers.customer_id'), nullable=False)
    claim_date: Mapped[str] = mapped_column(String(20), nullable=False)
    loss_date: Mapped[str] = mapped_column(String(20), nullable=False)
    loss_amount: Mapped[float] = mapped_column(Float, nullable=False)
    cause: Mapped[str] = mapped_column(String(100), nullable=False)
    final_payout: Mapped[float] = mapped_column(Float, nullable=False)
    fraud_flag: Mapped[str] = mapped_column(String(20), default='No')

    policy: Mapped[Policy] = relationship(back_populates='claims')
    customer: Mapped[Customer] = relationship(back_populates='claims')
