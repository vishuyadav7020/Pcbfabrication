"""Per-IP rate limits keyed by scope, usable on function-based views.

DRF's ScopedRateThrottle reads the scope from the *view*, which is awkward with
@api_view. Here the scope lives on the throttle class, and the rate is read
from settings at request time so tests can override it.
"""

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class ScopeThrottle(SimpleRateThrottle):
    scope = ""

    def get_rate(self):
        return settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][self.scope]

    def parse_rate(self, rate):
        """Like DRF's, but also accepts "5/10min" style periods."""
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        mult = "".join(ch for ch in period if ch.isdigit()) or "1"
        unit = period.lstrip("0123456789")[0]
        seconds = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
        return int(num), int(mult) * seconds

    def get_cache_key(self, request, view):
        ident = request.user.pk if request.user and request.user.is_authenticated else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


def scoped(scope_name: str) -> type[ScopeThrottle]:
    return type(f"{scope_name.title()}Throttle", (ScopeThrottle,), {"scope": scope_name})
