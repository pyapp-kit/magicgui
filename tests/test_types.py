from collections.abc import Sequence
from enum import Enum
from pathlib import Path
from typing import Annotated, Optional, Union, get_args
from unittest.mock import Mock

import pytest

from magicgui import magicgui, register_type, type_map, type_registered, types, widgets
from magicgui.application import use_app
from magicgui.type_map import TypeMap


def test_forward_refs():
    """Test that forward refs parameter annotations get resolved."""

    @magicgui
    def testA(x: "tests.MyInt" = "1"):  # type: ignore  # noqa
        pass

    @magicgui
    def testB(x="1"):
        pass

    # because tests.MyInt is a subclass of int, it will be shown as a SpinBox
    assert isinstance(testA.x, widgets.SpinBox)
    # whereas without the forward ref type annotation, it would have been a LineEdit
    assert isinstance(testB.x, widgets.LineEdit)

    with pytest.raises(ImportError) as err:
        # bad forward ref
        @magicgui
        def testA(x: "testsd.MyInt" = "1"):  # type: ignore  # noqa
            pass

    assert "Magicgui could not resolve ForwardRef" in str(err.value)


@pytest.mark.parametrize(
    "cls, string", [("LineEdit", "str"), ("SpinBox", "int"), ("FloatSpinBox", "float")]
)
def test_pick_widget_builtins_forward_refs(cls, string):
    wdg = type_map.get_widget_class(annotation=string)[0]
    assert wdg.__name__ == cls


@pytest.mark.parametrize(
    "hint, expected_wdg",
    [
        (Annotated[int, {"min": 8, "max": 9}], widgets.SpinBox),
        (
            Annotated[float, {"widget_type": "FloatSlider", "step": 9}],
            widgets.FloatSlider,
        ),
        (
            Annotated[Annotated[int, {"widget_type": "Slider"}], {"max": 10}],
            widgets.Slider,
        ),
    ],
)
def test_annotated_types(hint, expected_wdg):
    wdg, options = type_map.get_widget_class(annotation=hint)
    assert wdg is expected_wdg
    for k, v in get_args(hint)[1].items():
        if k != "widget_type":
            assert options[k] == v


def test_forward_refs_return_annotation():
    """Test that forward refs return annotations get resolved."""

    @magicgui
    def testA() -> int:
        return 1

    @magicgui
    def testB() -> "tests.MyInt":  # type: ignore  # noqa
        return 1

    from tests import MyInt

    results = []
    register_type(MyInt, return_callback=lambda *x: results.append(x))

    testA()
    assert not results

    testB()
    gui, result, return_annotation = results[0]
    assert isinstance(gui, widgets.FunctionGui)
    assert result == 1
    # the forward ref has been resolved
    assert return_annotation is MyInt


def test_pathlike_annotation():
    import pathlib

    @magicgui(fn={"mode": "r"})
    def widget(fn: types.PathLike):
        print(fn)

    assert isinstance(widget.fn, widgets.FileEdit)
    assert widget.fn.mode is types.FileDialogMode.EXISTING_FILE

    # an equivalent union also works
    @magicgui(fn={"mode": "rm"})
    def widget2(fn: Union[bytes, pathlib.Path, str]):
        print(fn)

    assert isinstance(widget2.fn, widgets.FileEdit)
    assert widget2.fn.mode is types.FileDialogMode.EXISTING_FILES


def test_optional_type():
    @magicgui(x={"choices": ["a", "b"]})
    def widget(x: Optional[str] = None): ...

    assert isinstance(widget.x, widgets.ComboBox)
    assert widget.x.value is None
    assert None in widget.x.choices


def test_widget_options():
    """Test bugfix: widget options shouldn't persist to next widget."""
    E = Enum("E", ["a", "b", "c"])
    choice1 = widgets.create_widget(annotation=E)
    choice2 = widgets.create_widget(annotation=Optional[E])
    choice3 = widgets.create_widget(annotation=E)
    assert choice1._nullable is choice3._nullable is False
    assert choice2._nullable is True


def test_type_registered():
    assert isinstance(widgets.create_widget(annotation=Path), widgets.FileEdit)
    with type_registered(Path, widget_type=widgets.LineEdit):
        assert isinstance(widgets.create_widget(annotation=Path), widgets.LineEdit)
    assert isinstance(widgets.create_widget(annotation=Path), widgets.FileEdit)
    assert isinstance(
        widgets.create_widget(annotation=Sequence[Path]), widgets.FileEdit
    )


def test_type_registered_callbacks():
    _return_callbacks = TypeMap.global_instance()._return_callbacks

    @magicgui
    def func(a: int) -> int:
        return a

    assert not _return_callbacks[int]
    mock = Mock()
    func(1)
    mock.assert_not_called()

    cb = lambda g, v, r: mock(v)  # noqa
    cb2 = lambda g, v, r: None  # noqa

    with type_registered(int, return_callback=cb):
        func(2)
        mock.assert_called_once_with(2)
        mock.reset_mock()
        assert _return_callbacks[int] == [cb]
        register_type(int, return_callback=cb2)
        assert _return_callbacks[int] == [cb, cb2]

    func(3)
    mock.assert_not_called()
    assert _return_callbacks[int] == [cb2]


def test_type_registered_warns():
    """Test that type_registered warns if the type was changed during context."""
    assert isinstance(widgets.create_widget(annotation=Path), widgets.FileEdit)
    with pytest.warns(UserWarning, match="Type definition changed during context"):
        with type_registered(Path, widget_type=widgets.LineEdit):
            assert isinstance(widgets.create_widget(annotation=Path), widgets.LineEdit)
            register_type(Path, widget_type=widgets.TextEdit)
            assert isinstance(widgets.create_widget(annotation=Path), widgets.TextEdit)
    assert isinstance(widgets.create_widget(annotation=Path), widgets.FileEdit)


def test_type_registered_optional_callbacks():
    _return_callbacks = TypeMap.global_instance()._return_callbacks
    assert not _return_callbacks[int]
    assert not _return_callbacks[Optional[int]]

    @magicgui
    def func1(a: int) -> int:
        return a

    @magicgui
    def func2(a: int) -> Optional[int]:
        return a

    mock1 = Mock()
    mock2 = Mock()
    mock3 = Mock()

    register_type(int, return_callback=mock2)

    with type_registered(Optional[int], return_callback=mock1):
        func1(1)
        mock1.assert_called_once_with(func1, 1, int)
        mock1.reset_mock()
        func2(2)
        mock1.assert_called_once_with(func2, 2, Optional[int])
        mock1.reset_mock()
        mock2.assert_called_once_with(func1, 1, int)
        assert _return_callbacks[int] == [mock2, mock1]
        assert _return_callbacks[Optional[int]] == [mock1]
        register_type(Optional[int], return_callback=mock3)
        assert _return_callbacks[Optional[int]] == [mock1, mock3]

    assert _return_callbacks[Optional[int]] == [mock3]
    assert _return_callbacks[int] == [mock2, mock3]


def test_pick_widget_literal():
    from typing import Literal

    cls, options = type_map.get_widget_class(
        annotation=Annotated[Literal["a", "b"], {"widget_type": "RadioButtons"}]
    )
    assert cls == widgets.RadioButtons
    assert set(options["choices"]) == {"a", "b"}


def test_redundant_annotation() -> None:
    # just shouldn't raise
    @magicgui
    def f(a: Annotated[list[int], {"annotation": list[int]}]):
        pass


def test_multiple_type_maps():
    typemap1 = TypeMap()

    typemap1.register_type(int, widget_type=widgets.Slider)

    def f(a: int, b: str):
        pass

    fgui0 = magicgui(f)
    fgui1 = typemap1.magicgui(f)

    assert isinstance(fgui0[0], widgets.SpinBox)
    assert isinstance(fgui0[1], widgets.LineEdit)
    assert isinstance(fgui1[0], widgets.Slider)
    assert isinstance(fgui1[1], widgets.LineEdit)


def test_pep604_union_matches_typing_union():
    """`X | None` should behave exactly like `Optional[X]`.

    On python < 3.14 `get_origin(int | None)` is `types.UnionType` rather than
    `typing.Union`, so anything comparing against `Union` must accept both.
    """
    old = widgets.create_widget(annotation=Optional[int])
    new = widgets.create_widget(annotation=int | None)

    assert type(new) is type(old)
    assert new._nullable is old._nullable is True
    # the Optional wrapper is stripped from the reported annotation
    assert new.annotation is old.annotation is int


def test_pep604_union_return_callback():
    """Registering `X | Y` should register each member, as `Union[X, Y]` does."""
    mock = Mock()
    register_type(int | str, return_callback=mock)
    try:
        # registering a union registers a callback for each member type
        @magicgui
        def f() -> int:
            return 1

        f()
        mock.assert_called_once()
    finally:
        callbacks = TypeMap.global_instance()._return_callbacks
        for key in (int, str, Union[int, str]):
            callbacks.pop(key, None)


def test_create_widget_custom_widget_type():
    """`widget_type` picks the class and must not be forwarded to its constructor."""

    # a custom widget that passes its own backend class to `Widget.__init__`
    class _MyEdit(widgets.bases.ValueWidget):
        def __init__(self, **kwargs):
            super().__init__(widget_type=use_app().get_obj("LineEdit"), **kwargs)

    w1 = widgets.create_widget(annotation=str, widget_type=_MyEdit)
    w2 = widgets.create_widget(annotation=str, options={"widget_type": _MyEdit})
    for wdg in (w1, w2):
        assert isinstance(wdg, _MyEdit)
        wdg.value = "hi"
        assert wdg.value == "hi"

    class T: ...

    with type_registered(T, widget_type=_MyEdit):
        assert isinstance(widgets.create_widget(annotation=T), _MyEdit)

    # built-in widgets are unaffected
    slider = widgets.create_widget(value=1, widget_type="Slider", options={"max": 5})
    assert isinstance(slider, widgets.Slider)
    assert slider.max == 5
    assert isinstance(
        widgets.create_widget(annotation=int, widget_type=widgets.Slider),
        widgets.Slider,
    )
    pw = widgets.create_widget(annotation=str, name="password")
    assert isinstance(pw, widgets.Password)
