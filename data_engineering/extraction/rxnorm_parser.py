"""RxNorm REST JSON parser into typed medicine concepts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ParsedMedicineConcept(BaseModel):
    """Parsed standardized RxNorm medicine concept."""

    rxcui: str
    preferred_name: str
    tty: str | None = None
    is_generic: bool = True


_BRAND_TTYS = {"BN", "BPCK", "SBD", "SBDC", "SBDF", "SBDG"}


def parse_rxnorm_drugs_payload(payload: dict[str, Any]) -> list[ParsedMedicineConcept]:
    """Extract normalized concepts from an RxNorm /drugs.json response."""
    concepts: list[ParsedMedicineConcept] = []
    seen_rxcuis: set[str] = set()

    groups = payload.get("drugGroup", {}).get("conceptGroup", []) or []
    for group in groups:
        tty = group.get("tty")
        for prop in group.get("conceptProperties") or []:
            rxcui = str(prop.get("rxcui") or "").strip()
            name = str(prop.get("name") or "").strip()
            if not rxcui or not name or rxcui in seen_rxcuis:
                continue
            seen_rxcuis.add(rxcui)
            prop_tty = str(prop.get("tty") or tty or "").strip() or None
            concepts.append(
                ParsedMedicineConcept(
                    rxcui=rxcui,
                    preferred_name=name,
                    tty=prop_tty,
                    is_generic=(prop_tty not in _BRAND_TTYS) if prop_tty else True,
                )
            )
    return concepts
