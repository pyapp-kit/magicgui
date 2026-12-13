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


def test_inner_settings_on_wrapper() -> None:
    @magicgui(x={"max": 10}, s={"widget_type": "FloatSlider", "readout": False})
    def f(x: Optional[int] = None, s: Optional[float] = 1.0) -> None: ...

    assert f.x.max == 10
    f.x.max = 50
    assert f.x.inner.max == 50
    assert f.x.options["max"] == 50
    assert "max" not in vars(f.x)
    assert "max" in dir(f.x)
    assert f.s.readout is False
    f.s.readout = True
    assert f.s.inner.readout is True
    # every key of `options` is an attribute, as for any other widget
    assert all(getattr(f.s, k) == v for k, v in f.s.options.items())


def test_other_inner_attributes_point_to_inner() -> None:
    wdg = create_widget(value=None, annotation=Optional[int])
    with pytest.raises(AttributeError, match=r"use `\.inner\.range`"):
        _ = wdg.range
    with pytest.raises(AttributeError, match=r"use `\.inner\.range`"):
        wdg.range = (0, 5)
    with pytest.raises(AttributeError, match=r"no attribute .nonexistent.$"):
        _ = wdg.nonexistent
    wdg.my_attr = 1  # attributes unknown to the inner widget can still be added
    assert wdg.my_attr == 1


WRAPPED = [
    widgets.SpinBox,
    widgets.FloatSpinBox,
    widgets.Slider,
    widgets.FloatSlider,
    widgets.LogSlider,
    widgets.CheckBox,
    widgets.LineEdit,
    widgets.TextEdit,
    widgets.Password,
    widgets.DateEdit,
    widgets.TimeEdit,
    widgets.DateTimeEdit,
    widgets.RangeEdit,
    widgets.SliceEdit,
    lambda: widgets.ListEdit(value=[1]),
    lambda: widgets.TupleEdit(value=(1, "a")),
]


@pytest.mark.parametrize("factory", WRAPPED)
def test_wrapper_hides_no_inner_settings(factory: Any) -> None:
    # A setting that OptionalEdit also has itself refers to OptionalEdit (only
    # `orientation`, besides enabled/visible). Fail if OptionalEdit gets another.
    shared = set(factory().options) & set(dir(OptionalEdit))
    assert shared <= {"enabled", "visible", "orientation"}


@pytest.mark.parametrize("value", [None, 5])
def test_signature_round_trip(value: Any) -> None:
    # (real objects: a string annotation can't find the local `E`)
    c = widgets.Container(
        widgets=[
            create_widget(value, Optional[int], name="x", options={"max": 10}),
            create_widget(E.a, Optional[E], name="e"),
        ]
    )
    g = widgets.Container.from_signature(c.__signature__)
    assert isinstance(g.x, OptionalEdit)
    assert g.x.max == 10
    assert g.x.value == value
    assert None in g.e.choices  # in-band null survives too


def test_bound_input_not_wrapped() -> None:
    # the value of a bound parameter comes from `bind`, never from the user
    @magicgui(x={"bind": 7}, y={"bind": lambda w: type(w).__name__})
    def f(x: Optional[int] = None, y: Optional[int] = None) -> tuple:
        return x, y

    assert isinstance(f.x, widgets.SpinBox)
    assert not f.x.visible
    assert f() == (7, "SpinBox")


def test_optional_progress_bar() -> None:
    # a `ProgressBar` parameter is bound to the progress bar itself
    wdg = create_widget(value=None, annotation=Optional[widgets.ProgressBar])
    assert isinstance(wdg, widgets.ProgressBar)
    assert wdg.value is wdg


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


def test_literal_nullable() -> None:
    lit = Literal["a", "b"]
    assert None in create_widget(value=None, annotation=lit).choices
    assert None in create_widget(annotation=Annotated[lit, {"nullable": True}]).choices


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


class _ContainerWithValue(widgets.Container):
    """A widget with a value that isn't a `ValueWidget`."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(widgets=[widgets.SpinBox(name="x")])

    @property
    def value(self) -> int:
        return self.x.value

    @value.setter
    def value(self, value: int) -> None:
        self.x.value = value


def test_container_inner_changed() -> None:
    wdg = OptionalEdit(value=1, inner_type=_ContainerWithValue)
    emitted: list = []
    wdg.changed.connect(emitted.append)
    wdg.inner.x.value = 4
    assert emitted == [4]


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


class _Fails(widgets.SpinBox):
    def __init__(self, **kwargs: Any) -> None:
        raise TypeError("boom")


def test_inner_error_note() -> None:
    with pytest.raises(TypeError, match="boom") as e:
        OptionalEdit(annotation=int, inner_type=_Fails)
    assert "supports_none" in e.value.__notes__[0]


def test_repr_bound_to_self() -> None:
    assert repr(OptionalEdit(annotation=int, bind=lambda w: w))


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
