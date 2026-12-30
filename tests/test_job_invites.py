"""Recruiters create jobs and invite people to interview for them."""

import pytest


async def create_job(client, headers, **fields):
    response = await client.post(
        "/api/job-posts", headers=headers, json={"title": "Python Engineer", "status": "active", **fields}
    )
    assert response.status_code == 200, response.text
    return response.json()


async def invite(client, headers, job_id, email="asha@example.test"):
    return await client.post(
        "/api/candidates/invite",
        headers=headers,
        json={"name": "Asha", "email": email, "role": "Python Engineer", "job_post_id": job_id},
    )


async def people(client, headers, job_id):
    return (await client.get(f"/api/candidates?job_post_id={job_id}", headers=headers)).json()


@pytest.mark.asyncio
async def test_new_job_is_open_only_when_asked(client, recruiter_headers):
    assert (await create_job(client, recruiter_headers))["status"] == "active"
    draft = await client.post("/api/job-posts", headers=recruiter_headers, json={"title": "Later"})
    assert draft.json()["status"] == "draft"


@pytest.mark.asyncio
async def test_job_needs_a_title(client, recruiter_headers):
    response = await client.post("/api/job-posts", headers=recruiter_headers, json={"title": "  "})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_same_person_can_be_invited_to_two_jobs_but_once_to_each(client, recruiter_headers):
    first = (await create_job(client, recruiter_headers))["id"]
    second = (await create_job(client, recruiter_headers))["id"]
    assert (await invite(client, recruiter_headers, first)).status_code == 200
    assert (await invite(client, recruiter_headers, second)).status_code == 200

    repeat = await invite(client, recruiter_headers, first, email=" ASHA@example.test ")
    assert repeat.status_code == 409
    assert "already invited" in repeat.json()["detail"]


@pytest.mark.asyncio
async def test_invalid_email_is_refused(client, recruiter_headers):
    job = (await create_job(client, recruiter_headers))["id"]
    assert (await invite(client, recruiter_headers, job, email="asha")).status_code == 422


@pytest.mark.asyncio
async def test_closed_job_takes_no_invites(client, recruiter_headers):
    job = (await create_job(client, recruiter_headers))["id"]
    await client.put(f"/api/job-posts/{job}", headers=recruiter_headers, json={"status": "closed"})
    assert (await invite(client, recruiter_headers, job)).status_code == 409


@pytest.mark.asyncio
async def test_other_recruiter_cannot_see_or_invite(client, recruiter_headers):
    from backend.core.security.jwt_service import create_token_pair

    job = (await create_job(client, recruiter_headers))["id"]
    await invite(client, recruiter_headers, job)
    token = create_token_pair(
        {"user_id": "another-recruiter", "email": "o@example.test", "role": "recruiter"}
    ).access_token
    other = {"Authorization": f"Bearer {token}"}
    assert await people(client, other, job) == []
    assert (await invite(client, other, job, email="x@example.test")).status_code == 404
