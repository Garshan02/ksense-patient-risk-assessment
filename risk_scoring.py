
import math
import re


def parse_number(value):
    """Convert valid numeric values into numbers."""
    if isinstance(value, bool):
        return None

    if not isinstance(value, (int, float, str)):
        return None

    if isinstance(value, str) and not value.strip():
        return None

    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError, OverflowError):
        return None


def score_blood_pressure(value):
    """Return blood pressure risk score and validity."""
    if not isinstance(value, str):
        return 0, False

    parts = value.split("/")

    if len(parts) != 2:
        return 0, False

    systolic = parse_number(parts[0])
    diastolic = parse_number(parts[1])

    if systolic is None or diastolic is None:
        return 0, False

    if systolic >= 140 or diastolic >= 90:
        return 3, True

    if systolic >= 130 or diastolic >= 80:
        return 2, True

    if systolic >= 120:
        return 1, True

    return 0, True


def score_temperature(value):
    """Return temperature risk score and validity."""
    temperature = parse_number(value)

    if temperature is None:
        return 0, False

    if temperature >= 101.0:
        return 2, True

    if temperature >= 99.6:
        return 1, True

    return 0, True


def score_age(value):
    """Return age risk score and validity."""
    age = parse_number(value)

    if age is None:
        return 0, False

    if age > 65:
        return 2, True

    if age >= 40:
        return 1, True

    return 0, True


def assess_patient(patient):
    """Calculate risk and identify invalid patient fields."""
    bp_score, bp_valid = score_blood_pressure(
        patient.get("blood_pressure")
    )

    temp_score, temp_valid = score_temperature(
        patient.get("temperature")
    )

    age_score, age_valid = score_age(
        patient.get("age")
    )

    invalid_fields = []

    if not bp_valid:
        invalid_fields.append("blood_pressure")

    if not temp_valid:
        invalid_fields.append("temperature")

    if not age_valid:
        invalid_fields.append("age")

    total_score = bp_score + temp_score + age_score

    return {
        "patient_id": patient["patient_id"],
        "blood_pressure_score": bp_score,
        "temperature_score": temp_score,
        "age_score": age_score,
        "total_risk_score": total_score,
        "high_risk": total_score >= 4,
        "has_fever": temp_valid and temp_score > 0,
        "invalid_fields": invalid_fields
    }


def generate_alerts(patients):
    """Generate the three required assessment alert lists."""
    high_risk = set()
    fever = set()
    data_quality = set()

    for patient in patients:
        result = assess_patient(patient)
        patient_id = result["patient_id"]

        if result["high_risk"]:
            high_risk.add(patient_id)

        if result["has_fever"]:
            fever.add(patient_id)

        if result["invalid_fields"]:
            data_quality.add(patient_id)

    return {
        "high_risk_patients": sorted(high_risk),
        "fever_patients": sorted(fever),
        "data_quality_issues": sorted(data_quality)
    }
