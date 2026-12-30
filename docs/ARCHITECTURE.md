# Architecture

This page describes what the code does at commit `de4d654`. Some other documents in
this folder describe planned behaviour. Where they differ from this page, trust this
page, and trust the code over both.

## Processes

| Process | Started by | Role |
|---|---|---|
| Frontend | `npm run dev` (Vite) | React app on port 5173. |
| Backend | `uvicorn backend.main:app` | REST API, WebSockets, question generation, and scoring. Port 8000. |
| Worker | Celery, `backend.core.celery_app` | Creates avatar speech and partial transcripts. |
| Beat | Celery beat | Schedules analytics and log cleanup tasks. Both are placeholders that do nothing yet. |
| Flower | Celery Flower | Task monitor on port 5555. |
| PostgreSQL | `db` in Compose | Accounts, profiles, interview ownership, and results. |
| Redis | `redis` in Compose | Live interview state, the session registry, rate limits, and the Celery queue. |

Compose does not publish the PostgreSQL and Redis ports to your machine.

## A live interview, step by step

The active code is
[`InterviewGateway`](../backend/modules/interview/websocket/interview_gateway.py),
[`InterviewSession`](../backend/modules/interview/sessions/interview_session.py),
[`RedisSessionRegistry`](../backend/modules/interview/sessions/registry.py),
[`persistence.py`](../backend/modules/interview/persistence.py), and
[`RedisManager`](../backend/services/redis_manager.py).

1. **Start.** `POST /api/candidate/mock-interview/start` adds a `mock_interviews`
   row with status `in_progress` and returns a session ID.
2. **Connect.** The browser opens `/ws/interview` with its token and that ID. The
   gateway checks that the interview belongs to this candidate and is in progress.
3. **Claim.** The gateway raises the row's `connection_generation` in PostgreSQL,
   records the claim in Redis, and then marks the row `active`. A newer connection
   gets a higher generation, which blocks the older one from writing.
4. **Load.** The session loads its saved state from Redis if there is any. Otherwise
   it saves a first snapshot.
5. **Resume.** The candidate sends a resume over the socket. If the profile already
   has a parsed resume, the session uses that instead. `InterviewEngine` then
   generates the first question.
6. **Answer.** Audio chunks go to a temporary file. The worker transcribes them and
   sends partial text back through Redis. If no partial text arrived by the end of
   the answer, the backend transcribes the audio itself.
7. **Score and continue.** The backend scores the answer with the language model,
   adjusts the difficulty, and generates the next question. The default target is 10
   questions (`INTERVIEW_TOTAL_QUESTIONS`), but a limit of 8
   (`MAX_QUESTIONS_HARD_CAP`) applies first.
8. **Finish.** `complete_mock_interview` saves the scores, transcript, and report in
   the `mock_interviews` row, marks it `completed`, and uses one interview credit.

### Disconnects

If the active connection closes before the interview finishes, the row is marked
`abandoned` and the Redis state is deleted. The candidate cannot resume it. State is
reused only when a new connection takes over while the old one is still open. A
reconnect grace period is not implemented.

## Where the data ends up

| Data | Location | Lifetime |
|---|---|---|
| Interview state (`InterviewState` and the evaluation cache) | Redis `interview:state_obj:<session_id>` | 2 hours after the last save, or until the interview ends |
| Which connection is active | Redis `session:<session_id>` | 2 minutes, renewed by a heartbeat every 20 seconds |
| Index of active sessions | Redis set `session_active_ids` | No expiry. An ID is removed when its session ends, or at the next session count if its key has expired |
| Ownership and status | PostgreSQL `mock_interviews`: `status`, `connection_state`, `connection_generation`, `claim_id` | Permanent |
| Scores, transcript, and report | PostgreSQL `mock_interviews` | Permanent |

PostgreSQL has the final say on ownership. State saves and socket messages run while
the interview's row is locked, so a replaced connection cannot write after the new
one takes over.

**Practice and direct interviews.** Both run through the same live interview and
both are rows in `mock_interviews`. `invitation_id` tells them apart:

| | Practice mock | Direct interview |
|---|---|---|
| `invitation_id` | Empty | The recruiter's invitation (`candidates.id`) |
| Started by | `POST /api/candidate/mock-interview/start` | `POST /api/candidate/invitations/{id}/start` |
| Uses one of the free credits | Yes, when finished | No |
| How many | As many as there are credits | One finished interview per invitation. A lost connection can be restarted. |
| Topics come from | The resume | The job post's required skills, or the resume if none of them is a known topic |
| Who sees the result | The candidate | The candidate, the recruiter who owns the job post, and admins |

Recruiters create jobs on `/jobs` and invite people on `/jobs/<id>`. An invitation is
unique per job post and email address, so one person can be invited to several jobs. A
closed job takes no new invitations; links already sent keep working.

An account may start an invitation's interview once it has accepted the invite link,
which sets `candidates.candidate_profile_id`.

**Applications.** Candidates see a job on their own `/jobs` page when it is active and
has a pass mark (`job_posts.pass_mark`). A job without one is filled by invitation only,
which includes every job created before migration 008. Applying needs a resume, is
possible once per job, and is scored at once by
[`job_matching.py`](../backend/modules/candidate/services/job_matching.py):

- 80 points for the share of the job's required skills found in the profile. The skills
  come from the resume, and the candidate can edit them.
- 20 points for years of experience against the job's level.

The rules are fixed and use no language model. Practice results are not used. The score,
the pass mark at that moment, and the matched and missing skills are kept in
`job_applications`. At or above the pass mark, the same transaction creates an already
accepted invitation (`candidates` row, linked by `job_applications.invitation_id`) and an
in-app notification. No email is sent. Changing the pass mark later does not change
earlier applications. Someone the recruiter has already invited to the job is told to use
that link instead.

**Finding candidates.** A recruiter can open a candidate's profile and resume in two cases:

- The candidate turned on "Show my profile to recruiters"
  (`candidate_profiles.visible_to_recruiters`, off by default). They then also appear on
  `/talent`.
- The candidate finished an interview for one of the recruiter's jobs. This also shows the
  recruiter that interview and the email address used for it.

Practice results and the scores based on the profile are never included. The rules are in
[`talent_service.py`](../backend/services/talent_service.py).

From a profile, a recruiter can invite the person to apply to a job that takes
applications. This is a `job_invites` row, not an interview invitation (`candidates`): the
person still applies and is scored like everyone else.

**Messages.** A recruiter can write to a candidate who finished an interview for one of
their jobs, and the candidate can reply. There is one conversation per recruiter and
candidate (`conversations`, `messages`). Nothing is emailed: the candidate gets an in-app
notification, both see an unread count in the menu, and an open page checks for new
messages every 20 seconds.

**Recruiter views use different tables.** Recruiter reports read `interviews` and
`interview_questions`. When a direct interview finishes, `complete_mock_interview`
copies it there in the same transaction. If the copy fails, the interview is not
marked as finished, and the candidate can take it again.

## Code the live interview does not use

`backend/modules/interview` also has a second design: `InterviewAggregate` in
`domain/`, `InterviewService` and projections in `application/`, and repositories in
`infrastructure/`. Only the tests in `backend/tests` use it.

- `InMemoryInterviewRepository` works.
- `PostgresInterviewRepository` and `RedisInterviewRepository` are stubs. Every method raises `NotImplementedError`.

[ADR-008](../backend/docs/adr/ADR-008-Interview-Aggregate.md) describes this design.
Whether to adopt it is an open decision in
[Phase 3 of the remediation plan](INTERVUX_AI_REMEDIATION_PLAN.md).

## External services

| Purpose | Default | Alternative |
|---|---|---|
| Questions and scoring | Google Gemini (`GOOGLE_API_KEY`) | A local model through an Ollama-style API (`LOCAL_LLM_URL`), also used as the fallback |
| Avatar speech | Edge TTS, which needs internet access | ElevenLabs, when `ELEVENLABS_API_KEY` is set |
| Transcription | Whisper, run locally with `faster-whisper` | Off, with `DISABLE_STT=true` |

Inside a container, `localhost` is the container itself. For a model running on your
own machine, `LOCAL_LLM_URL` must use an address the container can reach.

## Sign-in and access

Sign-in uses JWT access and refresh tokens from
[`jwt_service.py`](../backend/core/security/jwt_service.py). The roles are
candidate, recruiter, and admin. The backend refuses to start without
`JWT_SECRET_KEY` and accepts only HS256, HS384, or HS512. Demo accounts are off by
default, as the [README](../README.md#5-open-the-app-and-sign-in) explains.
