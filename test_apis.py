
import os
import requests
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()


def test_gemini():
    print("\n========== GEMINI API TEST ==========")

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        print("ERROR: Google API key is missing.")
        return False

    try:
        llm = ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            google_api_key=api_key,
            temperature=0,
            timeout=30,
            max_retries=0
        )

        response = llm.invoke(
            "Reply only with: Gemini API connected successfully."
        )

        print("SUCCESS: Gemini API is working.")
        print(response.content)
        return True

    except Exception as e:
        print("ERROR: Gemini API connection failed.")
        print(str(e).replace(api_key, "[REDACTED]"))
        return False


def test_adzuna():
    print("\n========== ADZUNA API TEST ==========")

    app_id = os.getenv("ADZUNA_APP_ID")
    app_key = os.getenv("ADZUNA_APP_KEY")

    if not app_id or not app_key:
        print("ERROR: Adzuna credentials are missing.")
        return False

    url = "https://api.adzuna.com/v1/api/jobs/in/search/1"

    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": 5,
        "what": "Data Analyst",
        "where": "Bangalore",
        "content-type": "application/json"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30
        )

        print("HTTP Status:", response.status_code)

        if response.status_code == 200:
            data = response.json()
            jobs = data.get("results", [])

            print("SUCCESS: Adzuna API is working.")
            print("Total matching jobs:", data.get("count"))
            print("Retrieved jobs:", len(jobs))

            for index, job in enumerate(jobs, 1):
                print(f"\nJob {index}")
                print("Title:", job.get("title"))
                print("Company:", job.get("company", {}).get("display_name"))
                print("Location:", job.get("location", {}).get("display_name"))
                print("Minimum salary:", job.get("salary_min"))
                print("Maximum salary:", job.get("salary_max"))

            return True

        print("ERROR: Adzuna API request failed.")
        return False

    except Exception as e:
        print("ERROR:", type(e).__name__)
        return False


if __name__ == "__main__":
    gemini = test_gemini()
    adzuna = test_adzuna()

    print("\n========== FINAL STATUS ==========")
    print("Gemini:", "PASS" if gemini else "FAIL")
    print("Adzuna:", "PASS" if adzuna else "FAIL")

    if gemini and adzuna:
        print("\nBoth APIs connected successfully!")
    else:
        print("\nAPI configuration needs attention.")
