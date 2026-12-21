"""# Callable functions demo

Choose a function to display its inputs, then click Run to see the result.
Clearing the selection removes the form and its Run button.
"""

from magicgui import magicgui, widgets


def greet(name: str = "World") -> str:
    return f"Hello, {name}!"


def add(x: int = 1, y: int = 2) -> int:
    return x + y


# Each choice pairs a display label with the function itself.
selector = widgets.ComboBox(
    choices=[("Greet", greet), ("Add", add)], value=greet, nullable=True
)
example = widgets.Container(widgets=[selector], labels=False)


@selector.changed.connect
def update(func):
    # Keep the selector and replace the previous form, including its Run button.
    del example[1:]
    if func is not None:
        example.append(magicgui(func, result_widget=True))


update(selector.value)
example.show(run=True)
