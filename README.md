# DemoMed Patient Risk Assessment

A Python-based solution for the Ksense Tech healthcare API
assessment. The application retrieves simulated patient records,
calculates risk scores, identifies fever cases, and flags invalid
or missing clinical data.

## Assessment Results

The solution achieved a score of **100/100 on the first submission**.

| Category            | Submitted | Correct |
| ------------------- | --------: | ------: |
| High-risk patients  |        20 |      20 |
| Fever patients      |         9 |       9 |
| Data quality issues |         8 |       8 |

- Total patients processed: 47
- Automated tests passed: 82
- Assessment attempts used: 1 of 3
- Issues reported by the assessment API: None

## Technology Stack

- Python 3.13
- Requests
- python-dotenv
- Pytest
- Git

## Project Structure

```text
ksense-patient-risk-assessment/
├── api_client.py
├── risk_scoring.py
├── main.py
├── submit.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
└── tests/
    ├── test_api_client.py
    └── test_risk_scoring.py
```

### Module Responsibilities

- `api_client.py`: API authentication, pagination, response
  validation, retries, and patient record retrieval.
- `risk_scoring.py`: Patient risk calculations, invalid data
  handling, and alert classification.
- `main.py`: Coordinates patient retrieval and risk assessment,
  then generates the results JSON file.
- `submit.py`: Validates the generated results and submits them
  after explicit user confirmation.
- `tests/`: Automated scoring and mocked API client tests.

## Installation and Setup

### 1. Create a virtual environment

```bash
python3 -m venv .venv
```

Activate it on macOS or Linux:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create a local `.env` file using `.env.example` as a template.

```bash
cp .env.example .env
```

Configure the following variables:

```env
API_KEY=your_assessment_api_key
API_BASE_URL=https://assessment.ksensetech.com/api
```

The API key is loaded from the environment and is not hardcoded
in the application.

## Running the Application

Generate the patient assessment results:

```bash
python main.py
```

The application retrieves all available patient records, calculates
risk scores, and saves the output to `results.json`.

The output contains three categories:

```json
{
  "high_risk_patients": [],
  "fever_patients": [],
  "data_quality_issues": []
}
```

Each category contains the corresponding patient IDs.

Generating results does not submit them to the assessment API.

## Risk Scoring Rules

### Blood Pressure

| Classification | Criteria                                       | Score |
| -------------- | ---------------------------------------------- | ----: |
| Normal         | Systolic below 120 and diastolic below 80      |     0 |
| Elevated       | Systolic 120-129 and diastolic below 80        |     1 |
| Stage 1        | Systolic 130-139 or diastolic 80-89            |     2 |
| Stage 2        | Systolic at least 140 or diastolic at least 90 |     3 |

When systolic and diastolic readings fall into different
categories, the higher risk category is used.

### Temperature

| Temperature (Fahrenheit) | Score |
| ------------------------ | ----: |
| 99.5 or below            |     0 |
| 99.6-100.9               |     1 |
| 101.0 or above           |     2 |

### Age

| Age             | Score |
| --------------- | ----: |
| Below 40        |     0 |
| 40-65 inclusive |     1 |
| Above 65        |     2 |

### Alert Classification

- High-risk patients: Total risk score of 4 or higher.
- Fever patients: Temperature of 99.6°F or higher.
- Data quality issues: Invalid or missing blood pressure,
  temperature, or age.

Invalid values contribute zero points for the affected field.
Other valid fields continue to contribute to the total score.

A patient may belong to multiple alert categories.

## API Reliability and Error Handling

The API client uses a persistent HTTP session and retrieves
patients in pages of up to 20 records.

Reliability measures include:

- A 30-second request timeout.
- A maximum of six attempts per page.
- Exponential backoff between retry attempts.
- Support for numeric Retry-After headers.
- Retries for HTTP 429, 500, 502, 503, and 504 responses.
- Retries for temporary connection failures and timeouts.
- Validation of response structure and pagination information.
- Detection of duplicate and conflicting patient records.
- Verification of the retrieved patient count against the
  reported total when available.
- A pagination safety limit to prevent infinite loops.

Non-retryable HTTP errors are raised immediately.

Identical duplicate records are deduplicated, while conflicting
records cause retrieval to fail rather than silently selecting
potentially incorrect data.

## Design Decisions

The application separates API communication, scoring logic,
execution, and submission to make each component easier to
understand, maintain, and test independently.

Risk scoring is independent of network communication, allowing
scoring rules to be tested using synthetic patient records.

The application validates data before processing and avoids
silently treating incomplete retrieval as a successful result.

Submission is intentionally separated from result generation
because the assessment has a limited number of attempts.

## Automated Testing

Run the complete test suite:

```bash
python -m pytest -v
```

Test results:

| Test Module          | Passed |
| -------------------- | -----: |
| test_risk_scoring.py |     48 |
| test_api_client.py   |     34 |
| Total                |     82 |

The scoring tests cover:

- Blood pressure classification boundaries.
- Mixed systolic and diastolic risk categories.
- Temperature and age boundaries.
- Invalid and missing values.
- Numeric string inputs.
- High-risk score thresholds.
- Overlapping alert categories.
- Empty datasets and duplicate patient IDs.

The API tests cover:

- Authentication configuration.
- Successful requests and pagination.
- Rate limiting and temporary server errors.
- Exponential backoff and Retry-After handling.
- Connection failures and timeouts.
- Retry exhaustion.
- Non-retryable HTTP errors.
- Invalid response structures.
- Duplicate and conflicting patient records.
- Incomplete retrieval and changing patient totals.

HTTP requests and retry delays are mocked in the API tests,
so running the test suite does not require live API access
or consume assessment submission attempts.

## How I verified this

I verified the implementation using automated tests, manual
checks, and the live assessment API.

### Manual verification

I tested a synthetic patient with blood pressure of 145/85,
temperature of 100.2°F, and age 65.

The expected scores were:

- Blood pressure: 3
- Temperature: 1
- Age: 1
- Total risk score: 5

The application correctly classified this patient as both
high-risk and having a fever.

I also verified that the submission script could be cancelled
without sending an HTTP request.

### Live API verification

I retrieved 47 patient records across three pages containing
20, 20, and 7 records.

During live execution, the API returned temporary HTTP 503,
500, and 429 responses. I observed the retry mechanism recover
from these errors and complete patient retrieval.

The generated results contained 20 high-risk patients, 9 fever
patients, and 8 patients with data quality issues.

### Edge cases

I deliberately tested scoring boundaries, partial blood pressure
values, missing fields, invalid numeric values, duplicate records,
and patients belonging to multiple alert categories.

All 82 automated tests passed.

### Assessment verification

I submitted the generated results to the assessment API and
received a score of 100/100 on the first attempt.

All three patient classification categories matched the expected
results, and the API reported no issues.

### What I would test next

With additional time, I would add automated tests for the
submission workflow, HTTP-date Retry-After headers, malformed
JSON responses, and larger datasets.

I would also add tests for the pagination safety limit and
handling of interrupted submissions.

## Submitting Assessment Results

To preview and submit generated results:

```bash
python submit.py
```

The script validates the JSON structure and patient ID lists
before displaying a submission preview.

Typing `SUBMIT` explicitly confirms the submission.
Any other input cancels the operation.

The assessment response is saved locally to
`submission_response.json` when a successful HTTP response
contains valid JSON.

The submission request is not automatically retried because
a failed connection does not necessarily mean the server
failed to process the submission.

## Security and Data Handling

- API credentials are stored in environment variables.
- The local `.env` file is excluded from version control.
- Generated assessment results and submission responses are
  excluded from version control.
- Automated tests use synthetic records and mock credentials.
- The application processes simulated patient data provided
  by the assessment API.

## Known Limitations and Future Improvements

- Retry-After currently supports numeric delays rather than
  HTTP-date values.
- Patient records are collected in memory, which is appropriate
  for the assessment dataset but may require a different
  approach for significantly larger datasets.
- The submission workflow has been manually verified but does
  not yet have a dedicated automated test suite.
- A failed result-generation run may leave a previous results
  file on disk. Results should be regenerated successfully
  before submitting.
- Continuous integration could be added to automatically run
  tests whenever repository changes are made.

## AI usage

I used Claude as an AI-assisted development tool during
this assessment.

It helped with:

- Planning the project structure.
- Drafting the API client and risk scoring implementation.
- Designing retry and error-handling logic.
- Generating automated test cases.
- Implementing submission safeguards.
- Drafting project documentation.

I implemented the files locally in VS Code, executed the
application, reviewed terminal output, and verified the results
through automated tests and the assessment API.

I did not rely solely on AI-generated output for correctness.
I verified the scoring rules using boundary tests, checked
the API retry behavior during live execution, ran all 82
automated tests, and confirmed the final results against the
official assessment API.

## Author

Garshan Kumar Konuguru
