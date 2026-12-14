from functools import lru_cache

from app.broker.base import BrokerAdapter, ImpliedVolSource
from app.broker.paper import PaperBroker
from app.config import get_settings


@lru_cache
def get_broker() -> BrokerAdapter:
    settings = get_settings()
    if settings.broker == "robinhood":
        from app.broker.robinhood import RobinhoodBroker

        if not settings.rh_username or not settings.rh_password:
            raise RuntimeError("BROKER=robinhood requires RH_USERNAME and RH_PASSWORD")
        return RobinhoodBroker(
            username=settings.rh_username,
            password=settings.rh_password.get_secret_value(),
            totp_secret=settings.rh_totp_secret.get_secret_value() if settings.rh_totp_secret else None,
        )
    return PaperBroker()


def get_iv_source() -> ImpliedVolSource | None:
    """Robinhood is our only live option-chain source today; the paper broker has none."""
    broker = get_broker()
    return broker if hasattr(broker, "get_atm_iv") else None
