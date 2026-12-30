from decimal import Decimal, ROUND_HALF_UP


def cents(amount):
    return Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def format_cop(amount):
    return f"COP ${amount:,.2f}"
