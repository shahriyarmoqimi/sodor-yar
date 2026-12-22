from __future__ import annotations

DISCREPANCY_MESSAGES: dict[str, str] = {
    "UNREADABLE_IMAGE": "Front or back vehicle card image is unreadable or core fields could not be extracted; route to human review.",
    "UNREADABLE_PLATE": "License plate could not be fully extracted from the vehicle card; route to human review.",
    "ERR_DECLARED_PLATE_FORMAT": "Declared license plate does not match standard Iranian plate format.",
    "ERR_PLATE_MISMATCH": "License plate on the vehicle card does not match the declared plate.",
    "ERR_VIN_CHASSIS_MISMATCH": "VIN on the front of the card does not match the chassis number on the back; possible mismatched or tampered card images.",
    "ERR_PLATE_USAGE_CONFLICT": "Restricted license plate category conflicts with the declared policy usage.",
    "ERR_VEHICLE_CLASS_CONFLICT": "Vehicle type on the card does not match the declared vehicle type.",
    "ERR_YEAR_MISMATCH": "Model year on the vehicle card does not match the declared model year.",
    "ERR_DISCOUNT_EXCEEDS_AGE": "Declared no-claim discount years exceed plausible vehicle age without a policy transfer.",
    "ERR_DISCOUNT_TRANSFER_VERIFY": "Declared discount years exceed vehicle age with transfer flagged; verify transfer documents.",
    "ERR_DISCOUNT_PERCENT_TABLE": "Declared discount percentage is inconsistent with the standard 5%-per-year schedule (capped at 70%).",
    "ERR_VIN_FORMAT": "Extracted VIN fails the 17-character standard format check (excluding I, O, Q).",
}


def get_discrepancy_message(code: str) -> str:
    return DISCREPANCY_MESSAGES.get(code, f"Pre-issuance discrepancy detected: {code}.")
