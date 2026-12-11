from tests.conftest import RecordingGenerator

DOC = (
    b"# Policy\n\nEmployees receive 28 days of annual leave.\n\n"
    b"Passwords must be at least 14 characters long.\n"
)


def upload(client, name="policy.md", data=DOC, **kwargs):
    return client.post("/documents", files={"file": (name, data)}, **kwargs)


def test_health(make_client):
    assert make_client().get("/health").json() == {"status": "ok"}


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
    assert client.get("/documents").status_code == 401
    assert client.get("/documents", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/documents", headers={"X-API-Key": "secret"}).status_code == 200


def test_generator_failure_returns_502(make_client):
    class Broken:
        def answer(self, question, passages):
            raise RuntimeError("boom")

    client = make_client(generator=Broken())
    upload(client)
    assert client.post("/ask", json={"question": "annual leave days"}).status_code == 502
