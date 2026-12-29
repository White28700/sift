# sift.

A web search engine built on the [Exa](https://exa.ai) search API that cleans up its results: no duplicates, no login pages, just readable snippets. It started as a terminal program from a Codédex guided project, and I extended it into a full web app with Streamlit.

**[Try it live →](https://white28700-sift-app-77cqid.streamlit.app/)**

![sift search results](docs/screenshot.png)

> The free host puts the app to sleep when it isn't used for a while. If you see a "wake up" button, click it and give it about 30 seconds.

## Features

- **Search-engine style results:** site breadcrumb, linked title, a short text snippet, author, and date
- **Show more results:** starts with 10 and loads 10 more at a time, up to 100 (Exa charges the same for 1–10 results, so extra results are only paid for when someone asks for them)
- **Cleaner results:** duplicate pages (tracking links, mobile copies, the same video twice) and login pages are filtered out
- **Graceful fallbacks** when a result has no title, author, or date
- **TikTok video previews** that play right on the page when a TikTok video shows up in the results
- **Shareable searches:** the search is saved in the URL, e.g. `?q=hiking+trails`
- **Works on desktop and mobile**
- **Saves API credits:** repeat searches are cached for an hour
- **Friendly error messages** for a bad API key, no credits, rate limits, and network problems
- **The API key stays out of the code** (`.env` locally, Streamlit secrets when hosted)

## Built with

- Python
- [Exa API](https://exa.ai) (`exa-py`)
- [Streamlit](https://streamlit.io)
- `python-dotenv`

## Run it on your computer

1. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Get a free API key from the [Exa dashboard](https://dashboard.exa.ai). Create a file named `.env` in this folder containing:

   ```
   EXA_API_KEY=your_actual_key
   ```

3. Start the web app:

   ```
   streamlit run app.py
   ```

   It opens in your browser at http://localhost:8501.

The original terminal version is still here too:

```
python main.py
```

## Files

| File | What it does |
| --- | --- |
| `app.py` | The Streamlit web app |
| `main.py` | The original terminal version from the tutorial |
| `.streamlit/config.toml` | App theme: black and red colors, Inter and Space Grotesk fonts |
| `requirements.txt` | Python packages to install |
| `.env` | Your API key (never uploaded; listed in `.gitignore`) |

## Changes from the original tutorial

- `type='keyword'` became `type='auto'`, because Exa no longer offers keyword search.
- `include_domains` uses `'tiktok.com'` instead of `'https://www.tiktok.com'`, because Exa now expects a domain name, not a URL.
- The API key is read from `.env` instead of being written into the code.
- Added the Streamlit web interface in `app.py`, and widened the search from TikTok only to the whole web.

## Credits

Based on the [Codédex](https://www.codedex.io) guided project **Custom Search Engine with Exa**.
