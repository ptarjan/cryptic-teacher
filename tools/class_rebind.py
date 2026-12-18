"""Run a class's methods against another module's globals.

tools/edition_queue.py's dispatcher is built of mixin classes (the _Dispatch bases) that read the queue's
module-level names: its constants, helpers, gate readers and the standard modules it imports (`time`, `os`).
Tests and the queue itself rebind those names on edition_queue (`eq.time = fake`, `eq.log = ...`), and the
queue may run as __main__ and, in a test, again as `edition_queue`, each its own namespace. A class moved
into a module of its own (slot_balancer, rank_picker, unit_children) would look its names up in that module
instead, so a patch on edition_queue would no longer reach it, and importing edition_queue back from there
loads a second copy when the queue runs as a script.

`rebind(cls, ns)` is the move without that change: it returns a copy of `cls` whose functions are the same
code with `ns` (edition_queue's globals()) as their globals, so every name a method uses is looked up in
edition_queue's namespace, at call time, exactly as when the class stood in that file. Each call makes a
copy of its own, so two namespaces never share a class. The classes bound this way hold only functions and
plain values (no decorator, super() or annotation), which `rebind` checks.
"""
import types


def _function(f, ns):
    if f.__annotations__:
        raise TypeError(f"{f.__qualname__}: rebind does not carry annotations")
    if "__class__" in f.__code__.co_freevars:
        raise TypeError(f"{f.__qualname__}: rebind does not carry super() or __class__")
    g = types.FunctionType(f.__code__, ns, f.__name__, f.__defaults__, f.__closure__)
    g.__kwdefaults__ = f.__kwdefaults__
    g.__dict__.update(f.__dict__)
    g.__doc__ = f.__doc__
    g.__qualname__ = f.__qualname__
    g.__module__ = ns["__name__"]
    return g


def _member(value, ns):
    if isinstance(value, types.FunctionType):
        return _function(value, ns)
    if isinstance(value, (staticmethod, classmethod)):
        return type(value)(_function(value.__func__, ns))
    if isinstance(value, property):
        return property(*(None if f is None else _function(f, ns) for f in (value.fget, value.fset, value.fdel)), value.__doc__)
    return value


def rebind(cls, ns):
    """A copy of `cls` (same name, bases, attributes) whose methods run with `ns` as their globals."""
    body = {k: _member(v, ns) for k, v in vars(cls).items() if k not in ("__dict__", "__weakref__")}
    body["__module__"] = ns["__name__"]
    bound = type(cls)(cls.__name__, cls.__bases__, body)
    bound.__qualname__ = cls.__qualname__
    return bound
