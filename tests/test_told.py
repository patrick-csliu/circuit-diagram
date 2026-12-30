"""A mistake is told, not drawn. What cannot be meant is an error; what may be
meant is drawn."""
import json
import warnings

import pytest

from circuit_diagram import (Current, Diagram, Label, LabelError, LabelWarning,
                             Mesh, Note, Part, Switch, TextStyle,
                             ValidationError, Voltage, draw, draw_schematic,
                             load_schematic)

NET = [('V', 'V1', ('a', '0'), 'V_1'), ('R', 'R1', ('a', 'b'), 'R_1'),
       ('C', 'C1', ('b', '0'), 'C_1')]
AT = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'C1': '(3,0)-(3,3)'}
SHORT = {**AT, 'W': '(0,3)-(3,3)', 'x': '(0,0)-(-1,0)', 'y': '(-1,0)-(-1,3)',
         'z': '(-1,3)-(0,3)'}


# --- wrong drawings ------------------------------------------------------------

@pytest.mark.parametrize('short, more', [
    ('(0,3)-(3,3)', 1), ('(3,3)-(6,3)', 1), ('(2,3)-(4,3)', 2), ('(6,3)-(0,3)', 0)])
def test_a_wire_that_is_too_short_gets_only_the_missing_piece(short, more):
    net = [NET[0], ('R', 'R1', ('a', '0'), 'R_1')]
    figure = Diagram(net, {'V1': '(0,0)-(0,3)', 'R1': '(6,0)-(6,3)',
                           't': '(0,0)-(6,0)', 'b': short})
    assert figure.problems() == []
    assert len(figure.placements) == 4 + more
    assert figure.build().dots == []            # nothing branches


def test_two_parts_in_one_place_are_an_error():
    net = NET + [('R', 'R2', ('0', 'b'), 'R_2')]
    figure = Diagram(net, {**AT, 'R2': '(3,3)-(3,0)'})
    assert [i.kind for i in figure.problems()] == ['overlap']
    with pytest.raises(ValidationError, match='C1 and R2 are in the same place'):
        figure.svg()


def test_a_port_or_a_ground_may_share_its_place():
    net = NET + [('port', 'P1', ('b', '0'), 'v'), ('gnd', 'G1', ('0',), None),
                 ('gnd', 'G2', ('0',), None)]
    figure = Diagram(net, {**AT, 'P1': '(3,0)-(3,3)', 'G1': '(3,3)', 'G2': '(3,3)'})
    assert figure.problems() == []


def test_the_grounds_names_are_one_node():
    net = [('V', 'V1', ('a', '0'), 'V'), ('R', 'R1', ('a', 'gnd'), 'R'),
           ('C', 'C1', ('a', 'GND'), 'C')]
    figure = Diagram(net)
    assert set(figure.circuit.nets) == {'a', '0'}
    assert figure.problems() == []


# --- settings ------------------------------------------------------------------

@pytest.mark.parametrize('given, says', [
    (dict(labels={'R1': Label(style='red')}), r"R1: a label's style must be a "
     r"TextStyle, not 'red'. For example: TextStyle\(color='red', size=0.5\)"),
    (dict(text='cm'), "text= must be a TextStyle, not 'cm'"),
    (dict(labels=['V1']), r"labels= maps a part's name.*\['V1'\]"),
    (dict(parts=5), 'parts= takes a list of parts.*not 5'),
    (dict(annotations='v'), "annotations= takes a list of marks, and 'v'"),
    (dict(annotations=[Voltage('R1', 'v', style='red')]),
     "Voltage: a mark's style must be a TextStyle")])
def test_a_setting_of_the_wrong_kind_shows_how_it_is_written(given, says):
    with pytest.raises(ValueError, match=says):
        draw(NET, AT, **given)


def test_a_placement_is_a_mapping():
    with pytest.raises(ValueError, match="maps each part's name to where it goes"):
        draw(NET, ['V1'])


@pytest.mark.parametrize('name, says', [
    ('label', "no setting 'label'. Did you mean 'labels'"),
    ('label_sides', 'label_sides is now labels'),
    ('placement', 'cannot be changed once it is made'),
    ('circuit', 'cannot be changed once it is made')])
def test_a_misspelled_setting_on_a_figure_is_an_error(name, says):
    with pytest.raises(AttributeError, match=says):
        setattr(Diagram(NET, AT), name, {})


def test_a_setting_of_a_figure_can_still_be_changed():
    figure = Diagram(NET, AT)
    before = figure.svg()
    figure.labels = {'V1': 'left'}
    figure.title = 'filter'
    assert figure.svg() != before


# --- warnings ------------------------------------------------------------------

@pytest.mark.parametrize('at', [(1.5, 3), (3, 1.5), (0.6, 0)])
def test_a_note_over_a_wire_or_a_part_warns(at):
    figure = Diagram(NET, AT, annotations=[Note(at, r'\mathrm{output}')])
    with pytest.warns(LabelWarning, match='note-0 is drawn over'):
        figure.svg()


def test_a_note_in_the_clear_does_not_warn():
    figure = Diagram(NET, AT, annotations=[Note((1.5, 1.5), 'x'),
                                           Mesh((1.5, 1.5), '')])
    with warnings.catch_warnings():
        warnings.simplefilter('error', LabelWarning)
        figure.svg()


@pytest.mark.parametrize('facing', ['left', 'right', 'up', 'down'])
def test_a_letter_beside_a_switch_contact_does_not_warn(facing):
    net = [('switch', 'S', ('p', 'a', 'b'), None)]
    side = {'left': 'above', 'right': 'above', 'up': 'left', 'down': 'left'}[facing]
    figure = Diagram(net, {'S': Switch('(0,0)', facing=facing)},
                     annotations=[Note('S.a', 'a', side=side)])
    with warnings.catch_warnings():
        warnings.simplefilter('error', LabelWarning)
        figure.svg(validate=False)


# --- a dollar sign ---------------------------------------------------------------

@pytest.mark.parametrize('label', ['5$', '$R', 'a $x$', '$'])
def test_a_lone_dollar_is_an_error(label):
    with pytest.raises(LabelError, match=r'R1:.*has a \$ on its own.*write \\\$'):
        draw([NET[0], ('R', 'R1', ('a', 'b'), label), NET[2]], AT).svg()


@pytest.mark.parametrize('label', [r'5\$', '$R_1$', '$a$ and $b$'])
def test_a_dollar_that_is_meant_is_drawn(label):
    draw([NET[0], ('R', 'R1', ('a', 'b'), label), NET[2]], AT).svg()


# --- writing files ---------------------------------------------------------------

def test_a_figure_is_saved_as_it_was_drawn(tmp_path):
    figure = draw(NET, AT, scale=30, background='#fff3cd')
    figure.save(tmp_path / 'a.svg')
    text = (tmp_path / 'a.svg').read_text(encoding='utf-8')
    assert text == figure.svg() == figure._repr_svg_()
    assert text == Diagram(NET, AT).svg(scale=30, background='#fff3cd')
    assert figure.svg(background=None) == Diagram(NET, AT).svg(
        scale=30, background=None)


def test_a_figure_drawn_from_a_file_keeps_what_the_file_says(tmp_path):
    path = tmp_path / 'f.json'
    dress = dict(labels={'V1': 'left'}, component_scale=1.4, title='t',
                 text=TextStyle(size=0.4), annotations=[Current('R1', 'i')])
    Diagram(NET, AT, **dress).save_schematic(path)
    assert draw(NET, path).svg() == draw_schematic(path).svg()
    new = draw(NET, path, labels={'V1': 'right'}, component_scale=1.0)
    assert (new.labels, new.component_scale) == ({'V1': 'right'}, 1.0)


def test_a_picture_is_not_written_into_a_json_file(tmp_path):
    with pytest.raises(ValueError, match="use schematic_path='out.json'"):
        draw(NET, AT, 'out.json')


@pytest.mark.parametrize('save', [
    lambda at, p, **k: draw(NET, at, schematic_path=p, **k),
    lambda at, p, **k: Diagram(NET, at).save_schematic(p, **k),
    lambda at, p, **k: draw(NET, at, schematic_path=p, **k)])
def test_a_wrong_drawing_is_not_saved_unless_that_is_asked(tmp_path, save):
    path = tmp_path / 'f.json'
    path.write_text('old')
    with pytest.raises(ValidationError, match='validate=False'):
        save(SHORT, path)
    assert path.read_text() == 'old'
    save(SHORT, path, validate=False)
    assert load_schematic(path)['placement']['y'] == '(-1,0)-(-1,3)'
    save(AT, path)
    assert json.loads(path.read_text(encoding='utf-8'))['version'] == 2


def test_a_label_that_cannot_be_set_is_not_saved(tmp_path):
    with pytest.raises(LabelError):
        draw([NET[0], ('R', 'R1', ('a', 'b'), 'R_'), NET[2]], AT,
             schematic_path=tmp_path / 'f.json')
    assert list(tmp_path.iterdir()) == []


# --- a problem circuit on purpose --------------------------------------------------

def test_a_short_that_is_meant_is_drawn():
    said = [('V', 'V1', ('0', '0'), 'V'), ('R', 'R1', ('0', 'b'), 'R'),
            ('C', 'C1', ('b', '0'), 'C')]
    assert Diagram(said, SHORT).problems() == []
    wire = Part('short', pins={'p': (0, 5), 'n': (10, 5)}, path='M 0,5 H 10')
    assert Diagram([*NET, ('short', 'S1', ('a', '0'), None)],
                   parts=[wire]).problems() == []
    assert '<svg' in Diagram(NET, SHORT).svg(validate=False)
