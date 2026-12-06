# Preliminary Arnona discount checker

A small Hebrew, right-to-left Streamlit app for exploring possible arnona
(municipal property tax) discount tracks for seniors in Tel Aviv-Yafo. It asks
for approximate household information and suggests what to check and which
documents to prepare.

**Preliminary only, not legal advice. The municipality decides eligibility.**
The included tracks are leads to verify, not confirmed eligibility. Every
criterion, discount percentage, income threshold and document list in
`rules.json` is initially `TODO: verify`. Before relying on the app, replace
these placeholders with information verified against current official
municipal or government sources. The income ranges in the form are only broad
input categories, not eligibility thresholds.

## Built with Grok

The app uses xAI's `grok-4.7` through the OpenAI-compatible API at
`https://api.x.ai/v1`. It requires the model to call the single local
`check_eligibility` tool, which reads `rules.json` and returns the tracks and
the user's answers. Grok then explains potential tracks and documents; the
tool does not make an eligibility decision. See the [xAI model
documentation](https://docs.x.ai/developers/models/grok-4.7) and [function
calling documentation](https://docs.x.ai/developers/tools/function-calling).

## Run locally

Requires Python 3.10 or later and an xAI API key with access to the model.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Copy .env.example to .env and set XAI_API_KEY, or set it in your environment.
streamlit run app.py
```

Alternatively, put `XAI_API_KEY = "your-key"` in
`.streamlit/secrets.toml`. Environment variables take precedence. Never
commit the key, `.env`, or the secrets file.

Run the local, mocked tests with `python -m unittest -v test_app`.

## Deploy on Streamlit Community Cloud

1. Push the app, `requirements.txt`, and `rules.json` to a GitHub repository
   without a key.
2. On [Streamlit Community Cloud](https://share.streamlit.io/), create an app
   from the repository and select `app.py` as the entry point.
3. In the app's advanced settings, add the secret
   `XAI_API_KEY = "your-key"`, then deploy.

Community Cloud has a free tier; xAI API usage is billed separately. Check
the providers' current pricing and limits.

## Limitations and privacy

- The rules and required documents are unverified placeholders, not an
  exhaustive or authoritative list. Grok can also make mistakes; check every
  result with the municipality and current official sources.
- Answers, including income and disability information, are sent to xAI when
  the user explicitly consents. Review xAI's privacy and data handling terms
  before use. Do not enter ID numbers, passwords, or one-time codes.
- The app has no database, login, WhatsApp integration, or live lookup of
  municipal rules. It does not submit an application.
