"""Mutual inductance: the dots, the arc or arrows, and M."""
import math
import re

import pytest

from circuit_diagram import Coupling, Diagram
from circuit_diagram.schematic import load_schematic, to_schematic
from circuit_diagram.style import (BODY_LENGTH, COUPLING_DOT_ACROSS,
                                   COUPLING_DOT_ALONG, COUPLING_DOT_RADIUS,
                                   COUPLING_HEAD_LENGTH, COUPLING_HEAD_WIDTH,
                                   INDUCTOR_HEIGHT, INDUCTOR_JOG,
                                   INDUCTOR_LENGTH, MESH, STROKE)

#: Two loops, their coils facing each other a unit apart -- the book's
#: Figure 9.6. L2 is written upward; either way, its bumps face L1's.
NET = [('I', 'I1', ('a1', 'a0'), r'i_1'), ('L', 'L1', ('a1', 'a0'), r'L_1'),
       ('L', 'L2', ('b0', 'b1'), r'L_2'), ('I', 'I2', ('b1', 'b0'), r'i_2'),
       ('K', 'M1', ('L1', 'L2'), 'M')]
AT = {'I1': '(0,0)-(0,3)', 'L1': '(6,0)-(6,3)',
      'Wa_t': '(0,0)-(6,0)', 'Wa_b': '(0,3)-(6,3)',
      'L2': '(7,3)-(7,0)', 'I2': '(13,0)-(13,3)',
      'Wb_t': '(7,0)-(13,0)', 'Wb_b': '(7,3)-(13,3)'}


def coupled(*annotations, placement=None):
    return Diagram(NET, placement or AT, annotations=annotations)


def dots(drawing):
    """The coupling's filled dots, as (x, y), in the order they are drawn."""
    return [(round(s.cx, 3), round(s.cy, 3)) for s in drawing.overlay
            if getattr(s, "r", None) == COUPLING_DOT_RADIUS]


def test_a_k_row_draws_itself():
    drawing = coupled().build()
    assert drawing.skipped == []                   # no longer "skipped (K)"
    assert any(t.name == 'M1-k' for t in drawing.labels)


def test_no_dots_until_a_coupling_asks_for_them():
    """Which end each dot sits at IS the sign of M, and a K row does not say
    it -- so nothing is drawn until the figure does."""
    assert dots(coupled().build()) == []
    assert len(dots(coupled(Coupling('M1', dots=('p', 'p'))).build())) == 2


def test_a_dot_sits_where_the_book_puts_it():
    """0.19 beyond the coil's end along its axis, 0.24 off the lead line, on
    the side away from the bumps."""
    along = INDUCTOR_LENGTH * BODY_LENGTH / 2.0 + COUPLING_DOT_ALONG
    drawn = dots(coupled(Coupling('M1', dots=('p', 'p'))).build())
    assert drawn[0] == pytest.approx((6.0 - COUPLING_DOT_ACROSS, 1.5 - along),
                                     abs=1e-3)     # L1 runs (6,0) -> (6,3)


def test_dots_name_the_end_each_one_sits_at():
    plain = dots(coupled(Coupling('M1', dots=('p', 'p'))).build())
    turned = dots(coupled(Coupling('M1', dots=('p', 'n'))).build())
    assert plain[0] == turned[0]                   # L1 unchanged
    assert turned[1][1] < plain[1][1]              # L2's dot moved to the top


def test_facing_coils_get_the_arc_and_far_ones_get_arrows():
    def paths(drawing):
        return [s for s in drawing.overlay
                if getattr(s, "stroke", None) == MESH and "d" in vars(s)]
    near = paths(coupled().build())
    assert any(" Q " in s.d for s in near)         # one curve, two heads
    far = dict(AT, L2='(20,3)-(20,0)', I2='(26,0)-(26,3)',
               Wb_t='(20,0)-(26,0)', Wb_b='(20,3)-(26,3)')
    spread = paths(coupled(placement=far).build())
    assert not any(" Q " in s.d for s in spread)   # two straight arrows instead


def _heads_and_paths(drawing):
    """The mark's filled arrowheads, and the stroked paths they end."""
    marks = [s for s in drawing.overlay
             if getattr(s, "stroke", None) == MESH and "d" in vars(s)]
    heads = [s for s in marks if getattr(s, "fill", None) == MESH]
    return heads, [s for s in marks if s not in heads]


def _points(d):
    return [tuple(float(v) for v in pair.split(","))
            for pair in re.findall(r"(-?[\d.]+,-?[\d.]+)", d)]


def _inside(p, triangle):
    """How deep ``p`` lies inside ``triangle``: positive is in, 0 is on it."""
    (ax, ay), (bx, by), (cx, cy) = triangle
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    u = ((by - cy) * (p[0] - cx) + (cx - bx) * (p[1] - cy)) / d
    v = ((cy - ay) * (p[0] - cx) + (ax - cx) * (p[1] - cy)) / d
    return min(u, v, 1.0 - u - v)


def _assert_heads_swallow_the_stroke(drawing):
    """Every head's join, checked: see the test below for what goes wrong."""
    heads, paths = _heads_and_paths(drawing)
    assert len(heads) == 2
    for head in heads:
        tip, *corners = _points(head.d)
        # abs=2e-4: paths carry six significant figures, so a head out at
        # x = 14 rounds more coarsely than one at x = 1.
        assert math.dist(tip, ((corners[0][0] + corners[1][0]) / 2.0,
                               (corners[0][1] + corners[1][1]) / 2.0)) == (
            pytest.approx(COUPLING_HEAD_LENGTH, abs=2e-4))
        assert math.dist(*corners) == pytest.approx(COUPLING_HEAD_WIDTH,
                                                    abs=2e-4)

        path = min(paths, key=lambda s: min(math.dist(tip, _points(s.d)[0]),
                                            math.dist(tip, _points(s.d)[-1])))
        pts = _points(path.d)
        end, near = ((pts[-1], pts[-2]) if math.dist(tip, pts[-1])
                     < math.dist(tip, pts[0]) else (pts[0], pts[1]))
        # Both corners of the stroke's squared-off end, not just its centre.
        ux, uy = end[0] - near[0], end[1] - near[1]
        n = math.hypot(ux, uy)
        px, py = -uy / n * STROKE / 2.0, ux / n * STROKE / 2.0
        for corner in ((end[0] + px, end[1] + py), (end[0] - px, end[1] - py)):
            assert _inside(corner, (tip, *corners)) > 0.0
        # ... and it still stops well short of the tip, which has no width.
        assert math.dist(end, tip) < COUPLING_HEAD_LENGTH

        # The stroke meets the base square in the middle, not off to one side:
        # the head's axis runs along the curve, so the two agree.
        base = ((corners[0][0] + corners[1][0]) / 2.0,
                (corners[0][1] + corners[1][1]) / 2.0)
        along = (end[0] - tip[0], end[1] - tip[1])
        axis = (base[0] - tip[0], base[1] - tip[1])
        cross = abs(along[0] * axis[1] - along[1] * axis[0]) / COUPLING_HEAD_LENGTH
        assert cross < COUPLING_HEAD_WIDTH / 20.0


@pytest.mark.parametrize("mark", ["arc", "arrows"])
def test_a_head_swallows_the_stroke_it_takes_over_from(mark):
    """Two faults the book comparison caught, at opposite ends of one joint.

    Carry the stroke to the tip and it shows either side of a head that has no
    width left there -- a blunt wedge instead of a point. Stop it at the base
    instead and a hairline slit opens down one side, because a base is square
    to the head's axis while a butt end is square to the path, and on a curve
    those are never parallel. So the stroke stops short of the tip but runs on
    *inside* the head, both edges of it covered.
    """
    _assert_heads_swallow_the_stroke(coupled(Coupling('M1', mark=mark)).build())


def test_the_mark_and_side_can_be_said_outright():
    below = coupled(Coupling('M1', mark='arrows', side='below')).build()
    label = next(t for t in below.labels if t.name == 'M1-k')
    assert label.bounds()[1] > 3.0                 # under the circuits


def test_the_label_comes_from_the_k_row_unless_overridden():
    assert any(t.name == 'M1-k' for t in coupled().build().labels)
    figure = coupled(Coupling('M1', label=r'j2\,\Omega'))
    assert figure.build().labels                   # drawn, with the new text


def test_a_coupling_must_name_a_k_row():
    with pytest.raises(ValueError, match="must name a K or a T row"):
        coupled(Coupling('L1')).build()


def test_an_unknown_dot_or_mark_is_refused():
    with pytest.raises(ValueError, match="dots"):
        coupled(Coupling('M1', dots=('p', 'x'))).build()
    with pytest.raises(ValueError, match="mark"):
        coupled(Coupling('M1', mark='wiggle')).build()


def test_a_coupling_survives_a_schematic_round_trip():
    figure = coupled(Coupling('M1', dots=('p', 'n'), mark='arc'))
    parts = load_schematic(to_schematic(figure))
    assert parts['annotations'] == figure.annotations
    assert Diagram(parts['netlist'], parts['placement'],
                   annotations=parts['annotations']).svg() == figure.svg()


# --- the pair drawn every which way -----------------------------------------
#
# A coupling reads two placements and nothing else, so what has to be covered
# is arrangements: which way each coil runs, which side the gap between them
# is on, how far apart they are, and whether they belong to one circuit or to
# two. Each case below builds its own figure rather than reusing the book's.
#
# (The book's own convention -- facing coils a unit apart -- is a drawing
# rule, not the package's, so these stray from it freely.)

def loop(tag, coil, away, label=None):
    """One coil and a source, joined into a closed loop.

    ``coil`` is the coil's segment and ``away`` the step from it to the
    source, so a pair can be laid out any way round without wiring each case
    by hand. The two loops of a pair get their own net names, which makes them
    two separate circuits unless something else joins them.
    """
    (x1, y1), (x2, y2) = coil
    dx, dy = away
    hot, cold = f'{tag}1', f'{tag}0'
    net = [('L', f'L{tag}', (hot, cold), label or f'L_{tag}'),
           ('I', f'I{tag}', (hot, cold), None)]
    place = {
        f'L{tag}': f'({x1:g},{y1:g})-({x2:g},{y2:g})',
        f'I{tag}': f'({x1 + dx:g},{y1 + dy:g})-({x2 + dx:g},{y2 + dy:g})',
        f'W{tag}1': f'({x1:g},{y1:g})-({x1 + dx:g},{y1 + dy:g})',
        f'W{tag}0': f'({x2:g},{y2:g})-({x2 + dx:g},{y2 + dy:g})',
    }
    return net, place


def pair(a, b, *annotations):
    """Two loops, coupled. Each of ``a``/``b`` is (coil segment, step away)."""
    net, place = [], {}
    for tag, (coil, away) in (('a', a), ('b', b)):
        rows, at = loop(tag, coil, away)
        net += rows
        place |= at
    net.append(('K', 'M1', ('La', 'Lb'), 'M'))
    return Diagram(net, place, annotations=list(annotations))


#: name -> (coil a, away a, coil b, away b, which side, which mark)
ARRANGEMENTS = {
    # The book's: upright coils facing across a gap, each loop to its own side.
    'upright, facing, a unit apart':
        (((6, 0), (6, 3)), (-6, 0), ((7, 3), (7, 0)), (6, 0), 'above', 'arc'),
    # The same, pulled apart until an arc would have to stretch over a circuit.
    'upright, facing, cells apart':
        (((6, 0), (6, 3)), (-6, 0), ((14, 3), (14, 0)), (6, 0), 'above', 'arrows'),
    # Both coils on their circuit's top rail, the circuits side by side: the
    # gap runs across, so the mark goes above even though the coils lie flat.
    'flat, on the top rail of each circuit':
        (((0, 0), (3, 0)), (0, 3), ((5, 0), (8, 0)), (0, 3), 'above', 'arrows'),
    # One circuit above the other: now the gap runs down the page, and a mark
    # above would sit on the upper circuit.
    'flat, one circuit above the other':
        (((0, 0), (3, 0)), (0, -3), ((0, 1), (3, 1)), (0, 3), 'left', 'arc'),
    # Upright coils stacked, one over the other, in one column. Neither has an
    # end facing left, so the mark meets each one's middle -- and those are a
    # coil's length apart, which is too far for an arc.
    'upright, one above the other':
        (((0, 0), (0, 3)), (-3, 0), ((0, 4), (0, 7)), (-3, 0), 'left', 'arrows'),
    # Diagonal coils: nothing in the mark assumes an axis.
    'diagonal, side by side':
        (((2, 2), (4, 4)), (-2, 2), ((6, 2), (8, 4)), (2, -2), 'above', 'arrows'),
}


@pytest.mark.parametrize("case", list(ARRANGEMENTS))
def test_a_coupling_reads_any_arrangement_of_its_coils(case):
    a_coil, a_away, b_coil, b_away, side, mark = ARRANGEMENTS[case]
    figure = pair((a_coil, a_away), (b_coil, b_away))
    assert figure.problems() == []
    drawing = figure.build()
    assert drawing.skipped == []

    heads, paths = _heads_and_paths(drawing)
    assert len(heads) == 2 and paths
    assert (" Q " in paths[0].d) == (mark == 'arc')

    # The mark clears the coils on the side the gap between them leaves free.
    label = next(t for t in drawing.labels if t.name == 'M1-k')
    lx0, ly0, lx1, ly1 = label.bounds()
    coils = [p for c in (a_coil, b_coil) for p in c]
    if side == 'above':
        assert ly1 <= min(y for _x, y in coils)
    else:
        assert lx1 <= min(x for x, _y in coils)


@pytest.mark.parametrize("case", list(ARRANGEMENTS))
def test_every_arrangement_joins_its_heads_to_its_path(case):
    """The join has to hold however the pair is laid out, not just on the
    book's own figure."""
    a_coil, a_away, b_coil, b_away, _side, _mark = ARRANGEMENTS[case]
    _assert_heads_swallow_the_stroke(
        pair((a_coil, a_away), (b_coil, b_away)).build())


def test_a_side_given_outright_beats_the_arrangement():
    """Every side stays available whatever the coils are doing."""
    coils = (((6, 0), (6, 3)), (-6, 0)), (((7, 3), (7, 0)), (6, 0))
    for side, further in (('above', lambda b: b[1] <= 0.0),
                          ('below', lambda b: b[3] >= 3.0),
                          ('left', lambda b: b[0] <= 6.0),
                          ('right', lambda b: b[2] >= 7.0)):
        drawing = pair(*coils, Coupling('M1', side=side)).build()
        label = next(t for t in drawing.labels if t.name == 'M1-k')
        assert further(label.bounds()), side
        _assert_heads_swallow_the_stroke(drawing)


def test_a_flat_coil_is_met_at_its_middle_not_at_an_end():
    """A coil lying square to the mark's side has no end facing it, so the
    mark meets the middle -- held clear of the bumps, which stand off the
    segment the coil is placed on."""
    figure = pair((((0, 0), (3, 0)), (0, 3)), (((5, 0), (8, 0)), (0, 3)))
    heads, _paths = _heads_and_paths(figure.build())
    tips = sorted(_points(h.d)[0] for h in heads)
    assert tips[0][0] == pytest.approx(1.5)        # over the first coil
    assert tips[1][0] == pytest.approx(6.5)        # and over the second
    coil_half = INDUCTOR_JOG + INDUCTOR_HEIGHT * BODY_LENGTH
    assert all(t[1] <= -coil_half for t in tips)   # clear of the bumps


def test_both_coils_may_belong_to_one_circuit():
    """Nothing about a coupling needs two circuits: the coils are named, not
    the nets, so a pair in one loop draws the same way."""
    figure = Diagram(
        [('V', 'V1', ('in', '0'), None),
         ('L', 'L1', ('in', 'mid'), 'L_1'),
         ('L', 'L2', ('mid', '0'), 'L_2'),
         ('K', 'M1', ('L1', 'L2'), 'M')],
        {'V1': '(0,0)-(0,6)', 'L1': '(6,0)-(6,3)', 'L2': '(6,3)-(6,6)',
         'W_t': '(0,0)-(6,0)', 'W_b': '(0,6)-(6,6)'},
        annotations=[Coupling('M1', dots=('p', 'p'))])
    assert figure.problems() == []
    drawing = figure.build()
    assert len(dots(drawing)) == 2
    _assert_heads_swallow_the_stroke(drawing)


def _crest(drawing):
    """The arc's outermost point on the page: the least y along its curve."""
    arc = next(s for s in drawing.overlay if " Q " in getattr(s, "d", ""))
    nums = [float(v) for v in re.findall(r"-?[\d.]+(?:e-?\d+)?", arc.d)]
    (ax, ay), (cx, cy), (bx, by) = zip(nums[0::2], nums[1::2])
    return min((1 - t) ** 2 * ay + 2 * (1 - t) * t * cy + t * t * by
               for t in (i / 200 for i in range(201)))


def test_the_label_stands_a_gap_clear_of_the_arc():
    """M sat on the arc's centreline, so its foot overlapped the stroke."""
    from circuit_diagram.style import COUPLING_LABEL_GAP
    drawing = coupled(Coupling('M1', mark='arc')).build()
    label = next(t for t in drawing.labels if t.name == 'M1-k')
    ink_top = _crest(drawing) - STROKE / 2.0
    assert ink_top - label.bounds()[3] >= COUPLING_LABEL_GAP - 1e-6


def _bumps(drawing, name):
    """The page direction a coil's bumps stand toward."""
    item = next(i for i in drawing.items if i.name == name)
    coil = item.primitives[0]
    jog = float(re.match(r"M \S+ L [^,]+,(\S+)", coil.d).group(1))
    theta = math.radians(item.angle)
    side = math.copysign(1.0, jog)
    return -math.sin(theta) * side, math.cos(theta) * side


#: Every way round the two coils of a pair can be written: upright side by
#: side, and flat one above the other.
UPRIGHT = [('(6,0)-(6,3)', '(7,0)-(7,3)'), ('(6,0)-(6,3)', '(7,3)-(7,0)'),
           ('(6,3)-(6,0)', '(7,0)-(7,3)'), ('(6,3)-(6,0)', '(7,3)-(7,0)')]


@pytest.mark.parametrize("l1, l2", UPRIGHT)
def test_coupled_coils_bump_toward_each_other_however_written(l1, l2):
    net = [('L', 'L1', ('a1', 'a0'), None), ('I', 'I1', ('a1', 'a0'), None),
           ('L', 'L2', ('b1', 'b0'), None), ('I', 'I2', ('b1', 'b0'), None),
           ('K', 'M1', ('L1', 'L2'), 'M')]

    def ends(seg):
        return re.findall(r"\(([^)]*)\)", seg)

    a_top, a_bot = sorted(ends(l1), key=lambda p: float(p.split(',')[1]))
    b_top, b_bot = sorted(ends(l2), key=lambda p: float(p.split(',')[1]))
    first = {'L1': ends(l1)[0], 'L2': ends(l2)[0]}
    # Each source is wired so its pins meet the coil's own pins, whichever
    # end the coil starts at.
    at = {'L1': l1, 'L2': l2,
          'I1': f"(0,{first['L1'].split(',')[1]})-"
                f"(0,{ends(l1)[1].split(',')[1]})",
          'I2': f"(13,{first['L2'].split(',')[1]})-"
                f"(13,{ends(l2)[1].split(',')[1]})",
          'Wa_t': f'(0,0)-({a_top})', 'Wa_b': f'(0,3)-({a_bot})',
          'Wb_t': f'({b_top})-(13,0)', 'Wb_b': f'({b_bot})-(13,3)'}
    figure = Diagram(net, at, annotations=[Coupling('M1', dots=('p', 'p'))])
    assert figure.problems() == []
    drawing = figure.build()
    assert _bumps(drawing, 'L1')[0] > 0.5          # L1's bumps face right
    assert _bumps(drawing, 'L2')[0] < -0.5         # L2's face left
    # Each dot stays on the side its coil's bumps leave free.
    (x1, _), (x2, _) = dots(drawing)
    assert x1 < 6.0 and x2 > 7.0


def test_a_flat_pair_one_above_the_other_bumps_inward():
    net = [('L', 'L1', ('a1', 'a0'), None), ('I', 'I1', ('a1', 'a0'), None),
           ('L', 'L2', ('b1', 'b0'), None), ('I', 'I2', ('b1', 'b0'), None),
           ('K', 'M1', ('L1', 'L2'), 'M')]
    at = {'L1': '(0,0)-(3,0)', 'I1': '(0,-3)-(3,-3)',
          'Wa1': '(0,0)-(0,-3)', 'Wa0': '(3,0)-(3,-3)',
          'L2': '(0,1)-(3,1)', 'I2': '(0,4)-(3,4)',
          'Wb1': '(0,1)-(0,4)', 'Wb0': '(3,1)-(3,4)'}
    drawing = Diagram(net, at).build()
    assert _bumps(drawing, 'L1')[1] > 0.5          # down, toward L2
    assert _bumps(drawing, 'L2')[1] < -0.5         # up, toward L1


def test_an_uncoupled_coil_is_never_mirrored():
    from circuit_diagram.annotate import coil_facing
    from circuit_diagram.model import parse_netlist
    from circuit_diagram.place import parse_placement
    c = parse_netlist([('L', 'L1', ('a', 'b'), None)])
    assert coil_facing(c, parse_placement({'L1': '(0,3)-(0,0)'}, c)) == {}


# --- labels, and whole circuits -----------------------------------------------

def _gallery():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from figures import coupling
    return coupling.FIGURES


@pytest.mark.parametrize('name', _gallery())
def test_no_label_touches_a_mark_a_symbol_or_a_label(name):
    from circuit_diagram.layout import _body_box, _hits
    figure = _gallery()[name][0]()
    assert figure.problems() == []
    drawing, (placed, _, _) = figure.build(), figure._drawn()
    assert drawing.skipped == []
    labels = drawing.labels
    clashes = [(a.name, b.name) for i, a in enumerate(labels)
               for b in labels[i + 1:] if _hits(a.bounds(), b.bounds())]
    bodies = {n: _body_box(figure.circuit[n], p) for n, p in placed.items()
              if n in figure.circuit.components}
    clashes += [(a.name, n) for a in labels for n, box in bodies.items()
                if n != a.name and not a.name.startswith(n)
                and _hits(a.bounds(), box)]
    clashes += [(a.name, 'mark') for a in labels if a.name in bodies
                for box in drawing.marks if _hits(a.bounds(), box)]
    assert clashes == []


def _label_x(figure, name):
    text = next(t for t in figure.build().labels if t.name == name)
    return text.bx + text.bw / 2


PAIR = [('I', 'I1', ('a', 'a0'), None), ('L', 'L1', ('a', 'a0'), 'L_1'),
        ('L', 'L2', ('b', 'b0'), 'L_2'), ('R', 'R2', ('b', 'b0'), None),
        ('K', 'M1', ('L1', 'L2'), 'M')]
PAIR_AT = {'I1': '(0,0)-(0,3)', 'L1': '(3,0)-(3,3)', 'W1': 'I1.p-L1.p',
           'W2': 'I1.n-L1.n', 'L2': '(4,0)-(4,3)', 'R2': '(7,0)-(7,3)',
           'W3': 'L2.p-R2.p', 'W4': 'L2.n-R2.n'}


def test_a_coupled_coils_label_goes_away_from_its_partner():
    figure = Diagram(PAIR, PAIR_AT)
    assert _label_x(figure, 'L1') < 3 and _label_x(figure, 'L2') > 4
    said = Diagram(PAIR, PAIR_AT, labels={'L1': 'right'})
    assert _label_x(said, 'L1') > 3
    # And only a coupled one: on its own a coil keeps its label to the right.
    alone = Diagram(PAIR[:-1], PAIR_AT)
    assert _label_x(alone, 'L1') > 3


def test_a_label_gives_way_to_the_mark_by_changing_sides():
    """The mark lands on top of the flat coil, where its label would be."""
    figure = _gallery()['right-angle'][0]()
    label = next(t for t in figure.build().labels if t.name == 'L1')
    assert label.by > figure.placements['L1'].start.y


# --- worked out ---------------------------------------------------------------

def _coils(netlist):
    placed = Diagram(netlist).placements
    return placed['L1'], placed['L2']


def test_two_worked_out_circuits_bring_their_coupled_coils_together():
    figure = Diagram(PAIR)
    assert figure.auto and figure.problems() == []
    one, two = figure.placements['L1'], figure.placements['L2']
    assert one.start.x == one.end.x and two.start.x == two.end.x
    assert two.start.x - one.start.x == 1.0
    assert two.start.y < two.end.y                   # first pin up
    x = figure.placements['R2'].start.x
    assert x > two.start.x                           # nothing in between


def test_a_ground_is_never_turned_over():
    netlist = PAIR + [('gnd', 'G2', ('b0',), None)]
    figure = Diagram(netlist)
    assert figure.problems() == []
    ground = figure.placements['G2'].start.y
    assert ground == max(p.end.y for n, p in figure.placements.items()
                         if n in ('L2', 'R2')) or ground == max(
        p.start.y for n, p in figure.placements.items() if n in ('L2', 'R2'))


def test_a_source_in_the_second_circuit_keeps_its_side():
    """Its place on the left is a convention, so that circuit is not turned."""
    netlist = [r if r[1] != 'R2' else ('V', 'V2', ('b', 'b0'), None)
               for r in PAIR]
    alone = Diagram([r for r in netlist if r[1] in ('L2', 'V2')]).placements
    both = Diagram(netlist)
    assert both.problems() == []
    place = both.placements
    assert (place['V2'].start.x < place['L2'].start.x) == (
        alone['V2'].start.x < alone['L2'].start.x)


def test_uncoupled_circuits_are_laid_out_as_before():
    plain = Diagram(PAIR[:-1]).placements
    assert plain['L2'].start.x - plain['L1'].start.x >= 3.0
