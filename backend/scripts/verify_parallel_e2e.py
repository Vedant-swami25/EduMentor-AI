"""Live unmocked E2E verification for true parallel Notes + Video generation in Docker."""
from __future__ import annotations

import asyncio
import json
import time

import httpx
from sqlalchemy import text

from app.db.connection import db

BASE = "http://127.0.0.1:8000"
EMAIL = f"parallel_qa_{int(time.time())}@example.com"
PASS = "ParallelQA!2026"


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=180.0) as client:
        # 1. Register temporary QA student & onboard
        reg = await client.post(
            "/api/v1/auth/register",
            json={"name": "Parallel QA", "email": EMAIL, "password": PASS, "confirm_password": PASS},
        )
        assert reg.status_code in (200, 201), reg.text
        body_reg = reg.json()
        tok = body_reg.get("access_token") or (body_reg.get("tokens") or {}).get("access_token")
        assert tok, f"No token in {body_reg}"
        hdr = {"Authorization": f"Bearer {tok}"}

        prof = await client.post(
            "/api/v1/students/profile",
            headers=hdr,
            json={
                "education_level": "class_8",
                "board": "CBSE",
                "subjects": ["CBSE_8_SCI"],
                "strong_subjects": [],
                "weak_subjects": [],
            },
        )
        assert prof.status_code in (200, 201), prof.text

        # 2. Fire NOTES and VIDEO simultaneously at t = 0
        t0 = time.monotonic()
        notes_t: dict = {}
        video_t: dict = {}

        async def do_notes() -> None:
            s = time.monotonic()
            r = await client.post(
                "/api/v1/teaching/topics/lesson",
                headers=hdr,
                json={
                    "topic": "Water Cycle",
                    "mode": "basic_overview",
                    "language": "en",
                    "answer_source": "general_knowledge",
                },
            )
            notes_t["status"] = r.status_code
            notes_t["sec"] = round(time.monotonic() - s, 2)
            body = r.json()
            notes_t["success"] = body.get("success")
            notes_t["lesson_id"] = (body.get("data") or {}).get("lesson_id")
            notes_t["title"] = ((body.get("data") or {}).get("lesson") or {}).get("lesson_title")

        async def do_video() -> None:
            s = time.monotonic()
            r = await client.post(
                "/api/v1/teaching/videos/auto-generate",
                headers=hdr,
                json={
                    "topic": "Water Cycle",
                    "class_level": 8,
                    "board": "CBSE",
                    "subject": "Science",
                    "language": "en",
                    "voice_id": "charvi",
                    "avatar_id": "female_teacher_01",
                },
            )
            video_t["status"] = r.status_code
            video_t["accept_sec"] = round(time.monotonic() - s, 2)
            body = r.json()
            job = body.get("job") or {}
            video_t["lesson_id"] = body.get("lesson_id")
            video_t["job_id"] = job.get("id")
            video_t["avatar_id"] = job.get("avatar_id")
            video_t["est_total_sec"] = job.get("estimated_total_sec")
            video_t["est_source"] = job.get("estimate_source")
            video_t["est_rem_sec"] = job.get("estimated_remaining_sec")
            video_t["init_stage"] = job.get("current_stage")

        await asyncio.gather(do_notes(), do_video())
        parallel_wall = round(time.monotonic() - t0, 2)

        # 3. Duplicate prevention check while job is active
        dup = await client.post(
            "/api/v1/teaching/videos/auto-generate",
            headers=hdr,
            json={
                "topic": "Water Cycle",
                "class_level": 8,
                "board": "CBSE",
                "subject": "Science",
                "language": "en",
                "voice_id": "charvi",
                "avatar_id": "female_teacher_01",
            },
        )
        dup_job = (dup.json() or {}).get("job") or {}

        # 4. Poll background video job until completed / failed / cancelled (max 180s)
        polls: list[dict] = []
        final_job: dict | None = None
        job_id = video_t["job_id"]
        for _ in range(60):
            await asyncio.sleep(3)
            pr = await client.get(f"/api/v1/teaching/video-jobs/{job_id}", headers=hdr)
            j = pr.json()
            if not polls or polls[-1]["status"] != j["status"] or polls[-1]["pct"] != j["progress_pct"]:
                polls.append(
                    {
                        "t": round(time.monotonic() - t0, 1),
                        "status": j["status"],
                        "pct": j["progress_pct"],
                        "rem": j.get("estimated_remaining_sec"),
                        "stage": j["current_stage"],
                    }
                )
            if j["status"] in ("completed", "failed", "cancelled"):
                final_job = j
                break

        # 5. Check unified Documents Library (must have BOTH Notes and Video with ZERO duplicates)
        lib = (await client.get("/api/v1/teaching/library", headers=hdr)).json()
        lib_items = [
            {"type": x["content_type"], "title": x["title"], "status": x["status"]}
            for x in lib.get("items", [])
        ]

        # 6. Clean up ONLY temporary QA user
        await db.connect()
        async with db.session_factory() as s:
            await s.execute(text("DELETE FROM users WHERE email = :e"), {"e": EMAIL})
            await s.commit()

        print(
            json.dumps(
                {
                    "notes": notes_t,
                    "video_launch": video_t,
                    "parallel_wall_until_notes_ready_sec": parallel_wall,
                    "duplicate_prevented": bool(
                        dup_job.get("is_duplicate") and dup_job.get("id") == job_id
                    ),
                    "polls": polls,
                    "final_video_status": final_job["status"] if final_job else "timeout",
                    "final_video_error": final_job.get("error_message") if final_job else None,
                    "final_video_metrics": final_job.get("metrics_json") if final_job else None,
                    "library_items": lib_items,
                    "library_total": lib.get("total"),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
