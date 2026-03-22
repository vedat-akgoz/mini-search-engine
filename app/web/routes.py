from __future__ import annotations

from flask import Blueprint, current_app, jsonify, render_template, request

web_bp = Blueprint("web", __name__)


def get_crawl_service():
    return current_app.extensions["crawl_service"]


def get_search_service():
    return current_app.extensions["search_service"]


@web_bp.route("/")
def index():
    crawl_service = get_crawl_service()
    recent_jobs = crawl_service.list_jobs()

    summary = {
        "max_workers": current_app.config["MAX_WORKERS"],
        "max_queue_size": current_app.config["MAX_QUEUE_SIZE"],
        "rate_limit_per_sec": current_app.config["RATE_LIMIT_PER_SEC"],
    }

    return render_template("index.html", recent_jobs=recent_jobs, summary=summary)


@web_bp.route("/search")
def search_page():
    search_service = get_search_service()
    query = request.args.get("q", "").strip()
    results = search_service.search(query) if query else []

    return render_template("search.html", query=query, results=results)


@web_bp.route("/status")
def status_page():
    crawl_service = get_crawl_service()
    jobs = crawl_service.list_jobs()
    return render_template("status.html", jobs=jobs, selected_job=None)


@web_bp.route("/status/<int:job_id>")
def job_status_page(job_id: int):
    crawl_service = get_crawl_service()
    jobs = crawl_service.list_jobs()
    selected_job = crawl_service.get_job(job_id)

    return render_template("status.html", jobs=jobs, selected_job=selected_job)


@web_bp.route("/api/index", methods=["POST"])
def api_index():
    crawl_service = get_crawl_service()
    payload = request.get_json(silent=True) or {}

    origin = str(payload.get("origin", "")).strip()
    max_depth_raw = payload.get("max_depth", 0)

    if not origin:
        return jsonify({"error": "origin is required"}), 400

    try:
        max_depth = int(max_depth_raw)
    except (TypeError, ValueError):
        return jsonify({"error": "max_depth must be an integer"}), 400

    if max_depth < 0:
        return jsonify({"error": "max_depth must be >= 0"}), 400

    try:
        job_id = crawl_service.start_indexing(origin, max_depth)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify(
        {
            "job_id": job_id,
            "status": "running",
        }
    ), 201


@web_bp.route("/api/search")
def api_search():
    search_service = get_search_service()
    query = request.args.get("q", "").strip()
    results = search_service.search(query) if query else []

    return jsonify(
        {
            "query": query,
            "results": results,
            "status": "ok",
        }
    )


@web_bp.route("/api/status")
def api_status():
    crawl_service = get_crawl_service()
    return jsonify(crawl_service.get_global_status())


@web_bp.route("/api/status/<int:job_id>")
def api_status_job(job_id: int):
    crawl_service = get_crawl_service()
    job = crawl_service.get_job(job_id)

    if job is None:
        return jsonify({"error": "Job not found"}), 404

    return jsonify(job)