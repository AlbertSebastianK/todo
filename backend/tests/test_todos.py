"""Phase 3 checks: todo routes, safe retries, and users kept apart."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

TODOS = "/api/v1/todos"


def sign_in(client, username):
    account = {"username": username, "password": "correct-horse-battery"}
    assert client.post("/api/v1/auth/register", json=account).status_code == 201
    assert client.post("/api/v1/auth/login", json=account).status_code == 204
    return client


@pytest.fixture
def alice(client):
    return sign_in(client, "alice")


@pytest.fixture
def bob(client):
    # A second browser against the same app and database.
    other = TestClient(client.app, headers={"Origin": client.headers["Origin"]})
    return sign_in(other, "bob")


def new_todo(**changes):
    return {
        "id": str(uuid.uuid4()),
        "description": "buy milk",
        "due_at": "2026-12-20T10:00:00+05:30",
        **changes,
    }


def listed(client):
    return client.get(TODOS).json()["items"]


def test_add_done_and_delete(alice):
    todo = new_todo(description="  buy milk  ")
    response = alice.post(TODOS, json=todo)
    assert response.status_code == 201
    assert response.json()["description"] == "buy milk"
    assert response.json()["is_done"] is False

    url = f"{TODOS}/{todo['id']}"
    assert alice.patch(url, json={"is_done": True}).json()["is_done"] is True
    assert listed(alice)[0]["is_done"] is True
    assert alice.patch(url, json={"is_done": False}).json()["is_done"] is False

    assert alice.delete(url).status_code == 204
    assert alice.delete(url).status_code == 204  # safe to repeat
    assert listed(alice) == []
    assert alice.patch(url, json={"is_done": True}).status_code == 404


def test_delete_keeps_the_row(alice, db):
    todo = new_todo()
    alice.post(TODOS, json=todo)
    alice.delete(f"{TODOS}/{todo['id']}")
    assert db.execute(text("SELECT deleted_at IS NOT NULL FROM todos")).scalar_one()


def test_sending_twice_does_not_create_duplicates(alice):
    todo = new_todo()
    assert alice.post(TODOS, json=todo).status_code == 201
    assert alice.post(TODOS, json=todo).status_code == 200
    assert len(listed(alice)) == 1
    assert alice.post(TODOS, json={**todo, "description": "other"}).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"description": "   "},
        {"description": "x" * 501},
        {"description": "a\u0000b"},
        {"due_at": "2026-12-20T10:00:00"},
        {"due_at": 1797000000},
        {"due_at": "0001-01-01T00:00:00+05:30"},
        {"due_at": "9999-12-31T23:00:00-05:00"},
        {"id": "1"},
        {"is_done": True},
        {"user_id": str(uuid.uuid4())},
    ],
)
def test_invalid_todo_is_rejected(alice, changes):
    assert alice.post(TODOS, json=new_todo(**changes)).status_code == 422
    assert listed(alice) == []


def test_users_cannot_see_or_change_each_others_todos(alice, bob):
    todo = new_todo(description="alice's secret")
    alice.post(TODOS, json=todo)
    url = f"{TODOS}/{todo['id']}"

    assert listed(bob) == []
    assert bob.patch(url, json={"is_done": True}).status_code == 404
    assert bob.delete(url).status_code == 404
    # Even reusing the id, with identical content, gives nothing away.
    stolen = bob.post(TODOS, json=todo)
    assert stolen.status_code == 409
    assert "secret" not in stolen.text

    assert listed(alice)[0]["is_done"] is False


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", TODOS, None),
        ("POST", TODOS, new_todo()),
        ("PATCH", f"{TODOS}/{uuid.uuid4()}", {"is_done": True}),
        ("DELETE", f"{TODOS}/{uuid.uuid4()}", None),
    ],
)
def test_login_is_required(client, method, path, body):
    assert client.request(method, path, json=body).status_code == 401


def test_pages_follow_the_order_added(alice, db):
    # Tests run in one transaction, where now() never changes, so set the times here.
    for number, name in enumerate(["first", "second", "third"]):
        db.execute(
            text(
                "INSERT INTO todos (id, user_id, description, due_at, created_at) "
                "SELECT :id, id, :name, now(), now() + make_interval(secs => :n) FROM users"
            ),
            {"id": uuid.UUID(int=10 - number), "name": name, "n": number},
        )
    first = alice.get(TODOS, params={"limit": 2}).json()
    second = alice.get(TODOS, params={"limit": 2, "cursor": first["next_cursor"]}).json()
    names = [t["description"] for t in first["items"] + second["items"]]
    assert names == ["first", "second", "third"]
    assert second["next_cursor"] is None


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"cursor": "nonsense"}])
def test_bad_paging_is_rejected(alice, params):
    assert alice.get(TODOS, params=params).status_code == 422
