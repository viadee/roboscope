"""The harness as a library: called with an explicit directory, environment and engine, from
a worker thread of a process whose event loop runs (as the server calls it)."""

import asyncio
import json
import threading

import standin_engine

from roboscope import keywords, observe, run, session, targets

PAGE = {
    "title": "Orders for s3cr3t-value",
    "url": "file:///site/",
    "items": [
        {
            "tag": "button",
            "attributes": {"id": "save"},
            "text": "Save",
            "aria_role": "button",
            "aria_name": "Save",
            "ancestors": [{"tag": "body", "attributes": {}}],
            "in_shadow_dom": False,
            "n": 1,
        }
    ],
    "matches": {"#save": [0], 'role=button[name="Save"]': [0], 'text="Save"': [0]},
}


def test_step_and_observe_from_a_worker_thread_while_an_event_loop_runs(tmp_path, monkeypatch):
    project, state, elsewhere = tmp_path / "project", tmp_path / "state", tmp_path / "cwd"
    for d in (project, elsewhere):
        d.mkdir()
    (project / "targets.toml").write_text('[site]\ntechnology = "web"\n')
    (tmp_path / "page.json").write_text(json.dumps(PAGE))
    monkeypatch.setenv("STANDIN_PAGE", str(tmp_path / "page.json"))  # the stand-in's page
    monkeypatch.chdir(elsewhere)
    where = {"root": project, "state": state}

    def work():
        assert threading.current_thread() is not threading.main_thread()
        session.start("chat", standin_engine, env={}, **where)
        handle = session.live_handle(
            "chat", standin_engine, env={}, secrets={"s3cr3t-value"}, **where
        )
        return (
            session.step(standin_engine, handle, "Set Variable", ["hello"]),
            observe.page(standin_engine, handle),
            session.list_sessions(standin_engine, **where),
        )

    async def server():
        assert asyncio.get_running_loop().is_running()
        return await asyncio.to_thread(work)

    stepped, (page, digest), (listed, _) = asyncio.run(server())

    assert stepped == ({"status": "PASS", "output": "hello"}, "PASS  hello")
    assert page["elements"][0]["locator"] == 'role=button[name="Save"]'  # verified on the page
    assert digest.endswith(f"full page: {state.as_posix()}/observe/chat.json")
    assert listed == [{"session": "chat", "status": "running"}]
    # State lands in the given directory, masked with the given secret; nothing in the cwd.
    artifact = (state / "observe" / "chat.json").read_text()
    assert "s3cr3t-value" not in artifact and "Orders for ***" in artifact
    assert list(elsewhere.iterdir()) == []


def test_targets_keywords_and_dry_run_read_the_given_directory_not_the_cwd(tmp_path, monkeypatch):
    project, elsewhere = tmp_path / "project", tmp_path / "cwd"
    for d in (project, elsewhere):
        d.mkdir()
    (project / "suite.robot").write_text(
        "*** Test Cases ***\nGreen\n    Greet\n\n*** Keywords ***\nGreet\n    Log    hi\n"
    )
    monkeypatch.chdir(elsewhere)

    targets.add(project, "site", {"technology": "web", "addresses": ["file:db.sqlite"]})
    found = keywords.sources(project)
    digest = run.local("suite.robot", root=project, env={}, dry_run=True)

    assert targets.read(project)[1] == "site  web  ?  ?  file:db.sqlite"
    assert targets.facts(project)[0]["targets"][0]["state"] == "file missing"
    assert keywords.search(found, "greet")[0]["hits"][0]["source"] == "suite.robot"
    assert (digest["tests"], digest["failed"]) == (1, 0)
    assert digest["output"] == str(project / ".roboscope" / "run" / "output.xml")
    assert list(elsewhere.iterdir()) == []
