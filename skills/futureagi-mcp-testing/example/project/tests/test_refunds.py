import pytest

from refunds import refund_amount


def test_refund_cannot_exceed_total():
    with pytest.raises(ValueError):
        refund_amount(3500, 0, 3600)
