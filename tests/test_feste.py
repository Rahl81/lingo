"""Gli sfondi delle feste: il calendario, il cambio automatico e la scelta a mano."""

from datetime import date

import pytest

from engines import holidays


@pytest.mark.parametrize('year, day', [(2026, date(2026, 4, 5)), (2027, date(2027, 3, 28)), (2028, date(2028, 4, 16))])
def test_pasqua(year, day):
    assert holidays.easter(year) == day


@pytest.mark.parametrize('day, name', [
    (date(2027, 1, 1), 'newyear'), (date(2027, 1, 2), ''), (date(2026, 12, 31), 'newyear'), (date(2026, 12, 30), ''),
    (date(2027, 12, 23), ''), (date(2027, 12, 24), 'christmas'), (date(2027, 12, 26), 'christmas'), (date(2027, 12, 27), ''),
    (date(2027, 2, 3), ''), (date(2027, 2, 4), 'carnival'), (date(2027, 2, 9), 'carnival'), (date(2027, 2, 10), ''),
    (date(2027, 2, 14), 'valentine'),
    (date(2027, 3, 27), ''), (date(2027, 3, 28), 'easter'), (date(2027, 3, 29), 'easter'), (date(2027, 3, 30), ''),
    (date(2027, 10, 30), ''), (date(2027, 10, 31), 'halloween'), (date(2027, 11, 1), ''),
    (date(2027, 6, 20), ''), (date(2027, 6, 21), 'summer'), (date(2027, 9, 22), 'summer'), (date(2027, 9, 23), ''),
])
def test_festa_del_giorno(day, name):
    assert holidays.holiday_on(day) == name


def test_se_si_sovrappongono_vince_la_festa_piu_breve():
    # nel 2024 il martedi' grasso e' il 13 febbraio e il giovedi' grasso l'8; nel 2026 il 14 febbraio e' in Carnevale
    assert holidays.holiday_on(date(2026, 2, 13)) == 'carnival'
    assert holidays.holiday_on(date(2026, 2, 14)) == 'valentine'


ALL = lambda name: True


@pytest.fixture(scope='module')
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_durante_la_festa_cambia_lo_sfondo_e_dopo_torna_il_mio():
    assert holidays.background('garden', date(2027, 1, 1), True, '', ALL) == 'newyear'
    assert holidays.background('garden', date(2027, 1, 2), True, '', ALL) == 'garden'


def test_cambio_automatico_spento():
    assert holidays.background('garden', date(2027, 1, 1), False, '', ALL) == 'garden'


def test_senza_immagine_resta_lo_sfondo_normale():
    assert holidays.background('garden', date(2027, 1, 1), True, '', lambda name: False) == 'garden'


def test_se_durante_la_festa_ne_scelgo_un_altro_vale_il_mio_fino_alla_prossima():
    skip = holidays.skip_key(date(2027, 3, 28))
    assert holidays.background('garden', date(2027, 3, 29), True, skip, ALL) == 'garden'
    assert holidays.background('garden', date(2028, 4, 16), True, skip, ALL) == 'easter'
    assert holidays.skip_key(date(2027, 1, 2)) == ''


def test_capodanno_scelto_a_mano_il_31_vale_anche_il_primo():
    skip = holidays.skip_key(date(2026, 12, 31))
    assert holidays.background('garden', date(2027, 1, 1), True, skip, ALL) == 'garden'


def test_stanze_delle_feste_nel_programma(qapp, monkeypatch):
    from PySide6.QtGui import QImage, QPainter
    from widgets import room
    assert room.HOLIDAY_ROOMS == holidays.NAMES

    def drawn(name):
        image = QImage(204, 430, QImage.Format.Format_RGB32)
        image.fill(0)
        p = QPainter(image)
        room.draw_room(p, name, 204, 430)
        p.end()
        return bytes(image.constBits())

    for name in holidays.NAMES:
        if not room.has_image(name):                 # le immagini arrivano dopo: intanto si vede la biblioteca
            assert drawn(name) == drawn(room.LIBRARY)


def test_nel_menu_compaiono_solo_le_feste_con_la_loro_immagine(qapp, monkeypatch):
    from widgets import room
    from windows.assistant_glue import room_labels
    monkeypatch.setattr(room, 'has_image', lambda name: name == 'easter')
    labels = room_labels()
    assert 'easter' in labels and 'summer' not in labels


def test_a_mezzanotte_lo_sfondo_cambia_senza_riavviare(monkeypatch):
    from singletons.config import config
    from widgets import room
    from windows.assistant_glue import AssistantMixin

    class Room:
        name = 'garden'

        def set_room(self, name):
            self.name = name

    values = {('assistant', 'room'): 'garden', ('assistant', 'holidays'): True, ('assistant', 'holiday_skip'): ''}
    monkeypatch.setattr(config, 'value', lambda *key: values.get(key))
    monkeypatch.setattr(room, 'has_image', lambda name: True)
    window = AssistantMixin()
    window.room = Room()
    for day, expected in ((date(2026, 12, 30), 'garden'), (date(2026, 12, 31), 'newyear'),
                          (date(2027, 1, 1), 'newyear'), (date(2027, 1, 2), 'garden')):
        window.room_refresh(day)
        assert window.room.name == expected
