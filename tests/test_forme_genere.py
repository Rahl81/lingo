# -*- coding: utf-8 -*-



def test_forme_con_barra_o_parentesi_diventano_tag_di_genere():
    from engines.rules import fix_gender_forms
    assert fix_gender_forms('Overwhelmed', 'Sopraffatto/a') == 'Sopraffatt{M0.o}{F0.a}'
    assert fix_gender_forms('Overwhelmed', 'sopraffatto(a)') == 'sopraffatt{M0.o}{F0.a}'
    assert fix_gender_forms('Overwhelmed', 'Sei stanc(o/a) oggi') == 'Sei stanc{M0.o}{F0.a} oggi'
    assert fix_gender_forms('{1.SimFirstName} is tired', '{1.SimFirstName} è stanco / a') == '{1.SimFirstName} è stanc{M1.o}{F1.a}'
    assert fix_gender_forms('x', 'Amici/e') == 'Amic{M0.i}{F0.e}'
    assert fix_gender_forms('x', 'Sì/No, e/o, 3/4, giorno') == 'Sì/No, e/o, 3/4, giorno'      # non toccare il resto
    assert fix_gender_forms('x', 'Delus{M0.o}{F0.a}') == 'Delus{M0.o}{F0.a}'


def test_parola_vicina_al_segnaposto_non_si_perde():
    from engines.placeholders import repair_placeholders
    src = 'Choose {0.String} Enemies for {1.String}'
    assert repair_placeholders(src, 'Scegli {0.Nemici} per {1.String}') == 'Scegli {0.String} Nemici per {1.String}'
    # parola minuscola nell'originale -> minuscola
    assert repair_placeholders('Pick {0.String} sims', 'Scegli {0.Sim}') == 'Scegli {0.String} sim'
    # il modello ha tradotto il NOME di un segnaposto non generico: non si aggiunge nessuna parola
    assert repair_placeholders('Pick {0.Number} Friends', 'Scegli {0.Numero} Amici') == 'Scegli {0.Number} Amici'
    # senza parole vicine ci si limita a ripristinare
    assert repair_placeholders('{0.String}!', '{0.Impostazioni}!') == '{0.String}!'
    # parola PRIMA del segnaposto
    assert repair_placeholders('Enemies {0.String}', '{0.Nemici} di') == 'Nemici {0.String} di'
    assert repair_placeholders('{0.String} Settings', '{0.Stringa} Impostazioni') == '{0.String} Impostazioni'
    # niente da riparare: invariato
    assert repair_placeholders(src, 'Scegli {0.String} nemici per {1.String}') == 'Scegli {0.String} nemici per {1.String}'
