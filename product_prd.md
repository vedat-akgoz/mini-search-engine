# Product Requirements Document (PRD)
## Mini Search Engine: Local Web Crawler and Real-Time Search

## 1. Project Summary

This project is a localhost-run mini search engine built for the “AI Aided Computer Engineering” course assignment. The system must provide two main capabilities: indexing web pages starting from a given origin URL up to a maximum depth `k`, and searching indexed pages for relevant results while indexing is still in progress.

The project is intentionally scoped for a single machine and designed to be implemented within a short timeframe. The goal is not to build a production-grade web search engine, but to create a clean, well-structured, and working system that demonstrates architectural sensibility, concurrency control, search/index integration, and back pressure.

---

## 2. Objectives

The system must:

- crawl from an origin URL up to maximum depth `k`
- avoid crawling the same page more than once within a crawl job
- extract text content and links from HTML pages
- index crawled pages into a local searchable store
- allow search to run while indexing is still active
- return search results in the required format:
  - `(relevant_url, origin_url, depth)`
- provide a simple localhost web UI
- expose system state such as:
  - indexing progress
  - queue depth
  - active workers
  - back pressure / throttling status

---

## 3. Scope

## 3.1 In Scope

This project includes:

- recursive crawl from an origin URL
- depth-limited traversal
- duplicate URL prevention within each crawl job
- concurrent crawling with worker threads
- bounded queue / frontier
- rate limiting / load control
- HTML parsing for title, visible text, and links
- SQLite-based local persistence
- local inverted index for search
- search while crawl is running
- status monitoring through a web UI
- clean repository structure and documentation

## 3.2 Out of Scope

The following are intentionally not included in the first version:

- distributed crawling across multiple machines
- JavaScript rendering with headless browsers
- advanced production-grade ranking algorithms
- robots.txt support
- authenticated/private page crawling
- Docker-based deployment in the MVP
- pause/resume UI controls in the MVP
- guaranteed resume-after-restart in the MVP

Some of these may be recommended as future improvements in `recommendation.md`.

---

## 4. Final Technology Decisions

### Programming Language
- Python 3

### Web Framework
- Flask

### Database / Storage
- SQLite

### Concurrency Model
- `threading`
- `queue`
- `threading.Lock`

### Networking
- `urllib.request`

### HTML Parsing
- `html.parser`

### Search Strategy
- SQLite-backed inverted index
- simple relevance scoring based on:
  - title match boost
  - body term frequency
  - optional full-query coverage bonus

### Deployment Target
- localhost
- Ubuntu-friendly local execution

### Important Constraint
The crawler and search logic must be implemented primarily with language-native or lightweight components rather than relying on large crawler/search libraries that solve the core exercise out of the box.

---

## 5. Product Requirements

## 5.1 Indexing Capability

The system must provide an indexing operation that begins a crawl from an origin URL.

### Inputs
- `origin`: the starting URL
- `max_depth` (`k`): maximum allowed crawl depth

### Required Behavior
- create a new crawl job
- start from the origin URL at depth 0
- recursively follow links until maximum depth `k`
- never crawl the same normalized URL more than once within the same job
- keep track of the origin URL associated with each discovered page
- record the depth at which each page was discovered
- support large crawl sizes on a single machine
- apply load control through back pressure

### Assumptions
- only `http` and `https` URLs are crawled
- only HTML pages are indexed
- invalid or non-HTML pages may be skipped safely

---

## 5.2 Search Capability

The system must provide a search operation over indexed pages.

### Input
- `query`: a text string

### Required Behavior
- search already indexed pages
- work while indexing is still in progress
- reflect newly indexed pages as they become available
- return all relevant URLs according to a simple and explainable ranking method

### Required Output Format
Each search result must contain:
- `relevant_url`
- `origin_url`
- `depth`

The internal score may also be returned by the API or shown in the UI for debugging and transparency, but the required output must include the triple above.

---

## 5.3 Relevance Definition

For this project, relevance may be defined using a simple heuristic scoring model.

Recommended scoring behavior:
- higher score if query terms appear in the page title
- additional score for query term frequency in body text
- optional bonus if all query terms are present
- results sorted by descending score

This scoring model should remain:
- simple
- deterministic
- explainable in the demo and report

The system does not need to implement a production search ranking algorithm.

---

## 6. User Experience Requirements

The application must provide a simple localhost web interface.

## 6.1 Home / Index Page

The home page must allow the user to:
- enter an origin URL
- enter a maximum depth
- start a crawl job

The page should also show:
- recent jobs
- high-level system summary if available

---

## 6.2 Search Page

The search page must allow the user to:
- enter a text query
- submit the query
- view search results

Displayed results should show:
- relevant URL
- origin URL
- depth
- optional score

---

## 6.3 Status Page

The status page must allow the user to inspect system state.

It should show:
- current and recent crawl jobs
- job status
- processed page count
- discovered page count
- failed page count
- queue depth
- active worker count
- throttling / back pressure status

A per-job detailed status page is recommended.

---

## 7. System Requirements

## 7.1 Concurrency

The system must support concurrent crawling through multiple worker threads.

Required properties:
- multiple URLs may be processed in parallel
- shared data structures must be thread-safe
- duplicate crawl prevention must remain correct under concurrency
- search must be able to read indexed data while workers continue writing new data

---

## 7.2 Back Pressure

The indexer must include explicit back pressure and load control.

The first version will implement back pressure with:

- maximum worker count
- maximum queue size
- rate limiting

Expected behavior:
- the queue must be bounded
- the system must not allow unbounded work accumulation
- the system should expose whether throttling is currently active
- the status page should show queue depth and related state

---

## 7.3 Persistence

The system must store crawl and index state in SQLite.

Minimum persisted data:
- crawl jobs
- crawled pages
- seen URLs
- term index for search

This enables:
- live search during crawl
- stable local storage
- simpler monitoring
- future extension to resume support

---

## 8. Architecture Overview

The project will use a modular single-machine architecture.

## 8.1 Web Layer
Responsible for:
- HTML pages
- form handling
- API endpoints

## 8.2 Crawl Service
Responsible for:
- accepting crawl start requests
- coordinating with the crawler manager

## 8.3 Crawler Manager
Responsible for:
- creating crawl jobs
- managing worker threads
- coordinating frontier access
- tracking job lifecycle

## 8.4 Frontier / Queue
Responsible for:
- storing pending crawl tasks
- bounded queue behavior
- queue depth tracking

## 8.5 Dedup / Seen URL Store
Responsible for:
- URL normalization
- duplicate prevention
- URL crawl state tracking

## 8.6 Fetcher
Responsible for:
- HTTP fetching
- timeout handling
- content-type validation

## 8.7 Parser
Responsible for:
- extracting title
- extracting visible text
- extracting outgoing links

## 8.8 Indexer
Responsible for:
- tokenization
- frequency counting
- writing page-term records to SQLite

## 8.9 Search Service
Responsible for:
- query parsing
- candidate lookup
- score computation
- final result formatting

## 8.10 Status Tracking
Responsible for:
- processed/discovered/failed counts
- queue depth
- active worker count
- throttling state

---

## 9. Final Project Structure

```text
mini-search-engine/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── db.py
│   ├── utils.py
│   ├── crawler/
│   │   ├── __init__.py
│   │   ├── manager.py
│   │   ├── worker.py
│   │   ├── fetcher.py
│   │   ├── parser.py
│   │   ├── frontier.py
│   │   ├── dedup.py
│   │   ├── rate_limiter.py
│   │   └── status.py
│   ├── search/
│   │   ├── __init__.py
│   │   ├── indexer.py
│   │   ├── query.py
│   │   └── scorer.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── crawl_service.py
│   │   └── search_service.py
│   └── web/
│       ├── __init__.py
│       ├── routes.py
│       ├── templates/
│       │   ├── base.html
│       │   ├── index.html
│       │   ├── status.html
│       │   └── search.html
│       └── static/
│           └── style.css
├── data/
│   └── crawler.db
├── scripts/
│   └── init_db.py
├── tests/
│   ├── test_parser.py
│   ├── test_dedup.py
│   ├── test_scorer.py
│   └── test_search.py
├── README.md
├── product_prd.md
├── recommendation.md
├── requirements.txt
├── run.py
└── .gitignore