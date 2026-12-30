
import pytest

from risk_scoring import assess_patient, generate_alerts


def make_patient(**overrides):
    patient = {
        "patient_id": "TEST001",
        "blood_pressure": "110/70",
        "temperature": 98.6,
        "age": 35,
    }
    patient.update(overrides)
    return patient


@pytest.mark.parametrize(
    "bp, expected",
    [
        ("119/79", 0),
        ("120/79", 1),
        ("129/79", 1),
        ("130/79", 2),
        ("139/79", 2),
        ("140/79", 3),
        ("110/80", 2),
        ("110/89", 2),
        ("110/90", 3),
        ("125/85", 2),
        ("135/95", 3),
        ("145/75", 3),
    ],
)
def test_blood_pressure_boundaries(bp, expected):
    result = assess_patient(make_patient(blood_pressure=bp))
    assert result["blood_pressure_score"] == expected


@pytest.mark.parametrize(
    "temperature, expected, fever",
    [
        (98.6, 0, False),
        (99.5, 0, False),
        (99.6, 1, True),
        (100.9, 1, True),
        (101.0, 2, True),
        (102.5, 2, True),
        ("100.2", 1, True),
    ],
)
def test_temperature_boundaries(temperature, expected, fever):
    result = assess_patient(make_patient(temperature=temperature))
    assert result["temperature_score"] == expected
    assert result["has_fever"] == fever


@pytest.mark.parametrize(
    "age, expected",
    [
        (39, 0),
        (40, 1),
        (65, 1),
        (66, 2),
        ("53", 1),
    ],
)
def test_age_boundaries(age, expected):
    result = assess_patient(make_patient(age=age))
    assert result["age_score"] == expected


@pytest.mark.parametrize(
    "value",
    ["150/", "/90", "INVALID", "N/A", "", None],
)
def test_invalid_blood_pressure(value):
    patient = make_patient(blood_pressure=value)
    result = assess_patient(patient)

    assert result["blood_pressure_score"] == 0
    assert result["invalid_fields"]
    assert generate_alerts([patient])["data_quality_issues"] == [
        "TEST001"
    ]


@pytest.mark.parametrize(
    "value",
    ["TEMP_ERROR", "invalid", "", None],
)
def test_invalid_temperature(value):
    patient = make_patient(temperature=value)
    result = assess_patient(patient)

    assert result["temperature_score"] == 0
    assert result["has_fever"] is False
    assert result["invalid_fields"]
    assert generate_alerts([patient])["data_quality_issues"] == [
        "TEST001"
    ]


@pytest.mark.parametrize(
    "value",
    ["fifty-three", "unknown", "", None],
)
def test_invalid_age(value):
    patient = make_patient(age=value)
    result = assess_patient(patient)

    assert result["age_score"] == 0
    assert result["invalid_fields"]
    assert generate_alerts([patient])["data_quality_issues"] == [
        "TEST001"
    ]


@pytest.mark.parametrize(
    "field, score_key",
    [
        ("blood_pressure", "blood_pressure_score"),
        ("temperature", "temperature_score"),
        ("age", "age_score"),
    ],
)
def test_missing_fields(field, score_key):
    patient = make_patient()
    del patient[field]

    result = assess_patient(patient)

    assert result[score_key] == 0
    assert result["invalid_fields"]
    assert generate_alerts([patient])["data_quality_issues"] == [
        "TEST001"
    ]


@pytest.mark.parametrize(
    "bp, temperature, age, total, high_risk",
    [
        ("130/80", 99.6, 35, 3, False),
        ("140/80", 99.6, 35, 4, True),
        ("145/85", 100.2, 65, 5, True),
        ("150/95", 101.5, 70, 7, True),
    ],
)
def test_total_risk(bp, temperature, age, total, high_risk):
    result = assess_patient(
        make_patient(
            blood_pressure=bp,
            temperature=temperature,
            age=age,
        )
    )

    assert result["total_risk_score"] == total
    assert result["high_risk"] == high_risk


def test_generate_alerts():
    patients = [
        make_patient(patient_id="TEST001"),
        make_patient(
            patient_id="TEST002",
            blood_pressure="145/95",
            temperature=101.2,
            age=70,
        ),
        make_patient(
            patient_id="TEST003",
            temperature="TEMP_ERROR",
        ),
        make_patient(
            patient_id="TEST004",
            temperature=99.6,
        ),
        make_patient(
            patient_id="TEST005",
            blood_pressure="INVALID",
            temperature=101.2,
            age=70,
        ),
    ]

    assert generate_alerts(patients) == {
        "high_risk_patients": ["TEST002", "TEST005"],
        "fever_patients": ["TEST002", "TEST004", "TEST005"],
        "data_quality_issues": ["TEST003", "TEST005"],
    }


def test_empty_patient_list():
    assert generate_alerts([]) == {
        "high_risk_patients": [],
        "fever_patients": [],
        "data_quality_issues": [],
    }


def test_duplicate_patient_ids():
    patient = make_patient(
        blood_pressure="150/95",
        temperature=101.5,
        age=70,
    )

    results = generate_alerts([patient, patient])

    assert results["high_risk_patients"] == ["TEST001"]
    assert results["fever_patients"] == ["TEST001"]
