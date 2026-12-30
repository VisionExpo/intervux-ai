"""Recruiters find candidates who chose to be visible, invite them to apply, and message
the ones they interviewed."""

import json
import uuid

import pytest
import pytest_asyncio

from backend.core.security.jwt_service import Role, create_token_pair
from backend.infrastructure.database.database import User
from backend.models.candidate_portal import CandidateProfile
from backend.modules.recruiter.routes import talent_routes
from tests.test_invited_interviews import (  # noqa: F401  (fixture used by name)
    candidate_routes_use_test_session,
    finish,
    finish_practice,
    start,
)
from tests.test_job_applications import apply, jobs, open_job, profile  # noqa: F401
from tests.test_job_invites import create_job, invite


@pytest.fixture
def other_recruiter_headers():
    token = create_token_pair(
        {"user_id": "other-recruiter", "email": "o@example.test", "name": "Other",
         "role": Role.RECRUITER, "jti": str(uuid.uuid4())}
    )
    return {"Authorization": f"Bearer {token.access_token}"}


@pytest_asyncio.fixture
async def interviewed(client, db_session, profile, candidate_headers, recruiter_headers):  # noqa: F811
    """The candidate, hidden from browsing, has finished an interview for the recruiter's job."""
    job = await open_job(client, recruiter_headers)
    await apply(client, candidate_headers, job)
    waiting = (await client.get("/api/candidate/invitations", headers=candidate_headers)).json()
    started = await start(client, candidate_headers, waiting[0]["id"])
    await finish(db_session, started.json()["session_id"])
    return profile


async def show(client, headers, visible=True):
    return await client.put(
        "/api/candidate/profile", headers=headers, json={"visible_to_recruiters": visible}
    )


async def found(client, headers, search=""):
    response = await client.get("/api/talent", headers=headers, params={"search": search})
    return [person["name"] for person in response.json()]


async def ask(client, headers, profile_id, job_id):
    return await client.post(
        f"/api/talent/{profile_id}/invite-to-apply", headers=headers, json={"job_post_id": job_id}
    )


async def write(client, headers, profile_id, body="Hello"):
    return await client.post(
        f"/api/messages/to-candidate/{profile_id}", headers=headers, json={"body": body}
    )


async def notes(client, headers):
    return [
        note["type"]
        for note in (await client.get("/api/candidate/notifications", headers=headers)).json()
    ]


@pytest.mark.asyncio
async def test_candidates_are_hidden_until_they_choose_to_be_visible(
    client, profile, candidate_headers, recruiter_headers  # noqa: F811
):
    before = await client.get("/api/candidate/profile", headers=candidate_headers)
    assert before.json()["visible_to_recruiters"] is False
    assert await found(client, recruiter_headers) == []
    assert (await client.get(f"/api/talent/{profile.id}", headers=recruiter_headers)).status_code == 404

    assert (await show(client, candidate_headers)).json()["visible_to_recruiters"] is True
    assert await found(client, recruiter_headers) == ["Asha"]
    assert (await client.get(f"/api/talent/{profile.id}", headers=recruiter_headers)).status_code == 200

    await show(client, candidate_headers, visible=False)
    assert await found(client, recruiter_headers) == []
    assert (await client.get(f"/api/talent/{profile.id}", headers=recruiter_headers)).status_code == 404


@pytest.mark.asyncio
async def test_search_needs_every_word(client, db_session, recruiter_headers):
    for name, skills, education in (
        ("Asha", ["Python", "Résumé design"], "IIT Bombay"),
        ("Ben", ["Python"], "MIT"),
    ):
        db_session.add(CandidateProfile(
            user_id=f"talent-{name}", name=name, skills=json.dumps(skills), education=education,
            visible_to_recruiters=True,
        ))
    await db_session.commit()
    assert sorted(await found(client, recruiter_headers, "python")) == ["Asha", "Ben"]
    assert await found(client, recruiter_headers, "PYTHON bombay") == ["Asha"]
    assert await found(client, recruiter_headers, "résumé") == ["Asha"]
    assert await found(client, recruiter_headers, "%") == []


@pytest.mark.asyncio
async def test_browsing_never_shows_practice_results_or_contact_details(
    client, db_session, profile, candidate_headers, recruiter_headers  # noqa: F811
):
    await finish_practice(db_session, profile.id)
    profile.github_url = "github.com/asha"
    profile.linkedin_url = "javascript://x/%0aalert(1)"
    await db_session.commit()
    await show(client, candidate_headers)
    seen = (await client.get(f"/api/talent/{profile.id}", headers=recruiter_headers)).json()
    assert (seen["email"], seen["interviews"], seen["can_message"]) == (None, [], False)
    assert not any("score" in key or "mock" in key for key in seen)
    assert (seen["github_url"], seen["linkedin_url"]) == ("https://github.com/asha", None)


@pytest.mark.asyncio
async def test_resume_opens_only_with_the_profile(
    client, profile, candidate_headers, recruiter_headers, tmp_path, monkeypatch  # noqa: F811
):
    monkeypatch.setattr(talent_routes, "RESUME_ROOT", tmp_path)
    (tmp_path / profile.user_id).mkdir()
    (tmp_path / profile.user_id / "r.pdf").write_bytes(b"my resume")
    url = f"/api/talent/{profile.id}/resume"
    assert (await client.get(url, headers=recruiter_headers)).status_code == 404
    await show(client, candidate_headers)
    assert (await client.get(url, headers=recruiter_headers)).content == b"my resume"
    assert (await client.get(url, headers=candidate_headers)).status_code == 403


@pytest.mark.asyncio
async def test_invited_candidate_still_applies_and_is_scored(
    client, profile, candidate_headers, recruiter_headers  # noqa: F811
):
    await show(client, candidate_headers)
    job = await open_job(client, recruiter_headers, pass_mark=81)
    await open_job(client, recruiter_headers)  # newer, but listed after the invited one
    assert (await ask(client, recruiter_headers, profile.id, job)).status_code == 200
    assert await notes(client, candidate_headers) == ["job_invite"]
    assert [(j["id"] == job, j["invited"]) for j in await jobs(client, candidate_headers)] == [
        (True, True), (False, False),
    ]
    # Not an interview invitation.
    assert (await client.get("/api/candidate/invitations", headers=candidate_headers)).json() == []
    assert (await client.get(f"/api/candidates?job_post_id={job}", headers=recruiter_headers)).json() == []

    assert (await apply(client, candidate_headers, job)).json()["selected"] is False
    seen = (await client.get(f"/api/talent/{profile.id}", headers=recruiter_headers)).json()
    assert [(i["job_title"], i["applied"]) for i in seen["invites"]] == [("Python Engineer", True)]


@pytest.mark.asyncio
async def test_inviting_twice_to_the_same_job_is_refused(
    client, profile, candidate_headers, recruiter_headers  # noqa: F811
):
    await show(client, candidate_headers)
    job = await open_job(client, recruiter_headers)
    await ask(client, recruiter_headers, profile.id, job)
    again = await ask(client, recruiter_headers, profile.id, job)
    assert again.status_code == 409 and "already invited Asha" in again.json()["detail"]


@pytest.mark.asyncio
async def test_invites_that_could_not_lead_to_an_application_are_refused(
    client, db_session, profile, candidate_headers, recruiter_headers, other_recruiter_headers  # noqa: F811
):
    job = await open_job(client, recruiter_headers)
    assert (await ask(client, recruiter_headers, profile.id, job)).status_code == 404  # hidden
    await show(client, candidate_headers)
    assert (await ask(client, other_recruiter_headers, profile.id, job)).status_code == 404
    by_invitation_only = (await create_job(client, recruiter_headers))["id"]
    assert (await ask(client, recruiter_headers, profile.id, by_invitation_only)).status_code == 409

    # Already invited to interview, at the address of this account.
    account = User(email="Asha@example.test", password_hash="x", name="Asha", role="candidate")
    db_session.add(account)
    await db_session.flush()
    person = CandidateProfile(
        user_id=f"candidate-{account.id}", name="Asha", skills="[]", visible_to_recruiters=True
    )
    db_session.add(person)
    await db_session.commit()
    await invite(client, recruiter_headers, job, email="asha@example.test")
    refused = await ask(client, recruiter_headers, person.id, job)
    assert refused.status_code == 409 and "interview invitation" in refused.json()["detail"]

    await apply(client, candidate_headers, job)
    refused = await ask(client, recruiter_headers, profile.id, job)
    assert refused.status_code == 409 and "already applied" in refused.json()["detail"]


@pytest.mark.asyncio
async def test_interviewing_opens_the_profile_to_that_recruiter_only(
    client, interviewed, recruiter_headers, other_recruiter_headers
):
    row = (await client.get("/api/candidates", headers=recruiter_headers)).json()[0]
    report = await client.get(f"/api/interview/{row['interview_id']}", headers=recruiter_headers)
    assert row["profile_id"] == report.json()["candidate"]["profile_id"] == interviewed.id

    seen = (await client.get(f"/api/talent/{interviewed.id}", headers=recruiter_headers)).json()
    assert (seen["email"], seen["can_message"]) == ("candidate@intervux.ai", True)
    assert [i["overall_score"] for i in seen["interviews"]] == [70]
    assert await found(client, recruiter_headers) == []  # still hidden from browsing

    other = await client.get(f"/api/talent/{interviewed.id}", headers=other_recruiter_headers)
    assert other.status_code == 404
    assert (await write(client, other_recruiter_headers, interviewed.id)).status_code == 404


@pytest.mark.asyncio
async def test_accepting_an_invitation_is_not_enough_to_open_the_profile(
    client, profile, candidate_headers, recruiter_headers  # noqa: F811
):
    await apply(client, candidate_headers, await open_job(client, recruiter_headers))
    row = (await client.get("/api/candidates", headers=recruiter_headers)).json()[0]
    assert (row["status"], row["profile_id"]) == ("scheduled", None)
    assert (await client.get(f"/api/talent/{profile.id}", headers=recruiter_headers)).status_code == 404


@pytest.mark.asyncio
async def test_visible_candidate_cannot_be_messaged_before_an_interview(
    client, profile, candidate_headers, recruiter_headers  # noqa: F811
):
    await show(client, candidate_headers)
    assert (await write(client, recruiter_headers, profile.id)).status_code == 404


@pytest.mark.asyncio
async def test_conversation(
    client, interviewed, candidate_headers, recruiter_headers, other_recruiter_headers
):
    async def unread(headers):
        return (await client.get("/api/messages/unread", headers=headers)).json()["count"]

    assert (await write(client, recruiter_headers, interviewed.id, "  ")).status_code == 422
    first = await write(client, recruiter_headers, interviewed.id, "Can you start in May?")
    second = await write(client, recruiter_headers, interviewed.id, "Or June?")
    url = f"/api/messages/{first.json()['conversation_id']}"
    assert first.json() == second.json()
    assert (await notes(client, candidate_headers)).count("message") == 1
    assert (await unread(candidate_headers), await unread(recruiter_headers)) == (2, 0)

    listed = (await client.get("/api/messages", headers=candidate_headers)).json()
    assert [(c["with_name"], c["last_message"], c["unread"]) for c in listed] == [
        ("Recruiter Test User", "Or June?", 2)
    ]
    opened = (await client.get(url, headers=candidate_headers)).json()
    assert [(m["body"], m["mine"]) for m in opened["messages"]] == [
        ("Can you start in May?", False), ("Or June?", False),
    ]
    assert opened["profile_id"] is None
    assert await unread(candidate_headers) == 0

    assert (await client.post(url, headers=candidate_headers, json={"body": "June"})).status_code == 200
    assert (await unread(candidate_headers), await unread(recruiter_headers)) == (0, 1)
    seen = (await client.get(url, headers=recruiter_headers)).json()
    assert (seen["with_name"], seen["profile_id"]) == ("Asha", interviewed.id)
    assert [m["mine"] for m in seen["messages"]] == [True, True, False]
    assert await unread(recruiter_headers) == 0

    # Read by now, so the next message notifies again.
    await write(client, recruiter_headers, interviewed.id, "Great")
    assert (await notes(client, candidate_headers)).count("message") == 2

    # Nobody else can read or write here.
    assert (await client.get("/api/messages", headers=other_recruiter_headers)).json() == []
    assert (await client.get(url, headers=other_recruiter_headers)).status_code == 404
    refused = await client.post(url, headers=other_recruiter_headers, json={"body": "Hi"})
    assert refused.status_code == 404


@pytest.mark.asyncio
async def test_candidates_cannot_use_the_recruiter_side(client, interviewed, candidate_headers):
    assert (await client.get("/api/talent", headers=candidate_headers)).status_code == 403
    assert (await write(client, candidate_headers, interviewed.id)).status_code == 403
