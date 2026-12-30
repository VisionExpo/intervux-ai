"""Candidates apply to jobs; the app scores them and invites those who reach the pass mark."""

import json

import pytest
import pytest_asyncio
from sqlalchemy import select

from backend.models.candidate_portal import CandidateProfile, Notification
from backend.models.recruiter_dashboard_models import Candidate
from backend.modules.candidate.services.job_matching import match_job
from tests.test_invited_interviews import (  # noqa: F401  (fixture used by name)
    candidate_routes_use_test_session,
    finish,
    start,
)
from tests.test_job_invites import create_job, invite, people

SKILLS = ["Python", "PostgreSQL", "Docker", "AWS"]


@pytest_asyncio.fixture
async def profile(db_session) -> CandidateProfile:
    """The candidate_headers account: 3 of the 4 SKILLS and enough experience."""
    profile = CandidateProfile(
        user_id="test-candidate-001",
        name="Asha",
        skills=json.dumps(["python 3", "Postgres", "docker"]),
        experience_years=3,
        resume_url="/api/resume/files/test-candidate-001/r.pdf",
    )
    db_session.add(profile)
    await db_session.commit()
    return profile


async def open_job(client, headers, pass_mark=80, **fields):
    return (
        await create_job(client, headers, required_skills=SKILLS, pass_mark=pass_mark, **fields)
    )["id"]


async def apply(client, headers, job_id):
    return await client.post(f"/api/candidate/jobs/{job_id}/apply", headers=headers)


async def jobs(client, headers):
    return (await client.get("/api/candidate/jobs", headers=headers)).json()


async def applicants(client, headers, job_id):
    return await client.get(f"/api/job-posts/{job_id}/applications", headers=headers)


@pytest.mark.parametrize(
    "required, level, skills, years, score",
    [
        (["Python", "SQL"], "mid", ["python", "sql"], 3, 100),
        (["Python", "SQL"], "mid", ["Python"], 3, 60),
        (["Python"], "senior", ["Python"], None, 80),
        (["Python"], "senior", ["Python"], 2, 88),
        (["Python"], "entry", [], None, 20),
        (["React", "Node.js", "Kubernetes"], "entry", ["React.js", "NodeJS", "k8s"], None, 100),
        (["JavaScript"], "entry", ["Java"], None, 20),
        (["Java"], "entry", ["JavaScript"], None, 20),
        (["C"], "entry", ["C++", "C#"], None, 20),
        (["C++"], "entry", ["C"], None, 20),
        (["Python", "python ", ""], "entry", ["Python"], None, 100),
        ([], "mid", ["Python"], 10, 20),
    ],
)
def test_match_score(required, level, skills, years, score):
    assert match_job(required, level, skills, years).score == score


@pytest.mark.asyncio
async def test_reaching_the_pass_mark_leads_to_the_direct_interview(
    client, db_session, profile, candidate_headers, recruiter_headers
):
    job = await open_job(client, recruiter_headers, pass_mark=80)
    listed = (await jobs(client, candidate_headers))[0]
    assert (listed["id"], listed["application"]) == (job, None)
    assert "pass_mark" not in listed and "recruiter_id" not in listed

    result = await apply(client, candidate_headers, job)
    assert result.status_code == 200, result.text
    assert result.json() == {
        "score": 80, "selected": True, "missing_skills": ["AWS"], "interview_status": "scheduled",
    }
    notes = (await client.get("/api/candidate/notifications", headers=candidate_headers)).json()
    assert [note["type"] for note in notes] == ["interview_invite"]
    assert "Python Engineer" in notes[0]["message"]

    waiting = (await client.get("/api/candidate/invitations", headers=candidate_headers)).json()
    assert [item["job_title"] for item in waiting] == ["Python Engineer"]
    started = await start(client, candidate_headers, waiting[0]["id"])
    await finish(db_session, started.json()["session_id"])
    row = (await people(client, recruiter_headers, job))[0]
    assert (row["name"], row["status"], row["score"]) == ("Asha", "completed", 70)
    assert (await jobs(client, candidate_headers))[0]["application"]["interview_status"] == "completed"


@pytest.mark.asyncio
async def test_below_the_pass_mark_gets_no_invite_but_the_recruiter_sees_why(
    client, db_session, profile, candidate_headers, recruiter_headers
):
    job = await open_job(client, recruiter_headers, pass_mark=81)
    result = (await apply(client, candidate_headers, job)).json()
    assert (result["score"], result["selected"], result["interview_status"]) == (80, False, None)
    assert (await client.get("/api/candidate/invitations", headers=candidate_headers)).json() == []
    assert (await db_session.execute(select(Notification.id))).all() == []

    row = (await applicants(client, recruiter_headers, job)).json()[0]
    assert (row["name"], row["email"]) == ("Asha", "candidate@intervux.ai")
    assert (row["score"], row["pass_mark"], row["selected"]) == (80, 81, False)
    assert (row["matched_skills"], row["missing_skills"]) == (SKILLS[:3], ["AWS"])
    # The recruiter can still invite the person by hand.
    invited = await invite(client, recruiter_headers, job, email="candidate@intervux.ai")
    assert invited.status_code == 200


@pytest.mark.asyncio
async def test_practice_scores_do_not_count(
    client, db_session, profile, candidate_headers, recruiter_headers
):
    profile.interview_score = profile.resume_score = profile.profile_score = 100
    await db_session.commit()
    job = await open_job(client, recruiter_headers)
    assert (await apply(client, candidate_headers, job)).json()["score"] == 80


@pytest.mark.asyncio
async def test_applying_once_even_after_improving_the_profile(
    client, db_session, profile, candidate_headers, recruiter_headers
):
    job = await open_job(client, recruiter_headers, pass_mark=100)
    await apply(client, candidate_headers, job)
    profile.skills = json.dumps(SKILLS)
    await db_session.commit()
    repeat = await apply(client, candidate_headers, job)
    assert repeat.status_code == 409
    assert "already applied" in repeat.json()["detail"]
    assert await people(client, recruiter_headers, job) == []


@pytest.mark.asyncio
async def test_resume_is_needed(client, db_session, profile, candidate_headers, recruiter_headers):
    profile.resume_url = None
    await db_session.commit()
    job = await open_job(client, recruiter_headers)
    refused = await apply(client, candidate_headers, job)
    assert refused.status_code == 409 and "resume" in refused.json()["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize("fields", [{"pass_mark": None}, {"status": "draft"}])
async def test_only_open_jobs_with_a_pass_mark_are_shown(
    client, profile, candidate_headers, recruiter_headers, fields
):
    job = await open_job(client, recruiter_headers, **fields)
    assert await jobs(client, candidate_headers) == []
    assert (await apply(client, candidate_headers, job)).status_code == 404


@pytest.mark.asyncio
async def test_closed_job_stays_listed_only_for_those_who_applied(
    client, db_session, profile, candidate_headers, recruiter_headers
):
    applied = await open_job(client, recruiter_headers)
    other = await open_job(client, recruiter_headers)
    await apply(client, candidate_headers, applied)
    for job in (applied, other):
        await client.put(f"/api/job-posts/{job}", headers=recruiter_headers, json={"status": "closed"})
    assert [job["id"] for job in await jobs(client, candidate_headers)] == [applied]


@pytest.mark.asyncio
async def test_invited_person_is_sent_to_their_invite(
    client, db_session, profile, candidate_headers, recruiter_headers
):
    """Signing up with an invited address must not hand over that person's invitation."""
    job = await open_job(client, recruiter_headers)
    await invite(client, recruiter_headers, job, email="Candidate@intervux.ai")
    refused = await apply(client, candidate_headers, job)
    assert refused.status_code == 409 and "invite link" in refused.json()["detail"]
    rows = (await db_session.execute(select(Candidate.candidate_profile_id))).scalars().all()
    assert rows == [None]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fields, advice",
    [
        ({"status": "cancelled"}, "withdrew"),
        ({"candidate_profile_id": "own"}, "Interviews page"),
        ({"candidate_profile_id": "own", "status": "cancelled"}, "withdrew"),
    ],
)
async def test_refusal_fits_the_state_of_the_invitation(
    client, db_session, profile, candidate_headers, recruiter_headers, fields, advice
):
    job = await open_job(client, recruiter_headers)
    await invite(client, recruiter_headers, job, email="candidate@intervux.ai")
    invitation = (await db_session.execute(select(Candidate))).scalar_one()
    for name, value in fields.items():
        setattr(invitation, name, profile.id if value == "own" else value)
    await db_session.commit()
    refused = await apply(client, candidate_headers, job)
    assert refused.status_code == 409 and advice in refused.json()["detail"]


@pytest.mark.asyncio
async def test_other_people_cannot_see_applicants(
    client, profile, candidate_headers, recruiter_headers, admin_headers
):
    from backend.core.security.jwt_service import create_token_pair

    job = await open_job(client, recruiter_headers)
    await apply(client, candidate_headers, job)
    token = create_token_pair(
        {"user_id": "another-recruiter", "email": "o@example.test", "role": "recruiter"}
    ).access_token
    assert (await applicants(client, {"Authorization": f"Bearer {token}"}, job)).status_code == 404
    assert (await applicants(client, candidate_headers, job)).status_code == 403
    assert len((await applicants(client, admin_headers, job)).json()) == 1
    assert (await apply(client, recruiter_headers, job)).status_code == 403


@pytest.mark.asyncio
async def test_pass_mark_needs_skills_and_can_be_cleared(client, recruiter_headers):
    async def create(**fields):
        body = {"title": "Engineer", **fields}
        return await client.post("/api/job-posts", headers=recruiter_headers, json=body)

    assert (await create(pass_mark=70)).status_code == 422
    assert (await create(pass_mark=70, required_skills=[" "])).status_code == 422
    assert (await create(pass_mark=101, required_skills=["Python"])).status_code == 422

    job = await open_job(client, recruiter_headers, pass_mark=70)

    async def update(**fields):
        return await client.put(f"/api/job-posts/{job}", headers=recruiter_headers, json=fields)

    assert (await update(title="Renamed")).json()["pass_mark"] == 70
    assert (await update(pass_mark=None)).json()["pass_mark"] is None
