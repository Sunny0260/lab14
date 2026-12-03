from decimal import Decimal


def apply_discount(price, percent):
    """Цена со скидкой в процентах (0..100), округление до копеек."""
    percent = Decimal(str(percent))
    if percent < 0 or percent > 100:
        raise ValueError("Скидка должна быть от 0 до 100 процентов")
    price = Decimal(str(price))
    result = price * (Decimal(100) - percent) / Decimal(100)
    return result.quantize(Decimal("0.01"))
