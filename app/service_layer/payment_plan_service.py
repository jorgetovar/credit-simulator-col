from decimal import Decimal

from dateutil.relativedelta import relativedelta

from app.adapters.payment_printer import PaymentWriter
from app.domain.model import Due, PaymentPlan
from app.service_layer.money import cents, format_cop


class LoanSimulator:
    def __init__(self, loan):
        self.loan = loan
        self.rate = (1 + loan.interest_rate_per_year) ** (Decimal(1) / 12) - 1
        discount = (1 + self.rate) ** -loan.installments
        self.payment = cents(loan.total_due * self.rate / (1 - discount)
                             if self.rate else loan.total_due / loan.installments)

    def installment(self, balance, month, extra):
        loan = self.loan
        interest = cents(balance * self.rate)
        life = cents(balance * loan.fee_life_insurance / loan.total_due)
        insurance = life + loan.fee_disaster_insurance
        # Settle rounding differences at maturity and cap prepayments at payoff.
        capital = balance if month == loan.installments else min(balance, self.payment - interest)
        applied = min(extra, balance - capital)
        due = Due(interest, capital + interest + insurance, capital, life,
                  balance - capital - applied, insurance)
        return due, applied

    def extra_payment(self, date, month, writer):
        payments = self.loan.principal_dict
        extra = self.loan.monthly_principal
        for key in (date.strftime('%Y-%m-%d'), month):
            if key in payments:
                writer.write_line(f'principal extraordinary payment: {format_cop(payments[key])}')
                extra += payments[key]
        return extra

    def generate(self, first_due_date):
        result = PaymentPlan(interest_rate_per_month=self.rate)
        writer = PaymentWriter()
        writer.write_line('----- PAYMENT-PLAN -----\n')
        date = first_due_date
        balance = self.loan.total_due
        for month in range(1, self.loan.installments + 1):
            writer.write_line(f'----- current balance {format_cop(balance)} ----- ')
            writer.write_line(f'----- month plan {month} [{date}] ------')
            extra = self.extra_payment(date, month, writer)
            due, applied = self.installment(balance, month, extra)
            paid = due.month_payment + applied
            result.total_months = month
            if month == 1:
                result.month_due = due.month_payment
            if not result.inflexion_point and due.month_payment_interest * 5 <= paid:
                result.inflexion_point = month
                writer.write_line(f'**Inflexion point detected at month {month}**')
            result.total_principal += applied
            result.total_paid += paid
            result.total_fee_insurance += due.insurance
            result.total_interest += due.month_payment_interest
            balance = due.balance
            writer.write_due_information(
                due.insurance, due.month_payment, due.life_insurance, due.month_payment_interest,
                paid, due.month_capital, balance, min(self.loan.monthly_principal, applied), applied)
            date += relativedelta(months=1)
            if not balance:
                break

        result.total_in_years = result.total_months / 12
        result.reduced_years = (self.loan.installments - result.total_months) / 12
        self.write_summary(writer, result, date)
        return result, writer.file

    def write_summary(self, writer, result, date):
        loan = self.loan
        writer.write_line('*************************')
        writer.write_line('------ Overview ------')
        writer.write_overview(result, loan.monthly_principal)
        writer.write_line('------ loan ------')
        writer.write_loan(loan.property_price, loan.total_due, loan.interest_rate_per_year,
                          self.rate, loan.installments, loan.fee_life_insurance,
                          loan.fee_disaster_insurance, loan.property_price - loan.total_due)
        writer.write_line('------ time ------')
        writer.write_time(result, date, result.reduced_years)
        writer.write_line('*************************')


def generate(loan, first_due_date):
    return LoanSimulator(loan).generate(first_due_date)
