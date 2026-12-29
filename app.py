"""sift: a web search engine built on the Exa API.

Started from the Codédex guided project "Custom Search Engine with Exa".
Run it locally with:  streamlit run app.py
"""

import html
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

import streamlit as st
from dotenv import load_dotenv
from exa_py import Exa

APP_NAME = 'sift'

st.set_page_config(page_title=APP_NAME, page_icon=':material/search:', layout='centered')

# Exa charges the same for 1-10 results, then a little more for each result past 10,
# so the page starts with 10 and "Show more results" loads 10 more at a time, up to Exa's max of 100.
PAGE_SIZE = 10
MAX_RESULTS = 100
SNIPPET_LENGTH = 240

TIKTOK_HANDLE = re.compile(r'tiktok\.com/@([^/?#]+)')
TIKTOK_VIDEO = re.compile(r'/video/(\d+)')
TRACKING_PARAM = re.compile(r'^(utm_\w+|fbclid|gclid|ref|lang|is_from_webapp|sender_device|_r|_t)$', re.I)
LOGIN_PATH = re.compile(r'/(log-?in|sign-?in|sign-?up|accounts?/(log-?in|sign-?in))(/|$)', re.I)
LOGIN_TITLE = re.compile(
    r'^\s*(log ?in|sign ?in|sign ?up|create an account)( (to|with|or) [\w .]+)?\s*([|\-–:·].*)?$', re.I
)
GENERIC_TIKTOK_TITLE = {'', 'log in', 'tiktok', 'tiktok - make your day'}


# ---------- Exa ----------

def get_api_key() -> str | None:
    """Read the key from .env (on your computer) or Streamlit secrets (when hosted)."""
    load_dotenv(Path(__file__).parent / '.env')
    key = os.getenv('EXA_API_KEY')
    if not key:
        try:
            key = st.secrets['EXA_API_KEY']
        except Exception:
            key = None
    return None if key == 'your_key_here' else key


@st.cache_resource
def get_client(api_key: str) -> Exa:
    return Exa(api_key)


@st.cache_data(ttl=3600, max_entries=200, show_spinner=False)
def search(query: str, num_results: int) -> dict:
    """Search Exa and return cleaned results. Repeat searches within an hour cost no credits.

    'has_more' is False once Exa returns fewer results than asked for, or the max is reached.
    """
    response = get_client(get_api_key()).search(
        query,
        num_results=num_results,
        type='auto',
        contents={'highlights': {'max_characters': 400}},
    )
    return {
        'results': clean_results(response.results),
        'has_more': len(response.results) >= num_results and num_results < MAX_RESULTS,
    }


# ---------- Cleaning results ----------

def clean_results(raw_results) -> list[dict]:
    """Turn Exa results into display-ready dicts, dropping login pages and duplicates."""
    cleaned, seen_urls, seen_titles = [], set(), set()

    for raw in raw_results:
        url = raw.url or ''
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https'):
            continue

        host = parts.netloc.lower().removeprefix('www.').removeprefix('m.')
        handle_match = TIKTOK_HANDLE.search(url)
        video_match = TIKTOK_VIDEO.search(parts.path)
        is_tiktok = host.endswith('tiktok.com')
        handle = handle_match.group(1) if handle_match else None
        video_id = video_match.group(1) if is_tiktok and video_match else None
        title = html.unescape(raw.title or '').strip()

        # A TikTok video with a bad title is still a real video, so it gets a fallback title instead.
        if LOGIN_PATH.search(parts.path) or (LOGIN_TITLE.match(title) and not video_id):
            continue

        title = tiktok_title(title, handle) if is_tiktok else web_title(title, parts.path, host)

        url_key = f'tiktok:{video_id}' if video_id else normalized_url(host, parts)
        title_key = (host, title.lower())
        if url_key in seen_urls or title_key in seen_titles:
            continue
        seen_urls.add(url_key)
        seen_titles.add(title_key)

        author = html.unescape(raw.author or '').strip()
        if author.lower() in ('', (handle or '').lower(), host):
            author = ''

        cleaned.append({
            'url': url,
            'title': title,
            'source_line': f'{host} › @{handle}' if is_tiktok and handle else breadcrumb(host, parts.path),
            'snippet': clean_snippet(raw.highlights or [], title),
            'author': author,
            'date': format_date(raw.published_date),
            'video_id': video_id,
        })

    return cleaned


def normalized_url(host: str, parts) -> str:
    """The same page often shows up with tracking parameters or a trailing slash."""
    params = sorted((k, v) for k, v in parse_qsl(parts.query) if not TRACKING_PARAM.match(k))
    return f'{host}{parts.path.rstrip("/")}?{urlencode(params)}'


def tiktok_title(title: str, handle: str | None) -> str:
    """TikTok titles look like 'Caption | tag | TikTok' and are sometimes just 'Log in'."""
    title = title.split(' | ')[0].strip()
    if title.lower() in GENERIC_TIKTOK_TITLE:
        return f'Video by @{handle}' if handle else 'TikTok video'
    return title


def web_title(title: str, path: str, host: str) -> str:
    title = re.sub(r'[\s|·–-]+$', '', title)
    if title:
        return title
    # No title: build one from the last part of the URL, e.g. /best-hiking-trails -> Best hiking trails
    slug = re.sub(r'\.\w+$', '', path.rstrip('/').rsplit('/', 1)[-1])
    slug = re.sub(r'[-_]+', ' ', slug).strip()
    return slug.capitalize() if slug and not slug.isdigit() else host


def breadcrumb(host: str, path: str) -> str:
    segments = [s for s in path.split('/') if s][:2]
    return ' › '.join([host, *segments])


def clean_snippet(highlights: list[str], title: str) -> str:
    """Highlights arrive as raw page markdown; strip it down to readable sentences."""
    text = html.unescape(' ... '.join(h for h in highlights if h))
    text = re.sub(r'^\s*(?:[-*•]|\d+\.)\s+', '', text, flags=re.M)     # list markers
    text = re.sub(r'^\s*#{1,6}\s*', '', text, flags=re.M)              # headings
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)             # markdown links and images
    text = re.sub(r'\*{1,3}|`', '', text)                              # bold, italics, code
    text = re.sub(r'\s*(?:\.\.\.|…)\s*', ' … ', text)
    text = re.sub(r'\s*\n\s*', ' · ', text.strip())                    # separate lines -> " · "
    text = re.sub(r'([.!?:])\s*·\s*', r'\1 ', text)                    # ...unless a sentence already ended
    text = re.sub(r'\s+', ' ', text).strip(' …·').lstrip(',.;:)-–— ')  # highlights can start mid-sentence
    if text.lower() == title.lower():
        return ''
    if len(text) > SNIPPET_LENGTH:
        text = text[:SNIPPET_LENGTH].rsplit(' ', 1)[0].rstrip(' ,.;:…') + '…'
    return text


def format_date(published_date: str | None) -> str:
    if not published_date:
        return ''
    try:
        date = datetime.fromisoformat(published_date.replace('Z', '+00:00'))
    except ValueError:
        return ''
    return f'{date:%b} {date.day}, {date.year}'


def friendly_error(error: Exception) -> str:
    message = f'{type(error).__name__} {error}'.lower()
    if any(s in message for s in ('401', '403', 'unauthorized', 'invalid api key', 'api key')):
        return "Exa didn't accept the API key. Check `EXA_API_KEY` and try again."
    if any(s in message for s in ('402', 'credit', 'payment', 'quota')):
        return 'The Exa account is out of search credits.'
    if any(s in message for s in ('429', 'rate limit', 'too many')):
        return 'Too many searches at once. Wait a few seconds and try again.'
    if 'timeout' in message or 'timed out' in message:
        return 'The search took too long to respond. Please try again.'
    if 'connect' in message or 'network' in message:
        return "Couldn't reach Exa. Check your internet connection and try again."
    return 'Something went wrong with the search. Please try again.'


# ---------- Page ----------

STYLES = """
<style>
.block-container { max-width: 760px; padding-top: 4rem; padding-bottom: 3rem; }
.brand { text-align: center; margin-bottom: 1.75rem; }
.brand-name { font-family: 'Space Grotesk', sans-serif; font-size: 3rem; font-weight: 700; letter-spacing: -0.04em;
              line-height: 1; color: #FFFFFF; }
.brand-name span { color: #E5252A; }
.brand-tagline { color: #8E8E96; font-size: 0.95rem; margin-top: 0.6rem; }
.muted-center { text-align: center; color: #8E8E96; font-size: 0.9rem; margin: 2.5rem 0; }
.muted-center strong { display: block; color: #ECECEE; font-size: 1rem; margin-bottom: 0.25rem; }
.summary { color: #8E8E96; font-size: 0.85rem; margin: 0.25rem 0; }
[class*="st-key-result_"] { background: #111113; }
[class*="st-key-result_"]:hover { border-color: #3A3A40; }
.result-source { color: #8E8E96; font-size: 0.8rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
a.result-title { display: block; color: #FFFFFF !important; font-size: 1.06rem; font-weight: 600; line-height: 1.35;
                 text-decoration: none; margin: 0.2rem 0 0.4rem; overflow-wrap: anywhere; }
a.result-title:hover { color: #FF5A5F !important; text-decoration: underline; }
.result-snippet { color: #B4B4BB; font-size: 0.92rem; line-height: 1.55; margin: 0 0 0.4rem; }
.result-meta { color: #7E7E86; font-size: 0.8rem; }
[class*="st-key-result_"] iframe { border-radius: 8px; }
@media (max-width: 640px) {
  .block-container { padding: 2rem 1rem 2rem; }
  .brand-name { font-size: 2.4rem; }
  .brand { margin-bottom: 1.25rem; }
}
</style>
"""


def html_text(value: str) -> str:
    """Escape text from the web before putting it in the page. '$' is escaped so it isn't read as math."""
    return html.escape(value).replace('$', '&#36;')


def result_html(result: dict) -> str:
    meta = ' · '.join(x for x in (result['author'], result['date']) if x)
    parts = [
        f'<div class="result-source">{html_text(result["source_line"])}</div>',
        f'<a class="result-title" href="{html.escape(result["url"], quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">{html_text(result["title"])}</a>',
    ]
    if result['snippet']:
        parts.append(f'<p class="result-snippet">{html_text(result["snippet"])}</p>')
    if meta:
        parts.append(f'<div class="result-meta">{html_text(meta)}</div>')
    return '<div class="result">' + ''.join(parts) + '</div>'


def render_result(result: dict, index: int) -> None:
    with st.container(border=True, key=f'result_{index}'):
        st.markdown(result_html(result), unsafe_allow_html=True)
        if result['video_id']:  # TikTok videos can be played right on the page
            with st.expander('Preview video'):
                st.iframe(f'https://www.tiktok.com/player/v1/{result["video_id"]}?rel=0', width=270, height=480)


def show_more() -> None:
    st.session_state.limit = min(st.session_state.limit + PAGE_SIZE, MAX_RESULTS)


def render_message(title: str, detail: str) -> None:
    st.markdown(
        f'<div class="muted-center"><strong>{html_text(title)}</strong>{html_text(detail)}</div>',
        unsafe_allow_html=True,
    )


st.markdown(STYLES, unsafe_allow_html=True)
st.markdown(
    f'<div class="brand"><div class="brand-name">{APP_NAME}<span>.</span></div>'
    '<div class="brand-tagline">Search the web, without the clutter.</div></div>',
    unsafe_allow_html=True,
)

if not get_api_key():
    st.error('No Exa API key found. Add `EXA_API_KEY` to your `.env` file (see README.md).')
    st.stop()

# The search is saved in the page URL, so it can be bookmarked or shared, e.g. ?q=hiking+trails
with st.container(horizontal=True, vertical_alignment='bottom', gap='small'):
    query = st.text_input(
        'Search',
        key='q',
        bind='query-params',
        placeholder='Search for anything, e.g. best hiking trails in Colorado',
        max_chars=200,
        icon=':material/search:',
        label_visibility='collapsed',
    )
    st.button('Search', type='primary')

query = (query or '').strip()

# A new search starts back at the first 10 results
if st.session_state.get('limit_for') != query:
    st.session_state.limit_for = query
    st.session_state.limit = PAGE_SIZE

if not query:
    render_message('Start with a search', 'Type anything above and press Enter.')
else:
    found = None
    with st.spinner('Searching…'):
        try:
            found = search(query, st.session_state.limit)
        except Exception as error:
            logging.exception('Exa search failed')
            st.error(friendly_error(error), icon=':material/error:')

    if found and not found['results']:
        render_message(f'No results for “{query}”', 'Try different keywords.')
    elif found:
        results = found['results']
        count = f'{len(results)} result' if len(results) == 1 else f'{len(results)} results'
        st.markdown(f'<div class="summary">{count}</div>', unsafe_allow_html=True)
        for index, result in enumerate(results):
            render_result(result, index)
        if found['has_more']:
            st.button('Show more results', on_click=show_more, width='stretch')
