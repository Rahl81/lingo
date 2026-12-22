# -*- coding: utf-8 -*-

from singletons.config import config
from singletons.expansions import expansions, Expansion


def test_suggerimento_quando_manca_la_lingua(tmp_path, monkeypatch):
    client = tmp_path / 'Data' / 'Client'
    client.mkdir(parents=True)
    (client / 'Strings_ITA_IT.package').write_bytes(b'x')
    monkeypatch.setattr(config, 'save', lambda: None)
    vecchi = {k: config.value('dictionaries', k) for k in ('gamepath',)}
    vecchie_lingue = (config.value('translation', 'source'), config.value('translation', 'destination'))
    try:
        config.set_value('dictionaries', 'gamepath', str(tmp_path))
        config.set_value('translation', 'source', 'ENG_US')
        config.set_value('translation', 'destination', 'ITA_IT')
        assert expansions.installed_languages() == ['ITA_IT']
        hint = expansions.missing_hint()
        assert 'ITA_IT' in hint and 'ENG_US' in hint
        assert 'ENG_US' in Expansion('BASE GAME', 'Data/Client').status
        config.set_value('translation', 'source', 'ITA_IT')
        assert expansions.missing_hint() == ''
    finally:
        config.set_value('dictionaries', 'gamepath', vecchi['gamepath'])
        config.set_value('translation', 'source', vecchie_lingue[0])
        config.set_value('translation', 'destination', vecchie_lingue[1])
