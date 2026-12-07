from openaudio.ui import mobile


def test_mobile_menu_requires_choice_and_returns_on_exit(monkeypatch):
    calls = []

    def prompt(*args, **kwargs):
        calls.append(kwargs)
        return "5"

    menu = mobile.MobileTUI()
    monkeypatch.setattr(mobile.Prompt, "ask", prompt)
    monkeypatch.setattr(menu.console, "clear", lambda: None)
    monkeypatch.setattr(menu, "_print_header", lambda: None)

    menu.start()

    assert calls[0]["choices"] == ["1", "2", "3", "4", "5"]
    assert "default" not in calls[0]


def test_mobile_menu_handles_ctrl_c_cleanly(monkeypatch):
    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    menu = mobile.MobileTUI()
    monkeypatch.setattr(mobile.Prompt, "ask", interrupt)
    monkeypatch.setattr(menu.console, "clear", lambda: None)
    monkeypatch.setattr(menu, "_print_header", lambda: None)
    monkeypatch.setattr(menu.console, "print", lambda *args, **kwargs: None)

    menu.start()
