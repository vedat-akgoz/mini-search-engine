# Mini Search Engine

A localhost web crawler and mini search engine built for the **AI Aided Computer Engineering** assignment.

This project can:

- start a crawl from an origin URL up to a maximum depth `k`
- avoid crawling the same page twice within the same crawl job
- extract visible text and links from HTML pages
- index crawled pages into SQLite
- search indexed pages while crawling is still active
- show system state such as crawl progress, queue depth, and job status through a small web UI

---

## Features

- **Depth-limited crawling**
- **Duplicate URL prevention per job**
- **Thread-based concurrent crawling**
- **Bounded queue / back pressure**
- **SQLite-backed page and term storage**
- **Simple relevance scoring**
- **Live search during indexing**
- **Local status monitoring UI**

---

## Tech Stack

- **Python 3**
- **Flask**
- **SQLite**
- **threading**
- **queue**
- **urllib.request**
- **html.parser**

The project intentionally avoids using heavy crawler frameworks and instead implements the core crawling and indexing behavior directly.

---

## Project Structure

```text
mini-search-engine/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── db.py
│   ├── utils.py
│   ├── crawler/
│   ├── search/
│   ├── services/
│   └── web/
├── data/
│   └── crawler.db
├── scripts/
│   └── init_db.py
├── tests/
├── README.md
├── product_prd.md
├── recommendation.md
├── requirements.txt
└── run.py
```

---

## How It Works

The system has two main capabilities:

### 1. Index

A crawl job starts from an origin URL and visits linked pages up to depth `k`.

Example:
- origin = `https://example.com`
- depth = `2`

The crawler:
- starts from the origin at depth 0
- extracts outgoing links
- follows discovered links until maximum depth is reached
- keeps track of already seen URLs so they are not crawled twice within the same job

### 2. Search

The search engine looks through already indexed pages and returns relevant matches.

Each result includes:
- `relevant_url`
- `origin_url`
- `depth`

The search layer uses a simple scoring model based on:
- title term matches
- body term frequency
- query coverage
- small depth bonus

---

## Data Model

The system stores data in SQLite using these main tables:

- `crawl_jobs`
- `pages`
- `page_terms`
- `seen_urls`

### `crawl_jobs`

Stores job metadata such as:
- origin URL
- max depth
- status
- processed/discovered/failed counters
- queue depth
- throttling flag

### `pages`

Stores crawled page content such as:
- URL
- normalized URL
- origin URL
- depth
- title
- text
- status code
- fetch time

### `page_terms`

Stores a simple inverted index:
- term
- frequency
- whether the term appeared in the title

### `seen_urls`

Stores deduplication state per job:
- normalized URL
- depth
- state (`queued`, `processing`, `done`, `failed`)

---

## Back Pressure and Concurrency

The crawler is designed for a single machine but includes basic load control.

### Concurrency

- worker threads process crawl tasks in parallel
- a shared bounded queue is used as the crawl frontier

### Back Pressure

The system includes:
- maximum worker count
- maximum queue size
- request rate limiting

This prevents the crawler from generating unbounded work and makes the system easier to control.

---

## Setup

### 1. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the application

```bash
python run.py
```

Then open:

- `http://127.0.0.1:5000/`
- `http://127.0.0.1:5000/search`
- `http://127.0.0.1:5000/status`

---

## Optional: Initialize the Database Manually

The database is created automatically when the app starts, but you can also initialize it manually:

```bash
python scripts/init_db.py
```

---

## Running Tests

Run all tests:

```bash
pytest -q
```

Run a specific test file:

```bash
pytest tests/test_parser.py -q
```

---

## Web UI

### Home Page

Used to:
- enter origin URL
- enter max depth
- start a crawl job
- view recent jobs

### Search Page

Used to:
- enter a search query
- view indexed search results

### Status Page

Used to:
- see all jobs
- inspect job progress
- monitor processed/discovered/failed counts
- see queue depth and runtime state

---

## API Endpoints

### Start indexing

`POST /api/index`

Example request body:

```json
{
  "origin": "https://example.com",
  "max_depth": 2
}
```

### Search

`GET /api/search?q=example`

### Global status

`GET /api/status`

### Job status

`GET /api/status/<job_id>`

---

## Assumptions and Limitations

This project is intentionally scoped as an assignment prototype.

### Current assumptions

- only `http` and `https` URLs are supported
- only HTML pages are indexed
- JavaScript-rendered pages are not fully supported
- crawling is limited to a single machine
- relevance ranking is heuristic-based

### Current limitations

- no `robots.txt` handling in this version
- no advanced ranking or stemming
- no distributed crawl architecture
- resume-after-restart is not guaranteed in the MVP
- SQLite write concurrency is more limited than a production database

---

## Notes on SQLite File Content

The `data/crawler.db` file is a binary SQLite database file.  
If it is opened in a normal text editor, it will show unreadable symbols and mixed text fragments. This is expected and not an error.

To inspect it properly, use:

```bash
sqlite3 data/crawler.db
```

Then for example:

```sql
.tables
SELECT * FROM crawl_jobs;
SELECT * FROM pages LIMIT 5;
```

---

## Development Notes

This project prioritizes:
- clarity
- architectural sensibility
- explainable implementation
- reasonable scope for a 3–5 hour assignment

The goal is not to reproduce a production search engine, but to build a working and well-structured crawler/search system that demonstrates the required engineering ideas.

---

## Included Documents

- `product_prd.md` — project requirements and design decisions
- `recommendation.md` — short recommendations for production next steps
- `README.md` — setup and usage instructions

---

## Example Workflow

1. Open the home page
2. Start a crawl with:
   - origin: `https://example.com`
   - max depth: `1`
3. Open the status page and watch the job progress
4. Open the search page
5. Search for a keyword from the crawled content