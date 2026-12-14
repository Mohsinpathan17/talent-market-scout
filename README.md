# Talent Scout

Talent Scout turns a hiring request into a market brief for a recruiter. It searches Adzuna for job ads, measures advertised pay and skills, and exports the brief as Markdown and JSON. India is the default market.

## Run locally

Use Python 3.11 or newer. From the repository root on macOS or Linux, run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

Add the Adzuna app ID and app key to `.env`. For the included configuration, put a **Groq API key** in `OPENAI_API_KEY`. LangChain uses the OpenAI-compatible client with Groq's base URL and the `openai/gpt-oss-20b` model. Keep the key and endpoint paired. Use a model available to your account. Never commit the populated file.

```bash
python -m flask --app app run --port 5055
```

Open [localhost:5055](http://127.0.0.1:5055). This starts a local development server. Each new search can consume provider quota.

## Walk through a search

1. Enter a specific request such as **Data Analyst, Bangalore**.
2. For a clarification example, try **Engineer, India**. Answer the questions with a specialization and preferred region.
3. Review the matched postings, pay disclosure count, employer and skill frequencies, and run notes.
4. Download the JSON for analysis and the Markdown for sharing.

## Interpret the evidence

The posting count measures ads in the retrieved sample. It does not measure candidate supply or the number of people an employer plans to hire. Pay quartiles describe the subset with usable salary figures. Check disclosure before quoting a range. If only two ads disclose pay, even a precisely calculated median is a weak benchmark.

Skill counts depend on the text available in the ads. Check rare skills against individual postings before treating them as requirements. Review the search scope after any expansion. A national sample can differ significantly from a city-level market.

## Provider errors

For a model 404, check the active provider, API base and model together. For rate limits, check the provider's usage dashboard before repeating a run. A 503 or 504 may indicate temporary provider unavailability. Keep a copy of completed exports before starting another search.
