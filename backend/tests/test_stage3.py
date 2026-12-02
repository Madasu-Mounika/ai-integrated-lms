"""Automated tests for Stage 3: AI PPT outline validation, .pptx generation, download, and RBAC."""

import io
from pathlib import Path
import sys
from unittest.mock import patch

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from extensions import db
from services.gemini_service import GeminiServiceError, validate_ppt_response


@pytest.fixture()
def app(tmp_path):
    """Create isolated Flask app with temp SQLite DB and PPT output folder."""
    db_file = tmp_path / "test_stage3.db"
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
            "JWT_SECRET_KEY": "test-jwt-secret-key-at-least-32-bytes-long",
            "SECRET_KEY": "test-flask-secret-key-at-least-32-bytes",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "PPT_FOLDER": str(tmp_path / "ppts"),
            "GEMINI_API_KEY": "fake-test-key",
        }
    )
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _register_and_login(client, name, email, role):
    client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "password123", "role": role},
    )
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "password123"},
    )
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_validate_ppt_response_rejects_malformed_and_empty():
    with pytest.raises(GeminiServiceError) as bad_json:
        validate_ppt_response("{broken", "Databases")
    assert bad_json.value.status_code == 502

    with pytest.raises(GeminiServiceError) as no_slides:
        validate_ppt_response('{"deck_title": "Test", "slides": []}', "Databases")
    assert no_slides.value.status_code == 502


def test_ppt_generate_download_rbac_and_delete(app, client):
    tch1 = _register_and_login(client, "Prof Ada", "ada@test.com", "teacher")
    tch2 = _register_and_login(client, "Prof Bob", "bob@test.com", "teacher")
    stu = _register_and_login(client, "Sam Student", "sam@test.com", "student")

    # Student forbidden from generating PPT
    assert (
        client.post(
            "/api/ppt/generate",
            headers=stu,
            json={"topic": "Operating Systems", "num_slides": 6},
        ).status_code
        == 403
    )

    # Invalid slide count rejected
    assert (
        client.post(
            "/api/ppt/generate",
            headers=tch1,
            json={"topic": "Operating Systems", "num_slides": 2},
        ).status_code
        == 400
    )

    mocked_outline = {
        "deck_title": "Operating Systems Basics",
        "subtitle": "Processes, Scheduling, and Memory",
        "slides": [
            {
                "section": "Introduction",
                "title": "What is an Operating System?",
                "summary": "An operating system acts as the core software layer managing computer hardware and executing user applications.",
                "points": [
                    {
                        "heading": "Resource Management",
                        "detail": "Allocates CPU cycles, RAM, and I/O bandwidth fairly across competing programs.",
                    },
                    {
                        "heading": "Hardware Abstraction",
                        "detail": "Exposes clean system calls so applications run without knowing physical device details.",
                    },
                ],
                "takeaway": "Without an OS, every application would need custom drivers for every hardware component.",
                "visual": {
                    "type": "layers",
                    "title": "OS Abstraction Stack",
                    "items": [
                        {"label": "User Applications", "detail": "Browsers, editors, LMS"},
                        {"label": "OS Kernel", "detail": "Scheduler, memory, drivers"},
                        {"label": "Physical Hardware", "detail": "CPU, RAM, disk, network"},
                    ],
                },
            },
            {
                "section": "Core Topic",
                "title": "Processes and Threads",
                "summary": "Processes isolate memory per program, while threads allow concurrent execution inside one process.",
                "points": [
                    {
                        "heading": "Process Isolation",
                        "detail": "Each process owns an independent virtual address space and file descriptors.",
                    },
                    {
                        "heading": "Lightweight Threads",
                        "detail": "Threads share heap memory, making inter-thread communication faster than IPC.",
                    },
                ],
                "takeaway": "Modern web servers combine process isolation with multi-threaded request handling.",
                "visual": {
                    "type": "comparison",
                    "title": "Process vs Thread",
                    "items": [
                        {"label": "Process", "detail": "Separate virtual memory"},
                        {"label": "Thread", "detail": "Shared heap, own stack"},
                    ],
                },
            },
            {
                "section": "Key Concepts",
                "title": "CPU Scheduling Algorithms",
                "summary": "Schedulers decide which ready process runs next on a CPU core to optimize throughput and latency.",
                "points": [
                    {
                        "heading": "Round Robin",
                        "detail": "Gives every ready task an equal time quantum before rotating to the next.",
                    },
                    {
                        "heading": "Priority Scheduling",
                        "detail": "Executes higher-priority system tasks before background jobs.",
                    },
                ],
                "takeaway": "Time quantum tuning balances responsiveness against context-switch overhead.",
                "visual": {
                    "type": "flow",
                    "title": "Scheduling Cycle",
                    "items": [
                        {"label": "Ready Queue", "detail": "Processes waiting for CPU"},
                        {"label": "Dispatch", "detail": "Assign core for quantum"},
                        {"label": "Preempt / Finish", "detail": "Rotate or complete"},
                    ],
                },
            },
            {
                "section": "Examples",
                "title": "Round Robin Example",
                "summary": "Consider three processes P1, P2, P3 arriving together with a 4ms quantum.",
                "points": [
                    {
                        "heading": "Time Slices",
                        "detail": "P1 runs 0-4ms, P2 runs 4-8ms, and P3 runs 8-12ms before rotating back.",
                    },
                    {
                        "heading": "No Starvation",
                        "detail": "Every process receives bounded wait time regardless of total burst length.",
                    },
                ],
                "takeaway": "A 4ms quantum keeps interactive UIs responsive even during heavy background work.",
                "visual": {
                    "type": "flow",
                    "title": "4ms Quantum Timeline",
                    "items": [
                        {"label": "0-4ms: P1", "detail": "First slice executes"},
                        {"label": "4-8ms: P2", "detail": "Second slice executes"},
                        {"label": "8-12ms: P3", "detail": "Third slice executes"},
                    ],
                },
            },
            {
                "section": "Summary",
                "title": "Key Takeaways",
                "summary": "Operating systems coordinate hardware safety, concurrency, and fairness across workloads.",
                "points": [
                    {
                        "heading": "Abstraction + Protection",
                        "detail": "Kernels enforce isolation while exposing uniform APIs to software.",
                    },
                    {
                        "heading": "Scheduling Tradeoffs",
                        "detail": "Algorithms trade throughput, fairness, and response latency.",
                    },
                ],
                "takeaway": "Understanding process state transitions is essential for debugging performance bottlenecks.",
                "visual": {
                    "type": "concept_map",
                    "title": "OS Core Pillars",
                    "items": [
                        {"label": "CPU", "detail": "Scheduling & threads"},
                        {"label": "Memory", "detail": "Virtual paging"},
                        {"label": "I/O", "detail": "Device drivers"},
                        {"label": "Security", "detail": "User/kernel isolation"},
                    ],
                },
            },
        ],
    }

    with patch("routes.ppt.generate_ppt_outline", return_value=mocked_outline):
        gen_res = client.post(
            "/api/ppt/generate",
            headers=tch1,
            json={"topic": "Operating Systems", "num_slides": 6},
        )

    assert gen_res.status_code == 201
    ppt_meta = gen_res.get_json()["ppt"]
    assert ppt_meta["slide_count"] == 6  # 1 title slide + 5 content slides
    ppt_id = ppt_meta["id"]

    # Teacher 1 sees PPT in /mine; Teacher 2 does not
    assert len(client.get("/api/ppt/mine", headers=tch1).get_json()["ppts"]) == 1
    assert len(client.get("/api/ppt/mine", headers=tch2).get_json()["ppts"]) == 0

    # Teacher 1 can preview slides in browser; Student and Teacher 2 are forbidden
    assert client.get(f"/api/ppt/{ppt_id}/preview", headers=stu).status_code == 403
    assert client.get(f"/api/ppt/{ppt_id}/preview", headers=tch2).status_code == 403
    prev_res = client.get(f"/api/ppt/{ppt_id}/preview", headers=tch1)
    assert prev_res.status_code == 200
    prev_data = prev_res.get_json()["preview"]
    assert prev_data["deck_title"] == "Operating Systems Basics"
    assert len(prev_data["slides"]) == 5
    assert prev_data["slides"][0]["visual"]["type"] == "layers"

    # Student and Teacher 2 cannot download Teacher 1's PPT
    assert client.get(f"/api/ppt/{ppt_id}/download", headers=stu).status_code == 403
    assert client.get(f"/api/ppt/{ppt_id}/download", headers=tch2).status_code == 403

    # Teacher 1 downloads valid .pptx binary and python-pptx parses all 6 slides
    dl_res = client.get(f"/api/ppt/{ppt_id}/download", headers=tch1)
    assert dl_res.status_code == 200
    assert dl_res.data[:2] == b"PK"

    prs = Presentation(io.BytesIO(dl_res.data))
    dl_res.close()
    assert len(prs.slides) == 6
    title_text = "\n".join(shape.text for shape in prs.slides[0].shapes if shape.has_text_frame)
    assert "Operating Systems Basics" in title_text
    # Every slide (title + content slides) includes an embedded visual diagram/graphic image
    for slide in prs.slides:
        assert any(shape.shape_type == MSO_SHAPE_TYPE.PICTURE for shape in slide.shapes)
    slide2_text = "\n".join(shape.text for shape in prs.slides[1].shapes if shape.has_text_frame)
    assert "Resource Management" in slide2_text
    assert "Key Insight:" in slide2_text

    # Teacher 2 cannot delete; Teacher 1 deletes successfully
    assert client.delete(f"/api/ppt/{ppt_id}", headers=tch2).status_code == 403
    assert client.delete(f"/api/ppt/{ppt_id}", headers=tch1).status_code == 200
    assert client.get(f"/api/ppt/{ppt_id}/download", headers=tch1).status_code == 404
