"""Backend tests for BriefReady requirement analysis engine."""

from fastapi.testclient import TestClient

from app.ai_service import (
    AIProviderResponseError,
    AIProviderTimeoutError,
    AnalysisProvider,
    analyze_project_request,
)
from app.main import app
from app.schemas import (
    AIAnalysisResult,
    ConfirmedRequirement,
    UnclearRequirement,
    VagueTerm,
)
from app.validation import EvidenceValidationError

client = TestClient(app)


class _FabricatedQuoteProvider(AnalysisProvider):
    """Test provider that always returns a quote absent from the original request."""

    def __init__(self, succeed_on_repair: bool = False) -> None:
        self.calls = 0
        self.succeed_on_repair = succeed_on_repair

    @property
    def name(self) -> str:
        return "test-fabricated"

    def analyze(self, prompt: str, system_instruction: str) -> AIAnalysisResult:
        self.calls += 1
        if self.succeed_on_repair and self.calls == 2:
            return AIAnalysisResult(
                project_overview="Build a menu page.",
                confirmed_requirements=[
                    ConfirmedRequirement(
                        description="Menu page",
                        evidence_quote="menu page",
                        category="feature",
                    )
                ],
            )
        return AIAnalysisResult(
            project_overview="Build an e-commerce store.",
            confirmed_requirements=[
                ConfirmedRequirement(
                    description="Stripe payment integration",
                    evidence_quote="Add Stripe checkout",
                    category="feature",
                )
            ],
            unclear_requirements=[
                UnclearRequirement(
                    description="Unclear hosting",
                    evidence_quote="fabricated hosting quote",
                    reason_unclear="Not specified",
                    clarification_needed="Which host?",
                )
            ],
            vague_terms=[
                VagueTerm(
                    term="sleek",
                    evidence_quote="nonexistent vague quote",
                    reason_vague="Subjective",
                )
            ],
        )


class _FailingProvider(AnalysisProvider):
    """Test provider that simulates an AI timeout or response failure."""

    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    @property
    def name(self) -> str:
        return "test-failing"

    def analyze(self, prompt: str, system_instruction: str) -> AIAnalysisResult:
        raise self._exc


def test_health_endpoint_preserved() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "BriefReady API",
        "version": "0.1.0",
    }


def test_clear_request_with_explicit_requirements(monkeypatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")
    request_text = (
        "Build a restaurant website with a menu page and reservation form. "
        "Launch by 2026-06-30. "
        "Client will provide all photos and menu copy. "
        "Budget limit is 3000 USD. "
        "Acceptance criteria: tested on mobile and desktop browsers."
    )

    response = client.post("/api/analyze", json={"original_request": request_text})
    assert response.status_code == 200
    data = response.json()

    assert data["original_request"] == request_text
    assert data["provider"] == "mock"
    assert len(data["confirmed_requirements"]) >= 4
    assert len(data["deliverables"]) >= 1

    for req in data["confirmed_requirements"]:
        assert req["evidence_quote"] in request_text

    brief = data["draft_brief"]
    assert brief["project_overview"] != "To be confirmed"
    assert brief["deliverables"] != ["To be confirmed"]
    assert brief["features"] != ["To be confirmed"]
    assert brief["constraints"] != ["To be confirmed"]
    assert brief["deadline_and_timeline"] != ["To be confirmed"]
    assert brief["responsibilities"] != ["To be confirmed"]
    assert brief["acceptance_criteria"] != ["To be confirmed"]


def test_vague_request_with_modern_and_asap(monkeypatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")
    request_text = "Build a modern website ASAP for my restaurant."

    response = client.post("/api/analyze", json={"original_request": request_text})
    assert response.status_code == 200
    data = response.json()

    vague_terms = {item["term"].lower() for item in data["vague_terms"]}
    assert "modern" in vague_terms
    assert "asap" in vague_terms
    assert len(data["unclear_requirements"]) >= 2
    assert len(data["client_questions"]) >= 2

    for item in data["vague_terms"]:
        assert item["evidence_quote"] in request_text
    for item in data["unclear_requirements"]:
        assert item["evidence_quote"] in request_text


def test_request_with_missing_deadline(monkeypatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")
    request_text = "Create a landing page with a contact form. Client will provide all copy."

    response = client.post("/api/analyze", json={"original_request": request_text})
    assert response.status_code == 200
    data = response.json()

    decisions = [item["decision"].lower() for item in data["missing_decisions"]]
    assert any("deadline" in d or "launch date" in d for d in decisions)
    assert data["draft_brief"]["deadline_and_timeline"] == ["To be confirmed"]


def test_request_with_missing_content_and_responsibility(monkeypatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")
    request_text = "Build a booking page for our clinic by 2026-08-15."

    response = client.post("/api/analyze", json={"original_request": request_text})
    assert response.status_code == 200
    data = response.json()

    decisions = [item["decision"].lower() for item in data["missing_decisions"]]
    assert any("content" in d or "ownership" in d for d in decisions)
    assert data["draft_brief"]["responsibilities"] == ["To be confirmed"]


def test_empty_and_invalid_requests() -> None:
    for payload in [
        {"original_request": ""},
        {"original_request": "   "},
        {"original_request": "hi"},
        {},
    ]:
        response = client.post("/api/analyze", json=payload)
        assert response.status_code == 422


def test_invalid_evidence_quote_triggers_repair_and_rejects_persistent_failure() -> None:
    # 1. Repair succeeds on second attempt
    repaired_provider = _FabricatedQuoteProvider(succeed_on_repair=True)
    repaired = analyze_project_request("Build a menu page.", provider=repaired_provider)
    assert repaired_provider.calls == 2
    assert repaired.confirmed_requirements[0].evidence_quote == "menu page"

    # 2. Repair also fails -> raises EvidenceValidationError after 1 repair attempt (2 total calls)
    failing_provider = _FabricatedQuoteProvider(succeed_on_repair=False)
    try:
        analyze_project_request("Build a menu page.", provider=failing_provider)
        assert False, "Expected EvidenceValidationError"
    except EvidenceValidationError as exc:
        assert failing_provider.calls == 2
        assert len(exc.errors) == 3


def test_ai_provider_failures(monkeypatch) -> None:
    # Missing GEMINI_API_KEY in gemini mode returns 503 (never silently falls back to mock)
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    response = client.post(
        "/api/analyze",
        json={"original_request": "Build a restaurant menu page."},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["error"] == "ai_not_configured"

    # Timeout maps to 504
    monkeypatch.setattr(
        "app.ai_service.get_analysis_provider",
        lambda: _FailingProvider(AIProviderTimeoutError("Timed out")),
    )
    timeout_resp = client.post(
        "/api/analyze",
        json={"original_request": "Build a restaurant menu page."},
    )
    assert timeout_resp.status_code == 504
    assert timeout_resp.json()["detail"]["error"] == "ai_timeout"

    # Upstream response error maps to 502
    monkeypatch.setattr(
        "app.ai_service.get_analysis_provider",
        lambda: _FailingProvider(AIProviderResponseError("Bad response")),
    )
    bad_resp = client.post(
        "/api/analyze",
        json={"original_request": "Build a restaurant menu page."},
    )
    assert bad_resp.status_code == 502
    assert bad_resp.json()["detail"]["error"] == "ai_provider_error"


def test_functional_scenarios_a_b_c_d(monkeypatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")

    # Test A: Portfolio with pages, responsibility, and 30 January deadline
    req_a = (
        "Build a portfolio website with Home, About and Contact pages. "
        "The client will provide all images and text. Complete delivery by 30 January."
    )
    resp_a = client.post("/api/analyze", json={"original_request": req_a})
    assert resp_a.status_code == 200
    data_a = resp_a.json()
    categories_a = {r["category"] for r in data_a["confirmed_requirements"]}
    assert {"feature", "responsibility", "deadline"}.issubset(categories_a)
    assert data_a["draft_brief"]["deadline_and_timeline"] != ["To be confirmed"]
    assert data_a["draft_brief"]["responsibilities"] != ["To be confirmed"]

    # Test B: Vague restaurant request
    req_b = "Build a modern website quickly for my restaurant."
    resp_b = client.post("/api/analyze", json={"original_request": req_b})
    assert resp_b.status_code == 200
    data_b = resp_b.json()
    vague_b = {v["term"].lower() for v in data_b["vague_terms"]}
    assert {"modern", "quickly"}.issubset(vague_b)
    assert data_b["draft_brief"]["deadline_and_timeline"] == ["To be confirmed"]

    # Test C: E-commerce with payment integration, ASAP, deferred details
    req_c = (
        "Develop an e-commerce website with payment integration. "
        "Launch it ASAP. We will discuss the remaining details later."
    )
    resp_c = client.post("/api/analyze", json={"original_request": req_c})
    assert resp_c.status_code == 200
    data_c = resp_c.json()
    assert any("payment" in f.lower() for f in data_c["draft_brief"]["features"])
    assert any("asap" == v["term"].lower() for v in data_c["vague_terms"])
    assert any("discuss" in u["evidence_quote"].lower() for u in data_c["unclear_requirements"])

    # Test D: Mobile-friendly landing page with contact form and client-provided content
    req_d = "Create a mobile-friendly landing page with a contact form. The client will provide the content."
    resp_d = client.post("/api/analyze", json={"original_request": req_d})
    assert resp_d.status_code == 200
    data_d = resp_d.json()
    assert any(v["term"].lower() == "mobile-friendly" for v in data_d["vague_terms"])
    assert data_d["draft_brief"]["responsibilities"] != ["To be confirmed"]
    assert data_d["draft_brief"]["deadline_and_timeline"] == ["To be confirmed"]


def test_evidence_validation_cases(monkeypatch) -> None:
    from app.validation import validate_analysis_evidence

    original = "Build a menu page for my restaurant."

    # 1. Valid exact quote
    valid = AIAnalysisResult(
        project_overview="Build a menu page.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="Menu page",
                evidence_quote="menu page",
                category="feature",
            )
        ],
    )
    assert validate_analysis_evidence(valid, original) == []

    # 2. Fabricated quote
    fabricated = AIAnalysisResult(
        project_overview="Build a menu page.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="Stripe checkout",
                evidence_quote="Add Stripe checkout",
                category="feature",
            )
        ],
    )
    assert len(validate_analysis_evidence(fabricated, original)) == 1

    # 3. Modified quote not present in original request
    modified = AIAnalysisResult(
        project_overview="Build a menu page.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="Menu page",
                evidence_quote="Build a restaurant menu page",
                category="feature",
            )
        ],
    )
    assert len(validate_analysis_evidence(modified, original)) == 1

    # 4. Whitespace-only evidence quote
    whitespace_quote = AIAnalysisResult(
        project_overview="Build a menu page.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="Menu page",
                evidence_quote="   ",
                category="feature",
            )
        ],
    )
    assert len(validate_analysis_evidence(whitespace_quote, original)) == 1

    # 5. API endpoint rejects persistent unsupported requirements with HTTP 422
    monkeypatch.setattr(
        "app.ai_service.get_analysis_provider",
        lambda: _FabricatedQuoteProvider(succeed_on_repair=False),
    )
    resp = client.post("/api/analyze", json={"original_request": original})
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "evidence_validation_failed"


def test_gemini_provider_failure_handling_and_production_safety(monkeypatch) -> None:
    from types import SimpleNamespace
    from google.genai import errors as genai_errors
    from app.ai_service import (
        AIProviderConfigurationError,
        GeminiAnalysisProvider,
        get_analysis_provider,
    )

    # 1. Production default: unset AI_PROVIDER requires Gemini (never silently uses mock)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    try:
        get_analysis_provider()
        assert False, "Expected AIProviderConfigurationError when GEMINI_API_KEY is missing"
    except AIProviderConfigurationError:
        pass

    # 2. Unsupported AI_PROVIDER is rejected explicitly
    monkeypatch.setenv("AI_PROVIDER", "unknown_provider")
    try:
        get_analysis_provider()
        assert False, "Expected AIProviderConfigurationError for unsupported provider"
    except AIProviderConfigurationError:
        pass

    # 3. GeminiAnalysisProvider handles empty, invalid JSON, APIError, and TimeoutError
    provider = GeminiAnalysisProvider(api_key="dummy-test-value", model="gemini-3.5-flash-lite")

    def _mock_generate(return_value=None, side_effect=None):
        def _fn(**kwargs):
            if side_effect is not None:
                raise side_effect
            return return_value
        monkeypatch.setattr(provider._client.models, "generate_content", _fn)

    # Empty response
    _mock_generate(return_value=SimpleNamespace(parsed=None, text="   "))
    try:
        provider.analyze("prompt", "system")
        assert False, "Expected AIProviderResponseError for empty response"
    except AIProviderResponseError:
        pass

    # Invalid JSON / schema mismatch
    _mock_generate(return_value=SimpleNamespace(parsed=None, text="{not valid json"))
    try:
        provider.analyze("prompt", "system")
        assert False, "Expected AIProviderResponseError for invalid JSON"
    except AIProviderResponseError:
        pass

    # Simulated APIError (401/404/429)
    monkeypatch.setattr("app.ai_service.time.sleep", lambda _s: None)
    api_err = genai_errors.APIError(429, {"error": {"message": "Rate limit exceeded"}}, None)
    _mock_generate(side_effect=api_err)
    try:
        provider.analyze("prompt", "system")
        assert False, "Expected AIProviderResponseError for APIError"
    except AIProviderResponseError as exc:
        assert "rate limit" in str(exc).lower()

    # Transient 503 recovers on retry
    calls = {"count": 0}
    valid_payload = AIAnalysisResult(project_overview="To be confirmed")

    def _flaky_generate(**kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise genai_errors.APIError(503, {"error": {"message": "Service unavailable"}}, None)
        return SimpleNamespace(parsed=valid_payload, text=None)

    monkeypatch.setattr(provider._client.models, "generate_content", _flaky_generate)
    recovered = provider.analyze("prompt", "system")
    assert calls["count"] == 2
    assert recovered.project_overview == "To be confirmed"

    # Simulated timeout
    _mock_generate(side_effect=TimeoutError("Request timed out"))
    try:
        provider.analyze("prompt", "system")
        assert False, "Expected AIProviderTimeoutError for TimeoutError"
    except AIProviderTimeoutError:
        pass

    # 4. Health endpoint exposes no secrets or env keys
    health = client.get("/api/health").json()
    assert set(health.keys()) == {"status", "service", "version"}


def test_responsibility_extraction_regression_cases() -> None:
    from app.brief_builder import build_draft_brief

    # A. Confirmed requirement with category='content' and explicit client responsibility
    case_a = AIAnalysisResult(
        project_overview="Portfolio website.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="The client will provide all images and text.",
                evidence_quote="The client will provide all images and text.",
                category="content",
            )
        ],
    )
    brief_a = build_draft_brief(case_a)
    assert brief_a.responsibilities == ["The client will provide all images and text."]
    assert "The client will provide all images and text." in brief_a.confirmed_scope
    assert case_a.confirmed_requirements[0].category == "content"

    # B. Ordinary content requirement without explicit actor+responsibility must NOT become a responsibility
    case_b = AIAnalysisResult(
        project_overview="Product site.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="The website should contain product descriptions",
                evidence_quote="The website should contain product descriptions",
                category="content",
            )
        ],
    )
    brief_b = build_draft_brief(case_b)
    assert brief_b.responsibilities == ["To be confirmed"]

    # C. Responsibility classified under category='responsibility' continues working
    case_c = AIAnalysisResult(
        project_overview="Team build.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="The development team will build the website.",
                evidence_quote="The development team will build the website.",
                category="responsibility",
            )
        ],
    )
    brief_c = build_draft_brief(case_c)
    assert brief_c.responsibilities == ["The development team will build the website."]

    # D. No explicit responsibility -> 'To be confirmed'
    case_d = AIAnalysisResult(
        project_overview="Landing page.",
        confirmed_requirements=[
            ConfirmedRequirement(
                description="Contact form",
                evidence_quote="contact form",
                category="feature",
            )
        ],
    )
    brief_d = build_draft_brief(case_d)
    assert brief_d.responsibilities == ["To be confirmed"]

    # E. No unsupported responsibilities introduced (only confirmed items appear)
    assert len(brief_a.responsibilities) == 1
    assert len(brief_c.responsibilities) == 1


def test_question_prioritisation_rules_and_edge_cases() -> None:
    from app.question_prioritizer import prioritise_questions
    from app.schemas import ClientQuestion

    # Empty & None inputs
    assert prioritise_questions([]) == []
    assert prioritise_questions(None) == []

    # Malformed / missing fields handled safely
    malformed = [
        None,
        {"question": "   ", "related_item": "Blank"},
        {"question": 123, "related_item": "Non-string"},
        {"question": "What primary color palette and font style do you prefer?"},
        ClientQuestion(
            question="Which hosting platform should we use?",
            priority="low",
            related_item="Hosting setup",
        ),
        ClientQuestion(
            question="What criteria must be met for final sign-off and acceptance?",
            priority="low",
            related_item="Acceptance criteria",
        ),
        ClientQuestion(
            question="Who will provide the written copy and images?",
            priority="low",
            related_item="Responsibilities",
        ),
        ClientQuestion(
            question="Which deliverables must be handed off at launch?",
            priority="low",
            related_item="Deliverables",
        ),
        ClientQuestion(
            question="What specific pages and features are included in project scope?",
            priority="low",
            related_item="Scope",
        ),
        # Duplicate question should be deduplicated
        ClientQuestion(
            question="What specific pages and features are included in project scope?",
            priority="high",
            related_item="Scope",
        ),
    ]

    result = prioritise_questions(malformed)
    assert len(result) == 6

    # Ordered HIGH -> MEDIUM -> LOW
    priorities = [item.priority for item in result]
    assert priorities == ["high", "high", "high", "high", "medium", "low"]
    # Specifically verify each category
    by_q = {item.question: item for item in result}

    scope_q = by_q["What specific pages and features are included in project scope?"]
    assert scope_q.priority == "high"
    assert "Project scope" in scope_q.impact_areas
    assert scope_q.reason

    deliv_q = by_q["Which deliverables must be handed off at launch?"]
    assert deliv_q.priority == "high"
    assert "Deliverables" in deliv_q.impact_areas
    assert deliv_q.reason

    resp_q = by_q["Who will provide the written copy and images?"]
    assert resp_q.priority == "high"
    assert "Responsibilities" in resp_q.impact_areas
    assert resp_q.reason

    accept_q = by_q["What criteria must be met for final sign-off and acceptance?"]
    assert accept_q.priority == "high"
    assert "Acceptance criteria" in accept_q.impact_areas
    assert accept_q.reason

    cosmetic_q = by_q["What primary color palette and font style do you prefer?"]
    assert cosmetic_q.priority == "low"
    assert cosmetic_q.related_item == "General clarification"
    assert cosmetic_q.reason

    # Deterministic on repeated calls
    assert prioritise_questions(malformed) == result

    # Implementation detail (hosting) -> medium
    hosting_only = prioritise_questions(
        [
            ClientQuestion(
                question="Which hosting platform should we use?",
                priority="high",
                related_item="Hosting setup",
            )
        ]
    )
    assert hosting_only[0].priority == "medium"
    assert hosting_only[0].reason


def test_evaluator_metrics_and_edge_cases() -> None:
    from typing import Optional
    from app.brief_builder import build_draft_brief
    from app.evaluator import evaluate_benchmark_results, evaluate_single_case
    from app.schemas import AnalyzeResponse, Deliverable, MissingDecision

    def _make_response(
        original: str,
        confirmed: list[ConfirmedRequirement],
        missing: Optional[list[MissingDecision]] = None,
        deliverables: Optional[list[Deliverable]] = None,
    ) -> AnalyzeResponse:
        analysis = AIAnalysisResult(
            project_overview="Overview",
            confirmed_requirements=confirmed,
            missing_decisions=missing or [],
            deliverables=deliverables or [],
        )
        return AnalyzeResponse(
            original_request=original,
            confirmed_requirements=confirmed,
            unclear_requirements=[],
            missing_decisions=missing or [],
            vague_terms=[],
            deliverables=deliverables or [],
            client_questions=[],
            draft_brief=build_draft_brief(analysis),
            provider="mock",
        )

    # Empty benchmark dataset
    empty_agg = evaluate_benchmark_results([])
    assert empty_agg["dataset_size"] == 0
    assert empty_agg["classification"]["f1"] == 0.0
    assert empty_agg["evidence"]["grounding_rate"] == 0.0

    # Case 1: Correct classification + content/responsibility compatibility + grounded evidence
    req1 = "Build a portfolio website. The client will provide all images."
    case1 = {
        "id": "c1",
        "domain": "Portfolio",
        "original_request": req1,
        "expected_confirmed": [
            {"description": "Portfolio website", "category": "feature", "evidence_quote": "Build a portfolio website."},
            {"description": "Client will provide all images", "category": "responsibility", "evidence_quote": "The client will provide all images."},
        ],
        "expected_missing": ["deadline"],
    }
    resp1 = _make_response(
        req1,
        confirmed=[
            ConfirmedRequirement(description="Portfolio website", evidence_quote="Build a portfolio website.", category="feature"),
            ConfirmedRequirement(description="The client will provide all images", evidence_quote="The client will provide all images.", category="content"),
        ],
        missing=[MissingDecision(decision="Exact project deadline", why_it_matters="Timeline", priority="high")],
    )
    ev1 = evaluate_single_case(case1, resp1)
    assert ev1["classification"] == {"tp": 2, "fp": 0, "fn": 0, "precision": 1.0, "recall": 1.0, "f1": 1.0}
    assert ev1["evidence"]["grounding_rate"] == 1.0
    assert ev1["evidence"]["unsupported_requirements_retained"] == 0
    assert ev1["missing_information"]["precision"] == 1.0
    assert ev1["missing_information"]["recall"] == 1.0

    # Case 2: Incorrect classification, missing expected requirement, extra unsupported/absent evidence
    req2 = "Build a landing page."
    case2 = {
        "id": "c2",
        "domain": "Landing",
        "original_request": req2,
        "expected_confirmed": [
            {"description": "Landing page", "category": "feature", "evidence_quote": "Build a landing page."},
        ],
        "expected_missing": ["deadline", "acceptance_criteria"],
    }
    resp2 = _make_response(
        req2,
        confirmed=[
            # Wrong category ('constraint' instead of 'feature')
            ConfirmedRequirement(description="Landing page", evidence_quote="Build a landing page.", category="constraint"),
            # Fabricated evidence absent from original_request -> must NOT count as TP, must increment unsupported_retained
            ConfirmedRequirement(description="Stripe payment", evidence_quote="Add Stripe payment", category="feature"),
        ],
        missing=[],
    )
    ev2 = evaluate_single_case(case2, resp2)
    assert ev2["classification"]["tp"] == 0
    assert ev2["classification"]["fp"] == 2
    assert ev2["classification"]["fn"] == 1
    assert ev2["classification"]["precision"] == 0.0
    assert ev2["classification"]["recall"] == 0.0
    assert ev2["evidence"]["unsupported_requirements_retained"] == 1
    assert ev2["evidence"]["grounding_rate"] == 0.5
    assert ev2["missing_information"]["recall"] == 0.0

    # Case 3: Empty requirements & empty expected
    ev3 = evaluate_single_case(
        {"id": "c3", "domain": "Empty", "original_request": "Hello.", "expected_confirmed": [], "expected_missing": []},
        _make_response("Hello.", confirmed=[], missing=[]),
    )
    assert ev3["classification"]["f1"] == 1.0
    assert ev3["evidence"]["grounding_rate"] == 1.0

    # Aggregate metrics across c1 and c2
    agg = evaluate_benchmark_results([ev1, ev2])
    assert agg["dataset_size"] == 2
    assert agg["classification"]["tp"] == 2
    assert agg["classification"]["fp"] == 2
    assert agg["classification"]["fn"] == 1
    assert agg["classification"]["precision"] == 0.5
    assert agg["evidence"]["unsupported_requirements_retained"] == 1
