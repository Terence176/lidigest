"""SQLite database layer for Lithium Paper Radar (Beijing Time UTC+8 & Topic Profiles)."""

from __future__ import annotations

import re
import sqlite3
from datetime import timedelta
from pathlib import Path
from typing import Any

from config import DEFAULT_SETTINGS, DEFAULT_SOURCES, DEFAULT_TOPICS, beijing_now, beijing_today_str

DB_PATH = Path(__file__).parent / "data" / "papers.db"


def bj_now_str() -> str:
    return beijing_now().strftime("%Y-%m-%d %H:%M:%S")


def utc_now_iso() -> str:
    """Kept for backward compatibility; now returns Beijing Time (UTC+8) string."""
    return bj_now_str()


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", (title or "").lower()).strip()


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                url TEXT DEFAULT '',
                issn TEXT DEFAULT '',
                category TEXT DEFAULT '自定义',
                require_keyword_match INTEGER DEFAULT 1,
                enabled INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                last_synced_at TEXT DEFAULT '',
                last_status TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                keywords TEXT NOT NULL,
                color TEXT DEFAULT '#3b82f6',
                enabled INTEGER DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER,
                journal TEXT NOT NULL,
                title TEXT NOT NULL,
                title_zh TEXT DEFAULT '',
                normalized_title TEXT NOT NULL,
                authors TEXT DEFAULT '',
                published_date TEXT DEFAULT '',
                doi TEXT DEFAULT '',
                url TEXT DEFAULT '',
                oa_pdf_url TEXT DEFAULT '',
                abstract TEXT DEFAULT '',
                full_text_excerpt TEXT DEFAULT '',
                relevance_score INTEGER DEFAULT 0,
                matched_keywords TEXT DEFAULT '',
                matched_topics TEXT DEFAULT '',
                summary TEXT DEFAULT '',
                summary_provider TEXT DEFAULT '',
                summarized_at TEXT DEFAULT '',
                is_starred INTEGER DEFAULT 0,
                is_read INTEGER DEFAULT 0,
                fetched_at TEXT NOT NULL,
                fetched_date_bj TEXT DEFAULT '',
                FOREIGN KEY (source_id) REFERENCES sources(id) ON DELETE SET NULL
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_papers_doi
                ON papers(doi) WHERE doi != '';
            CREATE UNIQUE INDEX IF NOT EXISTS idx_papers_norm_title
                ON papers(normalized_title);

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sync_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT DEFAULT '',
                added_count INTEGER DEFAULT 0,
                scanned_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'running',
                message TEXT DEFAULT ''
            );
            """
        )

        # Safe schema migration for existing databases
        _ensure_column(conn, "papers", "title_zh", "TEXT DEFAULT ''")
        _ensure_column(conn, "papers", "matched_topics", "TEXT DEFAULT ''")
        _ensure_column(conn, "papers", "fetched_date_bj", "TEXT DEFAULT ''")
        conn.execute(
            "UPDATE papers SET fetched_date_bj = substr(fetched_at, 1, 10) WHERE fetched_date_bj = '' OR fetched_date_bj IS NULL"
        )

        # Seed default settings
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, str(value)),
            )

        # Seed default topics on first run
        topic_count = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        if topic_count == 0:
            now = bj_now_str()
            for t in DEFAULT_TOPICS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO topics (name, keywords, color, enabled, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (t["name"], t["keywords"], t.get("color", "#3b82f6"), 1 if t.get("enabled", True) else 0, now),
                )

        # Seed default sources only on first run
        count = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
        if count == 0:
            now = bj_now_str()
            for src in DEFAULT_SOURCES:
                conn.execute(
                    """
                    INSERT INTO sources (
                        name, source_type, url, issn, category,
                        require_keyword_match, enabled, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        src["name"],
                        src["source_type"],
                        src.get("url", ""),
                        src.get("issn", ""),
                        src.get("category", "自定义"),
                        1 if src.get("require_keyword_match", True) else 0,
                        1 if src.get("enabled", True) else 0,
                        src.get("notes", ""),
                        now,
                    ),
                )


def get_settings() -> dict[str, str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    result = dict(DEFAULT_SETTINGS)
    for row in rows:
        result[row["key"]] = row["value"]
    return result


def update_settings(updates: dict[str, Any]) -> dict[str, str]:
    with get_conn() as conn:
        for key, value in updates.items():
            conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )
    return get_settings()


# -------------------- TOPICS --------------------
def list_topics() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM topics ORDER BY enabled DESC, id ASC").fetchall()
    return [dict(r) for r in rows]


def add_topic(payload: dict[str, Any]) -> dict[str, Any]:
    now = bj_now_str()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO topics (name, keywords, color, enabled, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload["name"].strip(),
                payload["keywords"].strip(),
                (payload.get("color") or "#3b82f6").strip(),
                1 if payload.get("enabled", True) else 0,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM topics WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def update_topic(topic_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
    allowed = ["name", "keywords", "color", "enabled"]
    fields = []
    values: list[Any] = []
    for key in allowed:
        if key in payload:
            val = payload[key]
            if key == "enabled":
                val = 1 if val else 0
            elif isinstance(val, str):
                val = val.strip()
            fields.append(f"{key} = ?")
            values.append(val)
    if not fields:
        return None
    values.append(topic_id)
    with get_conn() as conn:
        conn.execute(f"UPDATE topics SET {', '.join(fields)} WHERE id = ?", values)
        row = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
    return dict(row) if row else None


def delete_topic(topic_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
    return cur.rowcount > 0


# -------------------- SOURCES --------------------
def list_sources() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM sources ORDER BY enabled DESC, id ASC").fetchall()
    return [dict(r) for r in rows]


def add_source(payload: dict[str, Any]) -> dict[str, Any]:
    now = bj_now_str()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO sources (
                name, source_type, url, issn, category,
                require_keyword_match, enabled, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["name"].strip(),
                payload["source_type"].strip(),
                payload.get("url", "").strip(),
                payload.get("issn", "").strip(),
                payload.get("category", "自定义").strip() or "自定义",
                1 if payload.get("require_keyword_match", True) else 0,
                1 if payload.get("enabled", True) else 0,
                payload.get("notes", "").strip(),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM sources WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def update_source(source_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
    fields = []
    values: list[Any] = []
    allowed = [
        "name",
        "source_type",
        "url",
        "issn",
        "category",
        "require_keyword_match",
        "enabled",
        "notes",
        "last_synced_at",
        "last_status",
    ]
    for key in allowed:
        if key in payload:
            val = payload[key]
            if key in ("require_keyword_match", "enabled"):
                val = 1 if val else 0
            fields.append(f"{key} = ?")
            values.append(val)
    if not fields:
        return None
    values.append(source_id)
    with get_conn() as conn:
        conn.execute(f"UPDATE sources SET {', '.join(fields)} WHERE id = ?", values)
        row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    return dict(row) if row else None


def delete_source(source_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
    return cur.rowcount > 0


# -------------------- PAPERS --------------------
def upsert_paper(paper: dict[str, Any]) -> bool:
    """Insert paper if not already present (by DOI or normalized title). Returns True if newly added."""
    title = (paper.get("title") or "").strip()
    if not title:
        return False
    norm_title = normalize_title(title)
    if not norm_title:
        return False
    doi = (paper.get("doi") or "").strip().lower()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)

    now_bj = bj_now_str()
    today_bj = beijing_today_str()

    with get_conn() as conn:
        if doi:
            exists = conn.execute("SELECT id FROM papers WHERE doi = ?", (doi,)).fetchone()
            if exists:
                return False
        exists = conn.execute(
            "SELECT id FROM papers WHERE normalized_title = ?", (norm_title,)
        ).fetchone()
        if exists:
            return False

        conn.execute(
            """
            INSERT INTO papers (
                source_id, journal, title, normalized_title, authors,
                published_date, doi, url, oa_pdf_url, abstract,
                full_text_excerpt, relevance_score, matched_keywords,
                matched_topics, fetched_at, fetched_date_bj
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                paper.get("source_id"),
                (paper.get("journal") or "Unknown Journal").strip(),
                title,
                norm_title,
                (paper.get("authors") or "").strip(),
                (paper.get("published_date") or "").strip(),
                doi,
                (paper.get("url") or "").strip(),
                (paper.get("oa_pdf_url") or "").strip(),
                (paper.get("abstract") or "").strip(),
                (paper.get("full_text_excerpt") or "").strip(),
                int(paper.get("relevance_score") or 0),
                (paper.get("matched_keywords") or "").strip(),
                (paper.get("matched_topics") or "").strip(),
                now_bj,
                (paper.get("fetched_date_bj") or today_bj).strip(),
            ),
        )
    return True


def list_papers(
    search: str = "",
    journal: str = "",
    filter_mode: str = "all",
    date_range: str = "today",
    topic: str = "",
    sort_by: str = "relevance",
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []

    now_bj = beijing_now()
    today_bj = now_bj.strftime("%Y-%m-%d")
    yesterday_bj = (now_bj - timedelta(days=1)).strftime("%Y-%m-%d")

    if date_range == "today":
        clauses.append("fetched_date_bj = ?")
        params.append(today_bj)
    elif date_range == "yesterday":
        clauses.append("fetched_date_bj = ?")
        params.append(yesterday_bj)
    elif date_range == "3d":
        start_d = (now_bj - timedelta(days=2)).strftime("%Y-%m-%d")
        clauses.append("fetched_date_bj >= ?")
        params.append(start_d)
    elif date_range == "7d":
        start_d = (now_bj - timedelta(days=6)).strftime("%Y-%m-%d")
        clauses.append("fetched_date_bj >= ?")
        params.append(start_d)
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_range or ""):
        clauses.append("fetched_date_bj = ?")
        params.append(date_range)
    # else "all" -> no date filter

    if topic == "__any__":
        clauses.append("(matched_topics IS NOT NULL AND matched_topics != '')")
    elif topic.strip():
        clauses.append("matched_topics LIKE ?")
        params.append(f"%{topic.strip()}%")

    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append(
            "(title LIKE ? OR title_zh LIKE ? OR abstract LIKE ? OR summary LIKE ? OR authors LIKE ? OR matched_keywords LIKE ? OR matched_topics LIKE ?)"
        )
        params.extend([like, like, like, like, like, like, like])

    if journal.strip():
        clauses.append("journal = ?")
        params.append(journal.strip())

    if filter_mode == "unread":
        clauses.append("is_read = 0")
    elif filter_mode == "starred":
        clauses.append("is_starred = 1")
    elif filter_mode == "unsummarized":
        clauses.append("(summary IS NULL OR summary = '')")
    elif filter_mode == "summarized":
        clauses.append("(summary IS NOT NULL AND summary != '')")
    elif filter_mode == "oa":
        clauses.append("(oa_pdf_url IS NOT NULL AND oa_pdf_url != '')")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_sql = (
        "ORDER BY fetched_date_bj DESC, relevance_score DESC, published_date DESC, id DESC"
        if sort_by == "relevance"
        else "ORDER BY fetched_date_bj DESC, published_date DESC, id DESC"
    )

    with get_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM papers {where_sql}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM papers {where_sql} {order_sql} LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        journals = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT journal FROM papers ORDER BY journal ASC"
            ).fetchall()
        ]
        date_rows = conn.execute(
            """
            SELECT fetched_date_bj AS d, COUNT(*) AS cnt
            FROM papers
            WHERE fetched_date_bj != ''
            GROUP BY fetched_date_bj
            ORDER BY fetched_date_bj DESC
            LIMIT 30
            """
        ).fetchall()
        stats_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN fetched_date_bj = ? THEN 1 ELSE 0 END) AS today_total,
                SUM(CASE WHEN fetched_date_bj = ? AND matched_topics != '' THEN 1 ELSE 0 END) AS today_topic_hits,
                SUM(CASE WHEN summary != '' THEN 1 ELSE 0 END) AS summarized,
                SUM(CASE WHEN is_starred = 1 THEN 1 ELSE 0 END) AS starred,
                SUM(CASE WHEN oa_pdf_url != '' THEN 1 ELSE 0 END) AS oa_count
            FROM papers
            """,
            (today_bj, today_bj),
        ).fetchone()

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "today_bj": today_bj,
        "yesterday_bj": yesterday_bj,
        "available_dates": [{"date": r["d"], "count": r["cnt"]} for r in date_rows],
        "journals": journals,
        "stats": {
            "total": stats_row["total"] or 0,
            "today_total": stats_row["today_total"] or 0,
            "today_topic_hits": stats_row["today_topic_hits"] or 0,
            "summarized": stats_row["summarized"] or 0,
            "starred": stats_row["starred"] or 0,
            "oa_count": stats_row["oa_count"] or 0,
        },
    }


def list_all_papers_raw() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT id, title, abstract FROM papers").fetchall()
    return [dict(r) for r in rows]


def bulk_update_paper_scores(updates: list[tuple[int, str, str, int]]) -> None:
    """updates: list of (relevance_score, matched_keywords, matched_topics, paper_id)."""
    with get_conn() as conn:
        conn.executemany(
            """
            UPDATE papers
            SET relevance_score = ?, matched_keywords = ?, matched_topics = ?
            WHERE id = ?
            """,
            updates,
        )


def list_untranslated_papers(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, title FROM papers
            WHERE (title_zh IS NULL OR title_zh = '')
            ORDER BY fetched_date_bj DESC, relevance_score DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def bulk_update_title_zh(pairs: list[tuple[str, int]]) -> None:
    """pairs: list of (title_zh, paper_id)."""
    with get_conn() as conn:
        conn.executemany("UPDATE papers SET title_zh = ? WHERE id = ?", pairs)


def get_paper(paper_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
    return dict(row) if row else None


def get_papers_by_ids(paper_ids: list[int]) -> list[dict[str, Any]]:
    if not paper_ids:
        return []
    placeholders = ",".join("?" for _ in paper_ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM papers WHERE id IN ({placeholders}) ORDER BY relevance_score DESC, published_date DESC, id DESC",
            paper_ids,
        ).fetchall()
    return [dict(r) for r in rows]


def update_paper(paper_id: int, updates: dict[str, Any]) -> dict[str, Any] | None:
    allowed = [
        "title_zh",
        "summary",
        "summary_provider",
        "summarized_at",
        "is_starred",
        "is_read",
        "full_text_excerpt",
        "abstract",
    ]
    fields = []
    values: list[Any] = []
    for key in allowed:
        if key in updates:
            val = updates[key]
            if key in ("is_starred", "is_read"):
                val = 1 if val else 0
            fields.append(f"{key} = ?")
            values.append(val)
    if not fields:
        return get_paper(paper_id)
    values.append(paper_id)
    with get_conn() as conn:
        conn.execute(f"UPDATE papers SET {', '.join(fields)} WHERE id = ?", values)
        row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
    return dict(row) if row else None


def delete_paper(paper_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
    return cur.rowcount > 0


def create_sync_log() -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO sync_logs (started_at, status) VALUES (?, 'running')",
            (bj_now_str(),),
        )
        return int(cur.lastrowid)


def finish_sync_log(
    log_id: int, added_count: int, scanned_count: int, status: str, message: str
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE sync_logs
            SET finished_at = ?, added_count = ?, scanned_count = ?, status = ?, message = ?
            WHERE id = ?
            """,
            (bj_now_str(), added_count, scanned_count, status, message, log_id),
        )


def list_sync_logs(limit: int = 10) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM sync_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
