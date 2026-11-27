from leadagent.util import interp, norm, slugify


def test_interp_inside_and_outside_range():
    pts = [[0, 0.0], [10, 1.0]]
    assert interp(pts, 5) == 0.5
    assert interp(pts, -3) == 0.0
    assert interp(pts, 99) == 1.0
    assert interp(pts, None) == 0.0


def test_interp_unsorted_points():
    assert interp([[10, 1.0], [0, 0.0]], 2.5) == 0.25


def test_norm_and_slugify():
    assert norm("  Clínica  DENTAL ") == "clinica dental"
    assert slugify("Clínica Dental Sonrisa, S.L.") == "clinica-dental-sonrisa-s-l"
    assert slugify("!!!") == "lead"
