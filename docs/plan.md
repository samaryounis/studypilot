StudyPilot — Implementation Plan
Companion to the Technical Specification v1.0 · 29 November 2026 · Structure only: files,
classes, functions. No code yet.


0. How to read this plan
This document turns the spec into a concrete build map. For every file you will see:

    Why this file/class exists: the one responsibility it owns.
    Function tables with three columns: the function signature in words ( inputs →
    output ), what it does, and why it belongs in this class (not somewhere else).

Signature notation: name(arg: Type, arg2?: Type) → ReturnType . A ? means optional.
list[X] is a list, X or None may be empty. → None means it only has side effects. Types
written in CamelCase are defined in §3 or in the schema tables.

Refinements to the spec made while planning (flagged here so nothing surprises you
later):

 1. Hybrid search fusion happens in Python, not SQL. The two searches (vector,
    keyword) run as two parallel SQL queries, and a small pure function merges them with
    Reciprocal Rank Fusion. Same result as the spec, but the merge logic becomes unit-
    testable and easy to explain.
 2. "Nearest topic to a hint" uses the same search machinery: search the hint, then map
    the top chunks to topics through topic_chunks . No separate topic embeddings
    needed.
 3. A single GradingService and ProgressService are shared by quizzes, exams, and
    review so there is exactly one place where grading and mastery rules live.




                                                                                            1 / 80
1. Architecture rules (read this before the code map)

1.1 The layers

  HTTP request
    │
    ▼
  api/        Routers: parse the request, call ONE service method, shape the
 response
    │
    ▼
  services/   Use cases: permissions, transactions, orchestration, quotas
    │   │
    │   ├──► ai/        LLM calls, RAG, generators, agent (never touches the
 HTTP layer)
    │   ├──► domain/    Pure rules: scoring, mastery, SM-2, streaks, planning
 (no I/O at all)
    │   └──► ingestion/ File parsing, cleaning, chunking
    ▼
  repositories/   The only place that writes SQL
    ▼
  db/models       SQLAlchemy table classes


  Why layers? Each layer can be tested and understood alone. If you later change the
  database, only repositories change. If you change the AI provider, only ai/ changes.
  If you change a rule (for example the weak-topic threshold), only domain/ changes,
  and its tests tell you immediately whether you broke something.


1.2 Dependency rules (arrows only point downward)
 1. domain/ imports nothing from the project (only the standard library). It is the most
   protected layer.
 2. repositories/ import db/models and schemas -free plain types only. They never
   call services, AI, or the HTTP layer.
 3. ai/ may use domain/ helpers and repositories through services, never directly
   from routers.
 4. services/ may call repositories, ai/ , domain/ , ingestion/ , and lower-level
   services (levels in §1.3). A service never calls a service on the same or a higher level,
   which prevents circular imports.
 5. api/ calls services only. A router never imports a repository or a model.


                                                                                               2 / 80
1.3 Service levels (who may call whom)

 Level              Services                                        May call

 L1                  AccessService , QuotaService ,                 repositories, ai/ ,
 (foundation)        NotificationService , GradingService           domain/

 L2                  ProgressService , EventService ,               L1
                     TaskService , ReminderService ,
                     StatsService , ProfileService

 L3                  CourseService , MaterialService ,              L1, L2
                     RoadmapService , SearchService ,
                     QuizService , ReviewService ,
                     FlashcardService , SummaryService

 L4                  StudySessionService , ExamService ,            L1–L3
                     PlanService

 L5 (top)            ChatService , DashboardService ,               L1–L4
                     AdminService



1.4 Cross-cutting conventions
      Async for I/O, plain functions for pure logic. Anything that touches the database,
      storage, or an LLM is async .
      One transaction per request. The get_session dependency opens it, commits on
      success, rolls back on error. Services and repositories never call commit .
      Personal-data methods take user_id as a required keyword argument and always
      filter by it. This is the repository-level privacy rule from spec §10.
      Errors are exceptions, not return codes. Services raise AppError subclasses; one
      global handler converts them into the API error shape.
      Time comes from a Clock , never from datetime.now() scattered in code, so tests
      can freeze time.
      Nothing outside ai/ knows a provider name. Everything else asks LLMClient or
      Embedder .
      Prompts live in files ( ai/prompts/*.md ) with versions, never as strings inside
      functions.




                                                                                           3 / 80
2. Repository layout (every file)
 studypilot/
 ├── README.md                      Setup, run, deploy notes
 ├── Makefile                       Short commands: dev, test, lint, migrate
 ├── render.yaml                    Render service definition
 ├── .github/workflows/
 │   ├── ci.yml                     Lint + tests for backend and web on every
 PR
 │   ├── cron.yml                   Calls /internal/cron/tick every 15 min
 │   └── backup.yml                 Weekly database dump
 ├── backend/
 │   ├── pyproject.toml uv.lock Dockerfile alembic.ini .env.example
 │   ├── alembic/
 │   │   ├── env.py                 Migration runner config
 │   │   └── versions/              0001_extensions.py, 0002_identity.py,
 0003_content.py,
 │   │                              0004_progress.py, 0005_quiz_review.py,
 0006_exam_plan.py,
 │   │                              0007_planner_groupchat.py,
 0008_chat_ops.py, 0009_indexes.py
 │   ├── scripts/
 │   │   ├── seed_dev.py            Demo course, users, sample data
 │   │   ├── reembed.py             Re-embed all chunks after changing the
 model
 │   │   ├── eval_golden_set.py     Runs the RAG golden-set evaluation
 │   │   └── make_admin.py         Grants can_create_course / admin role
 │   ├── app/
 │   │   ├── main.py                App factory, middleware, routers, lifespan
 │   │   ├── core/
 │   │   │   ├── config.py errors.py security.py clock.py
 │   │   │   ├── logging.py rate_limit.py pagination.py
 │   │   ├── db/
 │   │   │   ├── base.py session.py
 │   │   │   └── models/
 │   │   │       ├── identity.py content.py progress.py quiz.py review.py
 │   │   │       ├── exam.py plan.py planner.py groupchat.py chat.py
 ops.py
 │   │   ├── schemas/               Pydantic request/response models
 │   │   │   ├── common.py me.py courses.py materials.py roadmap.py
 chat.py
 │   │   │   ├── search.py study.py quiz.py review.py exam.py plan.py
 │   │   │   └── summary.py planner.py stats.py dashboard.py admin.py



                                                                                 4 / 80
│   │   ├── repositories/
│   │   │   ├── base.py course_repo.py account_repo.py material_repo.py
chunk_repo.py
│   │   │   ├── topic_repo.py question_repo.py flashcard_repo.py
progress_repo.py
│   │   │   ├── study_session_repo.py quiz_repo.py attempt_repo.py
review_repo.py
│   │   │   ├── exam_repo.py plan_repo.py event_repo.py task_repo.py
reminder_repo.py
│   │   │   ├── notification_repo.py summary_repo.py chat_repo.py
stats_repo.py usage_repo.py
│   │   ├── domain/                Pure logic, no I/O
│   │   │   ├── scoring.py mastery.py progress.py srs.py streak.py
│   │   │   ├── section_builder.py path_planner.py exam_builder.py
study_planner.py
│   │   │   ├── chat_export_parser.py time_windows.py
│   │   ├── ingestion/
│   │   │   ├── types.py validators.py storage.py cleaner.py chunker.py
pipeline.py
│   │   │   └── parsers/ base.py pdf_parser.py pptx_parser.py registry.py
│   │   ├── ai/
│   │   │   ├── llm.py embeddings.py schemas.py guards.py
prompt_registry.py
│   │   │   ├── prompts/ p1_agent.md p2_grounded_answer.md
p3_chat_summary.md
│   │   │   │             p4_roadmap.md p5_questions.md p6_grading.md
│   │   │   │             p7_flashcards.md p8_plan_overview.md
p9_query_rewrite.md
│   │   │   ├── rag/ fusion.py query_rewriter.py retriever.py
context_builder.py
│   │   │   │         citations.py answerer.py
│   │   │   ├── generators/ question_generator.py flashcard_generator.py
│   │   │   │                roadmap_generator.py chat_summarizer.py
│   │   │   │                answer_grader.py plan_narrator.py
│   │   │   └── agent/ context.py factory.py runner.py events.py
│   │   │       └── tools/ base.py materials_tools.py study_tools.py
│   │   │                   planner_tools.py content_tools.py plan_tools.py
│   │   ├── services/
│   │   │   ├── access_service.py quota_service.py notification_service.py
│   │   │   ├── grading_service.py progress_service.py profile_service.py
│   │   │   ├── event_service.py task_service.py reminder_service.py
stats_service.py
│   │   │   ├── course_service.py material_service.py roadmap_service.py



                                                                              5 / 80
 search_service.py
 │   │   │    ├── quiz_service.py review_service.py flashcard_service.py
 summary_service.py
 │   │   │    ├── study_session_service.py exam_service.py plan_service.py
 │   │   │    └── chat_service.py dashboard_service.py admin_service.py
 │   │   ├── api/
 │   │   │    ├── deps.py sse.py router.py
 │   │   │    └── v1/ health.py me.py courses.py materials.py roadmap.py
 chat.py
 │   │   │             search.py study_sessions.py quizzes.py review.py
 flashcards.py
 │   │   │             exams.py plans.py summaries.py events.py tasks.py
 reminders.py
 │   │   │             notifications.py dashboard.py stats.py admin.py
 internal.py
 │   │   └── jobs/ cron.py reminders.py retention.py
 │   │                 exam_expiry.py ingestion_runner.py
 │   └── tests/ unit/ integration/ api/ ai/ fakes/ factories/
 conftest.py
 └── web/
     ├── package.json next.config.ts tailwind.config.ts tsconfig.json
 .env.example
     └── src/
          ├── middleware.ts
          ├── app/ (routes; full list in §14)
          ├── components/ layout/ dashboard/ chat/ viewer/ study/ review/
          │                exam/ plan/ stats/ planner/ summaries/ admin/
 ui/
          ├── hooks/ lib/ stores/ types/
          └── tests/




3. Shared types (small data containers used across layers)
These are plain data classes (no behavior). They exist so layers can talk to each other
without passing database rows or loose dictionaries.




                                                                                          6 / 80
Type              Fields                            Why it exists

CurrentUser       id , email                        The authenticated person, built
                                                    once from the JWT. Everything
                                                    downstream uses it instead of
                                                    re-reading the token.

CourseAccess      course_id , user_id , role        The result of a membership
                                                    check; carried so services need
                                                    not re-query.

ScoredChunk       chunk , vector_score ,            One search hit with how it was
                  keyword_rank , fused_score        found; used for the relevance
                                                    gate and debugging.

RetrievalResult   chunks: list[ScoredChunk] ,       Output of retrieval; the gate
                  best_similarity , keyword_hits    decides from this without
                                                    calling the LLM.

SourceBundle      labels: dict[str, Chunk] (S1…     The numbered sources shown
                  S8), rendered_text                to the LLM and later used to
                                                    verify citations.

Citation          marker , material_id ,            The one citation shape used by
                  file_name , page_start ,          API, chat, quizzes, and exams.
                  page_end , snippet , viewer_url

GroundedResult    status , answer , citations ,     What ask returns, whether
                  missing_info                      called from the agent or the
                                                    viewer.

GradeOutcome      verdict , score , explanation ,   The single result of grading one
                  matched_points ,                  answer.
                  missing_points , graded_by

SrsState          ease_factor , interval_days ,     The spaced-repetition state of
                  repetitions , due_on              one item (input and output of
                                                    the scheduler).

MasteryUpdate     topic_id , before , after ,       Tells the UI and agent what an
                  attempts , became_weak ,          answer changed.
                  review_scheduled




                                                                                       7 / 80
 Type                 Fields                                 Why it exists

  PathPlan            topic_ids , sections ,                 Output of study-path planning.
                      why_this_order

  PlanDraft           items , overloaded ,                   Output of the study-plan
                      coverage_pct                           algorithm before it is saved.

  ToolResult          ok , data , error ,                    Uniform shape every agent tool
                      entity_created? , citations?           returns, so the runner and UI
                                                             can treat all tools alike.

  AgentEvent          kind ( token , tool_start ,            The internal stream the agent
                      tool_result , citations ,              runner yields; the API layer
                      entity_created , done , error ),       converts it to SSE.
                      payload

  TickReport          reminders_sent , exams_closed ,        What a cron run did, returned
                      imports_purged                         for logging. (Stats are
                                                             counted on request: no
                                                             roll-up job.)




4. Backend plumbing: core/ and db/

4.1 core/config.py
Class Settings (extends Pydantic BaseSettings ). Why it exists: one validated object
holds every environment variable; the app refuses to start if a required one is missing,
instead of failing mysteriously later.


 Function                       Inputs →            Purpose and why here
                                Output

  get_settings()                → Settings          Builds the settings once and caches them.
                                                    A function (not a global) so tests can
                                                    override it.

  Settings.is_production()      → bool              Lets other code switch behavior (hide
                                                     /docs , stricter CORS) without comparing
                                                    strings everywhere. Lives on Settings
                                                    because it reads only settings.




                                                                                                8 / 80
4.2 core/errors.py
Class AppError (base exception) with subclasses NotFound , Forbidden ,
Unauthorized , ValidationFailed , Conflict , RateLimited , QuotaExceeded ,
AIUnavailable , DeadlinePassed . Why: services can say what went wrong without
knowing about HTTP; the API layer decides the status code. Each carries code , message ,
optional details .


 Function                                    Inputs →         Purpose and why here
                                             Output

  register_exception_handlers(app)           FastAPI app      Maps every AppError to {error:
                                             → None           {code,message,details}} with the
                                                              right HTTP status, plus a catch-all
                                                              that logs and returns a safe
                                                              message. Lives here so error shape
                                                              is defined next to the errors.



4.3 core/security.py
Class JWTVerifier . Why it exists: isolates all token logic so the rest of the app only ever
sees a verified CurrentUser .


 Function                      Inputs → Output          Purpose and why here

  verify(token: str)           token →                  Checks signature, expiry, issuer,
                               TokenClaims              audience; raises Unauthorized if
                                                        anything is off. This is the whole point of
                                                        the class.

  _load_signing_keys()         → key set                Fetches and caches the provider's public
                                                        keys; private because callers should not
                                                        care how keys are obtained.


Class TokenClaims (data): sub , email , exp . Why: a typed, minimal view of the token
instead of a raw dictionary.




                                                                                                      9 / 80
4.4 core/clock.py
Class Clock . Why: every "what time is it" goes through one object, so tests can freeze
time (essential for streaks, reminders, and spaced repetition).


 Function               Inputs → Output        Purpose and why here

  now()                 → aware UTC            The single source of "now."
                        datetime

  today_for(tz:         timezone name →        The student's local date, needed for streaks
 str)                   date                   and due dates. Belongs with time, not with
                                               stats.


Class FrozenClock (tests only): Clock with a fixed time and advance(delta) . Why:
makes time-based tests deterministic.


4.5 core/logging.py

 Function / class                  Inputs →          Purpose and why here
                                   Output

  configure_logging(settings)      → None            Sets structured JSON logging and
                                                     Sentry; called once at startup.

  RequestContextMiddleware         request →         Adds a request id and user id to every
                                   response          log line and strips message text from
                                                     logs (privacy rule). Middleware
                                                     because it must wrap every request.




                                                                                          10 / 80
4.6 core/rate_limit.py

 Function                  Inputs →            Purpose and why here
                           Output

 user_key(request)         request → str       Rate-limit key: the user id if logged in, else
                                               the IP. Passed to slowapi so limits are per
                                               person, not per shared university network.

 build_limiter(settings)   → Limiter           Creates the shared limiter with default
                                               limits.



4.7 core/pagination.py

 Function / class            Inputs → Output         Purpose and why here

 encode_cursor(values:       → opaque str            Hides paging internals from clients.
 dict)

 decode_cursor(cursor:       → dict                  Reverses it; raises ValidationFailed
 str)                                                on tampering.

 Page[T]                     items ,                 One generic list envelope used by
                             next_cursor             every paged endpoint.



4.8 db/base.py and db/session.py

 Item                                       Inputs →          Purpose and why here
                                            Output

 Base                                       declarative       Parent of all ORM tables.
                                            base

 UUIDPrimaryKeyMixin , TimestampMixin       mixins            Give every table an id and
                                                               created_at / updated_at
                                                              without repeating them 40
                                                              times.




                                                                                                11 / 80
 Item                                           Inputs →         Purpose and why here
                                                Output

  create_engine_from_settings(settings)         → async          Configures the pool; small
                                                engine           pool sizes for free-tier
                                                                 connection limits. Here
                                                                 because it is the only place
                                                                 that knows the database
                                                                 URL.

  create_session_factory(engine)                → session        Builds sessions; separated
                                                factory          from the engine so tests can
                                                                 use a different one.

  session_scope(factory)                        async            Opens a transaction,
                                                context          commits or rolls back. Used
                                                manager →        by the request dependency
                                                session          and by background jobs, so
                                                                 both behave identically.




5. ORM models ( db/models/ )
What a model is: a Python class that mirrors one database table (SQLAlchemy 2). Models
hold no business logic, only columns and relationships. Why separate files by domain:
each file maps to one block of the spec's schema (§7), so you can find a table by topic
instead of scrolling one giant file. Column lists are exactly those in spec §7; only
relationships and helpers are noted here.


 File              Classes (one per table)             Relationships and notes

  identity.py       Profile , Course ,                    Course.members ↔ CourseMember ↔
                    CourseMember                          Profile . CourseMember has the
                                                       composite key (course, user), which
                                                       is the root of every permission check.




                                                                                                12 / 80
File           Classes (one per table)         Relationships and notes

content.py     Material , Chunk , Topic ,      Material.chunks (cascade delete).
               Section , TopicChunk ,          Chunk.embedding uses the
               Question , Flashcard            Vector(768) column type;
                                               Chunk.tsv is a generated column
                                               (read-only in Python).
                                                Topic.sections . Question.chunk
                                               and Flashcard.chunk link every
                                               generated item to its source.

progress.py    UserSectionProgress ,           StudySession.sections ordered by
               TopicMastery , StudySession ,   position . StudyTime holds active
               StudySessionSection ,           study seconds per (user, course,
               StudyTime                       local date), with partial unique
                                               indexes because course_id can be
                                               null. Built so far: StudyTime.

quiz.py        Quiz , QuizItem , Attempt       Quiz.items ordered by position .
                                               Attempt can point to a quiz item or
                                               an exam item (exactly one is set; a
                                               database CHECK enforces it).

review.py      ReviewItem , ReviewLog          ReviewItem has a CHECK that exactly
                                               one of question_id / flashcard_id
                                               is set, and a unique constraint per
                                               (user, item).

exam.py        Exam , ExamItem                 Exam.items ;
                                               ExamItem.question_snapshot is a
                                               JSON copy so edits to a question
                                               never change a past exam.

plan.py        StudyPlan , StudyPlanItem       StudyPlan.items ordered by date
                                               then position.

planner.py     Event , Task , Reminder ,       Event.user_id is null for course-
               Notification                    wide events ( scope = course ).

groupchat.py   ChatImport , Summary ,          Summary.items ;
               SummaryItem ,                   UserSummaryItemState stores each
               UserSummaryItemState            student's own accept/dismiss
                                               decision.

chat.py        ChatThread , ChatMessage        ChatThread.messages ordered by
                                               time.




                                                                                     13 / 80
 File             Classes (one per table)             Relationships and notes

  ops.py          LLMUsage                            Append-only log; never updated.


db/models/__init__.py imports every model so Alembic and SQLAlchemy see all tables.
Why: a forgotten import means a table silently missing from migrations.


6. Schemas ( schemas/ ): the API's vocabulary
What a schema is: a Pydantic class that describes exactly what JSON enters or leaves the
API. Why separate from models: the database shape and the API shape must evolve
independently (for example, the API must never leak embedding vectors or another user's
ids). Every class below is request or response data only; they contain no methods except
small validators.


 File             Classes                                  Why

  common.py       ErrorBody , PageOut[T] ,                 Shapes reused everywhere
                  CitationOut , IdOut                      (errors, paging, the one citation
                                                           shape).

  me.py           MeOut , MeUpdate , ExportOut             Profile and account endpoints.

  courses.py      CourseCreate , CourseUpdate ,            Course and membership
                  CourseOut , CourseSummaryOut ,           endpoints.
                  JoinRequest , MemberOut ,
                  InviteCodeOut

  materials.py    MaterialOut , MaterialDetailOut ,        Upload status polling and the
                  MaterialStatusOut , PageContentOut ,     slide viewer.
                  OutlineItem

  roadmap.py      TopicOut , SectionOut ,                  Roadmap read and admin edits.
                  PageRangeOut , RoadmapOut ,
                  TopicCreate , TopicUpdate ,
                  RoadmapOrderUpdate ,
                  MyTopicProgress




                                                                                            14 / 80
File         Classes                                 Why

chat.py      ThreadCreate , ThreadOut ,              Chat endpoint and its stream.
             MessageOut , SendMessageRequest ,       Typed event classes make the
             FeedbackRequest , plus SSE payload      frontend's TypeScript types
             classes TokenEvent , ToolStartEvent ,   generate cleanly.
             ToolResultEvent , CitationsEvent ,
             EntityCreatedEvent , DoneEvent ,
             ErrorEvent

search.py    SearchRequest , SearchHitOut ,          Direct search and ask.
             SearchResponse , AskRequest ,
             AskResponse

study.py     StudyStartRequest ,                     Study Partner Mode.
             StudySessionOut , StudySectionOut ,     (Built: the heartbeat is
             StudySessionBriefOut ,                  stats.HeartbeatIn, with an
             SectionCompleteOut ,                    optional study_session_id;
             SessionSummaryOut                       StudySessionBriefOut feeds
                                                     "Continue studying".)

quiz.py      QuizCreateRequest , QuizOut ,           Quiz loop. QuizItemOut
             QuizItemOut , AnswerRequest ,           deliberately omits the correct
             AnswerFeedbackOut , QuizFinishOut ,     answer.
             FlagRequest

review.py    DueListOut , DueItemOut ,               Review and flashcards.
             ReviewAnswerRequest ,
             ReviewResultOut , FlashcardOut ,
             FlashcardGenerateRequest

exam.py      ExamCreateRequest , ExamOut ,           Exam mode.
             ExamItemOut , ExamItemSave ,
             ExamResultOut , ExamHistoryItem

plan.py      PlanCreateRequest , PlanOut ,           Study plan.
             PlanItemOut , PlanItemUpdate ,
             RegenerateRequest

summary.py   ChatImportRequest , ChatImportOut ,     Group chat summary.
             SummaryRequest , SummaryOut ,
             SummaryItemOut , AcceptItemRequest




                                                                                      15 / 80
 File              Classes                                    Why

 planner.py        EventCreate , EventUpdate ,                Events, tasks, reminders,
                   EventOut , TaskCreate , TaskUpdate ,       notifications.
                   TaskOut , ReminderCreate ,
                   ReminderOut , NotificationOut

 stats.py          StatsOverviewOut ,                         Statistics endpoints.
                   ActivityPointOut , StreakOut ,
                   WeakTopicOut

 dashboard.py      DashboardOut , HeaderStripOut ,            The one aggregated home-
                   CourseCardOut                              page payload.

 admin.py          UsageRowOut , FlagRowOut ,                 Admin pages.
                   QuestionAdminUpdate


LLM-facing structured outputs ( ai/schemas.py , kept separate from API schemas
because they describe what the model must return, not what the client sees):


 Class                             Fields                             Used by

 GroundedAnswerLLM                 status , answer ,                   GroundedAnswerer
                                   used_sources , missing_info        (P2)

 ChatSummaryLLM (+                 summary and item lists              ChatSummarizer (P3)
 AnnouncementLLM ,
 ActionItemLLM ,
 DeadlineLLM )

 RoadmapLLM (+                     topics with page ranges             RoadmapGenerator
 TopicDraftLLM )                                                      (P4)

 QuestionBatchLLM (+               typed questions                     QuestionGenerator
 QuestionLLM )                                                        (P5)

 GradeLLM                          verdict, matched/missing            AnswerGrader (P6)
                                   points, explanation, score hint

 FlashcardBatchLLM (+              cards                               FlashcardGenerator
 FlashcardLLM )                                                       (P7)

 RewriteLLM                        standalone_question                 QueryRewriter (P9)




                                                                                             16 / 80
7. Repositories ( repositories/ ): the only place with SQL
Why repositories exist: one class per table group owns every query for that group.
Services say what they need ("due review items for this user"), repositories know how to
get it. This keeps SQL out of business logic and makes the privacy rule enforceable in one
spot. Every repository receives the request's database session in its constructor.


7.1 base.py — BaseRepository

 Function                  Inputs → Output           Purpose and why here

  __init__(session)        session → None            Stores the session. All repositories inherit
                                                     it so none opens its own connection.

  _one_or_none(query)      query → row or            Shared helper for "fetch one"; avoids
                           None                      repeating result handling.

  _require(row, what)      row or None, label →      Raises NotFound if missing so services
                           row                       never write if x is None repeatedly.



7.2 course_repo.py — CourseRepository
Owns courses and membership: the data that every permission check depends on.


 Function                                   Inputs → Output            Purpose and why here

  create(name, code?, term?,                → Course                   Inserts a course with a
 color?, created_by)                                                   fresh invite code.

  get(course_id)                            → Course or None           Basic fetch.

  get_by_invite_code(code)                  → Course or None           Used when joining; lives
                                                                       here because the code is
                                                                       a course attribute.

  list_for_user(user_id)                    → list[(Course,            One join query for "my
                                            role)]                     courses" instead of N
                                                                       lookups.

  add_member(course_id, user_id,            → CourseMember             Membership write,
 role)                                                                 idempotent (joining
                                                                       twice does nothing).




                                                                                                    17 / 80
 Function                               Inputs → Output          Purpose and why here

  get_membership(course_id,             → CourseMember or        The query behind
 user_id)                               None                     AccessService .

  list_members(course_id)               → list[(Profile,         Admin members page.
                                        role, joined_at)]

  remove_member(course_id,              → None                   Removal and leaving
 user_id)                                                        share the same delete.

  update(course_id, fields: dict)       → Course                 Partial update.

  rotate_invite_code(course_id)         → str                    Generates and stores a
                                                                 new random code; here
                                                                 because uniqueness is
                                                                 checked against the
                                                                 table.



7.3 account_repo.py — AccountRepository
Owns whole-account operations that touch many personal tables. Why separate: "export
everything" and "delete everything" must know every personal table, and keeping that list
in one class prevents forgetting one.


 Function                                   Inputs →         Purpose and why here
                                            Output

  get_profile(user_id)                      → Profile or     Profile lookup.
                                            None

  upsert_profile(user_id,                   → Profile        Creates the profile on first
 display_name_default)                                       login, otherwise returns it.

  update_profile(user_id, fields)           → Profile        Settings changes.

  export_all(user_id)                       → dict           Collects every personal table
                                                             for the data export.

  solo_course_ids(user_id)                  → list[UUID]     Courses no one else is in:
                                                             they go with the account.

  stored_files(user_id, course_ids)         → list[str]      Storage paths to delete (old
                                                             exams, those courses' slides).

  delete_personal_data(user_id,             → None           Deletes those courses and the
 course_ids)                                                 profile; the database cascades
                                                             every personal table; keeps
                                                             shared content.




                                                                                            18 / 80
7.4 material_repo.py — MaterialRepository

 Function                               Inputs → Output       Purpose and why here

 create(course_id, uploaded_by,         → Material            Inserts the upload record.
 file_name, storage_path, mime,
 size, sha256, kind)

 get(material_id)                       → Material or         Fetch (excludes soft-
                                        None                  deleted).

 find_by_hash(course_id, sha256)        → Material or         Duplicate-upload
                                        None                  detection.

 list_for_course(course_id,             →                     Materials tab.
 status?)                                list[Material]

 set_status(material_id, status,        → None                Ingestion progress
 step_progress?, error?)                                      reporting; one narrow
                                                              method so the pipeline
                                                              cannot corrupt other fields.

 set_page_count(material_id, n)         → None                Stored after parsing.

 soft_delete(material_id)               → None                Marks deleted; real cleanup
                                                              is done by the service.

 list_stuck(older_than)                 →                     Finds jobs interrupted by a
                                         list[Material]       restart so they can resume.



7.5 chunk_repo.py — ChunkRepository
Owns searchable content. Why its own class: it holds the two most performance-sensitive
queries in the app.


 Function                                   Inputs → Output           Purpose and why
                                                                      here

 existing_hashes(material_id)               → dict[chunk_index,       Lets re-indexing
                                            hash]                     skip unchanged
                                                                      chunks.




                                                                                           19 / 80
Function                                Inputs → Output   Purpose and why
                                                          here

bulk_upsert(chunks: list[ChunkRow])     → None            Writes chunks in
                                                          batches;
                                                          idempotent so a
                                                          restarted job
                                                          creates no
                                                          duplicates.

set_embeddings(pairs: list[(chunk_id,   → None            Stores vectors
vector, model)])                                          separately from
                                                          text so embedding
                                                          can be retried
                                                          alone.

list_missing_embeddings(material_id,    → list[Chunk]     Feeds the
limit)                                                    embedding step;
                                                          makes it
                                                          resumable.

delete_for_material(material_id)        → None            Cleanup on delete
                                                          or full reindex.

vector_search(course_ids,               → list[(Chunk,    The meaning-
query_vector, top_k, material_id?,      similarity)]      based half of
topic_id?)                                                search; always
                                                          filtered by course.

keyword_search(course_ids,              → list[(Chunk,    The full-text half.
query_text, top_k, material_id?,        rank)]
topic_id?)

get_many(chunk_ids, course_ids)         → list[Chunk]     Fetches chunks for
                                                          citations, verifying
                                                          course access in
                                                          the same query.

get_page(material_id, page)             → list[Chunk]     Viewer text for
                                                          one page.




                                                                                20 / 80
 Function                                Inputs → Output          Purpose and why
                                                                  here

 outline(material_id)                    → list[(page,            Table of contents
                                         title)]                  for the viewer and
                                                                  the roadmap
                                                                  prompt.

 topics_for_chunks(chunk_ids)            → dict[chunk_id,         Maps search hits
                                         list[topic_id]]          to topics (used by
                                                                  study-path
                                                                  resolution).



7.6 topic_repo.py — TopicRepository

 Function                            Inputs → Output        Purpose and why here

 list_with_sections(course_id)       → list[Topic]          Whole roadmap in one
                                     (sections loaded)      query.

 get(topic_id) /                     → row or None          Basic fetch.
 get_section(section_id)

 replace_unedited(course_id,         → None                 Atomically swaps LLM-
 topics, sections, links)                                   generated topics while
                                                            keeping admin-edited
                                                            ones.

 create(course_id, fields) /         → Topic / None         Admin edits.
 update(topic_id, fields) /
 delete(topic_id)

 set_order(course_id, ordered_ids)   → None                 Re-numbers
                                                            order_index .

 link_chunks(topic_id,               → None                 Maintains
 chunk_ids_in_order)                                        topic_chunks .

 rebuild_sections(topic_id,          → list[Section]        Replaces a topic's
 drafts)                                                    sections after pages
                                                            change.




                                                                                       21 / 80
Function                    Inputs → Output   Purpose and why here

count_sections(course_id)   → int             Denominator for
                                              progress %.




                                                                     22 / 80
7.7 question_repo.py — QuestionRepository

 Function                               Inputs → Output   Purpose and why here

 get(question_id)                       → Question or     Fetch one.
                                        None

 insert_many(drafts)                    →                 Stores generated
                                        list[Question]    questions.

 candidates_for_section(section_id,     →                 Ranks the shared
 user_id, limit)                        list[Question]    bank for this student:
                                                          previously wrong first,
                                                          then due, then unseen
                                                          (it joins personal
                                                          attempts, hence takes
                                                           user_id ).

 count_active_for_section(section_id)   → int             Tells the service
                                                          whether to generate
                                                          more.

 existing_texts(section_id)             → list[str]       Passed to the
                                                          generator to avoid
                                                          duplicates.

 sample_for_exam(course_id,             →                 Picks exam questions
 topic_counts, user_id, mix)            list[Question]    per topic, preferring
                                                          unseen ones.

 increment_flag(question_id)            → int             Counts flags; the
                                                          service decides when
                                                          to hide.

 set_status(question_id, status)        → None            Hide, retire, or restore.

 list_flagged(course_id)                →                 Admin review queue.
                                        list[Question]




                                                                                  23 / 80
7.8 flashcard_repo.py — FlashcardRepository

 Function                            Inputs → Output            Purpose and why here

 insert_many(drafts)                 → list[Flashcard]          Stores generated
                                                                cards.

 list_for_course(course_id,          → list[(Flashcard,         Deck listing with the
 user_id, topic_id?,                 learned: bool)]            student's own learned
 material_id?)                                                  state joined in.

 existing_fronts(course_id,          → list[str]                Duplicate avoidance.
 topic_id?)

 get(card_id)                        → Flashcard or None        Fetch one.

 increment_flag(card_id) /           → int / None               Same flag mechanics
 set_status(card_id, status)                                    as questions.



7.9 progress_repo.py — ProgressRepository
Owns per-student progress and mastery. Why its own class: progress screens, weak-topic
detection, and the session engine all read these tables.


 Function                            Inputs → Output               Purpose and why
                                                                   here

 get_topic_mastery(user_id,          → TopicMastery or None        Read for the
 topic_id)                                                         update rule.

 save_topic_mastery(row)             → None                        Upsert after each
                                                                   answer.

 list_topic_mastery(user_id,         → list[TopicMastery]          Roadmap and
 course_id)                                                        dashboard.

 weak_topics(user_id, course_id,     → list[(Topic,                Applies the weak
 limit)                              TopicMastery)]                rule's SQL form and
                                                                   sorts worst first.

 get_section_progress(user_id,       → row or None                 Read one.
 section_id)




                                                                                        24 / 80
 Function                            Inputs → Output               Purpose and why
                                                                   here

 save_section_progress(row)          → None                        Upsert
                                                                   read/completed
                                                                   state and best
                                                                   score.

 list_section_progress(user_id,      →                             Numerator for
 course_id)                          list[UserSectionProgress]     progress %.



7.10 study_session_repo.py — StudySessionRepository

(Built, smaller: create, get, sections, list_open, abandon_open (a new session in the
same course ends the open one), add_active_seconds (open sessions only, at most a day),
course_name and flush. The state and section changes are made on the loaded rows by
StudySessionService, inside the request's one transaction, so no set_state,
set_section_status or finish.)

 Function                                     Inputs → Output      Purpose and why
                                                                   here

 create(session_row, section_rows)            → StudySession       Stores a new path
                                                                   together with its
                                                                   sections.

 get(session_id, user_id)                     → StudySession or    Fetch (user-
                                              None                 scoped).

 list_open(user_id)                           →                    Resume list.
                                              list[StudySession]

 set_state(session_id, state, position)       → None               Moves the state
                                                                   machine; narrow
                                                                   on purpose.

 set_section_status(session_section_id,       → None               Updates one step.
 status, quiz_id?, score?)

 add_active_seconds(session_id,               → None               Heartbeat
 seconds)                                                          accumulation.

 finish(session_id, summary)                  → None               Writes ended_at
                                                                   and summary.



7.11 quiz_repo.py and attempt_repo.py
QuizRepository (owns "a set of questions served to one student")




                                                                                     25 / 80
 Function                              Inputs → Output      Purpose and why here

 create(quiz_row, question_ids)        → Quiz               Creates the quiz and its
                                                            ordered items.

 get(quiz_id, user_id)                 → Quiz or None       User-scoped fetch.

 get_item(quiz_id, item_id,            → QuizItem or        Needed to grade the right
 user_id)                              None                 question.

 mark_item_answered(item_id)           → None               Prevents answering twice.

 finish(quiz_id, score)                → None               Closes the quiz.


AttemptRepository (owns the answer history, the raw material for mastery and stats.
Why separate from quizzes: attempts also come from exams and reviews.)


 Function                                 Inputs → Output      Purpose and why here

 add(attempt_row)                         → Attempt            Stores one graded answer.

 recent_for_topic(user_id, topic_id,      →                    Feeds the "last 5" part of
 n)                                        list[Attempt]       the weak rule.

 seen_question_ids(user_id,               → set[uuid]          Helps choose unseen
 question_ids)                                                 questions.

 accuracy_summary(user_id, course_id,     → dict               Statistics overview.
 from, to)



7.12 review_repo.py — ReviewRepository

 Function                               Inputs → Output          Purpose and why here

 get(review_item_id, user_id)           → ReviewItem or          User-scoped fetch.
                                        None

 get_for_question(user_id,              → ReviewItem or          Finds existing state
 question_id) /                         None                     before scheduling.
 get_for_flashcard(user_id,
 card_id)




                                                                                            26 / 80
 Function                             Inputs → Output         Purpose and why here

 save(item)                           → ReviewItem            Insert or update the
                                                              scheduler state.

 due_items(user_id, course_id?,       →                       Queue: oldest overdue
 now, limit)                          list[ReviewItem]        first, capped.

 count_due(user_id, now,              → int                   Dashboard badge.
 course_id?)

 count_new_today(user_id,             → int                   Enforces the 30-new-
 local_date)                                                  items cap.

 add_log(log_row)                     → None                  History for statistics.



7.13 exam_repo.py — ExamRepository

 Function                             Inputs →          Purpose and why here
                                      Output

 create(exam_row, item_rows)          → Exam            Stores the exam with
                                                        question snapshots.

 get(exam_id, user_id)                → Exam or         User-scoped fetch with items.
                                      None

 get_active_for_user(user_id,         → Exam or         Used by the exam lockdown.
 course_id?)                          None

 save_answer(item_id, answer_text?,   → None            Autosave.
 selected_index?, flagged?)

 set_status(exam_id, status,          → None            Moves exam state.
 submitted_at?)

 save_grades(grades: list[(item_id,   → None            Writes results in one
 verdict, score, explanation)],                         transaction.
 totals)

 list_for_user(user_id, course_id?)   →                 History.
                                       list[Exam]




                                                                                        27 / 80
 Function                                Inputs →          Purpose and why here
                                         Output

 list_overdue(now)                       →                 For auto-submit by cron
                                             list[Exam]    (system-level, not user-
                                                           scoped).



7.14 plan_repo.py — PlanRepository

 Function                               Inputs → Output       Purpose and why here

 archive_active(user_id, course_id)     → None                Ensures one active plan.

 create(plan_row, item_rows)            → StudyPlan           Saves a generated plan.

 get_active(user_id, course_id?)        → StudyPlan or        Read with items.
                                        None

 update_item(item_id, user_id,          → StudyPlanItem       Tick-off and date shifts.
 fields)

 replace_future_items(plan_id,          → None                Regeneration keeps past
 from_date, item_rows)                                        and completed items.

 delete(plan_id, user_id)               → None                Removal.



7.15 Planner repositories

 Class (file)                    Functions                         Why this class

 EventRepository                 list_visible(user_id,             Events mix personal
 ( event_repo.py )               course_ids, from?, to?,           and course-wide
                                 type?, status?) →                 rows; one class owns
                                 list[Event] ; get(event_id) ;     that visibility query
                                 create(fields) ;                  so it is never written
                                 update(event_id, fields) ;        twice.
                                 set_done(event_id, done) ;
                                 delete(event_id) ;
                                 upcoming(user_id,
                                 course_ids, limit) →
                                 list[Event]




                                                                                            28 / 80
 Class (file)                     Functions                       Why this class

 TaskRepository                   list(user_id, status?,          Plain personal CRUD.
 ( task_repo.py )                 course_id?, due_before?) ;
                                  get(task_id, user_id) ;
                                  create(fields) ;
                                  update(task_id, user_id,
                                  fields) ; delete(task_id,
                                  user_id)

 ReminderRepository               list(user_id, status?) ;         due_pending is
 ( reminder_repo.py )             create(fields) ;                system-wide (used by
                                  delete(reminder_id,             cron), so it is not
                                  user_id) ; due_pending(now,     user-scoped; kept in
                                  limit) → list[Reminder] ;       this class because it
                                  mark_sent(reminder_id,          is about reminder
                                  sent_at)                        state.

 NotificationRepository           add(user_id, type, title,       Bell data.
 ( notification_repo.py )         body, link) ; list(user_id,
                                  unread?, limit) ;
                                  mark_read(id, user_id) ;
                                  mark_all_read(user_id) ;
                                  count_unread(user_id)



7.16 summary_repo.py — SummaryRepository

 Function                              Inputs → Output          Purpose and why here

 save_import(course_id,                → ChatImport             Stores raw text with
 imported_by, source, raw_text,                                 expires_at (30 days).
 stats)

 get_import(import_id,                 → row or None / None     Import lifecycle.
 course_id) /
 delete_import(import_id)

 latest_import(course_id)              → ChatImport or None     Default input for
                                                                generation.

 purge_expired(now)                    → int                    Retention rule; returns
                                                                how many were deleted.




                                                                                         29 / 80
 Function                             Inputs → Output            Purpose and why here

 find_summary(course_id,              → Summary or None          Reuse a class-wide
 range_from, range_to)                                           summary instead of
                                                                 paying again.

 save_summary(summary_row,            → Summary                  Stores summary with its
 item_rows)                                                      items.

 latest_summary(course_id, days)      → rows                     History and the
 / list_summaries(course_id,                                     dashboard panel.
 limit, cursor)

 get_item(item_id)                    → SummaryItem or           For accept/dismiss.
                                      None

 set_item_state(user_id, item_id,     → None                     Per-student decision.
 state, event_id?, task_id?)

 items_with_state(summary_id,         → list[(SummaryItem,       Shows each student her
 user_id)                             state)]                    own accept/dismiss
                                                                 state.



7.17 chat_repo.py — ChatRepository

 Function                                Inputs → Output           Purpose and why here

 create_thread(user_id, course_id?,      → ChatThread              New thread.
 title?)

 list_threads(user_id, course_id?)       → list[ChatThread]        Thread selector.

 get_thread(thread_id, user_id)          → ChatThread or           User-scoped fetch.
                                         None

 add_message(thread_id, role,            → ChatMessage             One writer for every
 content, tool_fields?, citations?,                                message type.
 entities?, usage?)

 list_messages(thread_id, user_id,       →                         UI history.
 before?, limit)                             list[ChatMessage]

 recent_for_context(thread_id, n)        →                         The last N messages
                                             list[ChatMessage]     the agent sees.




                                                                                          30 / 80
 Function                               Inputs → Output     Purpose and why here

 set_rolling_summary(thread_id,         → None              Stores the
 text)                                                      compressed older
                                                            history.

 set_feedback(message_id, user_id,      → None              Thumbs up/down.
 value)

 delete_thread(thread_id, user_id)      → None              Removal.



7.18 stats_repo.py — StatsRepository

 Function                               Inputs → Output     Purpose and why here

 A Span is (timezone, first day or      Every "by day" query groups by the student's
 none, last day, course or none).       local date: date(timezone(tz, column)).

 add_seconds(user_id, course_id?,       → None              One upsert per heartbeat;
 local_date, seconds, beat_at)                              capped at a full day.

 last_beat_at(user_id)                  → datetime | None   Caps a beat at the time
                                                            since the last one.

 first_timed_day(user_id)               → date | None       Days before it keep the
                                                            older streak rule.

 seconds_by_day / quizzes_by_day /      → dict[date, int]   Counted straight from
 exams_by_day / reviews_by_day /                            the tables that record
 tutor_by_day(user_id, span)                                the work: no copies to
                                                            keep in step.

 answers_by_day(user_id, span)          → dict[date,        Questions and summed
                                        (count, score)]     score (half-right = 0.5).

 answers_by_type(user_id, span)         → dict[type,        Accuracy by question
                                        (count, score)]     type.

 misses_since(user_id, course_id?,      → list[(material,   Recent mistakes, matched
 since)                                 page)]              to topics by page.



7.19 usage_repo.py — UsageRepository

 Function                                     Inputs →       Purpose and why
                                              Output         here

 record(user_id, course_id?, feature,         → None         Append one usage
 model, prompt_version, in_tokens,                           row.
 out_tokens, cost, latency_ms)




                                                                                  31 / 80
 Function                                          Inputs →           Purpose and why
                                                   Output             here

  count_since(user_id, feature, since)             → int              Quota checks.

  usage_by_user(course_id, from, to)               → list[dict]       Admin usage table.

(Built: record, and usage_by_user summed per person, feature and model with the person's
name. count_since is not built: the daily limits count each feature's own rows, see
UsageService.)




8. Domain logic ( domain/ ): pure rules, no I/O
Why this layer exists: the rules that define your product (how a score is computed, when
a topic is weak, when a card is due) must be exactly right and easy to test. Pure functions
(same inputs always give the same output, no database, no clock, no network) are the
easiest code to test and to explain. Services fetch data, call these functions, and save the
result.




                                                                                           32 / 80
8.1 scoring.py

 Function                               Inputs → Output            Purpose and why here

 is_blank_answer(text)                  str → bool                 True for empty text or
                                                                   phrases like "I don't know";
                                                                   lets grading skip the LLM.
                                                                   Pure text rule, so it lives
                                                                   with scoring.

 score_choice(selected_index,           ints → (verdict,           Grades multiple-
 correct_index)                         score)                     choice/true-false by
                                                                   comparison.

 verdict_to_score(verdict,              verdict, float →           Spec §5.6 table: correct =
 score_hint?)                           float                      1.0, partial = hint clamped
                                                                   to 0.25–0.75 (default 0.5),
                                                                   wrong = 0. Keeps the LLM
                                                                   from setting arbitrary
                                                                   numbers.

 quiz_score(scores)                     list[float] →              Average for a section quiz
                                        float                      or exam part.

 is_mastered(section_score)             float → bool               The 0.70 "mastered"
                                                                   threshold, defined once.



8.2 mastery.py

 Function                                  Inputs → Output              Purpose and why here

 update_mastery(old, score, attempts)      float or None ,              Exponential moving
                                           float , int →                average with factor
                                           float                        0.3; first answer sets
                                                                        the value.

 update_recent_errors(recent_flags,        list of last results,        Maintains the "last 5
 verdict)                                  verdict →                    attempts" window
                                           list[bool]                   used by the weak rule.




                                                                                                  33 / 80
 Function                                  Inputs → Output          Purpose and why here

 is_weak(mastery, attempts,                → bool                   The weak-topic rule
 recent_error_count)                                                (below 0.60 with 3+
                                                                    attempts, or 2+ errors
                                                                    in last 5). One
                                                                    definition used by
                                                                    stats, dashboard, and
                                                                    agent.

 rank_weak(rows)                           list of (topic,          Orders worst first.
                                           mastery, errors) →
                                           sorted list



8.3 progress.py

 Function                                   Inputs → Output             Purpose and why
                                                                        here

 topic_progress(completed_sections,         ints → float                Topic coverage 0–
 total_sections)                                                        1.

 topic_status(completed, total,             → not_started or            Derives the status
 any_read)                                  in_progress or              label from counts.
                                            completed

 course_progress(completed_sections,        ints → float                The progress ring
 total_sections)                                                        value.

 course_mastery(topic_mastery,              dicts → float               Weighted average
 section_counts)                                                        mastery across
                                                                        topics.



8.4 srs.py (spaced repetition, SM-2)

 Function                              Inputs → Output          Purpose and why here

 new_state(today)                      date → SrsState          Starting state (ease 2.5,
                                                                interval 0).




                                                                                             34 / 80
 Function                           Inputs → Output         Purpose and why here

 quality_from_verdict(verdict)      → int                   wrong = 1, partial = 3,
                                                            correct = 4.

 next_state(state, quality,         SrsState , int ,        The SM-2 step: reset
 today)                             date → SrsState         below 3, intervals 1 → 6 → ×
                                                            ease, ease update,
                                                            minimum 1.3. The most
                                                            test-worthy function in
                                                            the app.

 cap_queue(items, today,            → list                  Orders oldest-overdue
 max_due=50)                                                first and trims to the cap.

 can_add_new(new_today_count,       → bool                  Enforces the daily new-
 cap=30)                                                    item cap.



8.5 streak.py

 Function                                Inputs → Output               Purpose and
                                                                       why here

 is_qualifying_day(minutes,              → bool                        The three-way
 section_quizzes, reviews_done)                                        qualifying rule
                                                                       (10 minutes, 1
                                                                       quiz section, 10
                                                                       reviews).

 compute_streak(qualifying_dates_desc,   list of dates, date →         Counts
 today)                                     StreakInfo(current,        consecutive
                                         today_done)                   days, allowing
                                                                       today to still be
                                                                       open.

 longest_streak(qualifying_dates)        → int                         For the stats
                                                                       page.




                                                                                           35 / 80
8.6 section_builder.py

 Function                            Inputs → Output               Purpose and why
                                                                   here

 split_into_sections(pages,          ordered pages with word       Groups consecutive
 min_slides=3, max_slides=8,         counts →                      slides into study
 target_minutes=10)                  list[SectionDraft]            sections; pure
                                                                   grouping logic so
                                                                   ingestion and admin
                                                                   edits share it.

 title_for_section(pages)            → str                         Chooses a readable
                                                                   section title from
                                                                   slide titles.



8.7 path_planner.py

 Function                                Inputs →       Purpose and why here
                                         Output

 build_study_path(topics,                → PathPlan     Implements spec §5.4: follow
 mastery_by_topic,                                      roadmap order, skip mastered
 completed_topics, start_topic_id,                      topics, insert at most one weak
 restudy)                                               prerequisite, return sections in
                                                        order.

 explain_order(plan, topic_names)        → str          Builds the human "why this
                                                        order" sentence from the plan
                                                        (no LLM needed).



8.8 exam_builder.py

 Function                                 Inputs → Output      Purpose and why here

 allocate_per_topic(topic_weights,        → dict[topic_id,     Proportional allocation
 total)                                   int]                 with rounding fixed so
                                                               the sum equals the
                                                               requested count.




                                                                                           36 / 80
 Function                                Inputs → Output         Purpose and why here

 type_mix(total)                         → dict[type,            50% multiple-choice,
                                         int]                    40% short, 10%
                                                                 true/false.

 difficulty_mix(total)                   → dict[level,           30/50/20 split.
                                         int]

 max_score(items)                        → float                 Total points.



8.9 study_planner.py

 Function                                 Inputs →           Purpose and why here
                                          Output

 build_plan(today, exam_date,             → PlanDraft        Orchestrates the seven
 minutes_by_weekday, topics, mastery)                        steps of spec §5.6.

 reserve_final_days(exam_date, days)      → reserved         Mock exam and light-review
                                          dates              days.

 planned_minutes(est_minutes,             → int              Minutes × (1 + (0.8 −
 mastery)                                                    mastery)).

 allocate_learn_items(days,               → items            Greedy placement under
 topics_with_minutes)                                        each day's capacity.

 add_review_blocks(items, exam_date)      → items            Adds +1, +3, +7 day reviews
                                                             before the exam.

 coverage_pct(items, topics)              → float            Used to flag an overloaded
                                                             plan.



8.10 chat_export_parser.py

 Function                       Inputs → Output                   Purpose and why here

 detect_format(text)            → whatsapp_ios ,                  Chooses the parser;
                                whatsapp_android ,                WhatsApp formats
                                telegram_text , or unknown        differ by phone and
                                                                  locale.



                                                                                           37 / 80
 Function                        Inputs → Output                   Purpose and why here

  parse_messages(text, fmt,      → list[ChatMessage(time,          Handles timestamps,
 tz)                             author, text)]                    multi-line messages,
                                                                   system lines; supports
                                                                   Arabic digits.

  filter_window(messages,        → list                            Keeps the requested 1–
 start, end)                                                       3 days.

  group_by_day(messages,         → dict[date, list]                Enables the per-day
 tz)                                                               "map" summarization.

  redact_contacts(text)          → str                             Strips phone numbers
                                                                   and emails before
                                                                   anything is sent to the
                                                                   LLM.



8.11 time_windows.py

 Function                     Inputs → Output         Purpose and why here

  last_n_days(now, n,         → (start_utc,           Local-midnight-aligned window for
 tz)                          end_utc)                summaries.

  to_local_date(dt, tz)       → date                  Student-local date used for activity
                                                      and streaks.

  due_label(due_at, now,      → str                   Server-side countdown label used in
 tz)                                                  notifications and the agent ("in 3
                                                      days").




9. Ingestion ( ingestion/ )
Why a separate package: turning a file into chunks is a self-contained pipeline with its
own dependencies (PyMuPDF, python-pptx). Keeping it apart from ai/ and services/
lets you test it with sample files and no database.




                                                                                             38 / 80
9.1 types.py (data containers)

 Class              Fields                                  Why

  ParsedPage        page_number , title , text ,            Parser output, independent
                    source_kind , has_images ,              of file type.
                    word_count

  ParsedDocument    pages , page_count , metadata           What cleaner and chunker
                                                            receive.

  ChunkingConfig    min_words , max_tokens ,                Tunable values in one object.
                    overlap_tokens

  ChunkDraft        chunk_index , page_start ,              A chunk before it is saved.
                    page_end , title , section_title ,
                    text , embedding_text ,
                    source_kind , token_count ,
                    content_hash , needs_ocr



9.2 validators.py — FileValidator
Why: file safety checks must happen before any parsing and be testable alone.


 Function                            Inputs →        Purpose and why here
                                     Output

  validate(filename, content,        → detected      Checks size, extension, and magic
 max_bytes)                          mime            bytes; raises ValidationFailed
                                                     otherwise.

  sha256(content)                    → str           Duplicate detection key.

  safe_filename(name)                → str           Removes path tricks and odd
                                                     characters before storage.



9.3 storage.py — StorageClient
Why: one wrapper around Supabase Storage so no other code knows where files live.




                                                                                            39 / 80
 Function                            Inputs → Output        Purpose and why here

 upload(path, content, mime)         → str storage          Saves a file to the private
                                     path                   bucket.

 download(path)                      → bytes                Used by the ingestion
                                                            pipeline.

 signed_url(path,                    → str                  Short-lived link for the viewer.
 ttl_seconds=900)

 delete(path)                        → None                 Cleanup.



9.4 parsers/ — turning files into ParsedDocument

 Class (file)            Functions                              Why

 DocumentParser           supports(mime) → bool ;               Defines the contract so
 ( base.py , abstract)    parse(content: bytes,                 new formats (DOCX later)
                         file_name) → ParsedDocument            plug in without touching
                                                                the pipeline.

 PdfParser                parse(...) ; _page_text(page)         Everything PDF-specific
 ( pdf_parser.py )       → str (blocks in reading order);       stays here.
                          _page_title(page) → str
                         (largest-font line);
                          _has_images(page) → bool

 PptxParser               parse(...) ;                          Everything PowerPoint-
 ( pptx_parser.py )       _slide_title(slide) ;                 specific; notes become
                          _slide_body(slide) (text              separate ParsedPage
                         frames and tables);                    entries of kind notes
                          _slide_notes(slide) → notes           attached to the same slide
                         page marked notes                      number.

 ParserRegistry           get_parser(mime, file_name)           Picks the right parser; the
 ( registry.py )         → DocumentParser                       single place that lists
                                                                supported formats.




                                                                                              40 / 80
9.5 cleaner.py — TextCleaner

 Function                             Inputs → Output          Purpose and why here

 clean(doc)                           ParsedDocument →         Runs all steps below in
                                      ParsedDocument           order.

 normalize(text)                      → str                    NFKC normalization,
                                                               whitespace collapse,
                                                               keeps Arabic diacritics.

 find_repeated_lines(pages,           → set[str]               Detects headers and
 threshold=0.6)                                                footers that appear on
                                                               most pages.

 strip_lines(text, lines)             → str                    Removes them.



9.6 chunker.py — Chunker

 Function                     Inputs → Output       Purpose and why here

 build_chunks(doc,            →                     Main entry: merge short slides, split
 course_name, file_name,      list[ChunkDraft]      long pages, attach headers and
 config)                                            hashes.

 _merge_short(pages,          → grouped pages       Title and divider slides join the next
 min_words)                                         slide.

 _split_long(page,            → list of texts       Uses
 config)                                            RecursiveCharacterTextSplitter
                                                    for oversized pages; keeps the page
                                                    number.

 _embedding_text(course,      → str                 Builds the context header text that is
 file, page, title, text)                           embedded.

 estimate_tokens(text)        → int                 Cheap token estimate (no provider
                                                    call).

 content_hash(text)           → str                 Detects unchanged chunks on re-
                                                    index.




                                                                                             41 / 80
9.7 pipeline.py — IngestionPipeline
Why it exists: it is the conductor. Each step is simple, but the order, status updates, and
resumability are the hard part, so one class owns them.


 Function                         Inputs → Output       Purpose and why here

  run(material_id)                → None                Runs all steps; on exception sets
                                                        status failed with a message.

  _step_parse(material)           →                     Download, parse, clean.
                                   ParsedDocument

  _step_chunk(material,           → None                Chunk and upsert rows (idempotent).
 doc)

  _step_embed(material)           → None                Embeds only chunks missing vectors,
                                                        in batches; resumable.

  _step_roadmap(material)         → None                Asks RoadmapService to
                                                        (re)generate topics and sections.

  resume_stuck()                  → int                 Restarts interrupted materials on app
                                                        startup.




10. AI layer ( ai/ )

10.1 llm.py — LLMClient
Why it exists: it is the only door to a language model. Every call goes through it so retries,
structured output, token counting, and usage logging are done once.


 Function                                 Inputs → Output        Purpose and why here

  chat_model(role)                        "chat" or "bulk"       Gives the agent its model;
                                          → LangChain chat       role chooses the configured
                                          model                  model name.




                                                                                                 42 / 80
 Function                             Inputs → Output     Purpose and why here

 generate_structured(role,            → instance of       Calls the model with
 schema, messages, feature,           schema              structured output, validates
 user_id?, course_id?,                                    with Pydantic, retries once
 prompt_version)                                          on invalid output, logs usage.
                                                          The workhorse for P2–P9.

 generate_text(role, messages,        → str               Plain text variant (rarely
 feature, ...)                                            needed).

 _with_retries(call)                  → result            Backoff via tenacity on
                                                          rate limits and timeouts;
                                                          raises AIUnavailable after
                                                          the limit.

 _record_usage(...)                   → None              Writes to llm_usage
                                                          through UsageRepository .

(Built: generate_structured and stream_structured take feature and course_id as keywords.
Who asked is not a parameter: the sign-in check notes the student once per request
(core/asker.py), and the background work the request starts sees the same student, so
dozens of functions don't carry a user_id only for the log; work nobody asked for, such
as catching up after a restart, has none. _record_usage hands each attempt to UsageLog
(ai/usage.py), which writes it in its own short transaction on a small pool of its own,
so busy requests can't hold every connection while their calls wait to be logged.
MeteredEmbedder logs embeddings as "embed", with tokens estimated at 4 characters each.)



10.2 embeddings.py — Embedder

 Function                    Inputs → Output            Purpose and why here

 embed_documents(texts)       list[str] →               Batched (about 50) with
                              list[list[float]]         document mode; checks the
                                                        returned dimension equals 768.

 embed_query(text)            str → list[float]         Query mode (different from
                                                        document mode for retrieval
                                                        models).

 model_name (property)       → str                      Stored per chunk to make
                                                        model changes safe.



10.3 prompt_registry.py

 Class / function                    Inputs → Output      Purpose and why here

 PromptTemplate (data)               name , version ,     A loaded prompt file.
                                     system , user




                                                                                       43 / 80
 Class / function                   Inputs → Output         Purpose and why here

 PromptRegistry.get(name)           → PromptTemplate        Loads from
                                                            ai/prompts/*.md (front-
                                                            matter holds the version)
                                                            and caches.

 PromptRegistry.render(name,        → (messages,            Fills placeholders and
 **vars)                            version)                returns chat messages plus
                                                            the version to log. Missing
                                                            variables raise an error
                                                            instead of sending a broken
                                                            prompt.



10.4 guards.py — safety helpers
Why: every defense from spec §5.3.3 is a small pure function; collecting them makes them
auditable.


 Function                           Inputs → Output                      Purpose and
                                                                         why here

 wrap_untrusted(label, text)        → str                                Wraps text in
                                                                         <<<LABEL ...
                                                                         LABEL>>> after
                                                                         neutralizing any
                                                                         delimiter-like
                                                                         text inside it.

 neutralize_delimiters(text)        → str                                Prevents text
                                                                         from "closing"
                                                                         the data block
                                                                         early.

 verify_markers(answer,             →                                    Removes
 used_sources, bundle)              VerifiedAnswer(valid_markers,        unknown
                                    cleaned_answer, ok)                  markers and
                                                                         decides
                                                                         whether any
                                                                         valid citation
                                                                         remains.




                                                                                          44 / 80
 Function                        Inputs → Output                    Purpose and
                                                                    why here

 clamp_text(text, max_chars)     → str                              Limits user-
                                                                    supplied
                                                                    lengths
                                                                    (answers, chat).



10.5 rag/ — the grounded-answer pipeline

 Class (file)              Functions                                Why this class

 fusion.py                 reciprocal_rank_fusion(ranked_lists,     Pure merge of
                           k=60) → ordered ids with scores          the two search
                                                                    rankings; a
                                                                    function, not a
                                                                    class, because
                                                                    it has no state.

 QueryRewriter             needs_rewrite(question, history) →       Isolates the
 ( query_rewriter.py )     bool (cheap heuristic: pronouns, short   follow-up
                           follow-ups); rewrite(question,           problem and
                           history, user_id, course_id) → str       skips the LLM
                           (LLM P9)                                 call when not
                                                                    needed.

 HybridRetriever           retrieve(query, course_ids,              Owns "how to
 ( retriever.py )          material_id?, topic_id?, top_k=8) →      find"; the gate is
                           RetrievalResult (runs embedding, both    here because it
                           searches in parallel, fusion);           needs the
                           passes_gate(result,                      scores only
                           min_similarity=0.35) → bool              retrieval has.

 ContextBuilder            build(chunks, max_tokens) →              Numbers the
 ( context_builder.py )    SourceBundle ; _label(i) → "S{i}"        sources and
                                                                    trims to the
                                                                    token budget;
                                                                    separate so
                                                                    prompt format
                                                                    changes in one
                                                                    spot.




                                                                                       45 / 80
 Class (file)                  Functions                                  Why this class

 CitationBuilder               from_markers(markers, bundle) →            Converts
 ( citations.py )              list[Citation] ; _snippet(text,            verified
                               n=200) ; _viewer_url(material_id,          markers to
                               page)                                      citation objects;
                                                                          shared by chat,
                                                                          quizzes, and
                                                                          exams.

 GroundedAnswerer              answer(question, course_ids,               The conductor
 ( answer.py / answerer.py )   user_id, history?, material_id?,           of RAG: rewrite
                               pinned_page?) → GroundedResult ;           → retrieve →
                               _not_found(retrieval) →                    gate → LLM →
                               GroundedResult (fixed message plus         verify. One
                               related slides); _ask_llm(question,        class, one
                               bundle) → GroundedAnswerLLM ;              public method,
                                _finalize(llm_result, bundle) →           so
                                GroundedResult (verify, retry once,        SearchService
                               downgrade)                                 and the agent
                                                                          tool call the
                                                                          same thing.



10.6 generators/ — LLM jobs that produce data (each is one prompt, one class)

 Class                   Functions                               Why this class

 QuestionGenerator       generate(chunks, n, types,              Owns P5; validation lives
                         difficulty_hint,                        here because it knows
                         existing_questions, course_id) →        the format it asked for.
                         list[QuestionDraft] ;
                         _validate(draft, chunk) → bool
                         (checks options count, correct index,
                         source id)

 FlashcardGenerator      generate(chunks, n,                     Owns P7 plus similarity-
                         existing_fronts, course_id) →           based de-duplication.
                         list[FlashcardDraft] ;
                         _dedupe(drafts, existing) → list




                                                                                             46 / 80
 Class                  Functions                            Why this class

 RoadmapGenerator       generate(course_name, outline) →     Owns P4; the LLM is
                        RoadmapDraft ;                       imperfect, so validation
                        _validate_coverage(draft,            and repair belong with it.
                        outline) → report; _repair(draft,
                        report) → RoadmapDraft (assign
                        orphan pages to nearest topic)

 ChatSummarizer         summarize(messages, window,          Owns P3 including map-
                        course_name, tz, today) →            reduce for long chats.
                        ChatSummaryLLM ;
                        _summarize_day(day, messages) →
                        partial; _merge(partials) → final

 AnswerGrader           grade(question, student_answer,      Owns P6; no tools, so
                        source_chunk, user_id,               injection cannot cause
                        course_id) → GradeLLM ;              actions.
                        _prepare_answer(text) → clamped,
                        wrapped text

 PlanNarrator           write_overview(plan_draft) → str     Owns P8, kept tiny and
                                                             cosmetic on purpose.



10.7 agent/ — the chat agent

 Class / file           Functions                            Why this class

 AgentContext           user_id , course_ids , timezone ,    Carries the server-side
 ( context.py , data)   language , thread_id , today ,       identity to every tool so
                        services (a bundle of the services   the LLM never supplies it.
                        tools need)

 AgentFactory           build(ctx) → agent (LangChain        Separates "how an agent
 ( factory.py )         create_agent with tools and P1);     is assembled" from "how
                        _system_prompt(ctx) → str (fills     it is run."
                        student name, date, courses)




                                                                                          47 / 80
 Class / file             Functions                                Why this class

  AgentRunner              stream(thread, user_message,            Runs one turn and turns
 ( runner.py )            ctx) →                                   framework events into
                           AsyncIterator[AgentEvent] ;             our own event type, so
                           _load_history(thread) →                 the API layer never sees
                          messages (last 10 + rolling summary);    LangChain classes.
                           _translate(event) → AgentEvent
                          or None ; _enforce_limits(state)
                          → None (max 6 tool calls);
                           _persist(...) → saves messages
                          and tool results

  AgentEvent              see §3                                   The stable internal event
 ( events.py )                                                     shape.


Tools ( agent/tools/ ). Each tool is a thin function: validate arguments (Pydantic), call one
service method with identity from AgentContext , return a ToolResult . Why thin: all
rules live in services, so the chat and the UI behave identically (spec §6.8).


 File                     Tool → service call                            Notes

  base.py                 ToolResult ; tool_guard(ctx,                   Shared helpers so
                          course_id?) → raises if an exam lockdown       no tool re-
                          is active; resolve_course(ctx,                 implements
                          course_id?) → validated course id;             lockdown or course
                           build_tools(ctx) → list[Tool]                 resolution.

  materials_tools.py      ask_materials(question, course_id?,            All three blocked
                          material_id?) → SearchService.ask ;            during an exam.
                          search_materials(query, course_id?,
                          top_k?) → SearchService.search ;
                          get_slide(material_id, page_start,
                          page_end?) →
                          MaterialService.get_pages

(Built: search_materials as the chat's SlidesAssistant, §11.5, until the agent exists.)




                                                                                               48 / 80
File               Tool → service call                      Notes

study_tools.py     list_courses() →                         submit_answer
                   CourseService.list_my_courses ;          resolves the
                   get_roadmap(course_id) →                 session's current
                   RoadmapService.get_roadmap ;             quiz item first.
                   start_study_session(course_id,
                   topic_hint?) →
                   StudySessionService.start ;
                   complete_section(session_id) →
                   StudySessionService.complete_section ;
                   submit_answer(session_id,
                   question_id, answer) →
                   QuizService.submit_answer ;
                   get_progress(course_id?) →
                   StatsService / ProgressService ;
                   get_weak_topics(course_id?, limit?) →
                   ProgressService.weak_topics

planner_tools.py   list_upcoming_events(days) →             Return
                   EventService.upcoming ;                  entity_created so
                   create_event(...) →                      the UI shows the
                   EventService.create ; create_task(...)   Undo chip.
                   → TaskService.create ;
                   create_reminder(...) →
                   ReminderService.create

content_tools.py   create_flashcards(material_id?,          Separate file
                   page?, topic_id?, count) →               because it calls the
                   FlashcardService.generate                generator path.

plan_tools.py      create_study_plan(course_id,             Exams start the
                   exam_date, minutes_per_day?) →           dedicated exam
                   PlanService.create ;                     page; the agent only
                   start_exam(course_id,                    creates them.
                   duration_minutes, question_count) →
                   ExamService.create




                                                                                   49 / 80
11. Services ( services/ ): the use cases
Why services exist: a use case ("submit a quiz answer") touches permissions, grading,
mastery, scheduling, and statistics. That orchestration needs a home that is neither HTTP
(routers) nor SQL (repositories). A service method equals one thing a user can do. Rules
for every service: take the repositories and lower-level services it needs in its
constructor; check permissions first; never commit; raise AppError subclasses on failure.

container.py — ServiceContainer (add to the file tree in §2). Builds every repository
and service from one session and one Clock , lazily, in dependency order (L1 first). Why:
the wiring is written once; routers, the agent, and jobs all ask the container instead of
constructing objects by hand. Functions: __init__(session, settings, clock, llm,
embedder, storage) ; one property per service ( course , material , …), each created on
first use.


11.1 L1: foundation services
AccessService (the single owner of "who may do what")


 Function                                  Inputs →          Purpose and why here
                                           Output

  get_access(user_id, course_id)           →                 Returns membership or raises
                                           CourseAccess       NotFound (never Forbidden ,
                                                             so course existence stays
                                                             private).

  require_admin(user_id, course_id)        →                 Same, but also requires the
                                           CourseAccess      admin role; raises Forbidden .

  course_ids_for(user_id)                  → list[uuid]      The list of courses a user may
                                                             search; passed into every
                                                             retrieval call.

  ensure_can_create_course(user_id)        → None            Checks the profile flag.


QuotaService (protects free-tier budgets)




                                                                                              50 / 80
Function                         Inputs → Output        Purpose and why here

 ensure_allowed(user_id,         → None                 Counts today's llm_usage rows
feature)                                                for the feature, raises
                                                         QuotaExceeded over the limit.
                                                        Called before any paid AI call.

 remaining(user_id)              → dict[feature,        Shown in the UI ("12 questions
                                 int]                   left today").

 limit_for(feature)              → int                  Reads the configured limits.


NotificationService


Function                                  Inputs →      Purpose and why here
                                          Output

 notify(user_id, type, title, body,       → None        The only way anything creates a
link?)                                                  bell item, so formatting stays
                                                        consistent.

 list(user_id, unread?, limit) /          rows / None   Bell operations.
 mark_read(user_id, id) /                 / int
 mark_all_read(user_id) /
 unread_count(user_id)


GradingService (one grading path for quizzes, exams, and reviews)




                                                                                          51 / 80
 Function                        Inputs → Output       Purpose and why here

 grade(user_id, course_id,       → GradeOutcome        Decides: blank → code;
 question, selected_index?,                            choice question → code;
 answer_text?)                                         short answer → quota check,
                                                        AnswerGrader , then
                                                        verdict_to_score .

 grade_many(user_id,             →                     Exam grading with limited
 course_id, pairs,               list[GradeOutcome]    parallelism so the free LLM
 concurrency=5)                                        tier is not flooded.

 citation_for(question)          → Citation            Builds the source citation
                                                       shown with feedback.



11.2 L2
ProgressService (what an answer changes about the student)


 Function                            Inputs → Output         Purpose and why here

 record_answer(user_id,              → MasteryUpdate         The heart of learning
 question, outcome, context,                                 bookkeeping: stores
 quiz_item_id?, exam_item_id?,                               the attempt, updates
 time_spent?)                                                mastery and recent-
                                                             error window,
                                                             schedules a review for
                                                             wrong or partly-correct
                                                             answers, logs activity.
                                                             Having one method
                                                             guarantees quizzes,
                                                             exams, and reviews all
                                                             update progress
                                                             identically.

 mark_section_read(user_id,          → None                  Marks a section as read.
 section_id)




                                                                                     52 / 80
 Function                             Inputs → Output              Purpose and why here

 complete_section(user_id,            →                            Marks completed, sets
 section_id, score)                   SectionProgressUpdate        best score and
                                                                   mastered flag,
                                                                   refreshes topic status.

 overview(user_id, course_id)         → ProgressSummary            Progress %, mastery %,
                                                                   per-topic status.

 weak_topics(user_id, course_id,      → list[WeakTopicOut]         Applies
 limit)                                                            domain.mastery rules
                                                                   to repository rows.

 mark_topic_complete(user_id,         → MyTopicProgress            Manual override.
 topic_id, completed)


ProfileService : get_me(user_id) → MeOut ; update_me(user_id, data) → MeOut ;
export_data(user) → DataExportOut ; delete_account(user) → None (the router checks
{confirm:true}; a site admin is refused; the allow-list entry and the sign-in, through
AuthAdmin.delete_account , go too, the sign-in last so a failure rolls everything
back). Why: account concerns are separate from learning concerns.

EventService


 Function                         Inputs → Output       Purpose and why here

 list(user_id, filters)           →                     Personal plus course-wide events,
                                   list[EventOut]       sorted by date.

 upcoming(user_id, limit)         →                     The dashboard panel and
                                   list[EventOut]       list_upcoming_events tool.

 create(user_id, data)            → EventOut            Course-wide scope needs admin
                                                        (calls AccessService ).

 update(user_id, event_id,        → EventOut /          Edits; owners edit personal events,
 data) / set_done(...) /          None                  admins edit course-wide ones.
 delete(...)


TaskService : list , create , update , delete (all user-scoped) and
create_from_summary_item(user_id, item) → TaskOut . ReminderService : list ,
create(user_id, data) (validates the time is in the future and that linked items belong
to the user), delete , deliver_due(now) → int (called by the cron job; creates




                                                                                             53 / 80
notifications via NotificationService ). Why each is its own class: events, tasks, and
reminders have different ownership and lifecycle rules, so mixing them would produce
one class with many unrelated conditions.

StatsService


 Function                            Inputs → Output            Purpose and why here

  heartbeat(user_id,                 → None                     Adds active seconds to
 HeartbeatIn)                                                   today (student's
                                                                timezone), never more
                                                                than the time since the
                                                                last beat.

  overview(user_id,                  → StatsOverviewOut         Totals, accuracy by type,
 course_id?, from?, to?)                                        mastery by topic (by
                                                                course without one).

  activity(user_id, from?, to?,      →                          Heatmap and charts: one
 course_id?)                         list[ActivityDayOut]       entry per day.

  streak(user_id)                    → StreakOut                Counts per day, calls the
                                                                pure study_days ,
                                                                compute_streak and
                                                                longest_streak .

  weak_topics(user_id,               → list[WeakTopicOut]       Low mastery or recent
 course_id?, limit)                                             mistakes, with the pages
                                                                to practice.

  header_strip(user_id)              → HeaderStripOut           Streak, minutes today
                                                                versus goal, due reviews,
                                                                unread count.



11.3 L3
CourseService : create(user_id, data) ; join_with_code(user_id, code) ;
list_my_courses(user_id) (adds progress and next topic); get_detail(user_id,
course_id) ; update(user_id, course_id, data) (admin); rotate_invite(user_id,
course_id) (admin); list_members(user_id, course_id) (admin);
remove_member(admin_id, course_id, user_id) ; leave(user_id, course_id) . Why:
the course lifecycle and invite logic belong together.

MaterialService




                                                                                            54 / 80
Function                           Inputs → Output          Purpose and why here

 upload(user_id, course_id,        → MaterialOut            Admin check, validate,
file_name, content, kind?)                                  hash, duplicate check,
                                                            store file, create row,
                                                            return (the router then
                                                            schedules ingestion).

 list(user_id, course_id,          → list[MaterialOut]      Materials tab.
status?)

 get_detail(user_id,               → MaterialDetailOut      Row, signed URL,
material_id)                                                outline.

 get_status(user_id,               → MaterialStatusOut      Polling endpoint.
material_id)

 get_page(user_id, material_id,    → PageContentOut         Viewer text and topics
page)                                                       on that page.

 get_pages(user_id, material_id,   →                        Used by the get_slide
start, end?)                       list[PageContentOut]     tool (capped at 5 pages).

 reindex(user_id, material_id)     → None                   Admin; resets status and
                                                            returns for scheduling.

 delete(user_id, material_id)      → None                   Admin; soft delete,
                                                            remove chunks and file,
                                                            retire linked questions
                                                            and cards.

 _load_accessible(user_id,         → Material               Loads and verifies
material_id)                                                membership once for all
                                                            methods above.


RoadmapService


Function                           Inputs → Output    Purpose and why here

 get_roadmap(user_id,              → RoadmapOut       Topics with sections plus this
course_id)                                            student's progress and
                                                      mastery.




                                                                                       55 / 80
Function                             Inputs → Output        Purpose and why here

 generate(user_id, course_id,        → None                 Admin; calls
material_ids?)                                              RoadmapGenerator on the
                                                            course outline, then
                                                            apply_generated .

 apply_generated(course_id,          → None                 Builds sections with
draft)                                                      split_into_sections , links
                                                            chunks, saves. Also called by
                                                            the ingestion pipeline.

 create_topic / update_topic /       → TopicOut /           Admin edits; each rebuilds
 delete_topic / reorder              None                   sections when page ranges
                                                            change.

 mark_complete(user_id,              →                      Delegates to
topic_id, completed)                 MyTopicProgress        ProgressService .


SearchService


Function                            Inputs → Output       Purpose and why here

 search(user_id, req)               →                     Course resolution, exam-
                                    SearchResponse        lockdown check, retrieval
                                                          without an LLM.

 ask(user_id, req)                  →                     Course resolution, lockdown
                                    GroundedResult        check, quota check, then
                                                          GroundedAnswerer .

 _resolve_courses(user_id,          → list[uuid]          One course if given
course_id?)                                               (membership verified),
                                                          otherwise all of the user's
                                                          courses.


QuizService


Function                         Inputs → Output       Purpose and why here

 create_quiz(user_id, req,       → QuizOut             Selects questions, generates missing
session_section_id?)                                   ones, creates the quiz.




                                                                                              56 / 80
Function                           Inputs → Output        Purpose and why here

 get_quiz(user_id, quiz_id)        → QuizOut              Reveals answers only for answered items.

 submit_answer(user_id, quiz_id,   →                      The central use case: verify item, grade
item_id, answer)                   AnswerFeedbackOut      ( GradingService ), record
                                                          ( ProgressService.record_answer ),
                                                          build feedback with citation, include the
                                                          next item.

 finish_quiz(user_id, quiz_id)     → QuizFinishOut        Computes score, completes the section if
                                                          the quiz belongs to a session, summarizes
                                                          mastery changes.

 flag_question(user_id,            → None                 Increments the counter; hides at 3 flags.
question_id, reason)

 _select_questions(user_id,        → list[Question]       Chooses from the shared bank (wrong,
scope, count, types, difficulty)                          due, unseen order).

 _ensure_supply(scope, needed,     → None                 If the bank is short, calls
user_id)                                                   QuestionGenerator (quota-checked)
                                                          and stores new questions.


ReviewService


Function                                Inputs → Output         Purpose and why here

 due(user_id, course_id?, limit)        → DueListOut            Builds the queue and attaches
                                                                answer, explanation, and
                                                                citation to each item.

 answer(user_id, review_item_id,        →                       Applies the SM-2 step
quality?, grade_with_ai?,               ReviewResultOut         ( domain.srs.next_state ),
answer_text?)                                                   logs the review, logs activity.
                                                                Optional AI grading uses
                                                                 GradingService .

 learn_flashcard(user_id,               → None                  Creates the student's review
card_id)                                                        item for a card.

 schedule_from_verdict(user_id,         → bool                  Used by ProgressService
question_id, verdict, today)                                    indirectly through a shared
                                                                helper, so wrong answers
                                                                enter the queue (respecting
                                                                the daily new-item cap).




                                                                                                      57 / 80
FlashcardService : generate(user_id, course_id, material_id, page_from,
page_to, count) → list[FlashcardOut] (quota, access, FlashcardGenerator , store);
list_cards(user_id, course_id, topic_id?, material_id?) ; flag(user_id,
card_id, reason) (hide at 3). Why separate from ReviewService : creating shared
content and studying personal schedules are different jobs.

SummaryService


 Function                           Inputs → Output    Purpose and why here

 import_chat(user_id,               →                  Parses with
 course_id, text, source?)          ChatImportOut       chat_export_parser , redacts
                                                       contacts, stores raw text with a
                                                       30-day expiry.

 generate_summary(user_id,          → SummaryOut       Reuses an existing class-wide
 course_id, days, import_id?,                          summary if present; otherwise
 force?)                                               filters the window and calls
                                                        ChatSummarizer .

 latest(user_id, course_id,         → SummaryOut /     Dashboard panel and history, with
 days?) / list(user_id,             list               the student's own accept/dismiss
 course_id, ...)                                       state.

 accept_item(user_id, item_id,      → EventOut or      Creates the event or task through
 as_type, overrides?)               TaskOut             EventService / TaskService and
                                                       records the decision.

 dismiss_item(user_id,              → None             Records a personal dismissal.
 item_id)

 delete_import(user_id,             → None             Admin deletion of raw text.
 import_id)



11.4 L4
StudySessionService (runs the state machine from spec §5.4)




                                                                                          58 / 80
Function                        Inputs → Output          Purpose and why here

 start(user_id, course_id,      → StudySessionOut        Resolves the topic, loads
topic_hint?, topic_id?,                                  roadmap and mastery, calls
restudy?)                                                 build_study_path , saves
                                                         the session.

 get(user_id, session_id) /     → out / list             Resume support.
 list_open(user_id)

 heartbeat(user_id,             → None                   Accumulates active time
session_id, seconds)                                     and logs activity.

 complete_section(user_id,      → SectionCompleteOut     Marks read, creates the
session_id, section_id)                                  section quiz through
                                                          QuizService , moves state
                                                         to QUIZZING .

 advance(user_id, session_id)   → StudySessionOut or     After a quiz finishes,
                                summary                  moves to the next section
                                                         or the summary.

 end(user_id, session_id)       → SessionSummaryOut      Computes average score,
                                                         weak topics, next steps;
                                                         sets DONE .

 _resolve_topic(user_id,        → Topic                  Exact name match,
course_id, hint, topic_id)                               otherwise hybrid search
                                                         the hint and map chunks to
                                                         topics.

(Built: the dependencies are StudySessionRepository, RoadmapService (the topics and her
standing on each, and the membership check), TopicRepository (marks a topic done once
all its sections are completed), QuizService (the section quiz, with source "session"
and a difficulty preference from domain/path_planner.preferred_difficulty),
QuizRepository and AttemptRepository (the quiz's score and her mastery in the topic's
range), ChunkRepository (a range with no text completes without a quiz),
MaterialRepository (file names), HybridRetriever (hint search) and the clock. The rules
are pure, in domain/path_planner.py: build_study_path, split_pages, explain_order,
session_totals, next_steps. There is no heartbeat() here: the stats heartbeat carries
study_session_id and calls StudySessionRepository.add_active_seconds.

StudyAssistant (built; services/study_assistant.py) is the chat's side: reply(user,
course_id, message) uses domain/study_intent.py (study_request, finished_section) and
StudySessionService, and returns a reply written by code (status "study", an action of
kind "study" linking to the session), or None so the planner or the tutor answers. The
chat service asks it before the PlannerAssistant; send_message and stream_message now
take the CurrentUser, because "I finished" checks the daily quiz limit.

Jobs: question_prep.prepare_section(app, material_id, page_from, page_to, counts,
user_id) writes the section's questions she hasn't seen while she reads (started by the
router after start, advance and an empty completion).


ExamService


Function                        Inputs → Output   Purpose and why here

 create(user_id, req)           → ExamOut         Uses exam_builder to allocate,
                                                  samples questions (generating if
                                                  short), snapshots them, sets
                                                   ends_at .

 get(user_id, exam_id)          → ExamOut         Items without answers plus
                                                   remaining_seconds .




                                                                                     59 / 80
 Function                          Inputs → Output       Purpose and why here

 save_item(user_id, exam_id,       → None                Autosave; raises DeadlinePassed
 item_id, data)                                          after the grace window.

 submit(user_id, exam_id)          →                     Marks submitted, grades choice
                                   ExamStatusOut         items immediately, schedules
                                                         short-answer grading.

 _grade_exam(exam_id)              → None                Background:
                                                         GradingService.grade_many ,
                                                         records answers via
                                                          ProgressService , saves totals,
                                                         notifies.

 get_result(user_id, exam_id)      → out / list          Results and history.
 / list(user_id, course_id?)

 has_active_exam(user_id,          → bool                Used by lockdown checks in
 course_id)                                              SearchService and tools.

 auto_submit_overdue(now)          → int                 Cron entry: submits exams past
                                                         ends_at .


PlanService : create(user_id, req) (loads topics, mastery, runs build_plan , then
PlanNarrator for the overview, saves); get_active(user_id, course_id?) ;
update_item(user_id, item_id, data) ; regenerate(user_id, plan_id,
from_date?) ; delete(user_id, plan_id) . Why in L4: it needs progress data and
sometimes the exam event.


11.5 L5
ChatService


 Function                              Inputs → Output                   Purpose and why
                                                                         here

 create_thread / list_threads /        thread / lists / None             Plain chat CRUD,
 list_messages / delete_thread /                                         user-scoped.
 set_feedback




                                                                                            60 / 80
 Function                               Inputs → Output                Purpose and why
                                                                       here

  send_message(user_id,                 →                              Quota check,
 thread_id, req)                        AsyncIterator[AgentEvent]      saves the user
                                                                       message, builds
                                                                        AgentContext ,
                                                                       runs
                                                                        AgentRunner ,
                                                                       saves the assistant
                                                                       message with
                                                                       citations,
                                                                       compresses old
                                                                       history.

  _build_context(user_id, thread,       → AgentContext                 Loads profile and
 req)                                                                  courses, attaches
                                                                       the service
                                                                       container and
                                                                       pinned page.

  _maybe_compress_history(thread)       → None                         Updates
                                                                        rolling_summary
                                                                       once messages
                                                                       exceed a limit.

(Built, smaller, with no agent yet: ChatService routes each message with cheap word
checks before the tutor: the StudyAssistant ("where do I start?", "I finished"), then
the SlidesAssistant ("show me the slides about X"), then the PlannerAssistant ("what's
due?", "remind me to ..."); anything else goes to the RAG answerer. The SlidesAssistant
(services/slides_assistant.py) stands in for the agent's search_materials:
domain/slides_intent.py spots the request and keeps the topic as she wrote it; the
HybridRetriever searches the course, or the file picked in "Search in";
retriever.slides_about keeps the hits that have every word of the topic, else those
closest in meaning (at least SLIDES_MIN_SIMILARITY, 0.65, and within 0.08 of the best,
both measured on real lectures with Gemini); domain/slide_ranges.py joins neighbouring
slides into one link and keeps the best 8, in course order. The reply is written by
code (status "slides", one citation per link with the slides' titles as its snippet),
so there is no AI call; the exam lock applies.)


DashboardService : build(user_id, course_id?) → DashboardOut (header strip, latest
summary, next 10 events, course cards, suggestions); _course_cards(user_id) ;
_suggestions(user_id) → rule-based hints ("12 reviews due", "next: Normalization",
"exam in 6 days, no plan yet"). Why top level: it composes almost every other service, and
nothing may depend on it.

AdminService : usage(admin_id, course_id, from, to) → list[UsageRowOut] ;
flags(admin_id, course_id) → list[FlagRowOut] ; update_question(admin_id,
question_id, data) → QuestionOut . Each starts with AccessService.require_admin .




                                                                                           61 / 80
12. API layer ( api/ and main.py )

12.1 Shared pieces

File            Item                              Inputs → Output        Purpose and why here

main.py         create_app()                      → FastAPI app          Application factory: logging, CORS (only the
                                                                         web origin), rate limiter, exception handlers,
                                                                         router, /docs only outside production. A
                                                                         factory so tests can build an isolated app.

main.py         lifespan(app)                     → async context        Startup: create engine,
                                                                         IngestionPipeline.resume_stuck() ;
                                                                         shutdown: dispose engine.

api/deps.py     get_session()                     → session              Opens the per-request transaction
                                                                         ( session_scope ).

api/deps.py     get_current_user(authorization)   header → CurrentUser   Verifies the JWT, ensures the profile row
                                                                         exists.

api/deps.py     get_services(session, user)       → ServiceContainer     One container per request.

api/deps.py     get_clock()                       → Clock                Overridable in tests.

api/sse.py      format_event(event)               AgentEvent → str       Converts an internal event to SSE text.

api/sse.py      sse_response(iterator)            async iterator →       Streams events with a keep-alive comment
                                                  StreamingResponse      every 15 seconds so proxies do not close the
                                                                         connection.

api/router.py   api_router                        → APIRouter            Includes every v1 router under /api/v1 .




12.2 Routers: each handler does three things only (parse input, call one service
method, return the schema)

 File                                              Handler → route → service call

  health.py                                         health → GET /health → checks database
                                                   connectivity directly

  me.py                                             get_me → GET /me → ProfileService.get_me ;
                                                    patch_me → PATCH /me → update_me ;
                                                    export_me → GET /me/export → export_data ;
                                                    delete_me → DELETE /me → delete_account




                                                                                                                     62 / 80
File                Handler → route → service call

courses.py          list_courses , create_course , join_course ,
                    get_course , patch_course , rotate_invite ,
                    list_members , remove_member , leave_course →
                    the nine routes of spec §6.2 → matching
                     CourseService methods

materials.py        upload_material → POST
                    /courses/{id}/materials →
                    MaterialService.upload , then
                    BackgroundTasks.add_task(run_ingestion,
                    id) ; list_materials , get_material ,
                    get_material_status , get_material_page ,
                    reindex_material (also schedules ingestion),
                    delete_material → MaterialService

roadmap.py          get_roadmap , generate_roadmap , create_topic ,
                    patch_topic , delete_topic , reorder_topics ,
                    complete_topic → RoadmapService

chat.py             list_threads , create_thread , list_messages ,
                    send_message (returns
                    sse_response(ChatService.send_message(...))
                    ), message_feedback , delete_thread →
                    ChatService

search.py           search → POST /search →
                    SearchService.search ; ask → POST /ask →
                    SearchService.ask

study_sessions.py   start_session , list_sessions , get_session ,
                    heartbeat , complete_section ,
                    advance_session , end_session →
                    StudySessionService
                    (Built: no heartbeat route here, the stats
                    heartbeat takes study_session_id; complete
                    checks the daily quiz limit first. Start,
                    advance and an empty completion start
                    prepare_section in the background.)

quizzes.py          create_quiz , get_quiz , submit_answer ,
                    finish_quiz , flag_question → QuizService

review.py           get_due , answer_review → ReviewService




                                                                     63 / 80
File                     Handler → route → service call

flashcards.py            list_flashcards , generate_flashcards ,
                         learn_flashcard , flag_flashcard →
                         FlashcardService /
                         ReviewService.learn_flashcard

exams.py                 create_exam , list_exams , get_exam ,
                         save_exam_item , submit_exam (schedules
                         _grade_exam as a background task),
                         get_exam_result → ExamService

plans.py                 create_plan , get_active_plan ,
                         patch_plan_item , regenerate_plan ,
                         delete_plan → PlanService

summaries.py             import_chat , generate_summary ,
                         latest_summary , list_summaries , accept_item ,
                         dismiss_item , delete_import →
                         SummaryService

events.py , tasks.py ,   CRUD handlers (+ mark_event_done ) →
reminders.py             EventService , TaskService , ReminderService

notifications.py         list_notifications , read_notification ,
                         read_all → NotificationService

dashboard.py             get_dashboard → DashboardService.build

stats.py                 overview , activity , streak , weak_topics →
                         StatsService / ProgressService.weak_topics

admin.py                 usage , flags , patch_question → AdminService

internal.py              cron_tick → POST /internal/cron/tick →
                         CronRunner.tick (checks the X-Cron-Secret
                         header first)




                                                                         64 / 80
13. Jobs and scripts

13.1 jobs/

File                  Function                             Inputs →       Purpose and why here
                                                           Output

cron.py               CronRunner.tick(now)                 → TickReport   Opens a session and runs each job below,
                                                                          isolating failures so one broken job does not
                                                                          stop the others; also runs a trivial query as
                                                                          database keep-alive.

reminders.py          send_due_reminders(services, now)    → int          Calls ReminderService.deliver_due .

retention.py          purge_expired_imports(services,      → int          Deletes chat imports older than 30 days.
                      now)

exam_expiry.py        close_overdue_exams(services, now)   → int          Auto-submits exams past their deadline.

ingestion_runner.py   run_ingestion(material_id)           → None         Background entry point: builds its own
                                                                          container (a background task outlives the
                                                                          request session) and runs
                                                                           IngestionPipeline.run .




13.2 scripts/ (run by you, not by users)

 Script                          Purpose

  seed_dev.py                    Creates a demo course, two users, a small material,
                                 and sample events for local testing.

  reembed.py                     Re-embeds all chunks with the current
                                 EMBEDDING_MODEL in resumable batches.

  eval_golden_set.py             Runs the golden question set and prints the not-
                                 found rate and citation accuracy (spec §5.7).

  make_admin.py                  Sets can_create_course or promotes a member
                                 to course admin.




                                                                                                                          65 / 80
14. Frontend ( web/src/ )
Frontend rules: pages in app/ only compose components and hooks; components never
call fetch directly (they use hooks); hooks never build URLs (they call lib/api ); server
state lives in React Query, small UI state in zustand. Why: the same three-layer idea as the
backend (UI → hooks → API client), so each piece is replaceable and testable.


14.1 Routes ( app/ )

 File                                          Route                 Renders

 layout.tsx , providers.tsx , globals.css ,    –                     Root shell: fonts, theme,
 error.tsx , not-found.tsx                                           React Query and Supabase
                                                                     providers, global error pages.

 (auth)/login/page.tsx                         /login                LoginForm

 (auth)/auth/callback/route.ts                 /auth/callback        Exchanges the magic-
                                                                     link/Google code for a
                                                                     session, then redirects.

 (auth)/onboarding/page.tsx                    /onboarding           OnboardingWizard

 (app)/layout.tsx                              wraps all signed-in   AppShell (navigation,
                                               pages                 header strip, wake-up
                                                                     banner).

 (app)/page.tsx                                /                     DashboardPage with the four
                                                                     panels.

 (app)/courses/[courseId]/page.tsx             course page           CourseTabs .

 (app)/courses/[courseId]/flashcards/page.ts   flashcards            DeckList , FlashcardStudy .
 x

 (app)/materials/[materialId]/page.tsx         viewer                SlideViewer and side panel.

 (app)/study/[sessionId]/page.tsx              study session         StudySessionView .

 (app)/review/page.tsx                         review                ReviewSession .

 (app)/exams/page.tsx ,                        exam list/setup,      ExamSetup , ExamRunner ,
 exams/[examId]/page.tsx ,                     taking, result        ExamResultView .
 exams/[examId]/result/page.tsx

 (app)/courses/[courseId]?tab=plan             study plan            PlanCalendar , PlanForm
                                                                     (the course's Plan tab; the
                                                                     home page shows today's items
                                                                     in TodayPlanPanel ).

 (app)/stats/page.tsx                          statistics            Charts and weak list.




                                                                                                  66 / 80
 File                                             Route                     Renders

 (app)/groups/[courseId]/summaries/page.tsx       group summaries           ImportBox ,
                                                                            SummaryHistory .

 (app)/planner/page.tsx                           events and tasks          EventList , TaskList .

 (app)/settings/page.tsx ,                        settings, admin           Forms and admin tables.
 (app)/admin/page.tsx

 middleware.ts                                    all routes                Refreshes the session cookie
                                                                            and redirects anonymous
                                                                            users to /login .




14.2 lib/ : plumbing (functions)

 File                        Function                          Inputs → Output     Purpose and why here

 lib/supabase/client.ts      getBrowserClient()                → Supabase          Browser auth client,
                                                               client              created once.

 lib/supabase/server.ts      getServerClient()                 → Supabase          Server components
                                                               client              read the session from
                                                                                   cookies.

 lib/api/client.ts           apiFetch<T>(path, init?)          → Promise<T>        Adds the JWT, parses
                                                                                   the error shape into
                                                                                    ApiError , retries
                                                                                   once after refreshing
                                                                                   an expired token, and
                                                                                   starts the “waking up”
                                                                                   timer. The only
                                                                                   function that calls
                                                                                    fetch .

 lib/api/client.ts           class ApiError                    code , message ,    Typed errors so the UI
                                                               status              can branch on
                                                                                    quota_exceeded , etc.




                                                                                                          67 / 80
File                         Function                   Inputs → Output   Purpose and why here

lib/api/sse.ts               streamChat(threadId,       →                 Opens the SSE
                             body, handlers, signal)    Promise<void>     stream with fetch-
                                                                          event-source and
                                                                          calls onToken ,
                                                                           onToolStart ,
                                                                           onCitations ,
                                                                           onEntityCreated ,
                                                                           onDone , onError .
                                                                          Separate because it is
                                                                          not request/response.

lib/api/types.ts             generated                  –                 TypeScript types
                                                                          generated from the
                                                                          backend's OpenAPI
                                                                          file ( pnpm gen:api )
                                                                          so the two sides
                                                                          cannot drift.

lib/api/*.ts ( dashboard ,   one typed function per     → typed result    Single place that
courses , materials ,        endpoint, e.g.                               knows URLs, so
roadmap , chat , study ,     listCourses() ,                              renaming a route
quizzes , review , exams ,   submitAnswer(quizId,                         touches one file.
plans , summaries ,          body)
planner , stats , admin )

lib/queryKeys.ts             keys.dashboard() ,         → key arrays      Consistent cache
                             keys.roadmap(courseId) ,                     keys, needed for
                             …                                            correct invalidation
                                                                          after mutations.

lib/format.ts                formatDue(dt, tz) ,        → string          All display formatting
                             countdown(dt) ,                              in one tested file.
                             percent(n) ,
                             minutesLabel(n)

lib/citations.ts             splitWithMarkers(text,     → list of         Turns [S2] markers
                             citations)                 text/citation     into clickable chip
                                                        parts             positions.

lib/cn.ts                    cn(...classes)             → string          Class-name merge
                                                                          helper used by
                                                                          shadcn/ui.




                                                                                                  68 / 80
14.3 Hooks ( hooks/ )

 Hook                           Returns                  Purpose

 useDashboard(courseId?)        query result             Loads /dashboard ;
                                                         refetches on window
                                                         focus.

 useCourses() , useCourse(id)   query results            Course lists and details.

 useUpdateMe() ,                mutations                Settings: save the profile
 useExportData() ,                                       (a new time zone refreshes
 useDeleteAccount()                                      every query), download the
                                                         JSON, delete and sign out.

 useRoadmap(courseId) +         query, mutation          Roadmap with
 useCompleteTopic()                                      optimistic completion
                                                         toggle.

 useMaterials(courseId) ,       query                    Status polling every 3 s
 useMaterialStatus(id)                                   until ready or failed .

 useChat(threadId)              {messages, send,         Combines stored
                                isStreaming, stop}       messages with
                                                         streaming state;
                                                         appends tokens;
                                                         handles
                                                         entity_created and
                                                         errors.

 useStudySession(sessionId)     {session,                Wraps study endpoints
                                completeSection,         and invalidates the
                                advance, end}            roadmap on completion.
 (Built in hooks/useStudy.ts: useStudySession returns {query, session, complete,
 advance, end}; useOpenSessions and useStartStudy (opens the new session) too.
 useHeartbeat(courseId, enabled, studySessionId?) sends the session's id.)

 useQuiz(quizId)                {quiz, submit, finish,   Handles answer
                                feedback}                submission and next-
                                                         item flow.

 useReviewQueue(courseId?)      {items, answer,          Review queue with local
                                remaining}               advance.

 useExam(examId)                {exam,                   Syncs the countdown to
                                remainingSeconds,        the server's ends_at
                                saveItem, submit}        (re-syncs on focus) and
                                                         debounces autosave.

 usePlan(courseId) ,            queries                  Statistics and plan.
 useStats(range) ,                                       useStudyDays feeds the
 useStudyDays(from, to) ,                                heatmap (all courses).
 useWeakTopics(courseId)




                                                                                     69 / 80
 Hook                                Returns                   Purpose

 useEvents(filters) ,                queries and mutations     Planner data.
 useTasks(filters) ,
 useReminders()

 useSummary(courseId, days) ,        query, mutation           Summary panel and
 useImportChat()                                               import.

 useHeartbeat(courseId,              → None                    Sends active-time
 enabled?)                                                     heartbeats only while
                                                               the tab is visible and the
                                                               user interacted in the
                                                               last 2 minutes; the rest
                                                               goes on leaving the page.
                                                               Used by the slides, quiz,
                                                               mock exam, review and tutor
                                                               chat.

 useWakeUpBanner()                   {isWaking}                True if the first API call
                                                               is slow; drives the
                                                               banner.

 useNotifications()                  query + mutations         Bell data.


Stores ( stores/ ): chatStore (drawer open, active thread id, pinned {materialId,
page} ) and uiStore (theme, wake-up flag). Why zustand and not React Query: these
values never come from the server.


14.4 Components ( components/ )

 Group         Component                Key props            Responsibility

 layout/        AppShell                children             Navigation, header strip,
                                                             notification bell, chat
                                                             drawer on mobile.

                HeaderStrip             header:              Streak, today's minutes
                                        HeaderStripOut       versus goal, due-review
                                                             badge.

                WakeUpBanner            –                    “Server is waking up…”
                                                             message.

                NotificationBell        –                    Unread count and
                                                             dropdown.




                                                                                            70 / 80
Group        Component           Key props           Responsibility

dashboard/   SummaryPanel        courseId            Day-range switch, three
                                                     item sections,
                                                     Accept/Dismiss, Import
                                                     button.

             SummaryItemCard     item , onAccept ,   One extracted item with
                                 onDismiss           evidence and confidence.

             EventsPanel         events              Sorted list, countdown,
                                                     filters, add button.

             EventForm           initial? , onSave   Create/edit event (react-
                                                     hook-form + zod).

             RoadmapPanel        courses             One card per course.

             CourseRoadmapCard   course              Progress ring, mastery bar,
                                                     next topic, Study now,
                                                     expandable topics.

             ChatPanel           defaultCourseId?    The right-hand chat
                                                     (wraps the chat
                                                     components below).

chat/        ThreadSelector ,    thread list;        Thread switching and
             QuickActions        callbacks           starter buttons.

             MessageList ,       messages            Renders Markdown with
             MessageBubble                           citation chips; thumbs
                                                     up/down.

             CitationChip        citation            Shows “file · slide N”;
                                                     opens the viewer at that
                                                     page.

             ToolActivityChip    tool , status       “Searching materials…”.

             EntityCreatedChip   entity , onUndo     “Created task… Undo”
                                                     (calls the normal delete
                                                     endpoint).

             ChatInput           onSend , disabled   Text box; shows remaining
                                                     quota.




                                                                                 71 / 80
Group     Component              Key props             Responsibility

viewer/   SlideViewer            signedUrl , page      PDF page rendering with
                                                       zoom.

          PageNavigator ,        page info             Move between pages;
          TopicsOnPage                                 topics for the page.

          AskAboutSlide          materialId , page     Mini ask box using /ask
                                                       with the pinned page.

study/    StudySessionView       sessionId             Split layout: slides left,
                                                       session panel right.

          SectionChecklist       sections              Progress through sections
                                                       and the “I finished” button.

          QuizCard , AnswerBox   question; callbacks   Shows a question; text or
                                                       choice input.

          FeedbackCard           feedback              Verdict, score, explanation,
                                                       citation, Next.

          SessionSummary         summary               Final score, weak topics,
                                                       next steps.

          (Built: StudySessionView, SectionChecklist, SectionQuiz (the quiz
          after a section: QuizRunner's QuizSteps and the quiz score page),
          StudySummary (the session's end; SessionSummary was already the
          quiz score page) and ContinueStudying (home page). The slides are
          SlideReader with inSession, which leaves timing to the session page.
          The "I finished" button sits in the session panel on computers and
          in a bar under the slides on phones. Entry points: "Start studying"
          or "Continue studying" and each topic's "Study" on the Roadmap tab,
          "Continue studying" on the home page, and the chat's "Where do I
          start?" chip.)

review/   ReviewSession ,        items                 Reveal and self-rating
          ReviewCard ,                                 (Again/Hard/Good/Easy).
          RatingButtons

exam/     ExamSetup ,            exam data             Setup, taking, timer,
          ExamRunner ,                                 navigation, results with
          ExamTimer ,                                  per-topic breakdown.
          QuestionNavigator ,
          ExamQuestion ,
          ExamResultView

plan/     PlanCalendar ,         plan                  Calendar of items with
          PlanItemRow ,                                check-off and the exam-
          PlanForm                                     date form.

stats/    StatsPage ,            stats                 Recharts-based charts and
          StreakPanel ,                                the weak list with Practice
          ActivityHeatmap ,                            now. Every chart card has a
          StatsFilters ,                               table view (ChartCard).
          KpiRow ,                                     (StreakBadge lives in
          MinutesChart ,                               progress/.)
          AccuracyChart ,
          MasteryCard ,
          TypeAccuracyCard ,
          WeakTopicsList ,
          ChartCard , MeterList




                                                                                    72 / 80
 Group           Component               Key props                Responsibility

  planner/       TaskList ,              lists                    Tasks and reminders UI.
                 ReminderEditor

  settings/      SettingsPage ,          me                       Profile form, data
                 ProfileForm ,                                    download, delete account
                 DataCard ,                                       (typed DELETE; a site
                 DeleteAccountCard                                admin sees why not).

  summaries/     ImportBox ,             course id                Paste or upload chat;
                 SummaryHistory                                   browse past summaries.

  admin/         MembersTable ,          course id                Admin tools.
                 IngestionLog ,
                 UsageTable ,
                 FlagQueue ,
                 RoadmapEditor ,
                 MaterialUploader

  ui/            shadcn/ui primitives    –                        Copied-in building blocks.
                 ( Button , Dialog ,
                  Tabs , …)




15. Tests
Why tests are planned now: the riskiest parts (grading, scheduling, citations, privacy) are
exactly the ones that break silently.


 Folder / file                                   What it proves

  fakes/                                             FakeLLMClient (scripted answers,
                                                 records prompts), FakeEmbedder
                                                 (deterministic vectors from text hash),
                                                  FakeStorage , FrozenClock . Let almost
                                                 every test run with no network.

  factories/                                         make_user , make_course ,
                                                     make_material_with_chunks ,
                                                     make_questions : quick test data.

  unit/test_scoring.py , test_mastery.py ,       Domain rules with fixed dates, including
  test_srs.py , test_streak.py                   SM-2 sequences (wrong → correct →
                                                 correct → wrong) and streak edge cases
                                                 around midnight and time zones.




                                                                                               73 / 80
Folder / file                              What it proves

unit/test_path_planner.py ,                Path order, prerequisite insertion,
test_study_planner.py ,                    capacity limits, overloaded plans,
test_exam_builder.py                       rounding of exam allocation.

unit/test_chat_export_parser.py            WhatsApp iOS/Android formats, Arabic
                                           digits, multi-line messages.

unit/test_chunker.py , test_cleaner.py ,   Merge/split behavior, header removal,
test_fusion.py , test_guards.py            RRF ordering, citation verification and
                                           delimiter neutralization.

integration/test_chunk_repo_search.py      Hybrid search filters by course and
                                           returns expected pages (needs a real
                                           Postgres with pgvector).

integration/test_quiz_flow.py              Start → answer → mastery update →
                                           review scheduled, using fakes.

integration/test_exam_service.py           Server timer, autosave rejection after
                                           deadline, auto-submit.

integration/test_summary_service.py        Window filtering, class-wide summary
                                           reuse, per-user accept state.

api/test_isolation.py                      Two users, every personal endpoint and
                                           tool: user B can never read or change
                                           user A's data. (Built: a classmate and
                                           a stranger, a whole-database check, and
                                           a guard over every id a route takes.)

api/test_permissions.py                    Student versus admin rules; non-
                                           members receive 404 .

api/test_chat_sse.py                       Event order and shape of the chat stream
                                           with a fake agent LLM.

ai/test_golden_set.py (slow, optional)     Not-found rate and citation accuracy
                                           against real models.

ai/test_injection.py                       Malicious slide, chat, and answer text
                                           cannot trigger tools or change verdicts.

ai/test_grader_consistency.py (slow,       Verdict stability across repeated
optional)                                  gradings.




                                                                                      74 / 80
 Folder / file                                 What it proves

 web/ tests                                     format.test.ts , citations.test.ts ,
                                                ExamTimer.test.tsx ,
                                                CitationChip.test.tsx ; Playwright
                                               end-to-end: sign in → ask → click citation;
                                               study loop to graded feedback.




16. Operations files

 File                             Contents and purpose

 .github/workflows/ci.yml         On every pull request: backend lint ( ruff ), type
                                  check, tests against a Postgres service with
                                  pgvector; web lint, type check, unit tests, build.
                                  Blocks merging on failure.

 .github/workflows/cron.yml       Every 15 minutes: calls POST
                                  /internal/cron/tick with the secret.

 .github/workflows/backup.yml     Weekly pg_dump , stored as a private artifact.

 backend/Dockerfile               Small Python image, installs locked dependencies,
                                  runs the server with gunicorn and uvicorn
                                  workers.

 render.yaml                      Declares the Render service, health check path,
                                  and env variable names.

 Makefile                         dev , test , lint , migrate , seed , gen-api
                                  shortcuts.

 .env.example (backend and web)   Variable names from spec §11.2 with no values.

 README.md                        Setup in under 10 steps, how to run tests, how to
                                  deploy.




                                                                                             75 / 80
17. Walk-throughs: how the pieces connect

17.1 A student asks, “What is third normal form?” in chat
 1. web: ChatInput → useChat.send → streamChat ( lib/api/sse.ts ) → POST
   /chat/threads/{id}/messages .
 2. api/v1/chat.send_message → get_current_user verifies the JWT →
    ChatService.send_message .
 3. ChatService checks QuotaService.ensure_allowed for the chat feature, saves the
   user message ( ChatRepository.add_message ), builds AgentContext .
 4. AgentRunner.stream loads history, runs the agent built by AgentFactory with
   prompt P1.
 5. The agent calls tool ask_materials → tool_guard (no active exam) →
    SearchService.ask .
 6. SearchService resolves the user's courses ( AccessService ), then
    GroundedAnswerer.answer : QueryRewriter → HybridRetriever (embed query, two
   searches, fusion) → gate → ContextBuilder → LLMClient.generate_structured
   (P2) → guards.verify_markers → CitationBuilder .
 7. The tool returns a ToolResult with the answer and citations; the agent writes its
    final message; AgentRunner yields token , citations , done events.
 8. api/sse.py formats them; ChatService saves the assistant message with citations;
   the browser renders MessageBubble with CitationChip s.


17.2 A student submits a short answer in a section quiz
 1. QuizCard → useQuiz.submit → POST /quizzes/{id}/answers →
    quizzes.submit_answer → QuizService.submit_answer .
 2. QuizService loads the quiz item (user-scoped) and the question.
 3. GradingService.grade : blank check → (not blank) quota check →
    AnswerGrader.grade (P6) → domain.scoring.verdict_to_score .
 4. ProgressService.record_answer : saves the attempt,
    domain.mastery.update_mastery , checks is_weak , schedules a review if wrong or
   partial ( domain.srs ), logs activity.
 5. QuizService marks the item answered, builds feedback with
    GradingService.citation_for , returns the next item (or finish hint).




                                                                                        76 / 80
 6. The UI shows FeedbackCard ; React Query invalidates dashboard and roadmap
    caches.


17.3 The admin uploads a PDF
 1. MaterialUploader → POST /courses/{id}/materials (multipart) →
    MaterialService.upload (admin check, FileValidator , StorageClient.upload ,
    row created with status uploaded ).
 2. The router schedules run_ingestion(material_id) with BackgroundTasks and
    returns 202 .
 3. IngestionPipeline.run : parse ( PdfParser ) → clean → chunk → save chunks →
    embed missing → roadmap ( RoadmapService.generate → RoadmapGenerator ) →
    status ready .
 4. The UI polls GET /materials/{id}/status through useMaterialStatus until ready .


18. Build order (mapped to milestones M0–M6)
Build each milestone completely, with its tests, before starting the next.


 Milestone                       Files to create (in this order)

 M0 Walking skeleton             core/config , core/errors , core/clock ,
                                 core/security , db/base , db/session ,
                                 models/identity , migrations 0001–0002,
                                 repositories/base , account_repo ,
                                 services/profile_service ,
                                 services/container , api/deps , api/v1/health ,
                                 api/v1/me , main.py ; web: Supabase clients,
                                 apiFetch , login page, callback, AppShell ,
                                 middleware.ts ; CI and deploy files




                                                                                   77 / 80
Milestone                   Files to create (in this order)

M1 Ingestion and viewer     models/content (materials, chunks), migration
                            0003, ingestion/* (types, validators, storage,
                            parsers, cleaner, chunker, pipeline),
                             ai/embeddings , llm.py (embedding-only use at
                            first), course_repo , material_repo , chunk_repo ,
                             access_service , course_service ,
                             material_service , jobs/ingestion_runner ,
                            routers courses , materials ; web: course page,
                             MaterialUploader , SlideViewer

M2 Grounded Q&A             ai/prompt_registry , guards , schemas , prompts
                            P2 and P9, rag/* , quota_service , usage_repo ,
                            search_service , router search ;
                            scripts/eval_golden_set ; web: viewer's
                            AskAboutSlide

M3 Dashboard and planner    models/planner , migration 0007 (planner part),
                            event/task/reminder/notification repos and
                            services, stats_repo + StatsService (header
                            only), dashboard_service , routers events ,
                             tasks , reminders , notifications , dashboard ,
                             jobs/cron + reminders ; web: dashboard page,
                             EventsPanel , HeaderStrip

M4 Roadmap and study loop   models/progress , quiz , migrations 0004–0005,
                            domain ( scoring , mastery , progress ,
                            section_builder , path_planner ), topic_repo ,
                            question_repo , progress_repo ,
                            study_session_repo , quiz_repo , attempt_repo ,
                            generators (roadmap, question, grader) with
                            prompts P4, P5, P6, roadmap_service ,
                            grading_service , progress_service ,
                            quiz_service , study_session_service , routers
                            roadmap , study_sessions , quizzes ; web:
                            RoadmapPanel , StudySessionView , quiz
                            components

M5 Agent chat               models/chat , migration 0008, chat_repo ,
                            agent/* with all tools, prompt P1, chat_service ,
                            router chat , api/sse ; web: chat components,
                             useChat , streamChat




                                                                                 78 / 80
 Milestone                       Files to create (in this order)

 M6 Group summary and beta        models/groupchat , domain/chat_export_parser ,
                                  time_windows , summary_repo , ChatSummarizer
                                 with P3, summary_service , router summaries ,
                                 jobs/retention ; isolation tests; web: ImportBox ,
                                 SummaryPanel ; admin usage page

(Built: all of M6; the isolation tests and the admin usage page came last, after F9.)




19. Clarifications and corrections found while planning
Planning in this much detail exposed a few places where the earlier text needs tightening.
These supersede anything above that disagrees.

 1. Exam lockdown placement. ExamService is L4, but SearchService (L3) and the
   tools need the lockdown check, which would break the dependency rule. Fix: move it
   to AccessService.ensure_not_in_exam(user_id, course_id) (L1, using
    ExamRepository.get_active_for_user ). Remove has_active_exam from
    ExamService ; tool_guard and SearchService call the AccessService method.
 2. Review scheduling placement. ProgressService (L2) must not call ReviewService
   (L3). Fix: ProgressService schedules reviews itself through ReviewRepository and
    domain.srs (a private _schedule_review ).
    ReviewService.schedule_from_verdict is removed; ReviewService only handles
   the study-the-queue side.
 3. Ordering inside L1. GradingService needs QuotaService . Rule: inside L1, order is
    AccessService → QuotaService → NotificationService → GradingService , and a
   service may call only those earlier in the list.
 4. File names. The grounded answerer's file is ai/rag/answerer.py (one name, not
   two). services/container.py is part of the layout even though §2 omitted it.
 5. AgentContext.services is the ServiceContainer , so tools reach services through
   one object and still never receive a user id from the LLM.
 6. Background tasks and sessions. BackgroundTasks run after the request's
   transaction closes, so run_ingestion and ExamService._grade_exam must open
   their own session_scope , never reuse the request session.




                                                                                        79 / 80
20. How we will do the “why” questions
When you ask “why” about a class or function, I will answer in the same four parts every
time:

 1. Job: the one responsibility, in plain words.
 2. Why here: why it belongs in this class, file, and layer and not elsewhere.
 3. Alternative: one other way and why I did not pick it.
 4. If removed: what would break or get harder.

Suggested learning order (easiest to hardest, so each step makes the next easier):
domain/ pure functions → repositories/ → services/ → ingestion/ → ai/rag →
ai/generators → ai/agent . Tell me which class or function to start with, or ask about
any item in this plan. I will write no code until you ask for it.




                                                                                           80 / 80
