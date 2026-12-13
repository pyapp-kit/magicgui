import contextlib
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, ClassVar
from unittest.mock import Mock

import psygnal
import pytest
from psygnal import SignalGroupDescriptor
from qtpy.QtTest import QTest

from magicgui.schema._guiclass import (
    GuiBuilder,
    GuiClass,
    button,
    guiclass,
    is_guiclass,
    unbind_gui_from_instance,
)
from magicgui.widgets import Container, PushButton


def test_guiclass() -> None:
    """Test that the guiclass decorator works as expected."""
    mock = Mock()

    @guiclass
    class Foo:
        a: int = 1
        b: str = "bar"

        @button
        def func(self) -> dict:
            d = asdict(self)
            mock(d)
            return d

        # example recommended for type checking
        if TYPE_CHECKING:
            gui: ClassVar[Container]
            events: ClassVar[psygnal.SignalGroup]

    foo = Foo()

    assert foo.a == 1
    assert foo.b == "bar"

    assert isinstance(foo.gui, Container)
    assert isinstance(foo.gui.func, PushButton)
    assert foo.gui.a.value == 1
    assert foo.gui.b.value == "bar"

    foo.gui.a.value = 3
    assert foo.a == 3

    foo.b = "baz"
    assert foo.gui.b.value == "baz"

    foo.func()
    mock.assert_called_once_with({"a": 3, "b": "baz"})
    assert is_guiclass(Foo)
    assert is_guiclass(foo)


def test_guiclass2() -> None:
    """Test that the guiclass descriptor works as expected."""
    mock = Mock()

    # this is a more direct way to create a guiclass, by using GuiBuilder directly
    # and (optionally) using SignalGroupDescriptor
    @dataclass
    class Foo:
        a: int = 1
        b: str = "bar"

        @button
        def func(self) -> dict:
            d = asdict(self)
            mock(d)
            return d

        # with explicit descriptors for type checking
        gui: ClassVar[GuiBuilder] = GuiBuilder()
        # also optional, since GuiBuilder will do it automatically
        events: ClassVar[SignalGroupDescriptor] = SignalGroupDescriptor()

    foo = Foo()

    assert foo.a == 1
    assert foo.b == "bar"

    assert isinstance(foo.gui, Container)
    assert isinstance(foo.gui.get_widget("func"), PushButton)
    assert foo.gui.a.value == 1
    assert foo.gui.b.value == "bar"

    foo.gui.a.value = 3
    assert foo.a == 3

    foo.b = "baz"
    assert foo.gui.b.value == "baz"

    foo.func()
    mock.assert_called_once_with({"a": 3, "b": "baz"})
    assert is_guiclass(Foo)
    assert is_guiclass(foo)


def test_frozen_guiclass() -> None:
    """Test that the guiclass decorator works as expected."""

    with pytest.raises(ValueError, match="not support dataclasses with `frozen=True`"):

        @guiclass(frozen=True)
        class Foo:
            a: int = 1
            b: str = "bar"


def test_on_existing_dataclass() -> None:
    """Test that the guiclass decorator works on pre-existing dataclasses."""

    @guiclass
    @dataclass
    class Foo:
        a: int = 1
        b: str = "bar"

    foo = Foo()
    assert foo.a == 1
    assert foo.b == "bar"
    assert isinstance(foo.gui, Container)


def test_slots_guiclass() -> None:
    """Test that the guiclass decorator works as expected."""

    psyg_v = tuple(int(x.split("r")[0]) for x in psygnal.__version__.split(".")[:3])
    old_psygnal = psyg_v < (0, 6, 1)

    # if you don't use weakref_slot, it will still work, but you'll get a warning
    # during signal connection on gui-creation
    @guiclass(slots=True, weakref_slot=True)
    class Foo:
        a: int = 1
        b: str = "bar"

    foo = Foo()

    with (
        pytest.warns(UserWarning, match="Please update psygnal")
        if old_psygnal
        else contextlib.nullcontext()
    ):
        gui = foo.gui
        # note that with slots=True, the gui is recreated on every access
        assert foo.gui is not gui

    assert isinstance(gui, Container)
    assert gui.a.value == 1
    foo.b = "baz"
    assert gui.b.value == "baz"
    gui.a.value = 3

    if old_psygnal:
        # no change :(
        assert foo.a == 1
        assert len(gui.a.changed._slots) == 2
    else:
        assert foo.a == 3
        assert len(gui.a.changed._slots) == 3

    unbind_gui_from_instance(gui, foo)
    assert len(gui.a.changed._slots) == 2
    foo.a = 5  # the instance no longer updates the gui either
    assert gui.a.value == 3
    del foo


def test_guiclass_as_class() -> None:
    # variant on @guiclass, using class instead of decorator
    class T2(GuiClass):
        x: int
        y: str = "hi"

        @button
        def foo(self) -> dict:
            return asdict(self)

    t2 = T2(1)
    assert t2.x == 1
    assert t2.y == "hi"
    assert t2.gui.x.value == 1
    assert t2.gui.y.value == "hi"
    t2.gui.x.value = 3
    assert t2.x == 3
    t2.y = "baz"
    assert t2.gui.y.value == "baz"
    assert isinstance(t2.gui.foo, PushButton)
    assert t2.foo() == {"x": 3, "y": "baz"}


def test_path_update() -> None:
    """One off test for FileEdits... which weren't updating.

    (The deeper issue is that things like FileEdit don't subclass ValueWidget...)
    """

    from pathlib import Path

    @guiclass
    class MyGuiClass:
        a: Path = Path("blabla")

    obj = MyGuiClass()
    assert obj.gui.a.value.stem == "blabla"
    assert obj.a.stem == "blabla"

    obj.gui.a.value = "foo"
    assert obj.gui.a.value.stem == "foo"
    assert obj.a.stem == "foo"


def test_list_edit_in_guiclass() -> None:
    """A change in the widget must not be echoed back to the widget (#690)."""

    @guiclass
    class Foo:
        x: list[int]

    foo = Foo([0])
    events_mock = Mock()
    gui_mock = Mock()
    foo.events.x.connect(events_mock)
    foo.gui.x.changed.connect(gui_mock)
    first_row = foo.gui.x[0]

    foo.gui.x.btn_plus.changed.emit(True)  # click "+"
    events_mock.assert_called_once()
    gui_mock.assert_called_once_with([0, 0])
    assert foo.x == [0, 0]

    first_row.btn_minus.changed.emit(True)  # click "-" on the original row
    assert foo.x == [0]


def test_guiclass_typing() -> None:
    """Typing in the middle of a field must not move the cursor."""

    @guiclass
    class Foo:
        s: str = "abcdef"

    foo = Foo()
    line_edit = foo.gui.s.native
    line_edit.setCursorPosition(2)
    QTest.keyClicks(line_edit, "XY")
    assert line_edit.text() == foo.s == "abXYcdef"


@pytest.mark.parametrize("connect_before_gui", [True, False])
def test_guiclass_instance_changes_value(connect_before_gui: bool) -> None:
    """A value changed by the instance in response to a change is shown in the gui."""

    @guiclass
    class Foo:
        n: int = 0

    def clamp(value: int) -> None:
        foo.n = min(value, 10)

    foo = Foo()
    if connect_before_gui:
        foo.events.n.connect(clamp)
    gui = foo.gui
    if not connect_before_gui:
        foo.events.n.connect(clamp)

    gui.n.value = 50
    assert foo.n == gui.n.value == 10
    foo.n = 70
    assert foo.n == gui.n.value == 10


def test_name_collisions() -> None:
    """Test that dataclasses can have names colliding with widget attributes."""

    @guiclass
    class Foo:
        name: str = "foo"
        annotation: str = "bar"

    foo = Foo()
    assert isinstance(foo.gui, Container)
    foo.gui.update({"name": "baz", "annotation": "qux"})
    assert asdict(foo) == {"name": "baz", "annotation": "qux"}
