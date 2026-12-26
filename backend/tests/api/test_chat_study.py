"""Study Partner Mode from the course chat: "where do I start?" starts a
session, "I finished" starts the section's quiz (offline, with the fake AI)."""

from tests.api.helpers import create_course
from tests.api.test_chat import _send, _thread
from tests.api.test_roadmap import _course_with_file, _roadmap
from tests.factories.files import words
from tests.unit.test_path_planner import plain

SESSIONS = "/api/v1/study-sessions"


async def test_where_do_i_start_starts_a_session(client):
    course_id, material_id = await _course_with_file(client)
    topics = (await _roadmap(client, course_id))["topics"]
    thread_id = await _thread(client, course_id)

    sent = await _send(client, thread_id, "ابدأ منين؟")
    message = sent["assistant_message"]
    assert message["status"] == "study"
    [action] = message["actions"]
    assert action["kind"] == "study" and action["title"] == "Start the session"
    session = (await client.get(f"{SESSIONS}/{action['id']}")).json()
    first = session["sections"][0]
    reply = message["content"].replace("\u2068", "").replace("\u2069", "")
    assert reply.startswith(
        f"Here’s your study path through Data Structures, {len(session['sections'])} sections:"
    )
    assert (
        f"1. [{first['title']}](/materials/{material_id}?page={first['page_from']}"
        f"&to={first['page_to']}) · slides {first['page_from']}–{first['page_to']}"
    ) in reply
    assert "more in the session" not in reply  # all 3 listed
    assert plain(session["why_this_order"]) in reply
    assert first["topic_id"] == topics[0]["id"]

    # Asked again: the open session, not a new one.
    again = (await _send(client, thread_id, "Where do I start?"))["assistant_message"]
    assert again["actions"][0]["id"] == session["id"]
    assert again["actions"][0]["title"] == "Continue studying"
    assert "You already have a study session open in this course." in again["content"]
    assert len((await client.get(SESSIONS)).json()) == 1


async def test_a_long_path_lists_its_first_sections(client):
    slides = [(f"Part {i}", f"Part {i} is a core idea. " + words(40, f"p{i}")) for i in range(45)]
    course_id, _ = await _course_with_file(client, slides=slides)
    thread_id = await _thread(client, course_id)
    message = (await _send(client, thread_id, "let's study"))["assistant_message"]
    session = (await client.get(f"{SESSIONS}/{message['actions'][0]['id']}")).json()
    assert len(session["sections"]) == 9
    assert "8. [" in message["content"] and "9. [" not in message["content"]
    assert "…and 1 more in the session." in message["content"]


async def test_a_named_topic_starts_there_and_the_course_name_is_no_topic(client):
    course_id, _ = await _course_with_file(client)
    topics = (await _roadmap(client, course_id))["topics"]
    thread_id = await _thread(client, course_id)

    named = await _send(
        client, thread_id, f"I'm studying {topics[2]['name']} now, where do I start?"
    )
    [action] = named["assistant_message"]["actions"]
    session = (await client.get(f"{SESSIONS}/{action['id']}")).json()
    assert session["sections"][0]["topic_id"] == topics[2]["id"]

    # Naming the course is the whole course: the open session comes back.
    whole = await _send(client, thread_id, "I'm studying Data Structures, where do I start?")
    assert whole["assistant_message"]["actions"][0]["id"] == session["id"]


async def test_i_finished_starts_the_section_quiz(client):
    course_id, _ = await _course_with_file(client)
    thread_id = await _thread(client, course_id)

    # No session yet: "done" is an ordinary message for the tutor.
    plain = await _send(client, thread_id, "done")
    assert plain["assistant_message"]["status"] != "study"

    started = await _send(client, thread_id, "Study with me")
    session_id = started["assistant_message"]["actions"][0]["id"]
    finished = (await _send(client, thread_id, "خلصت"))["assistant_message"]
    assert finished["status"] == "study"
    assert "Your quiz on" in finished["content"] and "3 short questions" in finished["content"]
    assert finished["actions"][0] == {
        "kind": "study",
        "id": session_id,
        "title": "Open the quiz",
        "when": None,
        "reminder": False,
    }
    session = (await client.get(f"{SESSIONS}/{session_id}")).json()
    assert session["state"] == "quizzing" and session["current_section"]["quiz_id"]

    waiting = (await _send(client, thread_id, "I finished"))["assistant_message"]
    assert "is waiting" in waiting["content"]
    after = (await client.get(f"{SESSIONS}/{session_id}")).json()
    assert after["current_section"]["quiz_id"] == session["current_section"]["quiz_id"]


async def test_a_course_without_topics_says_so(client):
    course_id = await create_course(client, "Empty")
    thread_id = await _thread(client, course_id)
    sent = (await _send(client, thread_id, "where should I begin?"))["assistant_message"]
    assert sent["status"] == "study" and sent["actions"] == []
    assert "no topics yet" in sent["content"]


async def test_questions_still_go_to_the_tutor(client):
    course_id, _ = await _course_with_file(client)
    thread_id = await _thread(client, course_id)
    sent = await _send(client, thread_id, "In a linked list, where do I start the search?")
    assert sent["assistant_message"]["status"] in ("answered", "partial", "not_found")
    assert (await client.get(SESSIONS)).json() == []
