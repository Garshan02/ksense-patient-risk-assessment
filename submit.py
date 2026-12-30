
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
RESULTS_FILE = BASE_DIR / "results.json"
RESPONSE_FILE = BASE_DIR / "submission_response.json"

REQUIRED_FIELDS = {
    "high_risk_patients",
    "fever_patients",
    "data_quality_issues",
}


def load_results():
    with RESULTS_FILE.open("r", encoding="utf-8") as file:
        results = json.load(file)

    if not isinstance(results, dict):
        raise ValueError("Results must be a JSON object.")

    if set(results) != REQUIRED_FIELDS:
        raise ValueError("Results contain unexpected or missing fields.")

    for field, patient_ids in results.items():
        if not isinstance(patient_ids, list):
            raise ValueError(f"{field} must be a list.")

        if not all(
            isinstance(pid, str) and pid.strip()
            for pid in patient_ids
        ):
            raise ValueError(f"{field} contains invalid patient IDs.")

        if len(patient_ids) != len(set(patient_ids)):
            raise ValueError(f"{field} contains duplicate patient IDs.")

    return results


def main():
    api_key = os.getenv("API_KEY")
    base_url = os.getenv(
        "API_BASE_URL",
        "https://assessment.ksensetech.com/api",
    ).rstrip("/")

    if not api_key:
        print("Error: API_KEY is missing.")
        return 1

    try:
        results = load_results()

        print("\nASSESSMENT SUBMISSION PREVIEW")
        print("=" * 50)

        for field, patient_ids in results.items():
            print(f"{field}: {len(patient_ids)}")

        print("\nPayload:")
        print(json.dumps(results, indent=2))

        print("\nWarning: You have limited submission attempts.")

        confirmation = input(
            "Type SUBMIT to confirm: "
        ).strip()

        if confirmation != "SUBMIT":
            print("Submission cancelled. No request was sent.")
            return 0

        response = requests.post(
            f"{base_url}/submit-assessment",
            headers={
                "x-api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=results,
            timeout=30,
            allow_redirects=False,
        )

        print(f"\nHTTP status: {response.status_code}")

        if not 200 <= response.status_code < 300:
            print("Submission returned an unsuccessful HTTP status.")
            print(response.text)
            print("Check the assessment portal before retrying.")
            return 1

        data = response.json()

        with RESPONSE_FILE.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)

        print("\nASSESSMENT RESPONSE")
        print("=" * 50)
        print(json.dumps(data, indent=2))
        print(f"\nResponse saved to {RESPONSE_FILE.name}")

        if not isinstance(data, dict) or data.get("success") is not True:
            print("Submission success was not confirmed.")
            return 1

        return 0

    except requests.RequestException as error:
        print(f"Submission request failed: {error}")
        print("Check the assessment portal before trying again.")
        return 1

    except (OSError, ValueError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
