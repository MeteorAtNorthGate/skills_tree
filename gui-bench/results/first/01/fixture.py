from math import sin
from datetime import date
DEFAULT_DATE = date(2026, 12, 15)
CHANNELS = ('一号炉上区','一号炉下区','二号炉上区','二号炉下区','预热区','冷却区')
HOURS = [i/12 for i in range(288)]
def series(day: date, channel: str) -> list[float]:
    """288 samples in degrees Celsius, 00:00 through 23:55. Pass a datetime.date and a CHANNELS entry."""
    n = CHANNELS.index(channel)
    phase = (day.toordinal() % 13)*0.19+n*0.59
    def sample(t):
        ramp = max(0,min(1,(t-5.5)/2.3,(20.3-t)/2.6))
        return round(64 + (0,-4,6,3,-10,-20)[n] + (17+n%2*4)*ramp + 1.4*sin(t*1.3+phase) + 0.45*sin(t*4+phase) + 0.17*sin(t*13+n),1)
    return [sample(t) for t in HOURS]
