"""Conservative local first-pass labels; never independent reference truth."""

from __future__ import annotations

import re

ACCESSORY = re.compile(
    r"\b(?:chargers?|adapters?|charging pads?|charging stations?|power banks?|cables?|cords?|"
    r"cases?|covers?|screen protectors?|screen guards?|stickers?|holders?|mounts?|docks?|"
    r"headsets?|earbuds?|earphones?|replacement batter(?:y|ies)|spare batter(?:y|ies))\b", re.I)
SMARTPHONE = re.compile(
    r"\b(?:smart\s*phone|smartphone|iphone|ipone|pixel\s*\d+[a-z]?|oneplus\s*\d|"
    r"galaxy\s*(?:(?:s|note|a|z)\s*)?\d+(?:\s*(?:fe|ultra|plus))?|"
    r"galaxy\s*z\s*(?:fold|flip)|samsung\s*z\s*(?:fold|flip)\s*\d+|samsung\s*a\s*\d+|"
    r"motorola\s*(?:moto|edge|razr)|moto\s*[xgze]\b|alcatel\s*idol|"
    r"zenfone|nexus\s*\d|htc\s*(?:evo|one)|redmi\s*\d|tcl\s*\d+\s*xe)\b", re.I)
GENERIC_PHONE = re.compile(r"\b(?:cell\s*phone|cellphone|mobile\s*phone|phone)\b", re.I)
FEATURE_PHONE = re.compile(r"\b(?:jitterbug\s*flip|flip\s*phone|landline|cordless\s*phone|telephone\s*receiver|fax\s*machine|beeper)\b", re.I)
TRACKER_CONTEXT = re.compile(r"\b(?:fitbit|fitness tracker|activity tracker|smartphone notifications)\b", re.I)
INTERNAL_BATTERY = re.compile(r"\b(?:internal|built[- ]?in|inside|in)\b.{0,28}\b(?:battery|phone)\b", re.I)
TOY_PRODUCT = re.compile(r"\b(?:toy|pretend|doll|trike|tricycle|bicycle)\b", re.I)
MIXED_HANDSET_ACCESSORY = re.compile(r"\b(?:and|with)\b.{0,40}\b(?:charger|adapter|cable|case|cover)\b", re.I)
HAZARDS = {
    "fire_smoke": re.compile(r"\b(?:fire|flame|flames|smoke|smoking|ignit(?:ed|ion)|caught fire)\b", re.I),
    "electrical_shock": re.compile(r"\b(?:electric(?:al)? shock|electrocut|shocked|electric current)\b", re.I),
    "thermal_overheating": re.compile(r"\b(?:overheat(?:ed|ing|s)?|hot|heat|burn(?:ed|ing|s)?|melt(?:ed|ing|s)?)\b", re.I),
    "physical_breakage": re.compile(r"\b(?:crack(?:ed|ing|s)?|shatter(?:ed|ing|s)?|break(?:ing)?|broke|broken|explode(?:d|s)?|burst)\b", re.I),
}


def suggest_eligibility(row: dict) -> tuple[str, list[str]]:
    product = (row.get("Product Description") or "").strip()
    model = (row.get("Model Name or Number") or "").strip()
    product_type = (row.get("Product Type") or "").casefold()
    if not product:
        return "uncertain", ["MISSING_PRODUCT_DESCRIPTION"]
    if TOY_PRODUCT.search(product) or TOY_PRODUCT.search(product_type):
        return "no", ["TOY_OR_NON_HANDSET_PRODUCT"]
    if FEATURE_PHONE.search(product):
        return "no", ["FEATURE_OR_LANDLINE_PHONE"]
    if "tracker" in product_type and TRACKER_CONTEXT.search(product):
        return "no", ["ACTIVITY_TRACKER_NOT_HANDSET"]
    if "television" in product_type and re.search(r"\b(?:hdtv|television|tv)\b", product, re.I):
        return "no", ["TELEVISION_NOT_HANDSET"]
    if ACCESSORY.search(product):
        if "batter" in product_type and INTERNAL_BATTERY.search(product):
            return "uncertain", ["POSSIBLE_INTERNAL_BATTERY"]
        if SMARTPHONE.search(product) and MIXED_HANDSET_ACCESSORY.search(product):
            return "uncertain", ["MIXED_HANDSET_AND_ACCESSORY"]
        return "no", ["ACCESSORY_PRODUCT_DESCRIPTION"]
    if any(term in product_type for term in ("charger", "adapter", "cable", "toy", "bicycle", "furniture")):
        return "no", ["NON_HANDSET_PRODUCT_TYPE"]
    if "batter" in product_type:
        return "uncertain", ["BATTERY_PRODUCT_TYPE"]
    if SMARTPHONE.search(product) or "android" in product.casefold():
        return "yes", ["SMARTPHONE_PRODUCT_DESCRIPTION"]
    if SMARTPHONE.search(model) or "android" in model.casefold():
        return "uncertain", ["MODEL_ONLY_SMARTPHONE_HINT"]
    if GENERIC_PHONE.search(product):
        return "uncertain", ["GENERIC_PHONE_NOT_PROVEN_SMARTPHONE"]
    return "uncertain", ["NO_DECISIVE_PRODUCT_CUE"]


def suggest_hazard(narrative: str) -> tuple[str | None, list[str]]:
    matches = [label for label, pattern in HAZARDS.items() if pattern.search(narrative)]
    if len(matches) == 1:
        return matches[0], matches
    return None, matches


def suggest_record(row: dict) -> dict:
    eligibility, rule_ids = suggest_eligibility(row)
    hazard, hazard_hits = suggest_hazard(row.get("Incident Description") or "") if eligibility == "yes" else (None, [])
    return {"source_record_id": (row.get("Report No.") or "").strip(),
            "weak_eligibility": eligibility,
            "weak_hazard_label": hazard,
            "hazard_keyword_hits": hazard_hits,
            "eligibility_rule_ids": rule_ids,
            "label_origin": "LOCAL_RULE_SUGGESTION_V6",
            "verification_status": "UNVERIFIED_WEAK_LABEL"}
