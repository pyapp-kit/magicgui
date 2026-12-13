# migration guide

## v0.11.0 migration guide

*Unreleased*

### Inputs that can be `None` now get a "None" checkbox

Here's a function with two inputs that can be `None`:

```python
@magicgui
def f(x: int | None = None, s: str | None = None): ...
```

In magicgui 0.10, `x` was a plain spin box and `s` a plain text box.  Neither could
show `None`, so the function recieved `x=0` and `s="None"`.  For some types, such as
`bool`, `date`, `list` and `tuple[int, int]`, the GUI failed to build at all.

In 0.11, each of these inputs gets a "None" checkbox next to its usual widget.  While
the box is checked, the widget is greyed out and your function gets `None`.  In the
example above, both boxes start checked, so the function receives `x=None` and `s=None`.

### What you need to do

1. **Find the inputs that changed.**  In the functions you decorate with `@magicgui`
   or `@magic_factory`, and in your `@guiclass` classes, look for:

    - `Optional[...]`, `Union[..., None]` and `... | None`
    - `= None` defaults, even on inputs that aren't annotated as optional, like
      `x: int = None`
    - the `nullable` option, as in `@magicgui(x={"nullable": True})`.  Most widgets
      ignored it in 0.10; now it makes the input accept `None`, usually by adding a
      checkbox.

2. **Decide, for each one, whether `None` should be a choice in the GUI.**

    - If it should, make sure your function handles `None`, and read
      [Things to watch for](#things-to-watch-for).
    - If not, [remove the checkbox](#removing-the-checkbox).

3. **If your code manipulates input widgets directly** (`f.x.value`, `f.x.max`,
   `f.x.native`, ...), read [`f.x` is now an `OptionalEdit`](#fx-is-now-an-optionaledit).
   The sections after it cover `create_widget`, `get_widget_class` and custom widget
   classes.

### Which inputs get a checkbox

magicgui treats an input as *nullable* (able to be `None`) if any of these is true:

- it's annotated `T | None` (or `Optional[T]`)
- its default is `None`
- you pass the `nullable=True` option (in `@magicgui(x={...})`, `Annotated` or
  `register_type`)

unless you pass `nullable=False`, which overrides all three.

Most nullable inputs get a checkbox.  There are two kinds of exception, which work as
they did in 0.10.

1. **Widgets that can already show `None`:**

    - Dropdowns and other choice widgets: enums, `Literal`, inputs with a `choices`
      option, and types registered with choices, like napari layers.  Their `-----` entry
      means `None`.
    - `Path` and `Sequence[Path]` inputs: an empty `FileEdit` means `None`.
    - Widget classes that declare `supports_none = True`, such as `LiteralEvalLineEdit`
      (see [Custom widgets](#custom-widgets)).

1. **Values that aren't set by someone using the GUI:**

    - Inputs with a `bind` option, types registered with `bind` (like napari's `Viewer`),
      and `ProgressBar` inputs.  Their value comes from your code.
    - Inputs of a type magicgui doesn't know.  These get a hidden widget.
    - Return values (`-> int | None`).

Picking the widget with `widget_type` follows the same rule: on `x: int | None`,
`{"widget_type": "Slider"}` gives a slider with a checkbox, and
`{"widget_type": "LiteralEvalLineEdit"}` gives no checkbox.

magicgui adds the checkbox only when it builds the widget for you (with `@magicgui`,
`@magic_factory`, `@guiclass` or `create_widget`).  Calling a widget class directly,
like `SpinBox(nullable=True)`, never adds one.

#### `Literal` inputs

`Literal` inputs don't get a checkbox, but they do respect `nullable` now.  In 0.10,
`nullable` was ignored when you passed it in `@magicgui(x={...})` or in `Annotated`.
Now `nullable=True` adds the `-----` entry, and `nullable=False` removes it, even
from `Literal["a", "b", None]`.

Also, `x: Literal["a", "b"] = None` used to raise an error.  Now it gets a `-----`
entry.

### Removing the checkbox

If your function never needs `None`, remove `| None` and give a real default:

```python
def f(x: int | None = None): ...  # before
def f(x: int = 0): ...  # after
```

If other code still calls your function with `None`, keep the annotation and pass
`nullable=False`:

```python
@magicgui(sigma={"nullable": False})
def f(sigma: float | None = 1.0): ...
```

Like any widget option, `nullable` can also go in `Annotated` metadata or in
`register_type`.  magicgui 0.10 already accepts `nullable=False`, so you can add it
before you upgrade.

### Things to watch for

#### Inputs without a default start at `None`

For `x: int | None` with no default, the checkbox starts checked, so your function
receives `None` until someone unchecks it.  In 0.10, the input started at `0` (or
`""`, `False`, ...).  To start at a value, give a default (`x: int | None = 0`), or,
if you can't change the function, pass the `value` option:
`magicgui(func, x={"value": 0})`.

#### `x: int = None` gets a checkbox too

magicgui treats `x: int = None` as `x: int | None = None`.  Type checkers reject this
form, but magicgui accepts it for legacy reasons.  If `None` should be a choice, write
`x: int | None = None`.  If not, give a real default, like `x: int = 0`.

The same goes for `= None` used as a placeholder, with the real starting value in the
`value` option: `x: Annotated[float, {"value": 12.0}] = None` gets a checkbox
(unchecked, at `12.0`).  Write the default directly instead: `x: float = 12.0`.

#### Special "no value" values

If your function uses a value like `-1` or `""` to mean "no value", and the input is
annotated `T | None`, the GUI now has two ways to say "no value": that value, and the
checkbox.  If you used that value only because magicgui couldn't show `None`, you can
now use `None` instead (once you require `magicgui>=0.11`).  To keep only your value,
pass `nullable=False`.

#### Checks for the string `"None"`

For `s: str | None = None`, 0.10 passed the string `"None"`.  If your function checks
for that string, pass `nullable=False` to keep getting it.  Once you require
`magicgui>=0.11`, you can check for `None` instead.

#### `changed` callbacks

Note that callbacks connected to `f.x.changed` get `None` when the box is
checked, so they need to handle `None` as well.

### `f.x` is now an `OptionalEdit`

For an input with a checkbox, `f.x` is now an
[`OptionalEdit`][magicgui.widgets.OptionalEdit]: a small container holding the usual
widget and the checkbox.

```python
@magicgui
def f(x: int | None = None): ...


f.x  # a SpinBox in v0.10, an OptionalEdit in v0.11
f.x.inner  # the SpinBox
```

Most existing code that uses `f.x` keeps working:

- `value`, `changed`, `enabled`, `visible` and the other common widget attributes
  apply to the whole `OptionalEdit`.  `f.x.value` is `None` while the box is checked,
  and the spin box's value otherwise.  `f.x.enabled = False` disables both the spin
  box and the checkbox.
- The spin box's settings, such as `min`, `max` and `step`, work on `f.x` directly:
  `f.x.max = 10` sets the spin box's maximum.
- `f.x.parent` is still `f`.

Some things now need `f.x.inner`:

- The spin box's other attributes, such as `range`.  `f.x.range` raises an
  `AttributeError` that tells you to use `f.x.inner.range`.  But
  `hasattr(f.x, "range")` and `getattr(f.x, "range", default)` don't raise: they
  quietly return `False` or the default.  Search your code for those too.
- The spin box's Qt widget: `f.x.inner.native`.  `f.x.native` is now the
  `OptionalEdit`'s Qt widget (which is the widget you likely want anyway if you
  are adding it to a layout).
- `isinstance` checks: `isinstance(f.x, SpinBox)` and `isinstance(f.x, ValueWidget)`
  are now `False`.

This works on both 0.10 and 0.11:

```python
from magicgui.widgets.bases import BaseValueWidget

spin_box = getattr(f.x, "inner", f.x)  # the SpinBox, on either version
has_checkbox = spin_box is not f.x
isinstance(f.x, BaseValueWidget)  # use instead of isinstance(f.x, ValueWidget)
```

### `create_widget` and `get_widget_class`

Passing `value=None` now counts as a `None` default, so you get an `OptionalEdit`:

```python
get_widget_class(value=None, annotation=float, options={"value": 0.5})
# 0.10: (FloatSpinBox, {...})
# 0.11: (OptionalEdit, {..., "inner_type": FloatSpinBox})
```

If you passed `value=None` only as a placeholder, leave it out:
`get_widget_class(annotation=float, options={"value": 0.5})`.

`options={"value": None}` is different.  It has never made an input accept `None`:
the widget just starts at its usual value, such as `0.0`.  To get a checkbox, pass
`nullable=True` in `options`.

### Custom widgets

This section is for widget classes you wrote yourself and use for an input, through
`register_type(MyType, widget_type=MyWidget)` or
`@magicgui(x={"widget_type": MyWidget})`.  That includes `Container` subclasses that
have a `value`.

For `x: MyType | None = None`, magicgui now puts `MyWidget` inside an
`OptionalEdit`, unless `MyWidget` says it can show `None` itself.

#### If your widget can show `None`

Set `supports_none = True` on the class:

```python
from magicgui.widgets.bases import ValueWidget


class MyWidget(ValueWidget):
    supports_none = True
```

magicgui then uses `MyWidget` directly, with no checkbox, and creates it just as 0.10
did: for `x: MyType | None = None`, with `value=None` and `nullable=True`.  magicgui
0.10 ignores `supports_none`, so you can add it now.  You can also set it on a
widget class from another library: `TheirWidget.supports_none = True`.

Only do this if someone using the GUI can set your widget to `None` (for example by
clearing it), and this code works:

```python
w = MyWidget(value=None, nullable=True)
w.value = None
assert w.value is None
```

A widget that returns `[]` or `""` when it's empty doesn't count.

#### If your widget can't show `None`

`MyWidget` goes inside an `OptionalEdit`, which handles `None` so that `MyWidget`
doesn't have to.  magicgui creates it with slightly different arguments than in 0.10:

- `value=Undefined` instead of `value=None`.  `Undefined` (from `magicgui.types`)
  means "no starting value".  It's what `MyWidget` already gets for an input with no
  default.  A default other than `None` is passed as before.
- `nullable=False` instead of `nullable=True`.
- `annotation=MyType` instead of `Annotated[MyType | None, {...}]`.
- `name=""` and `label=None`.  The input's real name and label, and its `tooltip`,
  `visible` and `enabled` options, go to the `OptionalEdit` instead.

`f.reset_choices()` still calls `MyWidget.reset_choices()`.

If `MyWidget` breaks after you upgrade, look for these:

- **The GUI fails to build** with a note starting "OptionalEdit failed to create
  MyWidget", **or `MyWidget` shows `...`** (which is how `Undefined` prints).
  `MyWidget.__init__` is setting `Undefined` as its value.  Set the value only when
  there is one: `if value is not Undefined: self.value = value`.
- **There are two "None" controls**: `MyWidget`'s own, and the checkbox.  Set
  `supports_none = True`.
- **`self.name` or `self.label` is `""`.**  Use `self.name or self.parent.name`
  (and likewise for `label`).  This works on 0.10 too, but only once the widget is in
  the GUI: during `__init__`, `self.parent` is still `None`.
- **`self.parent` is the `OptionalEdit`, not `f`.**  Follow `.parent` up until you
  reach the container you need.

## v0.3.0 migration guide

*October, 2021*

Version 0.3.0 of magicgui introduced some changes to the events and callbacks API.
See <https://github.com/pyapp-kit/magicgui/pull/253> for details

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
and the *backend* is available at`widget.native`.  If you are incorporating
magicgui widgets into a larger Qt-based GUI, please note that you will want
to use`widget.native` instead of `widget`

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
