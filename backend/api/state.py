# backend/api/state.py — process-wide singletons set at startup
from engine.config import settings
from engine.domain import load_domain
from engine import verification
from engine.entities import EntityIndex

pack = load_domain(settings.DOMAIN_DIR)
verification.ID_PREFIXES = tuple(pack.domain.get("verification", {}).get("id_prefixes", ()))
verification.SOURCE_LABEL = pack.domain.get("data_source_label", "source")
entities = EntityIndex(pack.schema_map.get("entity_stopwords"))
