"""Cross-check named tests, 119 dispatch routes and case evidence against one kit."""
from pathlib import Path
import collections
import csv
import json
import sys
import xml.etree.ElementTree as ET
from PIL import Image
from wallfice.ui.tool_catalog import requirements, GROUPS
from wallfice.ui.launchpad import ALL
from wallfice.ui.design.guides import GUIDES

ROOT=Path(__file__).resolve().parents[2]
DOCS=ROOT/'docs'
PART='CZĘŚCIOWO DZIAŁA'
OK='DZIAŁA I PRZETESTOWANA'
FIX='NAPRAWIONA I PRZETESTOWANA'
NONE='NIEZWERYFIKOWANA'
NO='NIE DZIAŁA'
EXTRA={
  'docx':'crash.log gallery/docx.png','sheet':'company.log gallery/xlsx.png','slides':'company.log gallery/pptx.png',
  'record':'media-usb.log','translate':'media-usb.log','captions':'media-usb.log gallery/subs.png',
  'local_ai':'model-usb.log ai-series.log','project_plan':'model-usb.log','project_quote':'model-usb.log',
  'project_estimate':'company.log model-usb.log','project_manage':'gallery/projects.png suite/test_wallfice_review.xml',
  'rescue':'recovery.log gallery/rescue.png suite/test_wallfice_review.xml','fala':'suite/test_wallfice_review.xml',
  'writer':'writer-usb.log suite/test_wallfice_review.xml','code':'sites-usb.log site-check.log suite/test_wallfice_review.xml',
  'offline_kit':'assembly.log payload-checked.log','appearance':'gallery.log layout-2.log',
  'tools':'resources.log gallery/tools.png','retouch':'walk3.log','reader':'walk3.log',
  'Z03':'model-usb.log suite/test_candidate_integrity.xml','Z04':'company.log hosting.log',
  'Z05.1':'media-usb.log','Z05.2':'media-usb.log','Z05.3':'gallery.log suite/test_connected.xml',
  'Z05.4':'media-usb.log','Z05.5':'suite/test_wallfice12.xml file-cases.log','Z05.6':'media-usb.log',
  'Z06':'writer-usb.log suite/test_wallfice_review.xml','Z06a':'suite/test_connected.xml suite/test_wallfice11.xml',
  'Z07':'sites-usb.log site-check.log','Z08':'company.log','Z09':'suite/test_automation13.xml',
  'Z10':'company.log','Z11':'crash.log recovery.log suite/test_wallfice_review.xml file-cases.log',
  'Z12':'suite/test_connected.xml suite/test_memory13.xml','Z13':'suite/test_dom_rc4.xml suite/test_rc10.xml',
  'Z14':'media-usb.log suite/test_rc10.xml','Z15':'company.log model-usb.log','Z16':'media-usb.log',
  'Z17':'media-usb.log packs.log','Z19':'suite/test_connected.xml','Z20':'company.log',
  'Z21':'suite/test_connected.xml','Z22':'suite/test_ocr.xml file-cases.log','Z25':'suite/test_connected.xml suite/test_delivery12.xml',
  'Z26':'company.log media-usb.log site-check.log','Z27':'suite/test_connected.xml','Z28':'model-usb.log company.log',
  'Z29':'model-usb.log media-usb.log bench.json','Z30':'assembly.log payload-checked.log portable.log',
  'Z31':'gallery.log layout-2.log walk3.log walk4.log walk5.log','Z32':'suite/test_connected.xml suite/test_wallfice_review.xml',
  'Z33':'suite/test_connected.xml suite/test_candidate_integrity.xml suite/test_wallfice_review.xml',
  'Z34':'suite.log payload-suite.log payload-resources.log walk3.log walk4.log walk5.log file-cases.log'}
CHANGES={
 'rescue':('Kopia Kosza, filtrowanie ścieżek, FAT32 i exFAT oraz odbudowa katalogu ZIP.','Dwa z sześciu plików skopiowane po filtrze. Otwarto odbudowane DOCX, XLSX, PPTX i ZIP.','Pary $I i $R oraz obrazy testowe. Brak próby na fizycznym dysku i w Koszu używanego Windows.'),
 'project_manage':('Wspólny znak W, aktywny motyw, filtr i blokada otwarcia pustej listy.','Wybór Łódź po wpisaniu lodz, odrzucenie pustego wyniku i zmiana projektu.','Bez potwierdzenia natywnych dialogów Windows.'),
 'code':('Pięć struktur, ręczny wybór i kalkulator w groszach.','Pięć układów w 360 i 1440 px, łącza, kontrolki, wynik oraz zerowanie. Osobna próba strony wielostronicowej.','Lokalne przykłady w Chromium. Bez publikacji, obsługi zaplecza i niezależnej kontroli dostępności.'),
 'fala':('Widok albumu, sterowanie, filtr metadanych i eksport M3U8.','Kolejka, ulubione, próbka dźwiękowa i powrót do zapisu.','Brak fizycznego odsłuchu i testów urządzeń Bluetooth.'),
 'writer':('Podział na akapity, kontrola powtórzeń, tempo i czas po zapisie.','Trzy krótkie rozdziały na podstawie przygotowanego planu. Osobna próba przeciążenia przerwana w drugim rozdziale.','Nie potwierdzono poprawnej fabuły długiej powieści ani terminu ukończenia.'),
 'local_ai':('Trzy ustawienia CPU oraz ponowne użycie kontekstu.','Dwa polecenia przez Qwen, poprawna kwota 1645 i pliki oferty po podaniu danych.','Oddzielne procesy modelu zakończyły się pod obciążeniem. Nie obiecywać konkretnego czasu.'),
 'project_compare':('Podpowiedź działania w katalogu.','Regresja porównywalności cen i blokadę rankingu sprawdzono w testach.','Nie powtarzano analizy trzech PDF przez Qwen dla bieżącego EXE.'),
 'offline_kit':('Sprawdzenie dziewięciu części przed instalacją oraz lokalny weryfikator.','Rozpakowano EXE, zweryfikowano aplikację, połączono model i odczytano cztery paczki.','Nie wykonano instalacji na Windows.'),
 'Z06':('Kontrola akapitów i tempa pracy.','Próba krótkiego szkicu na trzy rozdziały. Zapis SQLite po każdym etapie.','Jakość tekstu nadal wymaga redakcji.'),
 'Z07':('Różne układy i kalkulator.','Menu, portfolio, wydarzenie, strona książki i katalog oraz osobna strona wielostronicowa.','Brak tworzenia dowolnych aplikacji na podstawie rozmowy.'),
 'Z11':('Kosz i naprawa kontenerów.','Awaria po autozapisie, dawny folder, kopia na drugim systemie plików i rekonstrukcja katalogu ZIP.','Nie odtwarza nadpisanych danych.'),
 'Z30':('Kontrola kompletności i logo.','Sprawdzenie instalatora, odrzucenie podmiany pliku, brakujących modeli i złożenie zestawu w Linuksie.','Instalacja, naprawa i deinstalacja na Windows niezweryfikowane.'),
 'Z31':('Wspólne karty i logo, poprawiona wysokość okien.','Trzy motywy w katalogu i 16 geometrii pulpitu.','Bez badania każdej kontrolki we wszystkich stanach.'),
 'Z33':('Ochrona ścieżek w odzyskiwaniu.','Izolacja źródeł, zaszyfrowana kopia, błędne hasło, odrzucenie błędnego CRC i niedozwolonych ścieżek.','Bez pełnego audytu bezpieczeństwa i prywatności.'),
 'Z34':('Powtarzalny przegląd katalogu.','Trzy przejścia po 119 przyciskach, osobne 35 prób z danymi i regresja modułów.','Nie wykonano wszystkich kombinacji działań.')}
def write(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        for row in rows:
            assert all(not x.startswith(('=','@','+','-')) for x in row)
            writer.writerow(row)


def matrix(ev):
    groups={key:group for group,keys in GROUPS for key in keys}
    before=list(csv.reader((DOCS/'Macierz.csv').open(encoding='utf-8-sig')))[1:]
    assert set(r[0] for r in before[:119])==set(groups)==set(ALL)==set(GUIDES)
    names={}
    results=collections.Counter()
    for path in sorted((ev/'suite').glob('*.xml')):
        root=ET.parse(path).getroot()
        for suite in root.iter('testsuite'):
            for tag in ('tests','errors','failures','skipped'):results[tag]+=int(suite.get(tag))
        for test in root.iter('testcase'):
            if not any(test.find(k) is not None for k in ('failure','error','skipped')):
                names[test.get('classname')+'.'+test.get('name')]='suite/'+path.name
    assert results['tests'] and not any(results[k] for k in ('errors','failures','skipped'))
    modes=['final','verified/dark','verified/contrast']
    overview=[['Kategoria','Narzędzie','Pierwszy krok','Co jest potrzebne','Identyfikator']]
    report=[['Identyfikator','Nazwa','Obszar','Status w podanym zakresie','Zakres próby','Ograniczenia','Wymagania','Zmiana lub zakres przeglądu','Jasny z filtrem','Nocny','Wysoki kontrast','Dodatkowa próba z plikiem lub folderem','Dowody w archiwum testowym','Zgodne nazwy testów z bieżącego przebiegu']]
    for old in before:
        key,title,area,status,scope,needs=old[:6]
        change='Ponowna próba modułu w bieżącym zestawie testów.'
        limitation=old[10]
        filecase=''
        route=[]
        paths=EXTRA.get(key,'').split()
        matching=[t for t in old[12].split(' | ') if t in names]
        paths+=sorted({names[t] for t in matching})
        if key in ALL:
            title=ALL[key];area=groups[key];needs=requirements(key)
            overview.append([area,title,GUIDES[key],needs,key])
            change='Podpowiedź w katalogu i wyszukiwanie · '+GUIDES[key]
            if key in ('retouch','reader'):change+=' · dopasowanie wysokości okna'
            assert paths,key
            for m in modes:
                log=m+'/'+key+'.json'
                row=json.loads((ev/log).read_text())
                assert row['key']==key and row['views'] and not row['errors'],key
                view,media=row['views'][0]
                if view=='QFileDialog':route.append('Wybór pliku lub folderu')
                else:
                    with Image.open(ev/m/media) as screen:
                        assert screen.width<=1366 and screen.height<=768
                    route.append(view)
                paths.append(log)
            if route[0]=='Wybór pliku lub folderu':
                log='wejscia/'+key+'.json'
                row=json.loads((ev/log).read_text())
                assert not row['errors'],key
                filecase=' · '.join(row['checked']) or 'Otwarty widok · '+' · '.join(row['views'])
                paths.append(log)
        if key in CHANGES:
            change,scope,limitation=CHANGES[key]
        if key in ('rescue','code','fala','writer','local_ai','project_compare','project_manage'):status=PART
        if key=='project_manage':
            status=FIX
        if key=='project_question':limitation='Bez oceny wszystkich typów zapytań.'
        if key=='record':limitation='Dźwięk z pliku. Mikrofon i sterowniki niezweryfikowane.'
        if key=='translate':scope='Dwie frazy wejściowe przekazano do 14 opcji języka wynikowego.'
        if key=='Z18':change='Nie używano mikrofonu.'
        if key in ('Z23','Z24'):change='Brak pełnego wdrożenia.'
        if not paths and status not in (NONE,NO):status=NONE
        for path in paths:assert (ev/path).is_file() and (ev/path).stat().st_size,path
        assert status in (OK,PART,FIX,NO,NONE)
        report.append([key,title,area,status,scope,limitation,needs,change,*(route or ['','','']),filecase,' | '.join(paths),' | '.join(matching)])
    assert len(overview)==120 and len(report)==158
    assert sum(bool(row[11]) for row in report[1:])==35
    write(DOCS/'Narzedzia.csv',overview)
    write(DOCS/'Przeglad.csv',report)
    for rows in (report[1:120],report[120:],report[1:]):print(len(rows),dict(collections.Counter(r[3] for r in rows)))
    print('JUnit',dict(results))

if __name__=='__main__':
    matrix(Path(sys.argv[1]))
