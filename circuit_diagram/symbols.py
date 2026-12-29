"""Symbol art: the drawing primitives and one builder per component type.

Symbols are built in a **local frame**: the segment runs along ``x`` from
``-length/2`` to ``+length/2``, with the component's first pin at negative ``x``
and ``y`` perpendicular. The renderer rotates and translates that frame into
place, so a symbol never needs to know its own orientation. All coordinates and
widths are in grid units; scaling to output pixels happens once, at the root of
the SVG.

Shapes and proportions are locked art -- see ``docs/art.md`` before changing
them.

**The joint contract.** Two things meet at every endpoint, and how they meet is
uniform across the whole symbol set:

* **Every line end is a round cap, centred on the point it joins.** Wires, all
  leads, the resistor's zigzag, the inductor's coil, the ground stub and bars,
  the switch blade. Two segments meeting at an angle then look joined rather
  than notched, and -- where a component's own end is round too (R, L) -- the
  two caps are concentric and identical, because the wire and both body paths
  are stroked at the same ``STROKE``. They merge into one full disc: no seam to
  hide, and nothing overshooting into the body.
* **A body always paints over the wire running into it.** :func:`leads` marks
  both stubs ``under=True`` and ``render.py`` paints them first, so a lead
  ending on a body *edge* -- a source outline, a capacitor plate, a block or
  triangle side, a switch contact -- disappears under it. A builder's own
  primitives are therefore listed in painting order, bottom first.
* **:func:`lead_stop` is the only place a lead's inner endpoint is decided.**
  Corner rounding recomputes trimmed stubs from it, so it cannot drift from
  what the builders draw. It also absorbs the joints the shared-centre rule
  does not fit: a body stroked thinner than the wire cannot cover a cap centred
  on its own line, so the capacitors and the amplifier's back edge hold their
  lead out by half the stroke difference, and the amplifier's apex -- an
  angled joint, not a square one -- pushes its lead in instead.

:func:`leads` is assumed elsewhere (corner rounding) to return the tail of every
builder's list -- 0 or 2 primitives, always last. True today for every builder
that calls it; keep it that way.
"""
from __future__ import annotations

from dataclasses import dataclass

import math

from .model import Component
from .style import (
    AMP_APEX_INSET,
    OPAMP_SIZE,
    PAPER,
    ARROW_HEAD_LENGTH,
    ARROW_HEAD_WIDTH,
    ARROW_LENGTH,
    ARROW_SHAFT_WIDTH,
    BLACK,
    BODY_LENGTH,
    CAP_BOW,
    CAP_GAP,
    CAP_GAP_STRAIGHT,
    CAP_PLATE_LENGTH,
    CAP_STROKE,
    DIAMOND_HALF,
    GLYPH_LENGTH,
    GLYPH_FLAT_OFFSET,
    GLYPH_MINUS_OFFSET,
    GLYPH_PLUS_OFFSET,
    GLYPH_STROKE,
    GROUND_BAR_1,
    GROUND_BAR_2,
    DIODE_BAR,
    DIODE_HEIGHT,
    DIODE_LENGTH,
    GROUND_BAR_3,
    GROUND_BAR_GAP,
    GROUND_SHIFT,
    INDUCTOR_HEIGHT,
    INDUCTOR_JOG,
    INDUCTOR_LENGTH,
    LINECAP,
    LINEJOIN,
    NODE_RADIUS,
    R_AMPLITUDE,
    SOURCE_RADIUS,
    STROKE,
    WINDING_STROKE,
    STROKE_AMP,
    SWITCH_CONTACT,
    SWITCH_OPEN_HALF,
    SWITCH_OPEN_REACH,
    TERMINAL_RADIUS,
    GREY_TERMINAL_STROKE,
)

# --- primitives -------------------------------------------------------------


@dataclass(frozen=True)
class Path:
    d: str
    stroke: str
    width: float = STROKE
    fill: str = "none"
    linejoin: str = LINEJOIN
    linecap: str = LINECAP
    #: Render-time paint-order hint only -- see leads(). True means "paint this
    #: before (under) whatever else is in the same component's group." Never
    #: inspected by corners.py or by anything that reasons about a component's
    #: *semantic* geometry; only render.py's emission reads it.
    under: bool = False


@dataclass(frozen=True)
class Circle:
    cx: float
    cy: float
    r: float
    stroke: str
    width: float = STROKE
    fill: str = "none"
    under: bool = False


Primitive = Path | Circle


def line(x1: float, y1: float, x2: float, y2: float, stroke: str,
         width: float = STROKE, linecap: str | None = None,
         under: bool = False) -> Path:
    """A straight line. ``linecap`` overrides the ``Path`` dataclass default
    (``LINECAP``, i.e. butt) when given; leave it ``None`` to inherit that."""
    kw = {} if linecap is None else {"linecap": linecap}
    return Path(f"M {x1:g},{y1:g} L {x2:g},{y2:g}", stroke, width,
                under=under, **kw)


def leads(length: float, stops: tuple[float, float], stroke: str,
          width: float = STROKE) -> list[Primitive]:
    """The straight wire either side of a body.

    ``stops`` is :func:`lead_stop` for the component: how far from the local
    frame's centre each lead's inner endpoint sits, first pin's side first. The
    two are equal for every symmetric symbol; the amplifier is a triangle and
    needs different treatment at its flat back edge and its apex.

    Body geometry is fixed by the art, so a longer segment grows its leads
    rather than stretching the symbol.

    Both stubs are round-capped and marked ``under=True``: every joint is a
    round cap centred on the point it joins, and a wire's connection point is
    hidden by the component it runs into rather than sitting on top of it. See
    the joint contract in this module's docstring.
    """
    half = length / 2.0
    a, b = stops
    out: list[Primitive] = []
    if half - max(a, b) > 1e-9:
        out.append(line(-half, 0, -a, 0, stroke, width,
                        under=True, linecap="round"))
        out.append(line(b, 0, half, 0, stroke, width,
                        under=True, linecap="round"))
    return out


def _level(angle: float) -> tuple[float, float]:
    """The page's horizontal, in the frame of a segment turned by ``angle``.

    A sign inside a symbol is read on the page, so it is drawn level whichever
    way the symbol runs. On an upright segment that is across the axis, which
    is where the signs were always drawn, and it is given the same way round
    there so that such a figure is drawn exactly as before.
    """
    c, s = round(math.cos(angle), 12), round(-math.sin(angle), 12)
    if s < 0 or (s == 0 and c < 0):
        c, s = -c, -s
    return c + 0.0, s + 0.0


def _plus(cx: float, arm: float, stroke: str, width: float = STROKE,
          angle: float = 0.0) -> list[Path]:
    """A ``+`` centred at ``(cx, 0)``, upright on the page."""
    c, s = _level(angle)
    if not s or not c:      # along the axis and across it: either way round
        return [
            line(cx - arm, 0, cx + arm, 0, stroke, width),
            line(cx, -arm, cx, arm, stroke, width),
        ]
    return [
        line(cx - arm * c, -arm * s, cx + arm * c, arm * s, stroke, width),
        line(cx + arm * s, -arm * c, cx - arm * s, arm * c, stroke, width),
    ]


def _minus(cx: float, arm: float, stroke: str, width: float = STROKE,
           angle: float = math.pi / 2.0) -> list[Path]:
    """A minus sign centred at ``(cx, 0)``, level on the page.

    ``angle`` is the way the segment runs. On an upright one the sign lies
    across the axis; on a flat one, along it.
    """
    c, s = _level(angle)
    return [line(cx - arm * c, -arm * s, cx + arm * c, arm * s, stroke, width)]


def _arrow(x1: float, x2: float, stroke: str, head: float,
           head_width: float, width: float = STROKE) -> list[Primitive]:
    """A filled-head arrow along the local axis, from ``x1`` to ``x2``.

    ``head`` is the head's length along the axis, ``head_width`` its full width
    across. They are set separately, so neither is derived from the other.
    """
    d = 1.0 if x2 > x1 else -1.0
    back = x2 - d * head
    hw = head_width / 2.0
    return [
        line(x1, 0, back, 0, stroke, width),
        # width=0: the head is filled, and a stroke on top of a fill grows
        # outward from the centreline -- worst at the miter corners -- making
        # the rendered base visibly wider than the specified head_width.
        # Fill-only makes the rendered shape exactly its mathematical one.
        Path(f"M {x2:g},0 L {back:g},{hw:g} L {back:g},{-hw:g} Z",
             stroke, 0, fill=stroke),
    ]


# --- resistor --------------------------------------------------------------
#
# Along the axis, a zigzag 49.525 long takes 4.7 for the half stroke entering and
# leaving and 8.025 for each full stroke. Normalised below so that it is exactly
# BODY_LENGTH long. Its height is measured (R_AMPLITUDE). See docs/art.md.

_R_END = 0.0949016       # 4.7 / 49.525
_R_STEP = 0.1620394      # 8.025 / 49.525


def resistor(comp: Component, length: float) -> list[Primitive]:
    # The first excursion goes to the +y side of the axis -- a design choice
    # overriding the book, which goes to -y. Amplitude and period are
    # unaffected; only the sign flips, so the whole waveform mirrors.
    body = BODY_LENGTH
    amp, end, step = R_AMPLITUDE, _R_END * body, _R_STEP * body
    x, y = -body / 2.0, 0.0
    parts = [f"M {x:g},{y:g}"]
    for dx, dy in [(end, amp)] + [(step, -2 * amp), (step, 2 * amp)] * 2 + [
            (step, -2 * amp), (end, amp)]:
        x, y = x + dx, y + dy
        parts.append(f"L {x:g},{y:g}")
    # Round joins and caps: the zigzag's peaks are rounded rather than sharp,
    # overriding the book-matching bevel used elsewhere, and its two ends are
    # round because that is what the lead meets there. Zigzag and lead both end
    # at +/-body/2, so the two round caps are concentric, and the zigzag's, the
    # thicker of the two, covers the lead's.
    return [Path(" ".join(parts), comp.type.color, WINDING_STROKE,
                 linejoin="round", linecap="round"),
            *leads(length, lead_stop(comp), BLACK)]


# --- sources ---------------------------------------------------------------
#
# Independent is a circle, dependent a diamond; the colour is carried by the
# component type, because sources split by quantity rather than dependence.

def _shape(comp: Component) -> Primitive:
    """The source outline.

    Dependent sources are diamonds and independent ones circles, and the two are
    not the same size in the art -- see docs/art.md. Both are stroked at STROKE,
    so a lead ending on the outline's centreline is exactly covered by it;
    ``lead_stop()`` carries each one's axial extent.
    """
    color = comp.type.color
    if comp.type.name in ("v", "i"):
        r = DIAMOND_HALF
        return Path(f"M {-r:g},0 L 0,{-r:g} L {r:g},0 L 0,{r:g} Z", color)
    return Circle(0, 0, SOURCE_RADIUS, color)


def voltage_source(comp: Component, length: float,
                   angle: float = math.pi / 2.0) -> list[Primitive]:
    """A ``+`` toward the first pin, a minus toward the second.

    ``angle`` is the way the segment runs on the page, so that both signs can
    be drawn upright: a minus turned with a flat source would read as a bar.

    Glyph offsets are absolute, not fractions of the outline: the art draws
    glyphs at the same offsets inside both the circle and the larger diamond.
    Glyph length and stroke width are hand-set (see docs/art.md), not derived
    from the outline either.
    """
    color = comp.type.color
    shape = _shape(comp)
    arm = GLYPH_LENGTH / 2.0
    flat = abs(_level(angle)[0])        # 0 upright, 1 lying flat
    plus = GLYPH_PLUS_OFFSET * (1.0 - flat) - GLYPH_FLAT_OFFSET * flat
    minus = GLYPH_MINUS_OFFSET * (1.0 - flat) + GLYPH_FLAT_OFFSET * flat
    return [shape,
            *_plus(plus * BODY_LENGTH, arm, color,
                   width=GLYPH_STROKE, angle=angle),
            *_minus(minus * BODY_LENGTH, arm, color,
                    width=GLYPH_STROKE, angle=angle),
            *leads(length, lead_stop(comp), BLACK)]


#: The builders that are told which way their segment runs on the page.
TOLD_ANGLE = (voltage_source,)


def current_source(comp: Component, length: float) -> list[Primitive]:
    """An arrow toward the first pin: current leaves the ``p`` terminal."""
    color = comp.type.color
    shape = _shape(comp)
    half = ARROW_LENGTH * BODY_LENGTH / 2.0
    prims = _arrow(half, -half, color, width=ARROW_SHAFT_WIDTH,
                   head=ARROW_HEAD_LENGTH * BODY_LENGTH,
                   head_width=ARROW_HEAD_WIDTH * BODY_LENGTH)
    return [shape, *prims, *leads(length, lead_stop(comp), BLACK)]


# --- passive, remaining ----------------------------------------------------

def inductor(comp: Component, length: float,
             facing: float = -1.0) -> list[Primitive]:
    """Four bumps on one side of the axis, offset from the leads by a
    straight perpendicular jog at each end.

    ``facing`` is the local ``y`` the bumps stand toward: ``-1`` by default,
    ``+1`` for the coil mirrored across its own axis. A coupled pair uses it
    to turn both coils' bumps toward each other (``annotate.coil_facing``).
    The path is symmetric end for end, so mirroring moves no pin.

    The jog is a hand-set design value (see docs/art.md): the black lead and the
    purple coil sit at different heights, joined by a straight segment.

    The coil is longer than a resistor body and its bumps are taller than half
    their width, so the arc is not a semicircle -- measured 1.16 long by 0.268
    high against the resistor in test37.
    """
    span = INDUCTOR_LENGTH * BODY_LENGTH
    n = 4
    rx = span / (2.0 * n)
    ry = (INDUCTOR_HEIGHT * BODY_LENGTH - STROKE)
    y0 = facing * INDUCTOR_JOG
    sweep = 1 if facing < 0 else 0
    half_span = span / 2.0
    # One continuous path -- jog up, the four bumps, jog back down -- rather
    # than three separate primitives, so there is no internal seam between the
    # jog and the coil.
    x = -half_span
    parts = [f"M {-half_span:g},0", f"L {x:g},{y0:g}"]
    for _ in range(n):
        parts.append(f"A {rx:g},{ry:g} 0 0 {sweep} {x + 2 * rx:g},{y0:g}")
        x += 2 * rx
    parts.append(f"L {half_span:g},0")
    coil = Path(" ".join(parts), comp.type.color, WINDING_STROKE,
                linecap="round")
    # Coil and lead both end at +/-half_span, so their round caps are
    # concentric, and the coil's, the thicker, covers the lead's.
    return [coil, *leads(length, lead_stop(comp), BLACK)]


def capacitor(comp: Component, length: float) -> list[Primitive]:
    """Two straight parallel plates with a gap.

    The gap is CAP_GAP_STRAIGHT, wider than the polarized variant's CAP_GAP: a
    curved plate visually fills some of a gap, so the same numeric spacing
    reads as tighter on two straight plates.

    The leads stop just short of the plates rather than on their centrelines --
    see ``lead_stop()``: the plates are stroked thinner than the wire, so a
    round cap centred on a plate would poke into the gap.
    """
    gap, half = CAP_GAP_STRAIGHT / 2.0, CAP_PLATE_LENGTH / 2.0
    color = comp.type.color
    return [
        line(-gap, -half, -gap, half, color, width=CAP_STROKE),
        line(gap, -half, gap, half, color, width=CAP_STROKE),
        *leads(length, lead_stop(comp), BLACK),
    ]


def capacitor_polarized(comp: Component, length: float) -> list[Primitive]:
    """Like ``capacitor()``, but the n-side plate bows toward the straight one
    -- the standard polarized/electrolytic-capacitor symbol. The p-side plate
    stays straight, unchanged from the plain capacitor.

    The bow is centred on the nominal plate line: its ends flare ``CAP_BOW/2``
    outward and its control point sits ``CAP_BOW/2`` inward, so the curve's
    vertex -- the only point on it a lead can attach to -- lands exactly at
    ``gap``. Bow depth is unchanged by that centring, and ``gap`` stays an
    honest centre-to-centre plate distance, which ``lead_stop()`` builds on.
    """
    gap, half = CAP_GAP / 2.0, CAP_PLATE_LENGTH / 2.0
    bow = CAP_BOW / 2.0
    color = comp.type.color
    return [
        line(-gap, -half, -gap, half, color, width=CAP_STROKE),
        Path(f"M {gap + bow:g},{-half:g} Q {gap - bow:g},0 "
             f"{gap + bow:g},{half:g}", color, CAP_STROKE),
        *leads(length, lead_stop(comp), BLACK),
    ]


def diode(comp: Component, length: float) -> list[Primitive]:
    """A solid triangle pointing at the second pin, the way it conducts, with a
    bar across its tip. The triangle has no outline: its size is what is seen.
    """
    half, high, bar = DIODE_LENGTH / 2.0, DIODE_HEIGHT / 2.0, DIODE_BAR / 2.0
    color = comp.type.color
    return [
        Path(f"M {-half:g},{-high:g} L {half:g},0 L {-half:g},{high:g} Z",
             color, 0, fill=color),
        line(half, -bar, half, bar, color),
        *leads(length, lead_stop(comp), BLACK),
    ]


def block(comp: Component, length: float) -> list[Primitive]:
    """A plain rectangle; ``xbox`` adds the diagonal cross."""
    h = BODY_LENGTH / 2.0
    parts: list[Primitive] = [
        Path(f"M {-h:g},{-h:g} H {h:g} V {h:g} H {-h:g} Z", comp.type.color)]
    if comp.type.name == "xbox":
        parts.append(Path(
            f"M {-h:g},{-h:g} L {h:g},{h:g} M {-h:g},{h:g} L {h:g},{-h:g}",
            comp.type.color))
    return [*parts, *leads(length, lead_stop(comp), BLACK)]


def wire(comp: Component | None, length: float) -> list[Primitive]:
    """A bare wire, round-capped so a bend or a free end reads as a point
    rather than a square notch. The cap is centred on the segment endpoint.

    Marked ``under`` like a lead, because it is one: render.py paints all wiring
    before any component body, so a wire ending on a component never covers it."""
    half = length / 2.0
    return [line(-half, 0, half, 0, BLACK, linecap="round", under=True)]


def ground(comp: Component, length: float) -> list[Primitive]:
    """Three shortening bars, drawn at the far end of the stub.

    Bar lengths are hand-set absolute values and the group sits ``GROUND_SHIFT``
    further from the circuit than the un-shifted design (see docs/art.md);
    bar-to-bar spacing is unchanged. Every end is round: the stub's outer end
    is a wire terminus like any other, and its inner end lands on bar 1, whose
    own STROKE band covers the cap's STROKE/2 reach exactly.

    The stub is a deliberate exception to ``lead_stop()``'s edge-joint hold-out:
    it is not built by ``leads()``, and stub and bar are both black, so there is
    nothing for the cap to poke through.

    The stub is marked ``under`` like any lead, so render.py paints it with
    all the other wiring: a port ring or terminal sitting on the ground's top
    end covers the stub, rather than the stub running across it.
    """
    half = length / 2.0
    bar1_x = half - 0.30 * BODY_LENGTH + GROUND_SHIFT
    bars = [
        (GROUND_BAR_1, 0.0),
        (GROUND_BAR_2, GROUND_BAR_GAP),
        (GROUND_BAR_3, 2.0 * GROUND_BAR_GAP),
    ]
    # The stub stops AT bar1, not at the segment's nominal end -- otherwise it
    # visibly continues past bar1 (and bar2) once GROUND_SHIFT has moved the
    # bars away from where the un-shifted stub used to reach.
    out: list[Primitive] = [line(-half, 0, bar1_x, 0, BLACK, linecap="round",
                                 under=True)]
    for bar_length, offset in bars:
        x = bar1_x + offset
        out.append(line(x, -bar_length / 2.0, x, bar_length / 2.0, BLACK,
                        linecap="round"))
    return out


def switch(comp: Component, length: float) -> list[Primitive]:
    """Hollow contacts with a blade lifted off them, i.e. drawn open.

    The blade is anchored at the pivot contact's *centre* and the contacts are
    listed last, so their solid fill, the page's, covers both the blade's own end and
    the lead running in underneath. Order matters here: leads (``under``) paint
    first, then the blade, then the contacts on top. The blade is round-capped:
    its free tip is an exposed end, and its pivot end is well inside the
    contact's ink.

    This is the two-pin SPST form, placed along a segment. A switch with a
    second throw is :func:`two_way_switch`.
    """
    h, r = SWITCH_OPEN_HALF, SWITCH_CONTACT
    contacts = [Circle(x, 0, r, BLACK, fill=PAPER) for x in (-h, h)]
    blade = line(-h, 0, SWITCH_OPEN_REACH - h, -SWITCH_OPEN_REACH, BLACK,
                 linecap="round")
    return [blade, *contacts, *leads(length, lead_stop(comp), BLACK)]


def closed_switch(comp: Component, length: float) -> list[Primitive]:
    """The same two contacts with the blade lying across both."""
    h = SWITCH_OPEN_HALF
    return [line(-h, 0, h, 0, BLACK),
            *(Circle(x, 0, SWITCH_CONTACT, BLACK, fill=PAPER) for x in (-h, h)),
            *leads(length, lead_stop(comp), BLACK)]


def two_way_switch(comp: Component, placement) -> list[Primitive]:
    """The three-pin SPDT form: the blade resting on one of two throws.

    The blade runs centre to centre and the contacts are painted over both its
    ends, as they are over the wires reaching them. Those are ordinary wires
    generated from the :class:`~circuit_diagram.switch.Switch`, so this draws
    no leads.
    """
    from .switch import geometry

    spec = placement.spec
    local = geometry(spec)
    blade = line(*local["p"], *local[spec.to], BLACK, linecap="round")
    return [blade, *(Circle(x, y, SWITCH_CONTACT, BLACK, fill=PAPER)
                     for x, y in local.values())]


def _dot(x: float, color: str) -> Circle:
    """A filled terminal, drawn by the same numbers as a junction dot."""
    return Circle(x, 0, NODE_RADIUS, color, 0.0, fill=color)


def _ring(x: float, color: str) -> Circle:
    """A hollow terminal, filled so that it paints over the wire running in."""
    return Circle(x, 0, TERMINAL_RADIUS, color, GREY_TERMINAL_STROKE,
                  fill=PAPER)


def port(comp: Component, length: float) -> list[Primitive]:
    """Two filled terminals with nothing between them.

    A port is an open circuit, so there is deliberately no body and no leads --
    drawing a line between the terminals would short the thing it represents.
    test20 and test21 mark their terminals with dots the size of a junction dot,
    so that is what a black port is.
    """
    half = length / 2.0
    return [_dot(-half, comp.type.color), _dot(half, comp.type.color)]


def ring_port(comp: Component, length: float) -> list[Primitive]:
    """Two hollow rings: grey, a port held back from the circuit as in test15, or
    black."""
    half = length / 2.0
    return [_ring(-half, comp.type.color), _ring(half, comp.type.color)]


def tap(comp: Component, length: float) -> list[Primitive]:
    """One filled terminal, marking a net rather than joining two.

    Half a port: the same dot, on its own pin, with the label beside it. Like a
    port it draws no lead, so the wire arriving at it stops at the dot.
    """
    return [_dot(0, comp.type.color)]


def ring_tap(comp: Component, length: float) -> list[Primitive]:
    """One hollow ring: half a ``gport`` or an ``oport``."""
    return [_ring(0, comp.type.color)]


def amplifier(comp: Component, length: float) -> list[Primitive]:
    """A plain triangle pointing along the axis, toward the output.

    ``linejoin="round"`` rounds all three corners by half a stroke width
    without moving the path itself, so the apex and the back edge stay exactly
    where the art puts them. The two leads are placed differently: see
    ``lead_stop()`` and ``_AMP_APEX_INSET``.
    """
    h = BODY_LENGTH / 2.0
    return [Path(f"M {-h:g},{-h:g} L {h:g},0 L {-h:g},{h:g} Z",
                 comp.type.color, STROKE_AMP, linejoin="round"),
            *leads(length, lead_stop(comp), BLACK)]


def opamp(comp: Component, placement) -> list[Primitive]:
    """The five-pin triangle, drawn along its axis from back edge to apex.

    The outline, the ``+``/``-`` glyphs inside the back edge and the supply
    stubs are all the symbol's own. Everything that reaches it -- the input,
    output and supply wires -- is an ordinary wire generated from the
    :class:`~circuit_diagram.opamp.OpAmp`, so this draws no leads.
    """
    from .opamp import geometry

    spec = placement.spec
    local = geometry(spec)
    half = OPAMP_SIZE / 2.0
    body = [Path(f"M {-half:g},{-half:g} L {half:g},0 L {-half:g},{half:g} Z",
                 comp.type.color, STROKE, linejoin="round")]

    arm = GLYPH_LENGTH / 2.0
    gx, gy = local["glyph_plus"]
    body += [line(gx - arm, gy, gx + arm, gy, comp.type.color, GLYPH_STROKE),
             line(gx, gy - arm, gx, gy + arm, comp.type.color, GLYPH_STROKE)]
    gx, gy = local["glyph_minus"]
    body.append(line(gx - arm, gy, gx + arm, gy, comp.type.color, GLYPH_STROKE))

    # A supply stub, but only where the netlist connects that rail.
    stubs = []
    for pin in ("cc", "ee"):
        if pin not in comp.connected_pins:
            continue
        x0, y0 = local[f"{pin}_edge"]
        x1, y1 = local[pin]
        stubs.append(line(x0, y0, x1, y1, BLACK, STROKE, linecap="round",
                          under=True))
    return [*stubs, *body]


def node_dot(x: float, y: float) -> Circle:
    return Circle(x, y, NODE_RADIUS, BLACK, 0.0, fill=BLACK)


#: The mesh-current loop, spanning two units: an almost closed ring with an arrowhead, drawn as one filled outline (out along the
#: outer edge, back along the inner, then the head) rather than a stroked arc.
#: As drawn it turns clockwise, with the gap and the head at the upper right.
MESH_LOOP = (
    ("M", (0.0971, -0.9519)),
    ("C", (-0.0962, -0.9675), (-0.2941, -0.9243), (-0.4687, -0.8203)),
    ("C", (-0.8178, -0.6121), (-0.9971, -0.2056), (-0.9151, 0.1925)),
    ("C", (-0.8331, 0.5906), (-0.5079, 0.8934), (-0.1049, 0.9467)),
    ("C", (0.298, 1), (0.6908, 0.7922), (0.8734, 0.4291)),
    ("L", (0.8142, 0.3992)),
    ("C", (0.6441, 0.7373), (0.2789, 0.9305), (-0.0963, 0.8809)),
    ("C", (-0.4715, 0.8313), (-0.7738, 0.5498), (-0.8501, 0.1791)),
    ("C", (-0.9264, -0.1915), (-0.7598, -0.5695), (-0.4347, -0.7633)),
    ("C", (-0.1097, -0.9571), (0.3534, -0.9145), (0.6432, -0.671)),
    ("L", (0.5824, -0.6107)),
    ("L", (0.9348, -0.4033)),
    ("L", (0.7467, -0.7644)),
    ("L", (0.6782, -0.7066)),
    ("C", (0.5226, -0.8374), (0.2903, -0.9363), (0.0971, -0.9519)),
    ("Z",),
)


def mesh_loop(cx: float, cy: float, radius: float, color: str,
              clockwise: bool = True) -> Path:
    """:data:`MESH_LOOP` placed at ``cx, cy``, filled, turning either way.

    Mirroring in x reverses the turn, which also carries the arrowhead round to
    the other side -- the head is part of the same outline, so it cannot end up
    pointing against the loop it belongs to.
    """
    sx = radius if clockwise else -radius
    out = []
    for step in MESH_LOOP:
        if step[0] == "Z":
            out.append("Z")
            continue
        coords = " ".join(f"{cx + x * sx:g},{cy + y * radius:g}"
                          for x, y in step[1:])
        out.append(f"{step[0]} {coords}")
    return Path(" ".join(out), color, 0, fill=color)


def arrow_head(tip_x: float, tip_y: float, ux: float, uy: float,
               length: float, width: float, color: str) -> Path:
    """A filled triangle with its tip at ``tip_x, tip_y`` pointing along ``u``.

    Filled with no stroke, for the reason ``_arrow`` gives: a stroke on a fill
    widens the base past the measurement.
    """
    bx, by = tip_x - ux * length, tip_y - uy * length
    px, py = -uy * width / 2.0, ux * width / 2.0
    return Path(f"M {tip_x:g},{tip_y:g} L {bx + px:g},{by + py:g} "
                f"L {bx - px:g},{by - py:g} Z", color, 0, fill=color)


# --- per-type geometry lookups ----------------------------------------------

def across_half(comp: Component) -> float:
    """Half-extent perpendicular to the axis, for placing a label clear of it."""
    return comp.type.across


#: How far the amplifier's OUTPUT lead reaches inside the apex. The outline is
#: stroked thinner than the wire, so a lead stopping at the apex is wider than
#: the ink meant to meet it and the silhouette steps inward there. Pushing the
#: lead in instead lets it run flat until the arms have widened past the wire,
#: which removes the step. Safe window, for apex half-angle a, wire half-width
#: hw and outline half-width t:
#:
#:     (hw - t/cos a)/tan a  <=  inset  <=  t/sin a - hw
#:
#: -- below the lower bound the step survives; above the upper bound the cap's
#: ink runs past where the arms' inner edges converge and black leaks into the
#: open notch. STROKE/4 is the midpoint; tests/test_style.py recomputes the
#: bounds from the constants rather than assuming them.
#:
#: This is an apex-only remedy. The triangle's flat back edge is a plain
#: perpendicular joint and takes the opposite treatment -- see lead_stop().
_AMP_APEX_INSET = AMP_APEX_INSET


def lead_stop(comp: Component | None) -> tuple[float, float] | None:
    """How far from the local frame's centre each lead's inner endpoint sits,
    as ``(first pin's side, second pin's side)``.

    The numbers are the type's own (``components.TYPES``); this is the one way
    to ask for them, and explains them. It is the single definition
    of where a lead ends and a body begins. Read by
    :func:`leads` (every builder passes it) and by
    ``layout._trim_for_corners``/``corners._available``, which recompute a
    corner-trimmed stub from scratch. One function, so those two can never
    disagree; it replaced a second per-type lookup that had to be applied in
    both places by hand.

    Three cases.

    **The body ends in its own round cap** (R, L): half the body's axial
    extent, so the two caps are concentric, and the body's, stroked a little
    thicker, covers the lead's.

    **The lead meets a flat EDGE square on** (the source circles, the blocks,
    the capacitor plates, the amplifier's back edge): half the extent PLUS
    ``STROKE/2``. The outline is only ``body_stroke`` thick there, and a round
    cap carries ink half a stroke past its own endpoint, so without the hold-out
    the ink lands on the far side of it -- and every one of these bodies is
    ``fill="none"``, so past the far side is bare background and the wire shows
    through into the component. Holding the lead out by exactly the cap's reach
    puts the tip back on the outline's centreline, where a butt cap used to stop
    it, leaving half the body's own stroke as cover.

    **The body's ink runs deep at the joint** (the dependent sources' diamond
    vertex, the switch contact): no offset -- the cap is already well inside.
    Two arms meeting at a 90 deg vertex overlap for ``t/sin 45`` = 1.41 t rather
    than the ``t`` a flat edge gives, and a switch lead ends at the middle of a
    filled contact. Holding these out "for consistency" pulls the wire visibly
    short of the diamond's point, and on the switch it *cuts* the margin from
    0.0150 to 0.0026.

    **The amplifier's apex** is an angled joint too, but a sharp one whose arms
    are thinner than the wire, so it is pushed IN instead -- see
    ``_AMP_APEX_INSET``.

    ``None`` means no lead exists to trim there (any open terminal) or the type
    is unknown -- either way, any corner touching that endpoint is left sharp
    rather than guessed at. ``(0.0, 0.0)`` means one continuous line, not split
    stubs (``gnd``, a wire -- ``comp is None``).
    """
    if comp is None:
        return 0.0, 0.0
    if comp.type.name == "switch" and len(comp.connected_pins) > 2:
        # A two-way switch, like an op-amp, draws no leads of its own: every
        # wire reaching one is a real wire, generated from its placement.
        return None
    return comp.type.stops


#: Builders that need the whole placement, not just its length: a part whose
#: pins are not simply its two ends reads them off the placement's ``spec``,
#: the object it was placed by. Used for any component that has one.
SPEC_BUILDERS = {
    "opamp": opamp,
    "switch": two_way_switch,
}

#: Builder per component type. Types absent here are not drawn yet, and
#: ``layout.build`` reports them as skipped rather than failing.
BUILDERS = {
    "R": resistor,
    "L": inductor,
    "C": capacitor,
    "Cpol": capacitor_polarized,
    "D": diode,
    "V": voltage_source,
    "v": voltage_source,
    "I": current_source,
    "i": current_source,
    "square": block,
    "xbox": block,
    "amp": amplifier,
    "opamp": opamp,
    "switch": switch,
    "cswitch": closed_switch,
    "gnd": ground,
    "port": port,
    "gport": ring_port,
    "oport": ring_port,
    "tap": tap,
    "gtap": ring_tap,
    "otap": ring_tap,
    "wire": wire,
}
