
import json
import logging
from pathlib import Path

from api_client import APIClient
from risk_scoring import generate_alerts


OUTPUT_FILE = Path(__file__).resolve().parent / "results.json"

logger = logging.getLogger(__name__)


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s"
    )

    client = APIClient()

    try:
        patients = client.fetch_all_patients()

        if not patients:
            raise ValueError("No patient records were retrieved.")

        results = generate_alerts(patients)

        print("\n" + "=" * 50)
        print("PATIENT RISK ASSESSMENT")
        print("=" * 50)

        print(f"\nTotal patients: {len(patients)}")

        categories = {
            "high_risk_patients": "High-risk patients",
            "fever_patients": "Fever patients",
            "data_quality_issues": "Data quality issues"
        }

        for key, label in categories.items():
            patient_ids = results[key]

            print(f"\n{label}: {len(patient_ids)}")
            print(", ".join(patient_ids) or "None")

        with OUTPUT_FILE.open("w", encoding="utf-8") as file:
            json.dump(results, file, indent=2)

        print("\n" + "=" * 50)
        print(f"Results saved to: {OUTPUT_FILE.name}")
        print("No results have been submitted to the API.")
        print("=" * 50)

        return 0

    except Exception as error:
        logger.error("Assessment failed: %s", error)
        return 1

    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
