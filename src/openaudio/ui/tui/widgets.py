"""Reusable widgets and modal dialogs for the Textual interface."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import Click, MouseDown
from textual.message import Message
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Button, Input, Label, Static
from textual_image.widget import Image as _AutoImage


class SeekBar(Widget):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("left", "seek_backward", "", show=False),
        Binding("right", "seek_forward", "", show=False),
    ]
    can_focus = True

    class SeekRequested(Message):
        def __init__(self, seconds: float) -> None:
            super().__init__()
            self.seconds = seconds

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.current_seconds = 0.0
        self.duration_seconds = 0.0

    def render(self) -> Text:
        width = max(1, self.size.width)
        if self.duration_seconds <= 0:
            return Text("─" * width, style="#3f3f46")

        position = round(
            min(1.0, max(0.0, self.current_seconds / self.duration_seconds))
            * (width - 1)
        )
        cells = ["─"] * width
        for index in range(position):
            cells[index] = "━"
        cells[position] = "●"
        bar = Text("".join(cells), style="#3f3f46")
        # Played segment carries the brand gradient (sky -> green).
        sky, green = (125, 211, 252), (74, 222, 128)
        for index in range(position):
            frac = index / max(1, width - 1)
            red = round(sky[0] + (green[0] - sky[0]) * frac)
            green_c = round(sky[1] + (green[1] - sky[1]) * frac)
            blue = round(sky[2] + (green[2] - sky[2]) * frac)
            bar.stylize(f"#{red:02x}{green_c:02x}{blue:02x}", index, index + 1)
        bar.stylize("bold #ffffff", position, position + 1)
        return bar

    def update_playback(self, current_ms: int, duration_ms: int) -> None:
        self.current_seconds = max(0, current_ms) / 1000
        self.duration_seconds = max(0, duration_ms) / 1000
        self.refresh()

    def on_mouse_down(self, event: MouseDown) -> None:
        self.focus()
        if event.button == 1:
            self._seek_to_x(event.x)
            event.stop()

    def action_seek_backward(self) -> None:
        self._request_seek(self.current_seconds - 5)

    def action_seek_forward(self) -> None:
        self._request_seek(self.current_seconds + 5)

    def _seek_to_x(self, x: int) -> None:
        if self.duration_seconds <= 0:
            return
        fraction = min(1.0, max(0.0, x / max(1, self.size.width - 1)))
        self._request_seek(fraction * self.duration_seconds)

    def _request_seek(self, seconds: float) -> None:
        if self.duration_seconds <= 0:
            return
        target = min(self.duration_seconds, max(0.0, seconds))
        self.post_message(self.SeekRequested(target))


@dataclass(frozen=True)
class DialogAction:
    value: str
    label: str


class ActionDialog(ModalScreen[str | None]):
    CSS = """
    .action-dialog-screen {
        align: center middle;
        background: #000000 80%;
    }

    .action-dialog {
        width: 70;
        max-width: 90%;
        height: auto;
        border: solid #ffffff;
        background: #000000;
        padding: 1 2;
    }

    .dialog-title {
        width: 100%;
        text-style: bold;
        text-align: center;
        margin-bottom: 1;
    }

    .dialog-message {
        width: 100%;
        text-align: center;
        margin-bottom: 1;
    }

    .dialog-actions {
        align: center middle;
        width: 100%;
        height: 3;
    }

    .dialog-action-button {
        width: 1fr;
        min-width: 12;
        margin: 0 1;
    }
    """

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "cancel", "Cancel", show=False)
    ]

    def __init__(
        self,
        title: str,
        message: str,
        actions: Sequence[DialogAction],
        cancel_value: str | None = None,
    ) -> None:
        if not actions:
            raise ValueError("An action dialog requires at least one action")
        action_values = [action.value for action in actions]
        if len(set(action_values)) != len(action_values):
            raise ValueError("Dialog action values must be unique")
        if cancel_value is not None and cancel_value not in action_values:
            raise ValueError("The cancel value must match a dialog action")

        super().__init__(classes="action-dialog-screen")
        self.title_text = title
        self.message = message
        self.actions = tuple(actions)
        self.cancel_value = cancel_value
        self._button_actions = {
            f"dialog-action-{index}": action.value
            for index, action in enumerate(self.actions)
        }

    def compose(self) -> ComposeResult:
        with Vertical(classes="action-dialog"):
            yield Static(Text(self.title_text), classes="dialog-title")
            yield Static(Text(self.message), classes="dialog-message")
            with Horizontal(classes="dialog-actions"):
                for index, action in enumerate(self.actions):
                    yield Button(
                        action.label.upper(),
                        id=f"dialog-action-{index}",
                        classes="dialog-action-button",
                    )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = self._button_actions.get(event.button.id)
        if action is not None:
            self.dismiss(action)

    def action_cancel(self) -> None:
        if self.cancel_value is not None:
            self.dismiss(self.cancel_value)


class FilenameConflictScreen(ActionDialog):
    def __init__(self, path_name: str, allow_replace: bool) -> None:
        actions = [
            DialogAction("skip", "Skip"),
            DialogAction("duplicate", "Duplicate"),
        ]
        if allow_replace:
            actions.append(DialogAction("replace", "Replace"))
        super().__init__(
            title="Filename conflict",
            message=f"'{path_name}' is already in use.\nChoose what to do:",
            actions=actions,
            cancel_value="skip",
        )


class PlaylistNameDialog(ModalScreen[str | None]):
    """Modal prompt that asks for a playlist name."""

    CSS = """
    .playlist-dialog-screen {
        align: center middle;
        background: #000000 80%;
    }

    .action-dialog {
        width: 70;
        max-width: 90%;
        height: auto;
        border: solid #ffffff;
        background: #000000;
        padding: 1 2;
    }

    .dialog-title {
        width: 100%;
        text-style: bold;
        text-align: center;
        margin-bottom: 1;
    }

    .dialog-input {
        width: 100%;
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        margin-bottom: 1;
    }

    .dialog-input:focus {
        border: solid #ffffff;
        background: #0a0a0a;
    }

    .dialog-error {
        width: 100%;
        text-align: center;
        color: #f87171;
        margin-bottom: 1;
    }

    .dialog-actions {
        align: center middle;
        width: 100%;
        height: 3;
    }

    .dialog-action-button {
        width: 1fr;
        min-width: 12;
        margin: 0 1;
    }
    """

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "cancel", "Cancel", show=False)
    ]

    def __init__(
        self,
        *,
        title: str = "Name of the Playlist",
        initial: str = "",
        confirm_label: str = "Create",
    ) -> None:
        super().__init__(classes="playlist-dialog-screen")
        self.title_text = title
        self.initial = initial
        self.confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        with Vertical(classes="action-dialog"):
            yield Static(Text(self.title_text), classes="dialog-title")
            yield Input(
                value=self.initial,
                placeholder="Playlist name",
                id="playlist-name-input",
                classes="dialog-input",
            )
            error = Label("", id="playlist-name-error", classes="dialog-error")
            error.display = False
            yield error
            with Horizontal(classes="dialog-actions"):
                yield Button(
                    "CANCEL",
                    id="dialog-action-1",
                    classes="dialog-action-button",
                )
                yield Button(
                    self.confirm_label.upper(),
                    id="dialog-action-0",
                    classes="dialog-action-button",
                )

    def on_mount(self) -> None:
        self.query_one("#playlist-name-input", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "dialog-action-1":
            self.dismiss(None)
        elif event.button.id == "dialog-action-0":
            self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._submit()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def _submit(self) -> None:
        name = self.query_one("#playlist-name-input", Input).value.strip()
        if not name:
            error = self.query_one("#playlist-name-error", Label)
            error.update("PLAYLIST NAME CANNOT BE EMPTY")
            error.display = True
            return
        self.dismiss(name)


# textual-image's auto-selecting image widget: Sixel or the Kitty/iTerm
# graphics protocol where the terminal supports it (full-resolution pixels),
# half-cell blocks otherwise. It cannot be subclassed without repeating its
# renderable class kwarg, so AlbumArt is a plain alias; set the cover with
# ``widget.image = <PIL image>`` and size it via ``widget.styles.width/height``.
AlbumArt = _AutoImage


class LyricLine(Static):
    """One synced lyric line that seeks playback when clicked."""

    class SeekRequested(Message):
        def __init__(self, seconds: float) -> None:
            super().__init__()
            self.seconds = seconds

    def __init__(self, text: str, seconds: float, **kwargs) -> None:
        super().__init__(text, markup=False, **kwargs)
        self.seconds = seconds

    def on_click(self, event: Click) -> None:
        self.post_message(self.SeekRequested(self.seconds))
        event.stop()
