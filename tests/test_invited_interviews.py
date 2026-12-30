"""Practice mocks stay private; the direct interview for an invite reaches its recruiter."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select

from backend.models.candidate_portal import CandidateProfile, MockInterview
from backend.models.recruiter_dashboard_models import Candidate, Interview
from backend.modules.interview.persistence import complete_mock_interview, fail_mock_interview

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


async def finish(db_session, session_id: str) -> None:
    assert await complete_mock_interview(session_id, {"summary": "ok"}, ANSWERS, db=db_session)


async def finish_practice(db_session, profile_id: int) -> None:
    session_id = f"mock-{uuid.uuid4().hex}"
    db_session.add(
        MockInterview(
            candidate_id=profile_id, session_id=session_id, status="in_progress", interview_number=1
        )
    )
    await db_session.commit()
    await finish(db_session, session_id)


@pytest_asyncio.fixture
async def accepted(db_session, test_candidate, existing_profile) -> str:
    """An invitation the candidate_headers account has accepted."""
    test_candidate.candidate_profile_id = existing_profile.id
    test_candidate.status = "scheduled"
    await db_session.commit()
    return test_candidate.id


async def start(client, headers, invitation_id: str):
    return await client.post(f"/api/candidate/invitations/{invitation_id}/start", headers=headers)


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
async def test_invited_signup_then_direct_interview_reaches_the_recruiter(
    client, db_session, test_candidate, invite, recruiter_headers
):
    candidate_id = test_candidate.id
    signup = await client.post("/api/candidate/signup", json=signup_body(invite))
    assert signup.status_code == 200
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

    waiting = (await client.get("/api/candidate/invitations", headers=headers)).json()
    assert waiting == [{"id": candidate_id, "job_title": "Senior Python Engineer"}]
    started = await start(client, headers, candidate_id)
    assert started.status_code == 200
    await finish(db_session, started.json()["session_id"])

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
async def test_practice_stays_private_even_after_accepting_an_invite(
    client, db_session, accepted, existing_profile, candidate_headers, recruiter_headers
):
    await finish_practice(db_session, existing_profile.id)

    assert await interview_count(db_session) == 0
    assert (await client.get("/api/interviews", headers=recruiter_headers)).json() == []
    # Practice does not use up the invitation either.
    assert (await start(client, candidate_headers, accepted)).status_code == 200


@pytest.mark.asyncio
async def test_direct_interview_uses_no_credit_and_is_kept_out_of_practice_figures(
    client, db_session, accepted, existing_profile, candidate_headers
):
    existing_profile.mock_interviews_remaining = 0
    await db_session.commit()
    started = await start(client, candidate_headers, accepted)
    assert started.status_code == 200
    await finish(db_session, started.json()["session_id"])

    dashboard = (await client.get("/api/candidate/dashboard", headers=candidate_headers)).json()
    assert dashboard["mock_interviews_remaining"] == 0
    assert dashboard["mock_interview_score"] == 0
    history = (
        await client.get("/api/candidate/mock-interview/history", headers=candidate_headers)
    ).json()
    assert [(row["type"], row["role"]) for row in history] == [("invited", "Python Engineer")]


@pytest.mark.asyncio
async def test_practice_still_uses_a_credit(client, db_session, existing_profile, candidate_headers):
    before = existing_profile.mock_interviews_remaining
    await finish_practice(db_session, existing_profile.id)
    await db_session.refresh(existing_profile)
    assert existing_profile.mock_interviews_remaining == before - 1


@pytest.mark.asyncio
async def test_direct_interview_can_be_finished_once(
    client, db_session, accepted, candidate_headers
):
    first = (await start(client, candidate_headers, accepted)).json()["session_id"]
    # Starting again while unfinished continues the same interview.
    assert (await start(client, candidate_headers, accepted)).json()["session_id"] == first

    # A lost connection abandons it, and it may be taken again.
    assert await fail_mock_interview(first, db=db_session)
    second = (await start(client, candidate_headers, accepted)).json()["session_id"]
    assert second != first

    await finish(db_session, second)
    assert (await start(client, candidate_headers, accepted)).status_code == 409
    assert (await client.get("/api/candidate/invitations", headers=candidate_headers)).json() == []
    assert await interview_count(db_session) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("problem", ["not accepted", "someone else's", "cancelled"])
async def test_only_the_accepted_account_can_start(
    client, db_session, test_candidate, existing_profile, candidate_headers, problem
):
    if problem == "someone else's":
        other = CandidateProfile(user_id="someone-else", name="Other", skills="[]")
        db_session.add(other)
        await db_session.flush()
        test_candidate.candidate_profile_id = other.id
    elif problem == "cancelled":
        test_candidate.candidate_profile_id = existing_profile.id
        test_candidate.status = "cancelled"
    await db_session.commit()

    assert (await start(client, candidate_headers, test_candidate.id)).status_code == 404
    assert (await client.get("/api/candidate/invitations", headers=candidate_headers)).json() == []


@pytest.mark.asyncio
async def test_other_recruiter_sees_nothing(client, db_session, accepted, candidate_headers):
    from backend.core.security.jwt_service import create_token_pair

    await finish(db_session, (await start(client, candidate_headers, accepted)).json()["session_id"])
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
async def test_recruiter_cannot_start_a_candidates_interview(client, accepted, recruiter_headers):
    assert (await start(client, recruiter_headers, accepted)).status_code == 403


@pytest.mark.asyncio
async def test_latest_interview_is_the_one_listed_for_a_candidate(
    client, db_session, test_candidate, recruiter_headers
):
    now = datetime(2026, 1, 1)
    db_session.add_all(
        Interview(
            candidate_id=test_candidate.id, role="Engineer", overall_score=score,
            completed_at=now + timedelta(days=day),
        )
        for day, score in ((2, 80.0), (1, 95.0))
    )
    await db_session.commit()

    rows = (await client.get("/api/candidates", headers=recruiter_headers)).json()
    assert [row["score"] for row in rows] == [80.0]
    compared = (await client.get("/api/candidates/compare", headers=recruiter_headers)).json()
    assert [row["overall"] for row in compared] == [80.0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "job_skills, expected",
    [(["Python"], {"python"}), (["Underwater welding"], {"java"}), ([], {"java"})],
)
async def test_questions_follow_the_job_then_the_resume(monkeypatch, job_skills, expected):
    from backend.ai.engines.interview_engine import InterviewEngine
    from backend.modules.interview.models import InterviewPhase, InterviewState

    engine = InterviewEngine()

    async def first_question(**_kwargs):
        return ("Q", "S", "t", "explore", 1, "c", 1)

    monkeypatch.setattr(engine, "_generate_initial_question", first_question)
    state = InterviewState()
    state.transition_to(InterviewPhase.PROCESSING_RESUME)
    await engine.start_interview_from_profile(
        state, {"name": "A", "skills": ["Java"]}, {"job_skills": job_skills}
    )
    assert set(state.skill_map) == expected
    assert state.profile.skills == ["Java"]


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
async def test_link_is_listed_until_it_is_accepted(
    client, test_candidate, invite, existing_profile, recruiter_headers, candidate_headers
):
    url = f"/api/candidates?job_post_id={test_candidate.job_post_id}"
    row = (await client.get(url, headers=recruiter_headers)).json()[0]
    assert row["interview_link"] == f"/invite/{invite}"

    accepted = await client.post(
        "/api/candidate/invite/accept", headers=candidate_headers, json={"token": invite}
    )
    assert accepted.status_code == 200
    row = (await client.get(url, headers=recruiter_headers)).json()[0]
    assert (row["interview_link"], row["status"]) == (None, "scheduled")


@pytest.mark.asyncio
async def test_cancelled_invite_cannot_be_accepted(client, test_candidate, invite, recruiter_headers):
    page = f"/api/candidate/invite/validate/{invite}"
    assert (await client.get(page)).status_code == 200
    cancelled = await client.patch(
        f"/api/candidates/{test_candidate.id}/status?status=cancelled", headers=recruiter_headers
    )
    assert cancelled.status_code == 200
    assert (await client.get(page)).status_code == 404


@pytest.mark.asyncio
async def test_interview_is_not_finished_when_the_recruiter_copy_fails(
    client, db_session, accepted, candidate_headers, monkeypatch
):
    from backend.modules.interview import persistence

    async def broken(*_args, **_kwargs):
        raise RuntimeError("copy failed")

    monkeypatch.setattr(persistence, "_report_to_recruiter", broken)
    # Undoing the test transaction would also undo the setup, so only record it.
    undone = []

    async def rollback():
        undone.append(True)

    session_id = (await start(client, candidate_headers, accepted)).json()["session_id"]
    monkeypatch.setattr(db_session, "rollback", rollback)
    assert not await complete_mock_interview(session_id, {"summary": "ok"}, ANSWERS, db=db_session)
    assert undone
