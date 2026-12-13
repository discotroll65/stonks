import json
from datetime import date
from pathlib import Path

from app.broker.base import AccountSummary, OptionPosition, StockPosition

DEFAULT_SEED = Path(__file__).with_name("paper_seed.json")


class PaperBroker:
    """Simulated account loaded from a JSON seed file. Used for development and as the default broker."""

    name = "paper"

    def __init__(self, seed_path: Path = DEFAULT_SEED):
        self._seed_path = seed_path

    def get_account(self) -> AccountSummary:
        data = json.loads(self._seed_path.read_text())
        return AccountSummary(
            cash=data["cash"],
            buying_power=data["buying_power"],
            stocks=[StockPosition(**s) for s in data["stocks"]],
            options=[
                OptionPosition(**{**o, "expiration": date.fromisoformat(o["expiration"])})
                for o in data["options"]
            ],
        )
