"""
Stage 0 - Reddit trend scanner
Pulls hot/top posts from configured subreddits via PRAW
"""
import os
from typing import List, Dict
from video_engine.config import VideoEngineConfig as cfg


async def scan_reddit(subreddits: List[str], limit: int = 25) -> List[Dict]:
    """
    Pull last 24-48h hot/top posts from configured subreddits.
    Returns list of dicts with title, top comments, source.
    """
    if not cfg.REDDIT_CLIENT_ID or not cfg.REDDIT_CLIENT_SECRET:
        print("[reddit_scan] Reddit API not configured")
        return []

    try:
        import praw
        reddit = praw.Reddit(
            client_id=cfg.REDDIT_CLIENT_ID,
            client_secret=cfg.REDDIT_CLIENT_SECRET,
            user_agent=cfg.REDDIT_USER_AGENT,
        )

        results = []
        for subreddit_name in subreddits:
            try:
                subreddit = reddit.subreddit(subreddit_name)
                for post in subreddit.hot(limit=limit):
                    comments = [comment.body for comment in post.comments.list()[:3]
                                if hasattr(comment, 'body')]
                    results.append({
                        "topic_text": post.title,
                        "source": f"reddit/r/{subreddit_name}",
                        "raw_mentions": post.score,
                        "comments": comments,
                        "url": post.url,
                    })
            except Exception as e:
                print(f"[reddit_scan] Error scanning r/{subreddit_name}: {e}")

        return results
    except ImportError:
        print("[reddit_scan] praw not installed. Install with: pip install praw")
        return []
    except Exception as e:
        print(f"[reddit_scan] Reddit scan failed: {e}")
        return []
