# migration guide

## v0.11.0 migration guide

*Unreleased*

Every input whose type is `T | None` now gets a widget that can actually hold
`None`.  Before, most widgets ignored this, and your function received a made-up
value instead (`0` for numbers, the string `"None"` for text), or the widget failed
to build (e.g. `bool`, `date`, `list` and `tuple`).

To find the inputs this affects, look for `Optional[`, `| None` and `= None` in the
functions and classes you give to magicgui, and check them against the list below.

An input counts as `T | None` if it is annotated `T | None` (or `Optional[T]`).  For
such inputs:

- Widgets that can show `None` themselves are unchanged:
    - widgets with choices (`ComboBox`, `RadioButtons`, `Select` and their
      subclasses), which have an empty choice.  This covers enums, `Literal`, the
      `choices` option, and any type registered with `register_type(T, choices=...)`,
      such as napari layers and `napari.types.*Data`.
    - `FileEdit` (`Path`, `Sequence[Path]`), which treats empty text as `None`.
    - the hidden `EmptyWidget` used for unknown types.
- Parameters with a `bind` are unchanged, because the user never chooses their value.
  This includes types registered with a `bind` (such as napari's `Viewer`), and
  `ProgressBar` parameters, which are bound to the progress bar itself.
- Widgets you create yourself (e.g. `SpinBox(value=None)`) are unchanged.
- All other widgets are put inside a new
  [`OptionalEdit`][magicgui.widgets.OptionalEdit]: the widget for `T` plus a "None"
  checkbox.  When the box is ticked, the value is `None`.  This also happens when you
  choose the widget with `widget_type`: the class you name becomes the widget inside
  the `OptionalEdit`.

!!! warning
    magicgui also treats `x: int = None` as `x: int | None = None`.  That annotation
    is invalid typing (type checkers reject it), and is accepted only so that older
    code keeps working.  Don't use it: write `x: int | None = None`.

To get the old widget back (without the checkbox), on both old and new versions of
magicgui, either drop `| None` from the annotation (if the function can't take `None`
anyway), or pass the option `nullable=False`:

```python
@magicgui(sigma={"nullable": False})
def f(sigma: float | None = 1.0): ...
```

`nullable=False` also works in `Annotated` metadata
(`Annotated[float | None, {"nullable": False}]`) and in
`register_type(T, ..., nullable=False)`.  It is also the quickest fix for a `None`
default that is only a placeholder, e.g. when the real starting value is in a `value`
option (`x: Annotated[float, {"value": 12.0}] = None`).  For `Literal[..., None]`,
`nullable=False` now always removes the `None` choice.

### Your function can now receive `None`

```python
@magicgui
def f(x: int | None = None, s: str | None = None): ...


f()  # before: f(0, "None")   now: f(None, None)
```

If your function can't handle `None`, don't declare it: `Optional[T]` means "can be
`None`", not "has a default".  A parameter like `size: Optional[float] = 512` now
shows a "None" checkbox, and your function (and any callback connected to `changed`)
gets `None` if the user ticks it.

An optional input with no default, like `x: int | None`, now starts as `None` (with
the box ticked).  Before, it started at the widget's own default (e.g. `0`).

### The widget for an optional input is an `OptionalEdit`

For `x: int | None`, `gui.x` is now an `OptionalEdit`, and the `SpinBox` is
`gui.x.inner`.

- Settings of the inner widget (the keys of its `options`, e.g. `min`, `max` and
  `step`) can be read and set on `gui.x` itself, as before: `gui.x.max = 10`.
- Other attributes of the inner widget are on `gui.x.inner`.  Using them on `gui.x`
  raises an `AttributeError` that says so.  So `hasattr(gui.x, name)` is `False`,
  and `getattr(gui.x, name, default)` returns `default`.
- `isinstance(gui.x, SpinBox)` is now `False`.  To support old and new versions of
  magicgui, use `getattr(gui.x, "inner", gui.x)`.  (In tests, note that this also
  passes if an input you meant to keep bare was wrapped.)
- `gui.x.native` is the native widget of the whole `OptionalEdit` (holding both the
  inner widget and the checkbox), so e.g. `gui.x.native.setFocus()` acts on that.
  The native widget of the `SpinBox` is `gui.x.inner.native`.
- The inner widget's `parent` is the `OptionalEdit`, not your container, so a custom
  widget that finds its siblings through `self.parent` must go one level further up.
- `reset_choices()` on the container still reaches the inner widget.

### `None` as a starting value makes an input optional

`create_widget` and `get_widget_class` treat their `value` argument like a parameter
default: if it is `None`, the input is optional, even when `options` holds a
different `value`.  So `get_widget_class(None, float, {"value": 0.5})` now returns an
`OptionalEdit`.  If you have no starting value, leave `value` out:
`get_widget_class(annotation=float, options={"value": 0.5})`.  A `value` in `options`
(or `{"value": None}` in `@magicgui(x=...)`) never makes an input optional.

`nullable=True` (e.g. `options={"nullable": True}`), which most widgets used to
ignore, now adds the "None" checkbox too.

If you used your own stand-in for `None` (such as `-1`, or `""` or `"None"` for text),
you can use `None` itself once you require magicgui 0.11.  Until then, keep the
stand-in, and pass `nullable=False` if the input is annotated `T | None`.

### Custom widgets

This applies to any widget class that magicgui picks for an optional input: one you
registered with `register_type`, or named with `widget_type` (in options or in
`Annotated`), including `Container` and `ValuedContainerWidget` subclasses.

magicgui puts the class inside an `OptionalEdit`, and creates it as the widget for
`T`: it gets the annotation without `| None`, `nullable=False`, and `value=Undefined`
(not `None`) when the starting value is `None`.  `label` and `tooltip` go to the
`OptionalEdit`.  Typical signs that one of your classes is now wrapped: errors that
mention `_Undefined`, two "None" controls, or `self.parent` lookups that find nothing.

If your class can hold `None` (it accepts `value=None` when created and
`.value = None`, and then returns `None`), set the class attribute
`supports_none = True`, and magicgui uses it as it is.  Don't set it if the widget
only returns an empty value such as `[]`.

```python
from magicgui.widgets.bases import ValueWidget


class MyNullableEdit(ValueWidget):
    supports_none = True
```

Older versions of magicgui ignore this attribute, so you can add it without
requiring a newer magicgui.  For a class from a library you depend on, you can set
it from your own code until the library does: `TheirWidget.supports_none = True`.

## v0.3.0 migration guide

*October, 2021*

Version 0.3.0 of magicgui introduced some changes to the events and callbacks API.
See https://github.com/pyapp-kit/magicgui/pull/253 for details

### Callbacks now receive the value directly, instead of an `Event` object

magicgui 0.3.0 is now using [psygnal](https://github.com/tlambert03/psygnal)
as its event/callback handler.

Callbacks connected to `widget.changed` (and other event emitters) may now receive the
value(s) directly, instead of an event object:

```python title="👎 Old Method (< v0.3.0)"
@widget.changed.connect
def my_callback(event):
    # event was an `Event` object with a `value` attribute
    new_value = event.value
```

Existing code using callbacks with a single positional
argument will continue to receive a single Event object (and a
warning will be shown, until v0.4.0 where it will become an error).

To silence the warning and opt in to the new pattern of receiving
value directly, you can do one of two things:

1. type hint your single positional argument as *anything* other than `magicgui.events.Event`
2. provide a callback that takes no arguments

```python title="👍 New Method (>= v0.3.0)"
@widget.changed.connect
def my_callback(new_value: int): ...  # use new_value directly


# or, if you don't need to use new_value
@widget.changed.connect
def my_callback():
    # something that didn't need the value
    ...
```

### Event emitters take no keyword arguments

For the few packages who were manually emitting change events,
you should no longer provide the `value=` keyword when emitting.

```python title="👎 Old Method (< v0.3.0)"
widget.changed(value="whatever")
```

```python title="👍 New Method (>= v0.3.0)"
widget.changed.emit("whatever")
# OR (if you prefer the direct __call__ syntax)
widget.changed("whatever")
```

## v0.2.0 migration guide

*December, 2020*

Version 0.2.0 of magicgui was a complete rewrite that introduced a couple
breaking API changes

### `.Gui()` attribute removed

Before `v0.2.0`, the [`magicgui.magicgui`][magicgui.magicgui] decorator added a `Gui` attribute to
the decorated function that was to be called to instantiate a widget.  In `v0.2.0`
the object returned from the [`magicgui.magicgui`][magicgui.magicgui] decorator is already an
instantiated [`magicgui.widgets.Widget`][magicgui.widgets.Widget].

```python title="👎 Old Method (< v0.2.0)"
from magicgui import magicgui, event_loop


@magicgui
def function(x, y): ...


with event_loop():
    gui = function.Gui(show=True)
```

```python title="👍 New Method (>= v0.2.0)"
from magicgui import magicgui


@magicgui
def function(x, y): ...


function.show(run=True)
```


### New base widget type

Before `v0.2.0`, the `Gui()` object returned by the [`magicgui.magicgui`][magicgui.magicgui]
decorator was a `MagicGuiBase` widget class, which in turn was a *direct
subclass* of a backend widget, such as a
[`QtWidgets.QWidget`](https://doc.qt.io/qt-5/qwidget.html).  In `v0.2.0`, all
widgets derive from [`magicgui.widgets.Widget``][magicgui.widgets.Widget],
and the *backend* is available at `widget.native`.  If you are incorporating
magicgui widgets into a larger Qt-based GUI, please note that you will want
to use `widget.native` instead of `widget`

```python
from magicgui import magicgui, use_app

use_app("qt")


@magicgui
def function(x, y): ...
```

```python
>>> print(type(function))
<class 'magicgui.widgets.FunctionGui'>
>>> print(type(function.native))
<class 'PyQt5.QtWidgets.QWidget'>
```

### Starting the application

It is now easier to show a widget and start an application by calling
`widget.show(run=True)`. Calling `show(run=True)` will *immediately* block
execution of your script and show the widget.  If you wanted to (for instance)
show *multiple* widgets next to each other, then you would still want to use the
`event_loop` context manager:

```python
from magicgui import magicgui, event_loop


@magicgui
def function_a(x=1, y=3): ...


@magicgui
def function_b(z="asdf"): ...


with event_loop():
    function_a.show()
    function_b.show()
# both widgets will show (though b may be on top of a)
```

### Getting and setting values

To get or set the value of a widget programmatically, you no
longer set the corresponding widget attribute directly, but rather
use the `widget.value` attribute:

!!!danger "**Old Method 👎**"
    `gui.x` used to be a
    [descriptor](https://docs.python.org/3/glossary.html#term-descriptor) object
    to get/set the value, but the actual underlying widget was at `gui.x_widget`

    ```python
    gui = function.Gui()
    gui.x = 10
    ```

!!!tip "**New Method 👍**"
    now `function.x` IS the widget, and you set its value with
    `function.x.value`

    ```python
    function.x.value = 10
    ```

### Connecting callbacks to events

When binding callbacks to change events, you no longer connect to
`gui.<name>_changed`, you now connect to `function.<name>.changed`:

```python title="👎 Old Method (< v0.2.0)"
gui = function.Gui()
gui.x_changed.connect(my_callback)
```

```python title="👍 New Method (>= v0.2.0)"
function.x.changed.connect(my_callback)
```

### Renamed

- `Widget.refresh_choices` has been renamed to `Widget.reset_choices`.

- `@magicgui(result=True)` has been renamed to `@magicgui(result_widget=True)`
