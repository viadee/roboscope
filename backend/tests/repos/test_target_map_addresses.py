"""The addresses a repository's tests open, offered for its first target map."""

from src.repos import target_map


def test_the_addresses_of_steps_and_variables_with_their_first_file(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / ".git").mkdir()
    (tmp_path / "a" / "shop.robot").write_text(
        "*** Settings ***\nDocumentation    See https://docs.example\n"
        "*** Variables ***\n${URL}    https://shop.example:8443/start?x=1\n"
        "*** Test Cases ***\nT\n    # https://comment.example\n    New Page    HTTP://Shop.Example/a\n",
        encoding="utf-8",
    )
    (tmp_path / "b.resource").write_text(
        "*** Keywords ***\nK\n    GET    https://${HOST}/x\n    GET    https://api.example/y\n"
        "    GET    http://shop.example/b\n",
        encoding="utf-8",
    )
    (tmp_path / ".git" / "x.robot").write_text("https://hidden.example", encoding="utf-8")
    assert target_map.opened(str(tmp_path)) == {
        "https://shop.example:8443": "a/shop.robot",
        "http://shop.example": "a/shop.robot",
        "https://api.example": "b.resource",
    }
