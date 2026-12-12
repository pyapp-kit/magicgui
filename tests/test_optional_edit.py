"""Tests for widgets of optional values (`OptionalEdit` and when it is used)."""

from __future__ import annotations

import datetime
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, Literal, Optional

import pytest

from magicgui import magicgui, register_type, widgets
from magicgui.experimental import guiclass
from magicgui.widgets import OptionalEdit, create_widget


class E(Enum):
    a = 1
    b = 2


VALUES = [
    (int, 3),
    (float, 1.5),
    (bool, True),
    (str, "hi"),
    (datetime.date, datetime.date(2020, 1, 1)),
    (datetime.time, datetime.time(1, 2)),
    (datetime.datetime, datetime.datetime(2020, 1, 1, 1, 2)),
    (range, range(1, 5, 1)),
    (list[int], [1, 2]),
    (tuple[int, str], (1, "a")),
]


@pytest.mark.parametrize("type_, value", VALUES, ids=lambda x: str(x))
def test_optional_round_trip(type_: Any, value: Any) -> None:
    wdg = create_widget(value=None, annotation=Optional[type_])
    assert isinstance(wdg, OptionalEdit)
    assert wdg.value is None
    assert not wdg.inner.enabled

    wdg.value = value
    assert wdg.value == value
    assert wdg.inner.enabled
    wdg.value = None
    assert wdg.value is None

    wdg = create_widget(value=value, annotation=Optional[type_])
    assert isinstance(wdg, OptionalEdit)
    assert wdg.value == value


def test_same_widget_everywhere() -> None:
    # the widget depends only on the type, not on the default or where it is used
    @magicgui
    def f(a: int | None, b: int | None = None, c: int | None = 5) -> None: ...

    @guiclass
    class P:
        a: int | None
        b: int | None = None
        c: int | None = 5

    widgets_ = [
        f.a,
        f.b,
        f.c,
        P(a=1).gui.a,
        P(a=1).gui.b,
        P(a=1).gui.c,
        create_widget(annotation=Optional[int]),
        create_widget(annotation=Optional[int], value=None),
        create_widget(annotation=Optional[int], value=5),
    ]
    for wdg in widgets_:
        assert isinstance(wdg, OptionalEdit)
        assert isinstance(wdg.inner, widgets.SpinBox)


def test_function_gets_none() -> None:
    @magicgui
    def f(
        a: Optional[int] = None,
        b: Optional[str] = None,
        c: int | None = None,  # type: ignore [assignment]
        d: Optional[bool] = None,
        e: Optional[int] = 3,
    ) -> tuple:
        return a, b, c, d, e

    assert f() == (None, None, None, None, 3)
    f.a.value = 2
    f.b.value = ""
    f.e.value = None
    assert f() == (2, "", None, None, None)
    f(1, "x", 2, True, 4, update_widget=True)
    assert f.e.value == 4
    f(None, None, None, None, None, update_widget=True)
    assert f.e.value is None


def test_explicit_widget_type_is_wrapped() -> None:
    @magicgui(s={"widget_type": "FloatSlider", "max": 2})
    def f(s: float | None = 1.0) -> float | None:
        return s

    assert isinstance(f.s, OptionalEdit)
    assert isinstance(f.s.inner, widgets.FloatSlider)
    assert f.s.inner.max == 2
    assert f() == 1.0
    f.s.value = None
    assert f() is None


def test_inner_options() -> None:
    # (a real object: string annotations lose Annotated options, as for any widget)
    wdg = create_widget(value=None, annotation=Annotated[Optional[int], {"min": 5}])
    assert wdg.inner.min == 5

    @magicgui(x={"min": 2, "max": 100})
    def g(x: Optional[int] = None) -> None: ...

    assert g.x.inner.max == 100
    opts = g.x.options
    assert opts["min"] == 2
    assert opts["max"] == 100
    assert opts["enabled"] is True  # the wrapper's, not the (disabled) inner's


def test_bound_value() -> None:
    @magicgui(x={"bind": 7})
    def f(x: Optional[int] = None) -> Optional[int]:
        return x

    assert isinstance(f.x, OptionalEdit)
    assert not f.x.visible
    assert f() == 7


class _ShowsNone(widgets.bases.ValuedContainerWidget):
    """A widget that can hold `None` itself."""

    supports_none = True
    _value: Any = None

    def get_value(self) -> Any:
        return self._value

    def set_value(self, value: Any) -> None:
        self._value = value


class _CannotShowNone(_ShowsNone):
    """A widget that can't show `None` itself."""

    supports_none = False


class _Thing:
    pass


@pytest.mark.parametrize(
    "kwargs, cls",
    [
        ({"annotation": Optional[E]}, widgets.ComboBox),
        ({"annotation": Optional[Literal["a", "b"]]}, widgets.ComboBox),
        (
            {"annotation": Optional[str], "options": {"choices": ["a"]}},
            widgets.ComboBox,
        ),
        ({"annotation": Optional[Path]}, widgets.FileEdit),
        ({}, widgets.EmptyWidget),
        ({"annotation": Any}, widgets.EmptyWidget),
        (
            {"annotation": Optional[int], "options": {"nullable": False}},
            widgets.SpinBox,
        ),
        ({"annotation": int, "options": {"widget_type": _ShowsNone}}, _ShowsNone),
        ({"annotation": Optional[int], "is_result": True}, widgets.LineEdit),
    ],
)
def test_not_wrapped(kwargs: dict, cls: type) -> None:
    wdg = create_widget(value=None, raise_on_unknown=False, **kwargs)
    assert type(wdg) is cls


def test_widget_that_cannot_show_none_is_wrapped() -> None:
    wdg = create_widget(
        value=None, annotation=int, options={"widget_type": _CannotShowNone}
    )
    assert isinstance(wdg, OptionalEdit)
    assert type(wdg.inner) is _CannotShowNone

    register_type(_Thing, widget_type=_CannotShowNone)
    wdg = create_widget(annotation=Optional[_Thing])
    assert isinstance(wdg, OptionalEdit)
    assert type(wdg.inner) is _CannotShowNone


def test_none_checkbox() -> None:
    wdg = create_widget(value=None, annotation=Optional[int])
    assert isinstance(wdg, OptionalEdit)
    emitted: list = []
    wdg.changed.connect(emitted.append)

    wdg.none_checkbox.value = False
    assert wdg.inner.enabled
    assert emitted == [0]
    wdg.inner.value = 4
    assert emitted == [0, 4]
    wdg.none_checkbox.value = True
    assert not wdg.inner.enabled
    assert emitted == [0, 4, None]

    # changes to the inner widget while None are not emitted, and don't uncheck it
    wdg.inner.value = 10
    wdg.inner.max = 5  # clamps the inner value, which emits on the inner widget
    assert wdg.value is None
    assert emitted == [0, 4, None]

    # setting a value emits once
    wdg.value = 2
    assert emitted == [0, 4, None, 2]


def test_optional_edit_direct() -> None:
    wdg = OptionalEdit(value=3)
    assert isinstance(wdg.inner, widgets.SpinBox)
    assert wdg.value == 3
    wdg = OptionalEdit(annotation=Optional[str])
    assert isinstance(wdg.inner, widgets.LineEdit)
    assert wdg.value is None
    wdg = OptionalEdit(inner_type=widgets.Slider, max=20)
    assert wdg.inner.max == 20
    with pytest.raises(ValueError, match="needs an"):
        OptionalEdit()


def test_guiclass_optional_default_none() -> None:
    @guiclass
    class P:
        age: Optional[int] = None

    p = P()
    assert isinstance(p.gui.age, OptionalEdit)
    assert p.gui.age.value is None
    p.gui.age.value = 3
    assert p.age == 3
    p.age = None
    assert p.gui.age.value is None


def test_guiclass_optional_default_value() -> None:
    @guiclass
    class P:
        age: Optional[int] = 5

    assert P(age=None).gui.age.value is None  # #706
    p = P()
    assert p.gui.age.value == 5
    p.age = None
    assert p.gui.age.value is None


def test_guiclass_optional_no_default() -> None:
    @guiclass
    class Q:
        age: Optional[int]

    assert Q(None).gui.age.value is None
    assert Q(2).gui.age.value == 2
