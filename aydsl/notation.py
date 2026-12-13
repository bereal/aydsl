"""Parse the rhythmic notation and expand one cycle at a time."""

from dataclasses import dataclass
from fractions import Fraction
import re


_TOKEN = re.compile(r"[\[\]<>(),]|[^\s\[\]<>(),]+")
_NOTE = re.compile(r"([a-g])([#b♯♭]?)([1-8])(?::([0-9]{1,2}))?", re.IGNORECASE)
_PITCH = dict(c=0, d=2, e=4, f=5, g=7, a=9, b=11)
_ACCIDENTAL = {"": 0, "#": 1, "b": -1, "♯": 1, "♭": -1}


@dataclass(frozen=True)
class Atom:
    pitch: int | None
    volume: int | None = None
    sound: str | None = None


@dataclass(frozen=True)
class Sequence:
    children: tuple["Node", ...]


@dataclass(frozen=True)
class Alternate:
    children: tuple["Node", ...]


@dataclass(frozen=True)
class Parallel:
    children: tuple[Sequence, ...]


Node = Atom | Sequence | Alternate | Parallel


@dataclass(frozen=True)
class Span:
    start: Fraction
    end: Fraction
    atom: Atom


def parse(source: str) -> Sequence:
    tokens = iter(_TOKEN.finditer(source))
    current = next(tokens, None)

    def advance():
        nonlocal current
        token = current
        current = next(tokens, None)
        return token

    def fail(message):
        column = current.start() + 1 if current else len(source) + 1
        raise ValueError(f"{message} at character {column}")

    def sequence(stops, sound=None):
        children = []
        while current and current[0] not in stops:
            if current[0].startswith("!"):
                sound = current[0][1:]
                if not sound.isidentifier():
                    fail("expected a sound name after '!'")
                advance()
                if not current or current[0] in stops or current[0].startswith("!"):
                    fail("expected a note, rest or group after sound change")
            if current[0] == "(":
                advance()
                # Keep the local sound scope but share the parent's rhythm.
                children.extend(sequence({")"}, sound).children)
                if not current:
                    fail("expected ')'")
                advance()
            else:
                children.append(atom(sound))
        if not children:
            fail("expected a note, rest or group")
        return Sequence(tuple(children))

    def atom(sound):
        token = current[0]
        if token == "[":
            advance()
            branches = [sequence({",", "]"}, sound)]
            while current and current[0] == ",":
                advance()
                branches.append(sequence({",", "]"}, sound))
            if not current:
                fail("expected ']'")
            advance()
            return branches[0] if len(branches) == 1 else Parallel(tuple(branches))
        if token == "<":
            advance()
            alternatives = sequence({">"}, sound)
            if not current:
                fail("expected '>'")
            advance()
            return Alternate(alternatives.children)
        if token in {"~", "-"}:
            advance()
            return Atom(None, sound=sound)
        match = _NOTE.fullmatch(token)
        if not match:
            fail(f"unexpected token {token!r}")
        name, accidental, octave, volume_text = match.groups()
        pitch = 12 * (int(octave) - 1) + _PITCH[name.lower()] + _ACCIDENTAL[accidental.lower()]
        if not 0 <= pitch < 96:
            fail(f"note {token!r} is outside C1–B8")
        volume = int(volume_text) if volume_text is not None else None
        if volume is not None and volume > 15:
            fail("note volume must be 0–15")
        advance()
        return Atom(pitch, volume, sound)

    return sequence(set())


def sound_names(node: Node):
    if isinstance(node, Atom):
        if node.sound is not None:
            yield node.sound
    else:
        for child in node.children:
            yield from sound_names(child)


def spans(node: Node, cycle: int, start=Fraction(0), end=Fraction(1)):
    if isinstance(node, Atom):
        yield Span(start, end, node)
    elif isinstance(node, Alternate):
        repeat, index = divmod(cycle, len(node.children))
        yield from spans(node.children[index], repeat, start, end)
    elif isinstance(node, Parallel):
        for sequence in node.children:
            yield from spans(sequence, cycle, start, end)
    else:
        length = (end - start) / len(node.children)
        for index, child in enumerate(node.children):
            yield from spans(child, cycle, start + index * length, start + (index + 1) * length)
