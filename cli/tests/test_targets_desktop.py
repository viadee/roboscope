"""A desktop step stays inside a program the target map lists (`targets._check_desktop`)."""

import pytest

from roboscope import targets

APP = '/app:Application[@Name="Kundenportal"]'


@pytest.fixture
def root(tmp_path):
    (tmp_path / "targets.toml").write_text(
        "[portal]\ntechnology = \"desktop\"\nprograms = ['C:\\Apps\\Kundenportal.exe']\n",
        encoding="utf-8",
    )
    return tmp_path


def check(root, keyword, *args):
    targets.check_step(keyword, list(args), lambda a: a, root)


@pytest.mark.parametrize(
    "locator",
    [
        f'{APP}//Edit[@Id="user"]',
        f"({APP}//Edit)[2]",
        f"({APP}/Window)[1]",
        f'{APP}//Button[@Name="a|b/../app:x"]',  # a name may hold anything
        f'{APP}//Edit[@Id="x" and @Name="y"]',
        f'{APP}//*[@Id="a"]/Pane/*/Edit',
        f'{APP}//Text[contains(@Name, "ok")][last()]',
        "/app:Application[@Name='kundenportal']//Edit",
    ],
)
def test_an_element_of_a_listed_program_is_allowed(root, locator):
    check(root, "PlatynUI.BareMetal.Pointer Click", locator)
    check(root, "Pointer Click", f"descriptor={locator}")


@pytest.mark.parametrize(
    "locator",
    [
        "",
        "//Edit",
        "${button}",
        APP,
        '/app:Application[@Name="other"]//Edit',
        f"{APP}/../*",
        f"{APP}//Edit | //Button",
        f"{APP}//Edit/ancestor::*",
        f"{APP}//Edit, /Desktop",
        f"{APP}//Edit union/Desktop",
        f"{APP}//Edit/root()//Button",
        f"{APP}//X[/Desktop]",
        f"{APP}//X[//Desktop]",
        f"{APP}//Edit[@Name=${{x}}]",
        f'{APP}//Edit[@Name="x]',
    ],
)
def test_anything_else_is_refused(root, locator):
    with pytest.raises(targets.Refused):
        check(root, "PlatynUI.BareMetal.Pointer Click", locator)


def test_the_libraries_generic_names_are_checked_only_as_its_own(root):
    check(root, "Browser.Focus", "id=user")
    with pytest.raises(targets.Refused):
        check(root, "PlatynUI.BareMetal.Focus", "id=user")
    with pytest.raises(targets.Refused):
        check(root, "PlatynUI.BareMetal.Take Screenshot")  # the whole desktop
    check(root, "PlatynUI.BareMetal.Set Query Settings", "timeout=5")


@pytest.mark.parametrize("program", ["cmd.exe", "C:\\\\Windows\\\\explorer.exe", "", "PowerShell"])
def test_a_shell_is_no_target(tmp_path, program):
    (tmp_path / "targets.toml").write_text(f'[x]\nprograms = ["{program}"]\n', encoding="utf-8")
    with pytest.raises(targets.MapError):
        targets.load(tmp_path)


def test_add_writes_programs(tmp_path):
    targets.add(tmp_path, "portal", {"technology": "desktop", "programs": ["C:\\\\a b\\\\x.exe"]})
    data = targets.load(tmp_path)
    assert targets.programs(data) == ["x"]
    assert "programs:" in targets.read(tmp_path)[1]
