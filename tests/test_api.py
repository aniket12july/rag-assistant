from tests.conftest import RecordingGenerator

DOC = (
    b"# Policy\n\nEmployees receive 28 days of annual leave.\n\n"
    b"Passwords must be at least 14 characters long.\n"
)


def upload(client, name="policy.md", data=DOC, **kwargs):
    return client.post("/documents", files={"file": (name, data)}, **kwargs)


def test_health(make_client):
    assert make_client().get("/health").json() == {"status": "ok"}


def test_root_falls_back_to_api_docs_when_frontend_is_not_built(make_client):
    response = make_client().get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/docs"


def test_upload_list_and_delete(make_client):
    client = make_client()
    response = upload(client)
    assert response.status_code == 201
    document_id = response.json()["id"]
    assert client.get("/documents").json()[0]["filename"] == "policy.md"
    assert client.delete(f"/documents/{document_id}").status_code == 204
    assert client.get("/documents").json() == []
    assert client.delete(f"/documents/{document_id}").status_code == 404


def test_ask_returns_relevant_source(make_client):
    client = make_client()
    upload(client)
    body = client.post("/ask", json={"question": "How many days of annual leave?"}).json()
    assert "28 days" in body["sources"][0]["text"]
    assert body["sources"][0]["filename"] == "policy.md"


def test_ask_passes_retrieved_passages_to_the_generator(make_client):
    generator = RecordingGenerator()
    client = make_client(generator=generator)
    upload(client)
    body = client.post("/ask", json={"question": "How long must passwords be?"}).json()
    assert body["answer"] == "generated answer"
    question, passages = generator.calls[0]
    assert question == "How long must passwords be?"
    assert any("14 characters" in p.text for p in passages)


def test_ask_without_documents(make_client):
    body = make_client().post("/ask", json={"question": "anything at all"}).json()
    assert body["sources"] == []


def test_unsupported_file_type(make_client):
    assert upload(make_client(), name="notes.docx", data=b"x").status_code == 415


def test_empty_document(make_client):
    assert upload(make_client(), name="empty.txt", data=b"   \n").status_code == 422


def test_upload_size_limit(make_client):
    client = make_client(max_upload_mb=1)
    assert upload(client, data=b"a" * (1024 * 1024 + 1)).status_code == 413


def test_question_validation(make_client):
    assert make_client().post("/ask", json={"question": "hi"}).status_code == 422


def test_api_key_is_enforced_except_for_health(make_client):
    client = make_client(api_key="secret")

    assert client.get("/health").status_code == 200

    # Document listing is now public.
    assert client.get("/documents").status_code == 200
    assert (
        client.get(
            "/documents",
            headers={"X-API-Key": "wrong"},
        ).status_code
        == 200
    )

    # Upload and delete remain protected.
    assert upload(client).status_code == 401

    response = upload(
        client,
        headers={"X-API-Key": "secret"},
    )
    assert response.status_code == 201

    document_id = response.json()["id"]

    assert client.delete(f"/documents/{document_id}").status_code == 401

    assert (
        client.delete(
            f"/documents/{document_id}",
            headers={"X-API-Key": "secret"},
        ).status_code
        == 204
    )


def test_generator_failure_returns_502(make_client):
    class Broken:
        def answer(self, question, passages):
            raise RuntimeError("boom")

    client = make_client(generator=Broken())
    upload(client)
    assert client.post("/ask", json={"question": "annual leave days"}).status_code == 502


def test_uploading_identical_content_twice_does_not_create_a_copy(make_client):
    client = make_client()
    first = upload(client)
    second = upload(client, name="renamed.md")
    assert first.status_code == 201 and first.json()["duplicate"] is False
    assert second.status_code == 200 and second.json()["duplicate"] is True
    assert second.json()["id"] == first.json()["id"]
    assert len(client.get("/documents").json()) == 1
    sources = client.post("/ask", json={"question": "annual leave days", "top_k": 4}).json()
    texts = [s["text"] for s in sources["sources"]]
    assert len(texts) == len(set(texts))


def test_changed_content_is_a_new_document(make_client):
    client = make_client()
    upload(client)
    assert upload(client, data=DOC + b"\nExtra line.\n").status_code == 201
    assert len(client.get("/documents").json()) == 2


def test_reupload_after_delete_is_indexed_again(make_client):
    client = make_client(api_key="secret")
    headers = {"X-API-Key": "secret"}

    document_id = upload(
        client,
        headers=headers,
    ).json()["id"]

    client.delete(
        f"/documents/{document_id}",
        headers=headers,
    )

    assert (
        upload(
            client,
            headers=headers,
        ).status_code
        == 201
    )


def test_public_ask_leaves_uploads_protected(make_client):
    client = make_client(api_key="secret", public_ask=True)

    assert (
        client.post(
            "/ask",
            json={"question": "anything at all"},
        ).status_code
        == 200
    )

    # Public read-only access.
    assert client.get("/documents").status_code == 200

    # Upload still requires the API key.
    assert upload(client).status_code == 401

    assert (
        upload(
            client,
            headers={"X-API-Key": "secret"},
        ).status_code
        == 201
    )


def test_ask_is_rate_limited(make_client):
    client = make_client(ask_rate_limit_per_minute=2)
    statuses = [
        client.post("/ask", json={"question": "anything at all"}).status_code for _ in range(3)
    ]
    assert statuses == [200, 200, 429]


def test_seed_directory_is_indexed_once(tmp_path, make_client):
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "policy.md").write_bytes(DOC)
    (seed / "ignored.docx").write_bytes(b"x")
    first = make_client(seed_dir=str(seed))
    assert [d["filename"] for d in first.get("/documents").json()] == ["policy.md"]
    second = make_client(seed_dir=str(seed))  # same database, started again
    assert len(second.get("/documents").json()) == 1


def test_readiness_endpoint_checks_store(make_client):
    response = make_client().get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_invalid_pdf_returns_validation_error(make_client):
    response = upload(make_client(), name="broken.pdf", data=b"this is not a PDF")
    assert response.status_code == 422
    assert "valid PDF" in response.json()["detail"]


def test_ask_returns_request_id_and_records_stage_metrics(make_client):
    client = make_client()
    upload(client)
    response = client.post("/ask", json={"question": "How many days of annual leave?"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]
    stats = client.get("/observability/stats")
    assert stats.status_code == 200
    body = stats.json()
    assert body["scope"] == "current_process"
    assert body["request_count"] == 1
    assert body["stages"]["query_embedding"]["count"] == 1
    assert body["stages"]["hybrid_retrieval"]["count"] == 1
    assert body["stages"]["generation"]["count"] == 1
    trace = body["recent_requests"][-1]
    assert trace["request_id"] == response.headers["X-Request-ID"]
    assert trace["source_count"] > 0
    assert trace["sources"][0]["document_id"] == 1
    assert "question" not in trace
    assert "text" not in trace


def test_observability_stats_requires_api_key(make_client):
    client = make_client(api_key="secret")
    assert client.get("/observability/stats").status_code == 401
    response = client.get("/observability/stats", headers={"X-API-Key": "secret"})
    assert response.status_code == 200


def test_generation_failure_is_counted_in_observability(make_client):
    class Broken:
        def answer(self, question, passages):
            raise RuntimeError("sensitive provider detail")

    client = make_client(generator=Broken())
    upload(client)
    response = client.post("/ask", json={"question": "annual leave days"})
    assert response.status_code == 502
    stats = client.get("/observability/stats").json()
    assert stats["stages"]["generation"]["errors"] == 1
    trace = stats["recent_requests"][-1]
    assert trace["error_stage"] == "generation"
    assert trace["error_type"] == "RuntimeError"
    assert "sensitive provider detail" not in str(trace)
