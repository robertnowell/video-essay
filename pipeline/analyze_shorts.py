#!/usr/bin/env python3
"""Pull 24-hour metrics for the 3 shorts published per episode and pick the
winner that gets promoted to long-form.

Usage:
    python analyze_shorts.py <slug>             # pull all platforms, write report
    python analyze_shorts.py <slug> --dry-run   # show what would be pulled, no API calls
    python analyze_shorts.py <slug> --json      # print just the JSON, no human summary

Reads `episodes/<slug>/upload_result.json` to find per-angle video IDs.
Writes `episodes/<slug>/shorts_metrics.json`.

Per the shorts-first flow (v4.0), this is the moment the algorithm decides
which angle becomes a long-form essay. The script ALWAYS promotes the
highest-scoring angle, even on weak signal — `weak_winner` flag surfaces
for the user's manual review at the Stage 9 checkpoint.

TikTok analytics are intentionally NOT pulled (no reliable API). TikTok
posts happen for reach but don't enter scoring.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir


# ---------- Scoring weights (Bible Part 5 priority order) ----------
# 40% retention velocity, 30% watch-time signal, 20% unconnected reach, 10% absolute views
W_RETENTION_VELOCITY = 0.40
W_WATCH_TIME = 0.30
W_UNCONNECTED_REACH = 0.20
W_ABSOLUTE_VIEWS = 0.10

# Promotion thresholds (informational; never blocks promotion)
STRONG_WINNER_SCORE = 0.6
STRONG_WINNER_VIEWS = 500


# ---------- YouTube Shorts metrics ----------

def fetch_youtube_metrics(video_id: str) -> dict:
    """Fetch stats + analytics for one YT Shorts video.

    Returns dict with: views, likes, comments, avg_view_duration_sec,
    avg_percent_viewed, vvsa (None if Analytics API not yet authorized).
    """
    from providers.youtube_upload import get_authenticated_service

    youtube = get_authenticated_service()

    # Basic stats via Data API v3
    resp = youtube.videos().list(
        part="statistics,contentDetails",
        id=video_id,
    ).execute()

    items = resp.get("items", [])
    if not items:
        return {"error": f"video_id {video_id} not found"}

    stats = items[0].get("statistics", {})
    duration_iso = items[0].get("contentDetails", {}).get("duration", "PT0S")

    out = {
        "video_id": video_id,
        "views": int(stats.get("viewCount", 0)),
        "likes": int(stats.get("likeCount", 0)),
        "comments": int(stats.get("commentCount", 0)),
        "duration_iso": duration_iso,
    }

    # Analytics API v2 — requires yt-analytics.readonly scope.
    # If the cached token doesn't have it, this will fail gracefully.
    try:
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        from providers.youtube_upload import TOKEN_PATH

        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH))
        analytics = build("youtubeAnalytics", "v2", credentials=creds)

        # Pull average view duration and average % viewed for this video over the past 7 days.
        # YouTube Analytics API requires startDate/endDate even for single-video queries.
        end_date = datetime.now(timezone.utc).date().isoformat()
        start_date = (datetime.now(timezone.utc).date().replace(day=1)).isoformat()

        report = analytics.reports().query(
            ids="channel==MINE",
            startDate=start_date,
            endDate=end_date,
            metrics="averageViewDuration,averageViewPercentage,views",
            filters=f"video=={video_id}",
        ).execute()

        rows = report.get("rows", [])
        if rows:
            row = rows[0]
            cols = report.get("columnHeaders", [])
            for i, col in enumerate(cols):
                name = col["name"]
                if name == "averageViewDuration":
                    out["avg_view_duration_sec"] = float(row[i])
                elif name == "averageViewPercentage":
                    out["avg_percent_viewed"] = float(row[i])
    except Exception as e:
        out["_analytics_error"] = str(e)
        out["avg_view_duration_sec"] = None
        out["avg_percent_viewed"] = None
        # Most common cause: token lacks yt-analytics.readonly scope. Surface a
        # one-time hint so the user knows how to fix it.
        if "insufficient" in str(e).lower() or "permission" in str(e).lower() or "scope" in str(e).lower():
            print(
                "  hint: youtubeAnalytics call failed — likely missing yt-analytics.readonly scope.\n"
                "        delete pipeline/.youtube_token.json and re-run any publish_*.py to re-auth with the new scope.",
                file=sys.stderr,
            )

    # VVSA (Viewed-vs-Swiped-Away) is only available via Studio UI, not the API.
    # Leave as None; user can paste manually if needed.
    out["vvsa"] = None

    return out


# ---------- Instagram Reels + TikTok metrics (via Upload-Post) ----------

def fetch_uploadpost_metrics(record: dict, platform: str) -> dict:
    """Fetch insights for one IG/TikTok post via Upload-Post analytics endpoint.

    Pass the per-platform record from upload_result.json (must contain
    `request_id` from the original upload OR `platform_post_id`).
    """
    from providers.upload_post import get_post_analytics, normalize_analytics, UploadPostError

    request_id = record.get("request_id")
    platform_post_id = record.get("platform_post_id")
    if not request_id and not platform_post_id:
        return {"_status": "no_id", "_note": f"no request_id or platform_post_id in {platform} record"}

    try:
        raw = get_post_analytics(request_id=request_id, platform_post_id=platform_post_id)
    except UploadPostError as e:
        return {"_status": "error", "_error": str(e)}
    except Exception as e:
        return {"_status": "error", "_error": str(e)}

    return normalize_analytics(raw, platform)


# ---------- Composite viral score ----------

def compute_viral_score(angle_metrics: dict, all_angles_metrics: list[dict]) -> dict:
    """Compute composite viral score for one angle, normalized across the 3 angles.

    Uses z-scores (vs the other 2 angles) for each signal, then weights per Bible Part 5:
    - 40% retention velocity (avg % viewed on YT; completion-equivalent on IG/TikTok via avg_watch_time/duration)
    - 30% watch-time signal (avg_view_duration_sec, cross-platform sum)
    - 20% unconnected reach (IG sends + IG/TikTok shares — the asymmetric discovery lever per Mosseri)
    - 10% log10(absolute_views) tiebreaker

    Returns dict with score + per-component breakdown.
    """
    yt = angle_metrics.get("youtube", {})
    ig = angle_metrics.get("instagram", {})
    tt = angle_metrics.get("tiktok", {})

    all_yt = [a.get("youtube", {}) for a in all_angles_metrics]
    all_ig = [a.get("instagram", {}) for a in all_angles_metrics]
    all_tt = [a.get("tiktok", {}) for a in all_angles_metrics]

    # --- Signal 1: retention velocity ---
    # Combine YT avg_percent_viewed + best-available retention proxy from IG/TikTok.
    yt_pct = yt.get("avg_percent_viewed")
    ig_avg_wt = ig.get("avg_watch_time_sec")
    tt_avg_wt = tt.get("avg_watch_time_sec")

    all_yt_pct = [a.get("avg_percent_viewed") for a in all_yt if a.get("avg_percent_viewed") is not None]
    all_ig_wt = [a.get("avg_watch_time_sec") for a in all_ig if a.get("avg_watch_time_sec") is not None]
    all_tt_wt = [a.get("avg_watch_time_sec") for a in all_tt if a.get("avg_watch_time_sec") is not None]

    # --- Signal 2: watch-time signal (sum across platforms) ---
    yt_avd = yt.get("avg_view_duration_sec")
    all_yt_avd = [a.get("avg_view_duration_sec") for a in all_yt if a.get("avg_view_duration_sec") is not None]

    # --- Signal 3: unconnected reach — IG sends + IG/TikTok shares ---
    ig_sends = ig.get("sends") or 0
    tt_shares = tt.get("sends") or 0  # normalize_analytics maps shares → sends key
    unconnected_total = ig_sends + tt_shares
    all_unconnected = [
        ((a.get("instagram", {}).get("sends") or 0) + (a.get("tiktok", {}).get("sends") or 0))
        for a in all_angles_metrics
    ]

    # --- Signal 4: absolute views (cross-platform) ---
    yt_views = yt.get("views", 0) or 0
    ig_views = ig.get("plays") or ig.get("views") or 0
    tt_views = tt.get("plays") or tt.get("views") or 0
    total_views = yt_views + ig_views + tt_views

    def z(value, all_values):
        """Z-score squashed to [0, 1]. None → 0.5 (neutral)."""
        if value is None or not all_values or len(all_values) < 2:
            return 0.5
        mu = statistics.mean(all_values)
        sd = statistics.stdev(all_values) if len(all_values) > 1 else 1.0
        if sd == 0:
            return 0.5
        return max(0.0, min(1.0, 0.5 + (value - mu) / sd / 4))

    # Retention velocity is an unweighted mean of available platform retention z-scores
    retention_components = []
    if yt_pct is not None and len(all_yt_pct) >= 2:
        retention_components.append(z(yt_pct, all_yt_pct))
    if ig_avg_wt is not None and len(all_ig_wt) >= 2:
        retention_components.append(z(ig_avg_wt, all_ig_wt))
    if tt_avg_wt is not None and len(all_tt_wt) >= 2:
        retention_components.append(z(tt_avg_wt, all_tt_wt))
    retention_z = statistics.mean(retention_components) if retention_components else 0.5

    watch_time_z = z(yt_avd, all_yt_avd)
    unconnected_z = z(unconnected_total, all_unconnected)
    views_score = min(1.0, math.log10(max(1, total_views)) / 5.0)

    composite = (
        W_RETENTION_VELOCITY * retention_z
        + W_WATCH_TIME * watch_time_z
        + W_UNCONNECTED_REACH * unconnected_z
        + W_ABSOLUTE_VIEWS * views_score
    )

    return {
        "viral_score": round(composite, 4),
        "components": {
            "retention_velocity_z": round(retention_z, 4),
            "watch_time_z": round(watch_time_z, 4),
            "unconnected_reach_z": round(unconnected_z, 4),
            "absolute_views_score": round(views_score, 4),
        },
        "raw": {
            "yt_views": yt_views,
            "yt_avg_percent_viewed": yt_pct,
            "yt_avg_view_duration_sec": yt_avd,
            "ig_plays": ig_views,
            "ig_avg_watch_time_sec": ig_avg_wt,
            "ig_sends": ig_sends,
            "tt_plays": tt_views,
            "tt_avg_watch_time_sec": tt_avg_wt,
            "tt_shares": tt_shares,
            "total_views": total_views,
            "total_unconnected": unconnected_total,
        },
    }


# ---------- Promotion decision ----------

def decide_promotion(angles: dict) -> dict:
    """Always promote best-of-3 (user-decided 2026-04-15). Flag weak winners."""
    ranked = sorted(
        angles.items(),
        key=lambda kv: kv[1]["viral_score"],
        reverse=True,
    )
    if not ranked:
        return {"winner": None, "status": "no_data"}

    winner_letter, winner_data = ranked[0]
    winner_views = winner_data["raw"]["total_views"]
    winner_score = winner_data["viral_score"]

    if winner_score > STRONG_WINNER_SCORE and winner_views > STRONG_WINNER_VIEWS:
        status = "strong_winner"
        note = f"Angle {winner_letter} won decisively. Promote to long-form."
    else:
        status = "weak_winner"
        note = (
            f"Angle {winner_letter} won, but score {winner_score:.2f} is below {STRONG_WINNER_SCORE} "
            f"and/or views {winner_views} below {STRONG_WINNER_VIEWS}. "
            f"Promoting anyway (always-promote policy). Consider whether topic deserves a long-form."
        )

    return {
        "winner": winner_letter,
        "status": status,
        "note": note,
        "ranking": [{"angle": k, "score": v["viral_score"]} for k, v in ranked],
    }


# ---------- Main ----------

def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze 24h shorts metrics and pick winner")
    parser.add_argument("slug", help="episode slug, e.g. 005-foo")
    parser.add_argument("--dry-run", action="store_true", help="show what would be pulled, no API calls")
    parser.add_argument("--json", action="store_true", help="print only JSON, no human summary")
    args = parser.parse_args()

    ep = episode_dir(args.slug)
    upload_result_path = ep / "upload_result.json"
    if not upload_result_path.exists():
        print(f"error: {upload_result_path} not found. publish shorts first.", file=sys.stderr)
        return 2

    upload_result = json.loads(upload_result_path.read_text())
    shorts = upload_result.get("shorts", {})
    if not shorts:
        print(f"error: no 'shorts' key in upload_result.json. expected schema with shorts.A/B/C", file=sys.stderr)
        return 2

    if args.dry_run:
        for letter, post_record in shorts.items():
            print(f"angle {letter}: would fetch:")
            yt_id = post_record.get("youtube", {}).get("video_id")
            ig_rec = post_record.get("instagram", {})
            tt_rec = post_record.get("tiktok", {})
            print(f"  youtube video_id:          {yt_id}")
            print(f"  instagram request/post_id: {ig_rec.get('request_id')} / {ig_rec.get('platform_post_id')}")
            print(f"  tiktok request/post_id:    {tt_rec.get('request_id')} / {tt_rec.get('platform_post_id')}")
        return 0

    # Pull metrics per angle
    all_angle_records = []
    angles_data = {}

    for letter, post_record in shorts.items():
        print(f"angle {letter}:", file=sys.stderr)

        yt_id = post_record.get("youtube", {}).get("video_id")
        ig_rec = post_record.get("instagram", {})
        tt_rec = post_record.get("tiktok", {})

        yt_metrics = fetch_youtube_metrics(yt_id) if yt_id else {"_skipped": "no youtube id"}
        ig_metrics = fetch_uploadpost_metrics(ig_rec, "instagram") if (ig_rec.get("request_id") or ig_rec.get("platform_post_id")) else {"_skipped": "no instagram id"}
        tt_metrics = fetch_uploadpost_metrics(tt_rec, "tiktok") if (tt_rec.get("request_id") or tt_rec.get("platform_post_id")) else {"_skipped": "no tiktok id"}

        record = {
            "angle": letter,
            "youtube": yt_metrics,
            "instagram": ig_metrics,
            "tiktok": tt_metrics,
        }
        all_angle_records.append(record)
        print(
            f"  yt views={yt_metrics.get('views')}  avg_pct={yt_metrics.get('avg_percent_viewed')}  "
            f"ig plays={ig_metrics.get('plays')}  ig sends={ig_metrics.get('sends')}  "
            f"tt plays={tt_metrics.get('plays')}",
            file=sys.stderr,
        )

    # Compute scores (needs all angles for z-score normalization)
    for record in all_angle_records:
        scoring = compute_viral_score(record, all_angle_records)
        record.update(scoring)
        angles_data[record["angle"]] = record

    decision = decide_promotion(angles_data)

    output = {
        "episode": ep.name,
        "pulled_at": datetime.now(timezone.utc).isoformat(),
        "scoring_weights": {
            "retention_velocity": W_RETENTION_VELOCITY,
            "watch_time": W_WATCH_TIME,
            "unconnected_reach": W_UNCONNECTED_REACH,
            "absolute_views": W_ABSOLUTE_VIEWS,
        },
        "angles": angles_data,
        "decision": decision,
    }

    metrics_path = ep / "shorts_metrics.json"
    metrics_path.write_text(json.dumps(output, indent=2))

    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"\nwrote {metrics_path}")
        print(f"\n{'='*60}")
        print(f"WINNER: Angle {decision['winner']}  ({decision['status']})")
        print(f"{decision['note']}")
        print(f"\nRanking:")
        for r in decision["ranking"]:
            print(f"  {r['angle']}: {r['score']:.4f}")
        print(f"{'='*60}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
