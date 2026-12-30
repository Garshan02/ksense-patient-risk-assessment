
from unittest.mock import Mock

import pytest
import requests

from api_client import APIClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_KEY", "test-api-key")
    monkeypatch.setenv(
        "API_BASE_URL",
        "https://example.com/api"
    )

    api = APIClient()
    api.session.get = Mock()

    yield api

    api.close()


@pytest.fixture
def mock_sleep(monkeypatch):
    sleep = Mock()
    monkeypatch.setattr("api_client.time.sleep", sleep)
    return sleep


def make_patient(patient_id):
    return {
        "patient_id": patient_id,
        "age": 45,
        "blood_pressure": "120/80",
        "temperature": 98.6,
    }


def make_payload(page, patients, total, has_next):
    return {
        "data": patients,
        "pagination": {
            "page": page,
            "total": total,
            "hasNext": has_next,
        },
    }


def make_response(status=200, payload=None, headers=None):
    response = Mock()
    response.status_code = status
    response.headers = headers or {}
    response.json.return_value = payload

    if status >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(
            f"HTTP {status}",
            response=response,
        )

    return response


def test_api_key_required(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)

    with pytest.raises(ValueError, match="API_KEY"):
        APIClient()


def test_authentication_header(client):
    assert client.session.headers["x-api-key"] == "test-api-key"


def test_successful_request(client):
    payload = make_payload(
        1, [make_patient("TEST001")], 1, False
    )

    client.session.get.return_value = make_response(
        payload=payload
    )

    assert client.get_page(1) == payload

    client.session.get.assert_called_once_with(
        "https://example.com/api/patients",
        params={"page": 1, "limit": 20},
        timeout=30,
    )


def test_pagination(client):
    client.session.get.side_effect = [
        make_response(
            payload=make_payload(
                1,
                [make_patient("TEST001"), make_patient("TEST002")],
                3,
                True,
            )
        ),
        make_response(
            payload=make_payload(
                2, [make_patient("TEST003")], 3, False
            )
        ),
    ]

    patients = client.fetch_all_patients()

    assert len(patients) == 3
    assert [p["patient_id"] for p in patients] == [
        "TEST001", "TEST002", "TEST003"
    ]

    assert client.session.get.call_count == 2

    calls = client.session.get.call_args_list

    assert calls[0].kwargs["params"]["page"] == 1
    assert calls[1].kwargs["params"]["page"] == 2


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_retryable_http_errors(client, mock_sleep, status):
    payload = make_payload(
        1, [make_patient("TEST001")], 1, False
    )

    client.session.get.side_effect = [
        make_response(status=status),
        make_response(payload=payload),
    ]

    assert client.get_page(1) == payload
    assert client.session.get.call_count == 2

    mock_sleep.assert_called_once_with(1)


def test_retry_after_header(client, mock_sleep):
    payload = make_payload(1, [], 0, False)

    client.session.get.side_effect = [
        make_response(
            status=429,
            headers={"Retry-After": "5"},
        ),
        make_response(payload=payload),
    ]

    assert client.get_page(1) == payload
    mock_sleep.assert_called_once_with(5)


def test_exponential_backoff(client, mock_sleep):
    payload = make_payload(1, [], 0, False)

    client.session.get.side_effect = [
        make_response(status=500),
        make_response(status=503),
        make_response(status=429),
        make_response(payload=payload),
    ]

    assert client.get_page(1) == payload

    delays = [
        call.args[0] for call in mock_sleep.call_args_list
    ]

    assert delays == [1, 2, 4]


@pytest.mark.parametrize(
    "error",
    [requests.Timeout, requests.ConnectionError],
)
def test_network_error_recovery(client, mock_sleep, error):
    payload = make_payload(1, [], 0, False)

    client.session.get.side_effect = [
        error("Temporary network failure"),
        make_response(payload=payload),
    ]

    assert client.get_page(1) == payload
    assert client.session.get.call_count == 2

    mock_sleep.assert_called_once_with(1)


def test_retry_exhaustion(client, mock_sleep):
    client.session.get.return_value = make_response(
        status=503
    )

    with pytest.raises(requests.HTTPError):
        client.get_page(1)

    assert client.session.get.call_count == client.max_attempts
    assert mock_sleep.call_count == client.max_attempts - 1


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_non_retryable_errors(client, mock_sleep, status):
    client.session.get.return_value = make_response(
        status=status
    )

    with pytest.raises(requests.HTTPError):
        client.get_page(1)

    assert client.session.get.call_count == 1
    mock_sleep.assert_not_called()


@pytest.mark.parametrize(
    "invalid_payload",
    [
        [],
        {},
        {"data": None},
        {"data": [], "pagination": None},
        {
            "data": [],
            "pagination": {"page": 2, "hasNext": False},
        },
        {
            "data": [],
            "pagination": {"page": 1, "hasNext": "false"},
        },
    ],
)
def test_invalid_response_recovery(
    client, mock_sleep, invalid_payload
):
    payload = make_payload(1, [], 0, False)

    client.session.get.side_effect = [
        make_response(payload=invalid_payload),
        make_response(payload=payload),
    ]

    assert client.get_page(1) == payload
    assert client.session.get.call_count == 2


def test_duplicate_records(client):
    patient = make_patient("TEST001")

    client.session.get.side_effect = [
        make_response(
            payload=make_payload(1, [patient], 2, True)
        ),
        make_response(
            payload=make_payload(
                2,
                [patient.copy(), make_patient("TEST002")],
                2,
                False,
            )
        ),
    ]

    patients = client.fetch_all_patients()

    assert len(patients) == 2


def test_conflicting_duplicate_records(client):
    first = make_patient("TEST001")
    second = {**first, "age": 70}

    client.session.get.side_effect = [
        make_response(
            payload=make_payload(1, [first], 1, True)
        ),
        make_response(
            payload=make_payload(2, [second], 1, False)
        ),
    ]

    with pytest.raises(ValueError, match="Conflicting records"):
        client.fetch_all_patients()


def test_incomplete_retrieval(client):
    client.session.get.return_value = make_response(
        payload=make_payload(
            1, [make_patient("TEST001")], 2, False
        )
    )

    with pytest.raises(ValueError, match="Expected 2 patients"):
        client.fetch_all_patients()


def test_changing_patient_total(client):
    client.session.get.side_effect = [
        make_response(
            payload=make_payload(
                1, [make_patient("TEST001")], 2, True
            )
        ),
        make_response(
            payload=make_payload(
                2, [make_patient("TEST002")], 3, False
            )
        ),
    ]

    with pytest.raises(ValueError, match="Patient total changed"):
        client.fetch_all_patients()


@pytest.mark.parametrize(
    "record",
    [
        None,
        "invalid record",
        {},
        {"patient_id": ""},
        {"patient_id": None},
    ],
)
def test_invalid_patient_records(client, record):
    client.session.get.return_value = make_response(
        payload=make_payload(1, [record], 1, False)
    )

    with pytest.raises(ValueError):
        client.fetch_all_patients()


def test_empty_dataset(client):
    client.session.get.return_value = make_response(
        payload=make_payload(1, [], 0, False)
    )

    assert client.fetch_all_patients() == []
