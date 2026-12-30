"""Mock interviews taken through a recruiter's invite link reach that recruiter only."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select

from backend.models.candidate_portal import CandidateProfile, MockInterview
from backend.models.recruiter_dashboard_models import Candidate, Interview
from backend.modules.interview.persistence import complete_mock_interview

ANSWERS = [
    {
        "question": question,
        "answer": f"Answer to {question}",
        "evaluation": {
            "scores": {"Technical": 8, "Behavioral": 7, "Reasoning": 6, "Overall": score},
            "summary": f"Feedback on {question}",
        },
    }
    for question, score in (("first", 8), ("second", 6), ("third", 7))
]


@pytest.fixture(autouse=True)
def candidate_routes_use_test_session(monkeypatch, db_session):
    """Candidate routes open their own session; point them at the rolled-back one."""
    db_session.sync_session.expire_on_commit = False  # as in production

    class _Session:
        async def __aenter__(self):
            return db_session

        async def __aexit__(self, *exc):
            return False

    from backend.modules.candidate.routes import candidate_routes

    monkeypatch.setattr(candidate_routes, "AsyncSessionLocal", _Session)
    monkeypatch.setattr(candidate_routes, "allow_signup_attempt", lambda _ip: True)


@pytest_asyncio.fixture
async def invite(db_session, test_candidate) -> str:
    token = uuid.uuid4().hex
    test_candidate.interview_link = f"/invite/{token}"
    test_candidate.interview_link_expires_at = datetime.now(timezone.utc).replace(
        tzinfo=None
    ) + timedelta(days=1)
    await db_session.commit()
    return token


@pytest_asyncio.fixture
async def existing_profile(db_session) -> CandidateProfile:
    """Profile of the account behind the candidate_headers fixture."""
    profile = CandidateProfile(user_id="test-candidate-001", name="Existing", skills="[]")
    db_session.add(profile)
    await db_session.commit()
    return profile


async def finish_interview(db_session, profile_id: int, answers=ANSWERS) -> None:
    session_id = f"mock-{uuid.uuid4().hex}"
    db_session.add(
        MockInterview(
            candidate_id=profile_id, session_id=session_id, status="in_progress", interview_number=1
        )
    )
    await db_session.commit()
    assert await complete_mock_interview(session_id, {"summary": "ok"}, answers, db=db_session)


def signup_body(token):
    return {
        "email": f"{uuid.uuid4().hex}@example.test",
        "password": "long-enough-password",
        "name": "Invited Person",
        "invite_token": token,
    }


async def interview_count(db_session) -> int:
    return len((await db_session.execute(select(Interview.id))).all())


@pytest.mark.asyncio
async def test_invited_signup_then_interview_reaches_the_recruiter(
    client, db_session, test_candidate, invite, recruiter_headers
):
    candidate_id = test_candidate.id
    response = await client.post("/api/candidate/signup", json=signup_body(invite))
    assert response.status_code == 200
    await db_session.refresh(test_candidate)
    assert test_candidate.candidate_profile_id is not None

    await finish_interview(db_session, test_candidate.candidate_profile_id)

    rows = (await client.get("/api/interviews", headers=recruiter_headers)).json()
    assert [(row["candidate_id"], row["overall_score"]) for row in rows] == [(candidate_id, 70.0)]

    report = (await client.get(f"/api/interview/{rows[0]['id']}", headers=recruiter_headers)).json()
    assert report["interview"]["technical_score"] == 80.0
    assert report["interview"]["communication_score"] == 70.0
    assert report["interview"]["problem_solving_score"] == 60.0
    assert [(q["question"], q["score"]) for q in report["questions"]] == [
        ("first", 8.0),
        ("second", 6.0),
        ("third", 7.0),
    ]
    assert report["questions"][0]["answer"] == "Answer to first"
    assert report["questions"][0]["feedback"] == "Feedback on first"

    dashboard = (await client.get("/api/dashboard", headers=recruiter_headers)).json()
    assert dashboard["candidates"][0]["status"] == "completed"
    assert dashboard["candidates"][0]["interview_id"] == rows[0]["id"]
    assert dashboard["candidates"][0]["score"] == 70.0
    assert dashboard["stats"]["openRoles"] == "1"
    assert {"stage": "Completed", "count": "1"} in dashboard["pipeline"]
    assert "score of 70" in dashboard["activity_stream"][0]


@pytest.mark.asyncio
async def test_other_recruiter_sees_nothing(client, db_session, test_candidate, existing_profile):
    from backend.core.security.jwt_service import create_token_pair

    test_candidate.candidate_profile_id = existing_profile.id
    await db_session.commit()
    await finish_interview(db_session, existing_profile.id)
    interview_id = (await db_session.execute(select(Interview.id))).scalar_one()

    token = create_token_pair(
        {"user_id": "another-recruiter", "email": "o@example.test", "role": "recruiter"}
    ).access_token
    headers = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/api/interviews", headers=headers)).json() == []
    assert (await client.get(f"/api/interview/{interview_id}", headers=headers)).status_code == 404


@pytest.mark.asyncio
async def test_candidate_cannot_list_recruiter_interviews(client, candidate_headers):
    assert (await client.get("/api/interviews", headers=candidate_headers)).status_code == 403


@pytest.mark.asyncio
async def test_uninvited_interview_stays_private(db_session, test_candidate, existing_profile):
    await finish_interview(db_session, existing_profile.id)
    assert await interview_count(db_session) == 0


@pytest.mark.asyncio
async def test_interview_finished_before_accepting_stays_private(
    client, db_session, invite, existing_profile, candidate_headers
):
    await finish_interview(db_session, existing_profile.id)
    response = await client.post(
        "/api/candidate/invite/accept", json={"token": invite}, headers=candidate_headers
    )
    assert response.status_code == 200
    assert await interview_count(db_session) == 0

    await finish_interview(db_session, existing_profile.id)
    assert await interview_count(db_session) == 1


@pytest.mark.asyncio
async def test_latest_interview_is_the_one_listed_for_a_candidate(
    client, db_session, test_candidate, existing_profile, recruiter_headers
):
    test_candidate.candidate_profile_id = existing_profile.id
    await db_session.commit()
    await finish_interview(db_session, existing_profile.id)
    await finish_interview(db_session, existing_profile.id, ANSWERS[:1])

    rows = (await client.get("/api/candidates", headers=recruiter_headers)).json()
    assert [row["score"] for row in rows] == [80.0]
    compared = (await client.get("/api/candidates/compare", headers=recruiter_headers)).json()
    assert [row["overall"] for row in compared] == [80.0]
    assert len((await client.get("/api/interviews", headers=recruiter_headers)).json()) == 2


@pytest.mark.asyncio
async def test_invite_page_describes_the_job(client, test_candidate, invite):
    body = (await client.get(f"/api/candidate/invite/validate/{invite}")).json()
    assert body["candidate"]["name"] == test_candidate.name
    assert body["job"]["title"] == "Senior Python Engineer"
    assert "email" not in body["candidate"]


@pytest.mark.asyncio
@pytest.mark.parametrize("problem", ["unknown", "wildcard", "expired", "used"])
async def test_unusable_invite_is_refused_everywhere(
    client, db_session, test_candidate, invite, existing_profile, candidate_headers, problem
):
    token = {"unknown": "nope", "wildcard": "%"}.get(problem, invite)
    if problem == "expired":
        test_candidate.interview_link_expires_at = datetime(2020, 1, 1)
    elif problem == "used":
        other = CandidateProfile(user_id="someone-else", name="Other", skills="[]")
        db_session.add(other)
        await db_session.flush()
        test_candidate.candidate_profile_id = other.id
    await db_session.commit()
    linked_before = test_candidate.candidate_profile_id

    quoted = token.replace("%", "%25")
    assert (await client.get(f"/api/candidate/invite/validate/{quoted}")).status_code == 404
    accept = await client.post(
        "/api/candidate/invite/accept", json={"token": token}, headers=candidate_headers
    )
    assert accept.status_code == 404
    body = signup_body(token)
    assert (await client.post("/api/candidate/signup", json=body)).status_code == 404

    # The refused signup did not take the email address.
    assert (await client.post("/api/candidate/signup", json={**body, "invite_token": None})).status_code == 200
    await db_session.refresh(test_candidate)
    assert test_candidate.candidate_profile_id == linked_before


@pytest.mark.asyncio
async def test_failed_recruiter_copy_does_not_lose_the_candidates_result(
    db_session, test_candidate, existing_profile, monkeypatch
):
    from backend.modules.interview import persistence

    test_candidate.candidate_profile_id = existing_profile.id
    await db_session.commit()

    async def broken(*_args, **_kwargs):
        raise RuntimeError("copy failed")

    monkeypatch.setattr(persistence, "_share_with_recruiters", broken)
    await finish_interview(db_session, existing_profile.id)

    row = (
        await db_session.execute(
            select(MockInterview).where(MockInterview.candidate_id == existing_profile.id)
        )
    ).scalar_one()
    assert row.status == "completed"
    assert await interview_count(db_session) == 0
