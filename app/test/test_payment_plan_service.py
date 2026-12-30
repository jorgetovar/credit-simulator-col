import datetime
import unittest
from decimal import Decimal

from app.domain.model import Loan
from app.service_layer import payment_plan_service

loan = Loan(property_price=441_000_000,
            total_due=300_000_000,
            interest_rate_per_year=0.103999,
            installments=120,
            fee_life_insurance=210_000,
            fee_disaster_insurance=114_000)

loan_monthly = Loan(property_price=441_000_000,
                    total_due=300_000_000,
                    interest_rate_per_year=0.103999,
                    installments=120,
                    fee_life_insurance=210_000,
                    fee_disaster_insurance=114_000,
                    monthly_principal=1_000_000)

loan_monthly_and_principal = Loan(property_price=441_000_000,
                                  total_due=300_000_000,
                                  interest_rate_per_year=0.103999,
                                  installments=120,
                                  fee_life_insurance=210_000,
                                  fee_disaster_insurance=114_000,
                                  monthly_principal=1_000_000,
                                  principal_dict={
                                      '2021-01-28': 20_000_000,
                                      '2022-01-28': 20_000_000,
                                  })


class TestPayment(unittest.TestCase):

    def setUp(self):
        self.first_due_date = datetime.date(2020, 10, 28)

    def test_plans(self):
        cases = [
            (loan, 120, 93, "174443906.59", "28429448.99", "502873355.58", "0"),
            (loan_monthly, 85, 58, "118124714.91", "19677591.42", "437802306.33", "84000000"),
            (loan_monthly_and_principal, 71, 4, "88098623.40", "15542848.08", "403641471.48", "110000000"),
        ]
        for terms, months, point, interest, fees, paid, extra in cases:
            with self.subTest(months=months):
                plan, _ = payment_plan_service.generate(terms, self.first_due_date)
                self.assertEqual(plan.total_months, months)
                self.assertEqual(plan.inflexion_point, point)
                self.assertEqual(plan.total_interest, Decimal(interest))
                self.assertEqual(plan.total_fee_insurance, Decimal(fees))
                self.assertEqual(plan.total_paid, Decimal(paid))
                self.assertEqual(plan.total_principal, Decimal(extra))
                self.assertEqual(plan.total_paid, terms.total_due + plan.total_interest + plan.total_fee_insurance)
                self.assertEqual(plan.month_due, Decimal("4277699.22"))
                self.assertEqual(plan.total_in_years, months / 12)
                self.assertEqual(plan.reduced_years, (120 - months) / 12)
                self.assertEqual(plan.interest_rate_per_month.quantize(Decimal("1e-15")), Decimal("0.008279003131801"))

    def test_extraordinary_payment_matches_datetime_due_date(self):
        result, _ = payment_plan_service.generate(loan_monthly_and_principal, datetime.datetime(2020, 10, 28))
        self.assertEqual(result.total_principal, 110_000_000)

    def test_final_payment_cannot_overpay(self):
        simulator = payment_plan_service.LoanSimulator(loan)
        due, applied = simulator.installment(Decimal("100.00"), 2, Decimal("500"))
        self.assertEqual(due.balance, 0)
        self.assertEqual(due.month_capital, 100)
        self.assertEqual(applied, 0)

    def test_half_cent_and_repeat_runs(self):
        terms = Loan("100.005", "100.005", "0.12", 12, 0, 0, principal_dict={1: 200})
        self.assertEqual(terms.total_due, Decimal("100.01"))
        simulator = payment_plan_service.LoanSimulator(terms)
        for _ in range(2):
            plan, _ = simulator.generate(self.first_due_date)
            self.assertEqual(plan.total_months, 1)
            self.assertEqual(plan.total_paid, Decimal("100.96"))


if __name__ == '__main__':
    unittest.main()
