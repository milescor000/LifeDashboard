"""Presentation-only rounding: never feed formatted measurements into sums."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from PySide6.QtWidgets import QDoubleSpinBox


def measurement(value, signed=False):
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError('A finite measurement is required.')
    with localcontext() as context:
        context.prec = max(28,number.adjusted()+5,len(number.as_tuple().digits)+5)
        number = number.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    if not number:
        number = abs(number)  # Never show -0.00 from a small negative float.
    return format(number,'+.2f' if signed else '.2f')


class MeasurementEditor(QDoubleSpinBox):
    """Show two decimals without rounding an existing value just by opening it."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setDecimals(2)
        self.setRange(0,1_000_000_000)
        self.original = None
        self.displayed_original = None

    def load(self,value):
        self.setValue(value)
        self.original = value
        self.displayed_original = self.value()

    def precise_value(self):
        return self.original if self.original is not None and self.value()==self.displayed_original else self.value()
