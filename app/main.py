from decimal import Decimal
import datetime
import logging
import os
from typing import Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from app.domain.model import Loan
from app.service_layer import payment_plan_service
from app.service_layer.money import format_cop

logger = logging.getLogger(__name__)

app = FastAPI()

# Comma-separated list of allowed origins; defaults to any origin.
allowed_origins = [o.strip() for o in os.getenv("CORS_ALLOW_ORIGINS", "*").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Content-Type", "Authorization", "accept", "Origin", "Access-Control-Request-Method", "Access-Control-Request-Headers"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception("Unhandled error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


class PaymentPlanResponse(BaseModel):
    total_interest: Decimal
    total_months: int
    total_fee_insurance: Decimal
    inflexion_point: int
    interest_rate_per_month: Decimal
    total_paid: Decimal
    total_paid_plus_initial_payment: Decimal
    total_in_years: float
    reduced_years: float
    month_due: Decimal
    total_principal: Decimal
    file: List[str]

    def format_fields(self):
        return {
            "total_interest": format_cop(self.total_interest),
            "total_months": self.total_months,
            "total_fee_insurance": format_cop(self.total_fee_insurance),
            "inflexion_point_in_months": f"month {self.inflexion_point}: interest drops to 20% or less of the payment",
            "interest_rate_per_month": f"{self.interest_rate_per_month:.3%}",
            "total_paid": format_cop(self.total_paid),
            "total_paid_plus_initial_payment": format_cop(self.total_paid_plus_initial_payment),
            "total_in_years": self.total_in_years,
            "reduced_years": self.reduced_years,
            "month_due": format_cop(self.month_due),
            "total_principal": format_cop(self.total_principal),
            "payment_plan": self.file
        }


class LoanModel(BaseModel):
    property_price: Decimal = Field(gt=0)
    total_due: Decimal = Field(ge=Decimal("0.01"))
    interest_rate_per_year: Decimal = Field(gt=0)
    installments: int = Field(gt=0, le=600)
    fee_life_insurance: Decimal = Field(ge=0)
    fee_disaster_insurance: Decimal = Field(ge=0)
    monthly_principal: Decimal = Field(default=Decimal(0), ge=0)
    principal_dict: Dict[str, Decimal] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_amounts(self):
        if self.total_due > self.property_price:
            raise ValueError("total_due cannot exceed property_price")
        if any(amount < 0 for amount in self.principal_dict.values()):
            raise ValueError("principal_dict amounts cannot be negative")
        return self


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/credit/simulate")
async def simulate_credit(loan: LoanModel, first_due_date: str):
    try:
        first_due_date = datetime.datetime.strptime(first_due_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=422, detail="first_due_date must use the format YYYY-MM-DD")

    loan_obj = Loan(
        property_price=loan.property_price,
        total_due=loan.total_due,
        interest_rate_per_year=loan.interest_rate_per_year,
        installments=loan.installments,
        fee_life_insurance=loan.fee_life_insurance,
        fee_disaster_insurance=loan.fee_disaster_insurance,
        monthly_principal=loan.monthly_principal,
        principal_dict=loan.principal_dict,
    )

    payment_plan, file = payment_plan_service.generate(loan_obj, first_due_date)
    response_model = PaymentPlanResponse(
        total_interest=payment_plan.total_interest,
        total_months=payment_plan.total_months,
        total_fee_insurance=payment_plan.total_fee_insurance,
        inflexion_point=payment_plan.inflexion_point,
        interest_rate_per_month=payment_plan.interest_rate_per_month,
        total_paid=payment_plan.total_paid,
        total_paid_plus_initial_payment=payment_plan.total_paid + (loan_obj.property_price - loan_obj.total_due),
        total_in_years=payment_plan.total_in_years,
        reduced_years=payment_plan.reduced_years,
        month_due=payment_plan.month_due,
        total_principal=payment_plan.total_principal,
        file=file
    )

    return response_model.format_fields()
