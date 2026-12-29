import os

from dotenv import load_dotenv
from exa_py import Exa

# Load the API key from the .env file so it never appears in the code
load_dotenv()
api_key = os.getenv('EXA_API_KEY')

if not api_key or api_key == 'your_key_here':
    print('Missing API key. Add your Exa key to the .env file (see README.md).')
    raise SystemExit(1)

exa = Exa(api_key)

query = input('Search here: ').strip()

if not query:
    print('Please type something to search for.')
    raise SystemExit(1)

response = exa.search(
    query,
    num_results=5,
    type='auto',  # 'keyword' was removed from the Exa API; 'auto' is the default
    include_domains=['tiktok.com'],  # Exa now expects a domain, not a full URL
)

if not response.results:
    print('No results found. Try a different search.')

for result in response.results:
    print(f'Title: {result.title}')
    print(f'URL: {result.url}')
    print()
