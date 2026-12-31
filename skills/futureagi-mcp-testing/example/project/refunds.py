"""Refund rules of the Fernway shop."""


def refund_amount(total_cents: int, already_refunded: int, wanted: int) -> int:
    left = total_cents - already_refunded
    if wanted > left:
        raise ValueError("refund is higher than what is left of the order")
    return wanted
