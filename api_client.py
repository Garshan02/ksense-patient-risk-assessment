
import logging
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class APIClient:
    def __init__(self):
        self.api_key = os.getenv("API_KEY")
        self.base_url = os.getenv(
            "API_BASE_URL",
            "https://assessment.ksensetech.com/api"
        ).rstrip("/")

        if not self.api_key:
            raise ValueError("API_KEY is missing from the environment.")

        self.session = requests.Session()
        self.session.headers.update({
            "x-api-key": self.api_key,
            "Accept": "application/json"
        })

        self.max_attempts = 6
        self.timeout = 30

    def get_page(self, page, limit=20):
        url = f"{self.base_url}/patients"

        for attempt in range(self.max_attempts):
            delay = min(2 ** attempt, 30)

            try:
                response = self.session.get(
                    url,
                    params={"page": page, "limit": limit},
                    timeout=self.timeout
                )

                if response.status_code in (429, 500, 502, 503, 504):
                    retry_after = response.headers.get("Retry-After")

                    if retry_after:
                        try:
                            delay = max(delay, float(retry_after))
                        except ValueError:
                            pass

                    logger.warning(
                        "Page %s returned HTTP %s",
                        page,
                        response.status_code
                    )

                    response.raise_for_status()

                response.raise_for_status()

                payload = response.json()

                if not isinstance(payload, dict):
                    raise ValueError("Expected a JSON object.")

                if not isinstance(payload.get("data"), list):
                    raise ValueError("Missing or invalid patient list.")

                pagination = payload.get("pagination")

                if not isinstance(pagination, dict):
                    raise ValueError("Missing pagination information.")

                if pagination.get("page") != page:
                    raise ValueError("Unexpected page number.")

                if not isinstance(pagination.get("hasNext"), bool):
                    raise ValueError("Invalid pagination status.")

                return payload

            except requests.HTTPError as error:
                if error.response.status_code not in (
                    429, 500, 502, 503, 504
                ):
                    raise

                if attempt == self.max_attempts - 1:
                    raise

            except (
                requests.ConnectionError,
                requests.Timeout,
                ValueError
            ) as error:
                logger.warning(
                    "Page %s failed: %s", page, error
                )

                if attempt == self.max_attempts - 1:
                    raise

            logger.info("Retrying in %.1f seconds", delay)
            time.sleep(delay)

        raise RuntimeError("Request attempts exhausted.")

    def fetch_all_patients(self):
        patients = {}
        page = 1
        expected_total = None

        while True:
            if page > 1000:
                raise RuntimeError("Pagination safety limit exceeded.")

            payload = self.get_page(page)
            records = payload["data"]
            pagination = payload["pagination"]

            total = pagination.get("total")

            if isinstance(total, int) and not isinstance(total, bool):
                if expected_total is None:
                    expected_total = total
                elif total != expected_total:
                    raise ValueError("Patient total changed during retrieval.")

            for patient in records:
                if not isinstance(patient, dict):
                    raise ValueError("Invalid patient record.")

                patient_id = patient.get("patient_id")

                if not isinstance(patient_id, str) or not patient_id.strip():
                    raise ValueError("Patient record has no valid ID.")

                if patient_id in patients:
                    if patients[patient_id] != patient:
                        raise ValueError(
                            f"Conflicting records for {patient_id}"
                        )
                    continue

                patients[patient_id] = patient

            logger.info(
                "Page %s retrieved: %s records, %s unique patients",
                page,
                len(records),
                len(patients)
            )

            if not pagination["hasNext"]:
                break

            page += 1

        if expected_total is not None and len(patients) != expected_total:
            raise ValueError(
                f"Expected {expected_total} patients, "
                f"but retrieved {len(patients)}."
            )

        return list(patients.values())

    def close(self):
        self.session.close()
