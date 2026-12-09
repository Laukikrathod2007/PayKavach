import logging
from collections import OrderedDict
from typing import Optional
from ..models.schemas import RiskDossier

logger = logging.getLogger(__name__)

# In-memory cache. Bounded so a long-running process cannot grow without limit;
# the least recently used dossier is dropped first.
MAX_CACHED_DOSSIERS = 5000
_memory_cache: "OrderedDict[str, dict]" = OrderedDict()

class SessionStore:
    @staticmethod
    def save_dossier(dossier: RiskDossier) -> None:
        key = f"guardian:txn:{dossier.transaction_id}"
        _memory_cache[key] = dossier.model_dump(mode="json")
        _memory_cache.move_to_end(key)
        while len(_memory_cache) > MAX_CACHED_DOSSIERS:
            _memory_cache.popitem(last=False)
        logger.info(f"Saved risk dossier to session store for txn: {dossier.transaction_id}")

    @staticmethod
    def get_dossier(transaction_id: str) -> Optional[RiskDossier]:
        key = f"guardian:txn:{transaction_id}"
        raw = _memory_cache.get(key)
        if not raw:
            return None
        _memory_cache.move_to_end(key)
        return RiskDossier.model_validate(raw)

    @staticmethod
    def update_decision(transaction_id: str, final_action: str, reason: str = "") -> bool:
        """Record the human decision. Returns False when the transaction is unknown."""
        key = f"guardian:txn:{transaction_id}"
        if key in _memory_cache:
            _memory_cache[key]["final_action"] = final_action
            _memory_cache[key]["resolution_note"] = reason
            logger.info(f"Updated final decision for {transaction_id}: {final_action}")
            return True
        return False
