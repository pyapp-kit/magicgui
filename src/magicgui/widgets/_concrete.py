"""Widgets backed by a backend implementation, ready to be instantiated by the user.

All of these widgets should provide the `widget_type` argument to their
super().__init__ calls.
"""

from __future__ import annotations

import builtins
import datetime
import inspect
import math
import os
from collections.abc import Callable
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ForwardRef,
    Generic,
    Literal,
    TypeVar,
    Union,
    cast,
    get_args,
    get_origin,
    overload,
)
from weakref import ref

from magicgui._type_resolution import resolve_single_type
from magicgui._util import is_union, merge_super_sigs, safe_issubclass
from magicgui.application import use_app
from magicgui.types import ChoicesType, FileDialogMode, PathLike, Undefined, _Undefined
from magicgui.widgets.bases import (
    BaseContainerWidget,
    BaseValueWidget,
    ButtonWidget,
    CategoricalWidget,
    ContainerWidget,
    DialogWidget,
    MainWindowWidget,
    MenuBarWidget,
    MenuWidget,
    MultiValuedSliderWidget,
    RangedWidget,
    SliderWidget,
    StatusBarWidget,
    ToolBarWidget,
    TransformedRangedWidget,
    ValuedContainerWidget,
    ValueWidget,
    Widget,
    create_widget,
)
from magicgui.widgets.bases._mixins import _OrientationMixin, _ReadOnlyMixin

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from typing_extensions import Unpack

    from magicgui.widgets import protocols
    from magicgui.widgets.bases._container_widget import (
        ContainerKwargs,
        ValuedContainerKwargs,
    )
    from magicgui.widgets.bases._widget import WidgetKwargs


WidgetVar = TypeVar("WidgetVar", bound=Widget)
WidgetTypeVar = TypeVar("WidgetTypeVar", bound=type[Widget])
_V = TypeVar("_V")


def _strip_optional(annotation: Any) -> Any:
    """Return `T` for `Optional[T]` (or `T | None`), otherwise `annotation`."""
    if is_union(annotation):
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return annotation


@overload
def backend_widget(cls: WidgetTypeVar) -> WidgetTypeVar: ...


@overload
def backend_widget(
    cls: Literal[None] = ...,
    *,
    widget_name: str | None = ...,
    transform: Callable[[type], type] | None = ...,
) -> Callable[[WidgetTypeVar], WidgetTypeVar]: ...


def backend_widget(
    cls: WidgetTypeVar | None = None,
    *,
    widget_name: str | None = None,
    transform: Callable[[type], type] | None = None,
) -> WidgetTypeVar | Callable[[WidgetTypeVar], WidgetTypeVar]:
    """Decorate cls to inject the backend widget of the same name.

    The purpose of this decorator is to "inject" the appropriate backend
    `widget_type` argument into the `Widget.__init__` function, according to the
    app currently being used (i.e. returned by `use_app()`).

    Parameters
    ----------
    cls : Type, optional
        The class being decorated, by default None.
    widget_name : str, optional
        The name of the backend widget to wrap. If None, the name of the class being
        decorated is used.  By default None.
    transform : callable, optional
        A optional function that takes a class and returns a class.  May be used
        to transform the characteristics/methods of the class, by default None

    Returns
    -------
    cls : Type
        The final concrete class backed by a backend widget.
    """

    def wrapper(cls: WidgetTypeVar) -> WidgetTypeVar:
        def __init__(self: object, **kwargs: Any) -> None:
            app = use_app()
            assert app.native
            widget = app.get_obj(widget_name or cls.__name__)
            if transform:
                widget = transform(widget)
            kwargs["widget_type"] = widget
            super(cls, self).__init__(**kwargs)  # type: ignore

        cls.__init__ = __init__  # type: ignore
        cls = merge_super_sigs(cls)
        return cls

    return wrapper(cls) if cls else wrapper


class EmptyWidget(ValuedContainerWidget[Any]):
    """A base widget with no value.

    This widget is primarily here to serve as a "hidden widget" to which a value or
    callback can be bound.
    """

    _hidden_value = inspect.Parameter.empty
    supports_none = True

    def get_value(self) -> Any:
        """Return value if one has been manually set... otherwise return Param.empty."""
        return self._hidden_value

    def set_value(self, value: Any) -> None:
        self._hidden_value = value

    def __repr__(self) -> str:
        """Return string repr (avoid looking for value)."""
        try:
            name = f"(name={self.name!r})" if self.name else ""
            return f"<{self.widget_type} {name}>"
        except AttributeError:  # pragma: no cover
            return f"<Uninitialized {self.widget_type}>"


@backend_widget
class Label(ValueWidget[str]):
    """A non-editable text display."""


@backend_widget
class LineEdit(ValueWidget[str]):
    """A one-line text editor."""


@backend_widget
class Password(ValueWidget[str]):
    """A one-line text editor that obscures input."""


@backend_widget
class LiteralEvalLineEdit(ValueWidget[str]):
    """A one-line text editor that evaluates strings as python literals."""

    supports_none = True


@backend_widget
class TextEdit(ValueWidget[str], _ReadOnlyMixin):  # type: ignore
    """A widget to edit and display both plain and rich text."""


@backend_widget
class DateTimeEdit(ValueWidget[datetime.datetime]):
    """A widget for editing dates and times."""


@backend_widget
class DateEdit(ValueWidget[datetime.date]):
    """A widget for editing dates."""


TV = TypeVar("TV", bound=Union[datetime.time, datetime.timedelta])


@backend_widget
class TimeEdit(ValueWidget[TV]):
    """A widget for editing times."""


@backend_widget
class PushButton(ButtonWidget):
    """A clickable command button."""


@backend_widget
class CheckBox(ButtonWidget):
    """A checkbox with a text label."""


@backend_widget
class RadioButton(ButtonWidget):
    """A radio button with a text label."""


@backend_widget
class SpinBox(RangedWidget[int]):
    """A widget to edit an integer with clickable up/down arrows."""


@backend_widget
class FloatSpinBox(RangedWidget[float]):
    """A widget to edit a float with clickable up/down arrows."""


@backend_widget
class ProgressBar(SliderWidget[float]):
    """A progress bar widget."""

    def increment(self, val: float | None = None) -> None:
        """Increase current value by step size, or provided value."""
        self.value = self.get_value() + (val if val is not None else self.step)

    def decrement(self, val: float | None = None) -> None:
        """Decrease current value by step size, or provided value."""
        self.value = self.get_value() - (val if val is not None else self.step)

    @property
    def step(self) -> float:
        """Step size for widget values."""
        return self._step

    @step.setter
    def step(self, value: float) -> None:
        self._step = value


@backend_widget
class Slider(SliderWidget[int]):
    """A slider widget to adjust an integer value within a range."""


@backend_widget
class FloatSlider(SliderWidget[float]):
    """A slider widget to adjust an integer value within a range."""


@backend_widget
class RangeSlider(MultiValuedSliderWidget):
    """A slider widget to adjust a range between two integer values within a range."""


@backend_widget
class FloatRangeSlider(MultiValuedSliderWidget):
    """A slider widget to adjust a range defined by two float values within a range."""


@merge_super_sigs
class LogSlider(TransformedRangedWidget):
    """A slider widget to adjust a numerical value logarithmically within a range.

    Parameters
    ----------
    base : Enum, Iterable, or Callable
        The base to use for the log, by default math.e.
    """

    _widget: protocols.SliderWidgetProtocol

    def __init__(
        self,
        min: float = 1,
        max: float = 100,
        base: float = math.e,
        tracking: bool = True,
        **kwargs: Unpack[WidgetKwargs],
    ):
        self._base = base
        app = use_app()
        assert app.native
        kwargs["widget_type"] = app.get_obj("Slider")
        super().__init__(min=min, max=max, **kwargs)
        self.tracking = tracking

    @property
    def tracking(self) -> bool:
        """Return whether slider tracking is enabled.

        If tracking is enabled (the default), the slider emits the changed()
        signal while the slider is being dragged. If tracking is disabled,
        the slider emits the changed() signal only when the user releases
        the slider.
        """
        return self._widget._mgui_get_tracking()

    @tracking.setter
    def tracking(self, value: bool) -> None:
        """Set whether slider tracking is enabled."""
        self._widget._mgui_set_tracking(value)

    @property
    def _scale(self) -> float:
        minv = math.log(self.min, self.base)
        maxv = math.log(self.max, self.base)
        return (maxv - minv) / (self._max_pos - self._min_pos)

    def _value_from_position(self, position: float) -> float:
        minv = math.log(self.min, self.base)
        return math.pow(self.base, minv + self._scale * (position - self._min_pos))

    def _position_from_value(self, value: float) -> float:
        minv = math.log(self.min, self.base)
        pos = (math.log(value, self.base) - minv) / self._scale + self._min_pos
        return int(pos)

    @property
    def base(self) -> float:
        """Return base used for the log."""
        return self._base

    @base.setter
    def base(self, base: float) -> None:
        prev = self.value
        self._base = base
        self.value = prev


@backend_widget
class ComboBox(CategoricalWidget):
    """A dropdown menu, allowing selection between multiple choices."""


@backend_widget
class Select(CategoricalWidget):
    """A list of options, allowing selection between multiple choices."""

    _allow_multiple = True


@merge_super_sigs
class RadioButtons(CategoricalWidget, _OrientationMixin):  # type: ignore
    """An exclusive group of radio buttons, providing a choice from multiple choices."""

    def __init__(
        self,
        choices: ChoicesType = (),
        orientation: str = "vertical",
        **kwargs: Unpack[WidgetKwargs],
    ) -> None:
        app = use_app()
        assert app.native
        kwargs["widget_type"] = app.get_obj("RadioButtons")
        super().__init__(choices=choices, **kwargs)
        self.orientation = orientation


@backend_widget
class Container(ContainerWidget[WidgetVar]):
    """A Widget to contain other widgets.

    Note that `Container` implements the
    [`typing.MutableSequence`][typing.MutableSequence]
    interface, so you can use it like a list to add and remove widgets.
    """


@backend_widget
class Dialog(DialogWidget):
    """A modal container."""


@backend_widget
class MainWindow(MainWindowWidget):
    """A Widget to contain other widgets, includes a menu bar."""


@merge_super_sigs
class FileEdit(ValuedContainerWidget[Union[Path, tuple[Path, ...], None]]):
    """A LineEdit widget with a button that opens a FileDialog.

    Parameters
    ----------
    mode : FileDialogMode or str
        - ``'r'`` returns one existing file.
        - ``'rm'`` return one or more existing files.
        - ``'w'`` return one file name that does not have to exist.
        - ``'d'`` returns one existing directory.
    filter : str, optional
        The filter is used to specify the kind of files that should be shown.
        It should be a glob-style string, like ``'*.png'`` (this may be
        backend-specific)
    """

    supports_none = True

    def __init__(
        self,
        mode: FileDialogMode = FileDialogMode.EXISTING_FILE,
        filter: str | None = None,
        value: Path | tuple[Path, ...] | _Undefined | None = Undefined,
        **kwargs: Unpack[ValuedContainerKwargs],
    ) -> None:
        # use empty string as a null value
        if value is None or value is Undefined:
            _line_edit_value = ""
        elif isinstance(value, (str, Path)):
            _line_edit_value = str(value)
        elif isinstance(value, (list, tuple)):
            _line_edit_value = ", ".join(os.fspath(p) for p in value)
        else:
            raise TypeError(
                f"value must be a string, or list/tuple of strings, got {type(value)}"
            )
        self.line_edit = LineEdit(value=_line_edit_value)
        self.choose_btn = PushButton()
        self.mode = mode  # sets the button text too
        self.filter = filter
        kwargs["widgets"] = [self.line_edit, self.choose_btn]
        kwargs["labels"] = False
        kwargs["layout"] = "horizontal"
        super().__init__(**kwargs)
        self.margins = (0, 0, 0, 0)
        self._show_file_dialog = use_app().get_obj("show_file_dialog")
        self.choose_btn.changed.connect(self._on_choose_clicked)
        self.line_edit.changed.connect(lambda: self.changed.emit(self.value))

    @property
    def mode(self) -> FileDialogMode:
        """Mode for the FileDialog."""
        return self._mode

    @mode.setter
    def mode(self, value: FileDialogMode | str) -> None:
        self._mode = FileDialogMode(value)
        self.choose_btn.text = self._btn_text

    @property
    def _btn_text(self) -> str:
        if self.mode is FileDialogMode.EXISTING_DIRECTORY:
            return "Choose directory"
        else:
            return "Select file" + ("s" if self.mode.name.endswith("S") else "")

    def _on_choose_clicked(self) -> None:
        _p = self.value
        if _p:
            start_path: Path = _p[0] if isinstance(_p, tuple) else _p
            _start_path: str | None = os.fspath(start_path.expanduser().absolute())
        else:
            _start_path = None
        result = self._show_file_dialog(
            self.mode,
            caption=self._btn_text,
            start_path=_start_path,
            filter=self.filter,
        )
        if result:
            self.value = result

    def get_value(self) -> tuple[Path, ...] | Path | None:
        """Return current value."""
        text = self.line_edit.value
        if self._nullable and not text:
            return None
        if self.mode is FileDialogMode.EXISTING_FILES:
            return tuple(Path(p) for p in text.split(", ") if p.strip())
        return Path(text)

    def set_value(self, value: Sequence[PathLike] | PathLike | None) -> None:
        """Set current file path."""
        if value is None and self._nullable:
            value = ""
        elif isinstance(value, (list, tuple)):
            value = ", ".join(os.fspath(Path(p).expanduser().absolute()) for p in value)
        elif isinstance(value, (str, Path)):
            value = os.fspath(Path(value).expanduser().absolute())
        else:
            raise TypeError(
                f"value must be a string, or list/tuple of strings, got {type(value)}"
            )
        self.line_edit.value = value

    def __repr__(self) -> str:
        """Return string representation."""
        return f"FileEdit(mode={self.mode.value!r}, value={self.value!r})"


_V0 = TypeVar("_V0", range, slice)


class _RangeOrSliceEdit(ValuedContainerWidget[_V0]):
    _value_type: type[_V0]

    def __init__(
        self,
        start: int = 0,
        stop: int = 10,
        step: int = 1,
        min: int | tuple[int, int, int] | None = None,
        max: int | tuple[int, int, int] | None = None,
        **kwargs: Unpack[ValuedContainerKwargs],
    ) -> None:
        value = kwargs.pop("value", None)  # type: ignore [typeddict-item]
        if value is not None and value is not Undefined:
            if not all(hasattr(value, x) for x in ("start", "stop", "step")):
                raise TypeError(f"Invalid value type for {type(self)}: {type(value)}")
            start, stop, step = value.start, value.stop, value.step
        minstart, minstop, minstep = self._validate_min_max(min, "min", -9999999)
        maxstart, maxstop, maxstep = self._validate_min_max(max, "max", 9999999)
        self.start = SpinBox(value=start, min=minstart, max=maxstart, name="start")
        self.stop = SpinBox(value=stop, min=minstop, max=maxstop, name="stop")

        if self._value_type is range:
            if stop >= start:
                minstep, maxstep = builtins.max(1, minstep), maxstep
            else:
                minstep, maxstep = -maxstep, -builtins.min(1, abs(minstep))
        self.step = SpinBox(value=step, min=minstep, max=maxstep, name="step")
        self.start.changed.connect(self._emit_current_value)
        self.stop.changed.connect(self._emit_current_value)
        self.step.changed.connect(self._emit_current_value)
        kwargs.setdefault("layout", "horizontal")
        kwargs.setdefault("labels", True)
        kwargs["widgets"] = [self.start, self.stop, self.step]
        super().__init__(**kwargs)

    @classmethod
    def _validate_min_max(
        cls, arg: int | tuple[int, int, int] | None, name: str, default: int
    ) -> tuple[int, int, int]:
        """Validate input to the min/max arguments."""
        if isinstance(arg, (int, float)):
            return (int(arg),) * 3
        elif isinstance(arg, (list, tuple)):
            if len(arg) != 3:
                raise ValueError(f"{name} sequence must be length 3")
            return cast("tuple[int, int, int]", tuple(int(x) for x in arg))
        elif arg is not None:
            raise TypeError("min must be an integer or a 3-tuple of integers")
        else:
            return (int(default),) * 3

    def _emit_current_value(self) -> None:
        return self.changed.emit(self.value)

    def get_value(self) -> _V0:
        """Return current value of the widget."""
        return self._value_type(self.start.value, self.stop.value, self.step.value)

    def set_value(self, value: _V0) -> None:
        """Set current file path."""
        if not isinstance(value, self._value_type):
            raise TypeError(f"value must be a {self._value_type}, got {type(value)}")
        self.start.value = value.start
        self.stop.value = value.stop
        self.step.value = value.step

    def __repr__(self) -> str:
        """Return string representation."""
        return f"<{self.__class__.__name__} value={self.value!r}>"


@merge_super_sigs
class RangeEdit(_RangeOrSliceEdit[range]):
    """A widget to represent a python range object, with start/stop/step.

    A range object produces a sequence of integers from start (inclusive)
    to stop (exclusive) by step.  range(i, j) produces i, i+1, i+2, ..., j-1.
    start defaults to 0, and stop is omitted!  range(4) produces 0, 1, 2, 3.
    These are exactly the valid indices for a list of 4 elements.
    When step is given, it specifies the increment (or decrement).

    Parameters
    ----------
    start : int, optional
        The range start value, by default 0
    stop : int, optional
        The range stop value, by default 10
    step : int, optional
        The range step value, by default 1
    """

    _value_type = range


class SliceEdit(_RangeOrSliceEdit[slice]):
    """A widget to represent `slice` objects, with start/stop/step.

    slice(stop)
    slice(start, stop[, step])

    Slice objects may be used for extended slicing (e.g. a[0:10:2])

    Parameters
    ----------
    start : int, optional
        The range start value, by default 0
    stop : int, optional
        The range stop value, by default 10
    step : int, optional
        The range step value, by default 1
    """

    _value_type = slice


class _ListEditChildWidget(ValuedContainerWidget[_V]):
    """A widget to represent a single element of a ListEdit widget."""

    def __init__(self, widget: BaseValueWidget[_V]):
        btn = PushButton(text="-")
        super().__init__(widgets=[widget, btn], layout="horizontal", labels=False)
        self.btn_minus = btn
        self.value_widget = widget
        self.margins = (0, 0, 0, 0)
        widget.changed.connect(self.changed.emit)
        btn.max_height = btn.max_width = use_app().get_obj("get_text_width")("-") + 4

    def get_value(self) -> Any:
        """Return value of the child widget."""
        return self.value_widget.value

    def set_value(self, value: Any) -> None:
        """Set value of the child widget."""
        self.value_widget.value = value


@merge_super_sigs
class ListEdit(ValuedContainerWidget[list[_V]]):
    """A widget to represent a list of values.

    A ListEdit container can create a list with multiple objects of same type. It
    will contain many child widgets and their value is represented as a Python list
    object. If a list is given as the initial value, types of child widgets are
    determined from the contents. Number of contents can be adjusted with +/-
    buttons.

    Parameters
    ----------
    value : Iterable, optional
        The starting value for the widget.
    nullable : bool
        This widget can't hold `None`, even with `nullable=True`.  For one that can,
        use [`OptionalEdit`][magicgui.widgets.OptionalEdit].
    options: dict, optional
        Widget options of child widgets.
    """

    def __init__(
        self,
        value: Iterable[_V] | _Undefined = Undefined,
        options: dict | None = None,
        **container_kwargs: Unpack[ValuedContainerKwargs],
    ) -> None:
        self._args_type: type | None = None
        container_kwargs.setdefault("layout", "horizontal")
        container_kwargs.setdefault("labels", False)
        super().__init__(**container_kwargs)
        self.margins = (0, 0, 0, 0)

        if not isinstance(value, _Undefined):
            # check type consistency
            types = {type(a) for a in value}
            if len(types) > 1:
                raise TypeError("values have inconsistent types.")
            if self._args_type is None:
                self._args_type = types.pop()
            _value: Iterable[_V] = value
        else:
            _value = []

        self._child_options = options or {}

        button_plus = PushButton(text="+", name="plus")

        self._insert_widget(0, button_plus)
        button_plus.changed.connect(lambda: self._append_value())

        for a in _value:
            self._append_value(a)

        self.btn_plus = button_plus

    @property
    def annotation(self) -> Any:
        """Return type annotation for the parameter represented by the widget.

        ForwardRefs will be resolve when setting the annotation. For ListEdit,
        annotation will be like 'list[str]'.
        """
        return self._annotation

    @annotation.setter
    def annotation(self, value: Any) -> None:
        if value is None:
            self._annotation = None
            self._args_type = None
            return

        value_resolved = resolve_single_type(value)
        if isinstance(value, (str, ForwardRef)):
            value = value_resolved
        # unwrap annotated (options are not needed to normalize `annotation`)
        while get_origin(value) is Annotated:
            value = get_args(value)[0]
        arg: type | None = None

        if value_resolved and value_resolved is not inspect.Parameter.empty:
            orig = get_origin(value_resolved) or value_resolved
            if not (safe_issubclass(orig, list) or isinstance(orig, list)):
                raise TypeError(
                    f"cannot set annotation {value} to {type(self).__name__}."
                )
            args = get_args(value)
            arg = args[0] if len(args) > 0 else None
            args_resolved = get_args(value_resolved)
            if len(args_resolved) > 0:
                value = list[args_resolved[0]]  # type: ignore
            else:
                value = list

        self._annotation = value
        self._args_type = arg

    def __delitem__(self, key: int | slice) -> None:
        """Delete child widget(s)."""
        if isinstance(key, int):
            self._pop_widget(key)
        elif isinstance(key, slice):
            for i in range(*key.indices(len(self))):
                self._pop_widget(i)
        else:
            raise TypeError(
                f"{self.__class__.__name__} indices must be integers or slices, got "
                f"{type(key).__name__}"
            )
        self.changed.emit(self.value)

    def _append_value(self, value: _V | _Undefined = Undefined) -> None:
        """Create a new child value widget and append it."""
        i = len(self) - 1

        _value_widget = create_widget(
            annotation=self._args_type,
            name=f"value_{i}",
            options=self._child_options,
        )
        widget = _ListEditChildWidget(cast("BaseValueWidget", _value_widget))

        # connect the minus-button-clicked event
        def _remove_me() -> None:
            self._pop_widget(self.index(widget))
            self.changed.emit(self.value)

        widget.btn_minus.changed.connect(_remove_me)
        self._insert_widget(i, widget)

        # Value must be set after new widget is inserted because it could be
        # valid only after same parent is shared between widgets.
        if value is Undefined and i > 0:
            # copy value from the previous child widget if possible
            value = self._get_child_widget(i - 1).value
        if value is not Undefined:
            widget.value = value

        widget.changed.connect(lambda: self.changed.emit(self.value))
        self.changed.emit(self.value)

    def _get_child_widget(self, key: int) -> _ListEditChildWidget[_V]:
        if key < 0:
            key += len(self) - 1
        if key < 0 or key >= len(self) - 1:
            raise IndexError("list index out of range")
        return self[key]  # type: ignore

    def _get_child_widgets(self, key: slice) -> list[_ListEditChildWidget[_V]]:
        key = slice(*key.indices(len(self) - 1))
        return self[key]  # type: ignore

    def get_value(self) -> list[_V]:
        """Return current value as a list object."""
        return list(ListDataView(self))

    def set_value(self, vals: Iterable[_V]) -> None:
        with self.changed.blocked():
            for _ in range(len(self) - 1):
                self._pop_widget(0)
            for v in vals:
                self._append_value(v)
        self.changed.emit(self.value)

    @property
    def data(self) -> ListDataView[_V]:
        """Return a data view of current value."""
        return ListDataView(self)

    @data.setter
    def data(self, vals: Iterable[_V]) -> None:
        self.value = vals  # type: ignore[assignment]


class ListDataView(Generic[_V]):
    """Data view of ListEdit."""

    def __init__(self, obj: ListEdit[_V]):
        self._obj = obj
        self._widgets = list(obj._list[:-1])

    def __repr__(self) -> str:
        """Return list-like representation."""
        return f"{self.__class__.__name__}({list(self)!r})"

    def __len__(self) -> int:
        """Length as a list."""
        return len(self._widgets)

    def __eq__(self, other: object) -> bool:
        """Compare as a list."""
        return list(self) == other

    @overload
    def __getitem__(self, i: int) -> _V: ...

    @overload
    def __getitem__(self, key: slice) -> list[_V]: ...

    def __getitem__(self, key: int | slice) -> _V | list[_V]:
        """Slice as a list."""
        if isinstance(key, int):
            return self._obj._get_child_widget(key).value
        elif isinstance(key, slice):
            return [w.value for w in self._obj._get_child_widgets(key)]
        else:
            raise TypeError(
                f"list indices must be integers or slices, not {type(key).__name__}"
            )

    @overload
    def __setitem__(self, key: int, value: _V) -> None: ...

    @overload
    def __setitem__(self, key: slice, value: _V | Iterable[_V]) -> None: ...

    def __setitem__(self, key: int | slice, value: _V | Iterable[_V]) -> None:
        """Update widget value."""
        if isinstance(key, int):
            self._obj._get_child_widget(key).value = cast("_V", value)
        elif isinstance(key, slice):
            with self._obj.changed.blocked():
                if isinstance(value, type(self._obj._get_child_widget(0).value)):
                    for w in self._obj._get_child_widgets(key):
                        w.value = value
                else:
                    value_list = list(value)  # type: ignore
                    if len(value_list) != len(self._obj._get_child_widgets(key)):
                        raise ValueError("Length of value does not match.")
                    for w, v in zip(
                        self._obj._get_child_widgets(key), value_list, strict=False
                    ):
                        w.value = v
            self._obj.changed.emit(self._obj.value)
        else:
            raise TypeError(
                f"list indices must be integers or slices, not {type(key).__name__}"
            )

    @overload
    def __delitem__(self, key: int) -> None: ...

    @overload
    def __delitem__(self, key: slice) -> None: ...

    def __delitem__(self, key: int | slice) -> None:
        """Delete widget at the key(s)."""
        self._obj.__delitem__(key)

    def __iter__(self) -> Iterator[_V]:
        """Iterate over values of child widgets."""
        for w in self._obj._get_child_widgets(slice(None)):
            yield w.value


@merge_super_sigs
class TupleEdit(ValuedContainerWidget[tuple]):
    """A widget to represent a tuple of values.

    A TupleEdit container has several child widgets of different type. Their value is
    represented as a Python tuple object. If a tuple is given as the initial value,
    types of child widgets are determined one by one. Unlike ListEdit, number of
    contents is not editable.

    Parameters
    ----------
    value : Iterable, optional
        The starting value for the widget.
    nullable : bool
        This widget can't hold `None`, even with `nullable=True`.  For one that can,
        use [`OptionalEdit`][magicgui.widgets.OptionalEdit].
    options: dict, optional
        Widget options of child widgets.
    """

    def __init__(
        self,
        value: Iterable | _Undefined = Undefined,
        *,
        options: dict[str, Any] | None = None,
        **container_kwargs: Unpack[ValuedContainerKwargs[tuple]],
    ) -> None:
        self._args_types: tuple[type, ...] | None = None
        container_kwargs.setdefault("labels", False)
        container_kwargs.setdefault("layout", "horizontal")
        super().__init__(**container_kwargs)
        self._child_options = options or {}
        self.margins = (0, 0, 0, 0)

        if not isinstance(value, _Undefined):
            if self._args_types is None:
                self._args_types = tuple(type(a) for a in value)
            _value: Iterable[Any] = value
        elif self._args_types is not None:
            _value = (Undefined,) * len(self._args_types)
        else:
            raise ValueError(
                "Either 'value' or 'annotation' must be specified in "
                f"{type(self).__name__}."
            )

        for a in _value:
            i = len(self)
            widget = cast(
                "BaseValueWidget",
                create_widget(
                    value=a,
                    annotation=self._args_types[i],
                    name=f"value_{i}",
                    options=self._child_options,
                ),
            )
            self._insert_widget(i, widget)
            widget.changed.connect(lambda: self.changed.emit(self.value))

    @property
    def annotation(self) -> Any:
        """Return type annotation for the parameter represented by the widget.

        ForwardRefs will be resolve when setting the annotation. For TupleEdit,
        annotation will be like 'tuple[str, int]'.
        """
        return self._annotation

    @annotation.setter
    def annotation(self, value: Any) -> None:
        if value is None:
            self._annotation = None
            self._args_types = None
            return

        value_resolved = resolve_single_type(value)
        if isinstance(value, (str, ForwardRef)):
            value = value_resolved
        # unwrap annotated (options are not needed to normalize `annotation`)
        while get_origin(value) is Annotated:
            value = get_args(value)[0]
        args: tuple[type, ...] | None = None

        if value_resolved and value_resolved is not inspect.Parameter.empty:
            orig = get_origin(value_resolved)
            if not (safe_issubclass(orig, tuple) or isinstance(orig, tuple)):
                raise TypeError(
                    f"cannot set annotation {value} to {type(self).__name__}."
                )
            args = get_args(value)
            args_resolved = get_args(value_resolved)
            value = tuple[args_resolved]  # type: ignore [valid-type]

        self._annotation = value
        self._args_types = args

    def get_value(self) -> tuple:
        """Return current value as a tuple."""
        return tuple(w.value for w in self._list)  # type: ignore

    def set_value(self, vals: Sequence[Any]) -> None:
        if len(vals) != len(self):
            raise ValueError("Length of tuple does not match.")

        with self.changed.blocked():
            for w, v in zip(self._list, vals, strict=False):
                w.value = v  # type: ignore
        self.changed.emit(self.value)


# kwargs that configure the OptionalEdit container itself (all others go to `inner`)
_OPTIONAL_EDIT_OWN_KWARGS = frozenset(
    {
        "name",
        "annotation",
        "label",
        "description",
        "tooltip",
        "visible",
        "enabled",
        "gui_only",
        "parent",
        "backend_kwargs",
        "bind",
    }
)


@merge_super_sigs
class OptionalEdit(ValuedContainerWidget[Union[_V, None]]):
    """A widget for an optional value: an inner widget plus a "None" checkbox.

    When the checkbox is checked, the value is `None` and the inner widget is
    disabled. Otherwise the value is the inner widget's value. magicgui uses this
    for every `T | None` input when the widget for `T` can't show `None` itself.

    The inner widget's settings (the keys of its `options`, e.g. `min` and `max`)
    can be read and set on the `OptionalEdit` itself, just as they can be passed to
    it. Its other attributes are available on `inner`.

    Parameters
    ----------
    value : Any, optional
        The starting value. `None` (the default) checks the "None" checkbox.
    inner_type : str or type, optional
        Widget type of the inner widget. By default it is picked from `annotation`
        (without the `None`), or from the type of `value`.
    **kwargs : Any
        Arguments for this container (`name`, `label`, `tooltip`, etc...). All other
        arguments (e.g. `min`, `max`) are passed to the inner widget.
    """

    supports_none = True

    def __init__(
        self,
        value: _V | _Undefined | None = Undefined,
        *,
        inner_type: str | type | None = None,
        **kwargs: Any,
    ) -> None:
        kwargs.pop("widget_type", None)
        kwargs.pop("nullable", None)
        own_kwargs = {
            k: kwargs.pop(k) for k in list(kwargs) if k in _OPTIONAL_EDIT_OWN_KWARGS
        }

        annotation = own_kwargs.get("annotation")
        if get_origin(annotation) is Annotated:
            # options in Annotated[...] have already been merged into kwargs
            annotation = get_args(annotation)[0]
        inner_annotation = _strip_optional(resolve_single_type(annotation))
        inner_value = Undefined if value is None else value
        if inner_type is None and inner_annotation in (None, inspect.Parameter.empty):
            if inner_value is Undefined:
                raise ValueError(
                    "OptionalEdit needs an `annotation`, a non-None `value`, or "
                    "an `inner_type`."
                )
            inner_annotation = type(inner_value)

        try:
            self.inner = create_widget(
                value=inner_value,
                annotation=inner_annotation,
                widget_type=inner_type,
                options={**kwargs, "nullable": False},
            )
        except Exception as e:
            cls = getattr(inner_type, "__name__", inner_type) or "the widget"
            val = "Undefined" if inner_value is Undefined else repr(inner_value)
            e.add_note(
                f"OptionalEdit failed to create {cls} for "
                f"`{inspect.formatannotation(inner_annotation)}`, with value={val} "
                "and nullable=False (value=Undefined means no starting value). "
                "If that widget can show None itself, set `supports_none = True` "
                "on its class; otherwise, it must accept value=Undefined, as "
                "magicgui's own widgets do."
            )
            raise
        is_none = value is None or value is Undefined
        self.none_checkbox = CheckBox(text="None", value=is_none)
        # so that the inner widget gets all the extra width (and checkboxes align)
        use_app().get_obj("keep_natural_width")(self.none_checkbox.native)
        self.inner.enabled = not is_none

        own_kwargs["widgets"] = [self.inner, self.none_checkbox]
        own_kwargs["layout"] = "horizontal"
        own_kwargs["labels"] = False
        super().__init__(nullable=True, **own_kwargs)
        self.margins = (0, 0, 0, 0)
        self.none_checkbox.changed.connect(self._on_none_toggled)
        if isinstance(self.inner, (BaseValueWidget, BaseContainerWidget)):
            self.inner.changed.connect(self._on_inner_changed)
        # the inner widget's settings (e.g. `max`) that are accessed on this widget.
        # Being set also marks the end of __init__ for __getattr__/__setattr__.
        self._forwarded = frozenset(
            k for k in self.inner.options if not hasattr(type(self), k)
        )

    def __getattr__(self, name: str) -> Any:
        """Return the inner widget's setting `name` (e.g. `max`)."""
        if "_forwarded" not in self.__dict__:
            return super().__getattr__(name)
        if name in self._forwarded:
            return getattr(self.inner, name)
        try:
            return super().__getattr__(name)
        except AttributeError:
            if not name.startswith("_") and hasattr(self.inner, name):
                raise AttributeError(self._use_inner_msg(name)) from None
            raise

    def __setattr__(self, name: str, value: Any) -> None:
        """Set the inner widget's setting `name` (e.g. `max`)."""
        if "_forwarded" in self.__dict__ and not name.startswith("_"):
            if name in self._forwarded:
                setattr(self.inner, name, value)
                return
            if (
                name not in self.__dict__
                and not hasattr(type(self), name)
                and hasattr(self.inner, name)
            ):
                raise AttributeError(self._use_inner_msg(name))
        super().__setattr__(name, value)

    def __dir__(self) -> list[str]:
        """Include the inner widget's settings."""
        return sorted({*super().__dir__(), *self.__dict__.get("_forwarded", ())})

    def _use_inner_msg(self, name: str) -> str:
        return (
            f"{type(self).__name__!r} object has no attribute {name!r}. It is an "
            f"attribute of the widget for the non-None value: use `.inner.{name}`"
        )

    def _on_none_toggled(self, is_none: bool) -> None:
        self.inner.enabled = not is_none
        self.changed.emit(self.value)

    def _on_inner_changed(self, *_: Any) -> None:
        if not self.none_checkbox.value:
            self.changed.emit(self.value)

    def get_value(self) -> _V | None:
        """Return `None` if the "None" checkbox is checked, else the inner value."""
        if self.none_checkbox.value:
            return None
        return cast("_V", self.inner.value)  # type: ignore [attr-defined]

    def set_value(self, value: _V | None) -> None:
        """Set the value: `None` checks the "None" checkbox."""
        if value is None:
            self.none_checkbox.value = True
        else:
            # inner first, so changed is emitted once (by inner or by the checkbox)
            self.inner.value = value  # type: ignore [attr-defined]
            self.none_checkbox.value = False

    @property
    def options(self) -> dict:
        """Return options currently being used in this widget (and its inner)."""
        return {**self.inner.options, **super().options}

    def __repr__(self) -> str:
        """Return string representation."""
        try:
            val = self.value if self._bound_value is Undefined else self._bound_value
            return (
                f"OptionalEdit(value={val!r}, "
                f"inner={self.inner.widget_type}, name={self.name!r})"
            )
        except AttributeError:  # pragma: no cover
            return "<Uninitialized OptionalEdit>"


@backend_widget
class ToolBar(ToolBarWidget):
    """Toolbar that contains a set of controls."""


@backend_widget
class StatusBar(StatusBarWidget):
    """Status bar that displays status information."""


@backend_widget
class MenuBar(MenuBarWidget):
    """Menu bar that contains multiple menus."""


@backend_widget
class Menu(MenuWidget):
    """A menu that contains actions."""


class _LabeledWidget(Container):
    """Simple container that wraps a widget and provides a label."""

    def __init__(  # type: ignore [misc]  # overlap between argument names
        self,
        widget: Widget,
        label: str | None = None,
        position: str = "left",
        **kwargs: Unpack[ContainerKwargs],
    ) -> None:
        kwargs["layout"] = "horizontal" if position in {"left", "right"} else "vertical"
        self._inner_widget = widget
        widget._labeled_widget_ref = ref(self)
        _visible = False if widget._explicitly_hidden else None
        self._label_widget = Label(value=label or widget.label, tooltip=widget.tooltip)
        super().__init__(**kwargs, visible=_visible)
        self.native_parent_changed.disconnect()  # don't need _LabeledWidget to trigger
        self.labels = False  # important to avoid infinite recursion during insert!
        self._inner_widget.label_changed.connect(self._on_label_change)
        for w in [self._label_widget, widget]:
            with w.native_parent_changed.blocked():
                self.append(w)
        self.margins = (0, 0, 0, 0)

    def __repr__(self) -> str:
        """Return string representation."""
        return f"Labeled{self._inner_widget!r}"

    @property
    def value(self) -> Any:
        return getattr(self._inner_widget, "value", None)

    @value.setter
    def value(self, value: Any) -> None:
        if hasattr(self._inner_widget, "value"):
            self._inner_widget.value = value

    @property
    def label(self) -> str:
        return self._label_widget.label

    @label.setter
    def label(self, label: str) -> None:
        self._label_widget.label = label

    def _on_label_change(self, value: str) -> None:
        self._label_widget.value = value

    @property
    def label_width(self) -> int:
        return self._label_widget.width

    @label_width.setter
    def label_width(self, width: int) -> None:
        self._label_widget.min_width = width


@backend_widget
class QuantityEdit(ValueWidget):
    """A combined `LineEdit` and `ComboBox` to edit a `pint.Quantity`."""
