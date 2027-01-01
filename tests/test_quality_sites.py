from wallfice.office.site_brief import compose
from wallfice.office.sites_local import render
from wallfice.office.site_products import entries


def page(data):
    return render(data,'Bałtyk')['index.html']


def test_respects_negative_instructions_even_with_booking():
    d=compose('Strona dla hydraulika bez formularza, rezerwacja telefoniczna +48 500 111 222.')
    assert not d.get('_request')
    assert '<form' not in page(d) and 'tel:+48500111222' in page(d)
    assert 'href="#zapytanie"' not in page(dict(d,_request='Termin wizyty'))


def test_audience_and_offline_faq():
    d=compose('Strona szkoły językowej dla dorosłych z formularzem zapisu na kurs i FAQ.')
    html=page(d)
    assert 'dorosłych' in html and 'Dzieci' not in html and 'Młodzież' not in html
    assert 'Zapytaj o kurs' in html and '<details>' in html and 'samodzielnie' in html
    custom=compose('Szkoła językowa dla dorosłych. Oferta: Angielski 130 zł, Francuski 139 zł. Bez FAQ.')
    assert entries(custom)==[('Angielski','','130 zł'),('Francuski','','139 zł')]
    assert '<details>' not in page(custom)


def test_opening_hours_and_location():
    d=compose('Kawiarnia „Mniszek” w Lublińcu. Czynne pon.-pt. 08:00–18:00. Menu: herbata 12 zł, kawa 15 zł. FAQ.')
    assert d['location']=='Lubliniec'
    assert d['hours']=='pon.-pt. 08:00–18:00'
    assert d['hours'] in page(d)
    assert not compose('Kawiarnia czynna 08:00–25:00').get('hours')


def test_no_photography_when_requesting_no_pictures():
    d=compose('Strona dla grafika z portfolio w Lublińcu, bez zdjęć. Nazwa „Forma”.')
    assert d['brand']=='Forma' and 'Fotografia' not in d['line']
    assert '<img ' not in page(d)
