import unittest

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)

payload = {
    "property_price": 441_000_000,
    "total_due": 300_000_000,
    "interest_rate_per_year": 0.103999,
    "installments": 120,
    "fee_life_insurance": 210_000,
    "fee_disaster_insurance": 114_000,
}


class TestApi(unittest.TestCase):

    def test_simulate(self):
        response = client.post("/credit/simulate", params={"first_due_date": "2020-10-28"}, json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_months"], 120)
        self.assertEqual(response.json()["total_paid"], "COP $502,873,355.58")
        self.assertEqual(response.json()["total_paid_plus_initial_payment"], "COP $643,873,355.58")

    def test_invalid_date(self):
        response = client.post("/credit/simulate", params={"first_due_date": "28/10/2020"}, json=payload)
        self.assertEqual(response.status_code, 422)

    def test_invalid_loan_values(self):
        for override in ({"installments": 0}, {"interest_rate_per_year": 0}, {"total_due": 0},
                         {"total_due": 500_000_000}, {"monthly_principal": -1}):
            response = client.post("/credit/simulate", params={"first_due_date": "2020-10-28"},
                                   json={**payload, **override})
            self.assertEqual(response.status_code, 422, override)


if __name__ == '__main__':
    unittest.main()
