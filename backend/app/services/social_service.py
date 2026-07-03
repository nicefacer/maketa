"""
Social Service
Connects per-project social accounts and posts videos via browser automation (Playwright).
No API tokens required — uses username/password login or session cookies.
"""
from typing import List, Optional, Dict
import uuid
import json
import os
from datetime import datetime
from app.core.database import db
from app.models.social_account import SocialAccount, SocialAccountCreate


SESSION_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "sessions")


class SocialService:
    @staticmethod
    async def connect(account: SocialAccountCreate) -> SocialAccount:
        row = await db.fetchrow(
            """INSERT INTO social_accounts
               (project_id, platform, account_name, account_id, access_token, refresh_token,
                token_expires_at, auth_method, session_data)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
               ON CONFLICT (project_id, platform) DO UPDATE SET
                   account_name = EXCLUDED.account_name,
                   account_id = EXCLUDED.account_id,
                   access_token = EXCLUDED.access_token,
                   refresh_token = EXCLUDED.refresh_token,
                   token_expires_at = EXCLUDED.token_expires_at,
                   auth_method = EXCLUDED.auth_method,
                   session_data = EXCLUDED.session_data,
                   connected_at = NOW()
               RETURNING *""",
            account.project_id, account.platform, account.account_name,
            account.account_id, account.access_token, account.refresh_token,
            account.token_expires_at,
            getattr(account, 'auth_method', 'password'),
            getattr(account, 'session_data', None),
        )
        return SocialAccount(**dict(row))

    @staticmethod
    async def disconnect_by_id(account_id: uuid.UUID) -> bool:
        result = await db.execute(
            "DELETE FROM social_accounts WHERE id = $1", account_id
        )
        return result != "DELETE 0"

    @staticmethod
    async def get_accounts(project_id: uuid.UUID) -> List[SocialAccount]:
        rows = await db.fetch(
            "SELECT * FROM social_accounts WHERE project_id = $1 ORDER BY platform",
            project_id
        )
        return [SocialAccount(**dict(row)) for row in rows]

    @staticmethod
    async def post_video(project_id: uuid.UUID, video_path: str, title: str,
                          platforms: List[str] = None) -> List[Dict]:
        accounts = await SocialService.get_accounts(project_id)
        results = []

        for account in accounts:
            if platforms and account.platform not in platforms:
                continue

            poster = SocialPoster(account)
            result = await poster.post(video_path, title)
            results.append(result)

            if result.get("success"):
                await db.execute(
                    """INSERT INTO video_performance (video_id, platform, pulled_at)
                       VALUES ((SELECT id FROM videos WHERE video_path = $1 LIMIT 1), $2, NOW())""",
                    video_path, account.platform
                )

        return results


class SocialPoster:
    """Browser-automated poster using Playwright"""

    PLATFORM_URLS = {
        "tiktok": {
            "login": "https://www.tiktok.com/login",
            "upload": "https://www.tiktok.com/upload",
        },
        "instagram": {
            "login": "https://www.instagram.com/accounts/login/",
            "upload": "https://www.instagram.com/",
        },
        "youtube": {
            "login": "https://accounts.google.com/Login",
            "upload": "https://studio.youtube.com",
        },
    }

    def __init__(self, account: SocialAccount):
        self.account = account
        self.session_path = os.path.join(
            SESSION_DIR, str(account.project_id), account.platform, "state.json"
        )

    async def post(self, video_path: str, title: str) -> Dict:
        url = self.PLATFORM_URLS.get(self.account.platform)
        if not url:
            return {"success": False, "error": f"Unsupported platform: {self.account.platform}"}

        os.makedirs(os.path.dirname(self.session_path), exist_ok=True)

        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)

                # Restore or create context
                if os.path.exists(self.session_path):
                    with open(self.session_path) as f:
                        storage = json.load(f)
                    context = await browser.new_context(storage_state=storage)
                else:
                    context = await browser.new_context()

                page = await context.new_page()

                # Try posting directly — if session is dead, will redirect to login
                if self.account.platform == "tiktok":
                    result = await self._post_tiktok(page, video_path, title)
                elif self.account.platform == "instagram":
                    result = await self._post_instagram(page, video_path, title)
                elif self.account.platform == "youtube":
                    result = await self._post_youtube(page, video_path, title)
                else:
                    result = {"success": False, "error": "Unsupported platform"}

                # Save session state regardless
                try:
                    state = await context.storage_state()
                    with open(self.session_path, "w") as f:
                        json.dump(state, f)
                    # Also store in DB
                    await db.execute(
                        "UPDATE social_accounts SET session_data = $1 WHERE id = $2",
                        json.dumps(state), self.account.id
                    )
                except Exception:
                    pass

                await browser.close()
                return result

        except ImportError:
            return {"success": False, "error": "playwright not installed. Run: pip install playwright && playwright install chromium"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _ensure_logged_in(self, page, login_url: str, username_field: str,
                                 password_field: str, submit_selector: str) -> bool:
        """Log in if the page redirects to login"""
        current = page.url
        if login_url not in current.lower():
            return True  # Already logged in

        if not self.account.account_id or not self.account.access_token:
            return False  # No credentials

        await page.goto(login_url)
        await page.wait_for_load_state("networkidle")

        await page.fill(username_field, self.account.account_id)
        await page.fill(password_field, self.account.access_token)
        await page.click(submit_selector)
        await page.wait_for_timeout(5000)

        # Check if login succeeded
        if login_url in page.url.lower():
            return False
        return True

    async def _post_tiktok(self, page, video_path: str, title: str) -> Dict:
        try:
            await page.goto("https://www.tiktok.com/upload")
            await page.wait_for_load_state("networkidle")

            # Check if we hit login page
            if "login" in page.url.lower():
                logged_in = await self._ensure_logged_in(
                    page, "https://www.tiktok.com/login",
                    'input[name="username"]', 'input[name="password"]',
                    'button[type="submit"]'
                )
                if not logged_in:
                    return {"success": False, "error": "TikTok login failed"}
                await page.goto("https://www.tiktok.com/upload")
                await page.wait_for_load_state("networkidle")

            # Upload file — TikTok uses a file input
            file_input = await page.query_selector('input[type="file"]')
            if not file_input:
                return {"success": False, "error": "Upload button not found"}

            await file_input.set_input_files(video_path)
            await page.wait_for_timeout(5000)

            # Set caption
            caption_area = await page.query_selector('[data-text="true"]')
            if caption_area:
                await caption_area.fill(title)
                await page.wait_for_timeout(1000)

            # Post
            post_btn = await page.query_selector('button:has-text("Post")')
            if post_btn:
                await post_btn.click()
                await page.wait_for_timeout(5000)
                return {"success": True, "platform": "tiktok"}
            else:
                return {"success": False, "error": "Post button not found"}

        except Exception as e:
            return {"success": False, "error": str(e), "platform": "tiktok"}

    async def _post_instagram(self, page, video_path: str, title: str) -> Dict:
        try:
            await page.goto("https://www.instagram.com/")
            await page.wait_for_load_state("networkidle")

            if "login" in page.url.lower():
                logged_in = await self._ensure_logged_in(
                    page, "https://www.instagram.com/accounts/login/",
                    'input[name="username"]', 'input[name="password"]',
                    'button[type="submit"]'
                )
                if not logged_in:
                    return {"success": False, "error": "Instagram login failed"}

            # Click create button (+ icon)
            create_btn = await page.query_selector('[aria-label="New post"]')
            if not create_btn:
                create_btn = await page.query_selector('svg[aria-label="New post"]')
            if create_btn:
                await create_btn.click()
                await page.wait_for_timeout(2000)

            # Upload file
            file_input = await page.query_selector('input[type="file"]')
            if file_input:
                await file_input.set_input_files(video_path)
                await page.wait_for_timeout(5000)

                # Next → Next → Share flow
                for _ in range(3):
                    next_btn = await page.query_selector('div[role="button"]:has-text("Next")')
                    if next_btn:
                        await next_btn.click()
                        await page.wait_for_timeout(2000)

                # Caption
                caption_area = await page.query_selector('[aria-label="Write a caption..."]')
                if caption_area:
                    await caption_area.fill(title)

                share_btn = await page.query_selector('div[role="button"]:has-text("Share")')
                if share_btn:
                    await share_btn.click()
                    await page.wait_for_timeout(5000)
                    return {"success": True, "platform": "instagram"}

            return {"success": False, "error": "Upload flow failed", "platform": "instagram"}

        except Exception as e:
            return {"success": False, "error": str(e), "platform": "instagram"}

    async def _post_youtube(self, page, video_path: str, title: str) -> Dict:
        try:
            await page.goto("https://studio.youtube.com")
            await page.wait_for_load_state("networkidle")

            if "accounts.google.com" in page.url.lower():
                logged_in = await self._ensure_logged_in(
                    page, "https://accounts.google.com",
                    'input[type="email"]', 'input[type="password"]',
                    '#identifierNext'
                )
                if not logged_in:
                    return {"success": False, "error": "YouTube login failed"}

            # Click Upload button
            upload_btn = await page.query_selector('#upload-icon')
            if not upload_btn:
                upload_btn = await page.query_selector('ytcp-button[id="upload-button"]')
            if upload_btn:
                await upload_btn.click()
                await page.wait_for_timeout(3000)

            # File input
            file_input = await page.query_selector('input[type="file"]')
            if file_input:
                await file_input.set_input_files(video_path)
                await page.wait_for_timeout(10000)  # YouTube processes upload

                # Fill title
                title_input = await page.query_selector('#title-textarea')
                if title_input:
                    await title_input.fill(title)
                    await page.wait_for_timeout(1000)

                # Next → Next → Next → Public → Done
                for _ in range(3):
                    next_btn = await page.query_selector('ytcp-button:has-text("Next")')
                    if next_btn:
                        await next_btn.click()
                        await page.wait_for_timeout(2000)

                # Set public
                public_radio = await page.query_selector('#radio-container:has-text("Public")')
                if public_radio:
                    await public_radio.click()
                    await page.wait_for_timeout(1000)

                # Done
                done_btn = await page.query_selector('ytcp-button:has-text("Done")')
                if done_btn:
                    await done_btn.click()
                    await page.wait_for_timeout(5000)
                    return {"success": True, "platform": "youtube"}

            return {"success": False, "error": "Upload flow failed", "platform": "youtube"}

        except Exception as e:
            return {"success": False, "error": str(e), "platform": "youtube"}
