# NYC Rental Analyst
React front end, Python (Starlette + uvicorn) back end, Groq LLM for planning. Numbers are computed only by `backend/tools.py`.

## Run on your computer
1. Install Python 3.11+, then: `pip install -r requirements.txt`
2. Create a free API key at https://console.groq.com
3. Set it: Windows PowerShell `$env:GROQ_API_KEY="..."`; Mac/Linux `export GROQ_API_KEY=...`
4. `uvicorn backend.app:app` and open http://127.0.0.1:8000

## Deploy (Render free web service)
Push this folder to GitHub. New Web Service; build `pip install -r requirements.txt`;
start `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`; add environment variable GROQ_API_KEY.

## Tests
`pip install pytest`, then `python -m pytest`. The tests replace the LLM with fixed plans, so also test real questions by hand.

## Rebuild the front end (only after editing it)
`npm install react react-dom esbuild`, then
`npx esbuild frontend/src/main.jsx --bundle --minify --jsx=automatic --define:process.env.NODE_ENV='"production"' --outfile=static/app.js`
