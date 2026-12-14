"""Translate common formula names and separators while keeping XLSX formulas portable."""
import re

NAMES = {'INDEKS':'INDEX','PODAJ.POZYCJĘ':'MATCH','X.WYSZUKAJ':'XLOOKUP',
         'SEKWENCJA':'SEQUENCE','UNIKATOWE':'UNIQUE','SORTUJ':'SORT','FILTRUJ':'FILTER',
         'ORAZ':'AND','LUB':'OR','NIE':'NOT','SUMA.ILOCZYNÓW':'SUMPRODUCT','FRAGMENT.TEKSTU':'MID',
         'ZŁĄCZ.TEKSTY':'CONCATENATE','ZŁĄCZ.TEKST':'CONCAT','SUMA':'SUM', 'ŚREDNIA':'AVERAGE', 'JEŻELI':'IF', 'ZAOKR':'ROUND', 'ILE.LICZB':'COUNT',
         'WYSZUKAJ.PIONOWO':'VLOOKUP','LICZ.WARUNKI':'COUNTIFS','ŚREDNIA.JEŻELI':'AVERAGEIF',
         'MEDIANA':'MEDIAN','ZAOKR.GÓRA':'ROUNDUP','ZAOKR.DÓŁ':'ROUNDDOWN','LEWY':'LEFT','PRAWY':'RIGHT','USUŃ.ZBĘDNE.ODSTĘPY':'TRIM',
         'SUMA.WARUNKÓW':'SUMIFS', 'JEŻELI.BŁĄD':'IFERROR', 'LICZ.JEŻELI':'COUNTIF',
         'SUMA.JEŻELI':'SUMIF', 'ILE.NIEPUSTYCH':'COUNTA', 'ILOCZYN':'PRODUCT',
         'MODUŁ.LICZBY':'ABS', 'DŁ':'LEN', 'LITERY.WIELKIE':'UPPER', 'LITERY.MAŁE':'LOWER'}
NAMES.update({"PIERWIASTEK":"SQRT","POTĘGA":"POWER","LICZBA.CAŁK":"INT","ZNAK.LICZBY":"SIGN",
    "STOPNIE":"DEGREES","RADIANY":"RADIANS","LOS":"RAND","MAX.K":"LARGE","MIN.K":"SMALL",
    "ODCH.STANDARDOWE":"STDEV","ODCH.STANDARDOWE.S":"STDEV.S","ODCH.STANDARDOWE.P":"STDEV.P",
    "WARIANCJA":"VAR","WARIANCJA.S":"VAR.S","WARIANCJA.P":"VAR.P","POZYCJA":"RANK","POZYCJA.NAJW":"RANK.EQ",
    "LICZ.PUSTE":"COUNTBLANK","SUMA.KWADRATÓW":"SUMSQ","ŚREDNIA.GEOMETRYCZNA":"GEOMEAN",
    "ŚREDNIA.WARUNKÓW":"AVERAGEIFS","MAKS.WARUNKÓW":"MAXIFS","MIN.WARUNKÓW":"MINIFS",
    "PERCENTYL":"PERCENTILE","KWARTYL":"QUARTILE","CZY.PUSTA":"ISBLANK","CZY.TEKST":"ISTEXT",
    "CZY.LICZBA":"ISNUMBER","CZY.LOGICZNA":"ISLOGICAL","CZY.NIE.TEKST":"ISNONTEXT","PORÓWNAJ":"EXACT",
    "ZNAJDŹ":"FIND","SZUKAJ.TEKST":"SEARCH","PODSTAW":"SUBSTITUTE","ZASTĄP":"REPLACE",
    "POWT":"REPT","Z.WIELKIEJ.LITERY":"PROPER","OCZYŚĆ":"CLEAN","POŁĄCZ.TEKSTY":"TEXTJOIN",
    "DATA":"DATE","DZIŚ":"TODAY","TERAZ":"NOW","DZIEŃ":"DAY","MIESIĄC":"MONTH","ROK":"YEAR",
    "DNI":"DAYS","NR.SER.DATY":"EDATE","NR.SER.OST.DN.MIES":"EOMONTH","DZIEŃ.TYG":"WEEKDAY",
    "CZAS":"TIME","GODZINA":"HOUR","MINUTA":"MINUTE","SEKUNDA":"SECOND","DNI.ROBOCZE":"NETWORKDAYS",
    "DZIEŃ.ROBOCZY":"WORKDAY","RATA":"PMT"})
NAMES.update({"SUMY.CZĘŚCIOWE":"SUBTOTAL","AGREGUJ":"AGGREGATE","WARTOŚĆ":"VALUE","TEKST":"TEXT",
    "PRZESUNIĘCIE":"OFFSET","ADR.POŚR":"INDIRECT","ILE.WIERSZY":"ROWS","ILE.KOLUMN":"COLUMNS",
    "WIERSZ":"ROW","NR.KOLUMNY":"COLUMN","LOS.ZAKR":"RANDBETWEEN","JEŻELI.ND":"IFNA",
    "WARUNKI":"IFS","CZY.BŁĄD":"ISERROR","CZY.BRAK":"ISNA","WYBIERZ":"CHOOSE","JEŻELI.WIELE":"SWITCH",
    "ZAOKR.DO.CAŁK":"INT","LET":"LET","SUMA.KWADRATÓW":"SUMSQ"})
PL_NAMES = {v:k for k,v in NAMES.items()}
QUOTED = re.compile("""("(?:[^"]|"")*"|'(?:[^']|'')*')""")
FUNCTION = re.compile(r'(?<![\w.])([\w.]+)(?=\()')


def translate(formula, *, display=False):
    chunks = QUOTED.split(formula)
    unquoted = ''.join(chunks[::2])
    if any(c in unquoted for c in '{}'):return formula
    # Keep column names, file specifiers and quoted values intact.
    if '[' in unquoted:
        parts=[]
        for j,part in enumerate(chunks):
            parts.extend([part] if j%2 else re.split(r'(\[[^\]]*\])',part))
        chunks=parts
        unquoted=''.join(chunks[::2])
    names = PL_NAMES if display else NAMES
    localized = ';' in unquoted or '(' not in unquoted or any(
        fn.upper() in NAMES or fn.upper() in ('MAX','MIN') for fn in FUNCTION.findall(unquoted))
    decimal_comma = ',' in unquoted or '(' not in unquoted or any(
        fn.upper() in PL_NAMES for fn in FUNCTION.findall(unquoted))
    for i in range(0,len(chunks),2):
        part = chunks[i]
        if display:
            part = part.replace(',',';')
            if decimal_comma:
                part = re.sub(r'(?<![\w.])(\d+)\.(\d+)',r'\1,\2',part)
        elif localized:
            part = re.sub(r'(?<=\d),(?=\d)','.',part)
            part = part.replace(';',',')
        logical={'TRUE':'PRAWDA','FALSE':'FAŁSZ'} if display else {'PRAWDA':'TRUE','FAŁSZ':'FALSE'}
        part=re.sub(r'(?<![\w.])(?:TRUE|FALSE|PRAWDA|FAŁSZ)(?![\w.!])',lambda m:logical.get(m[0].upper(),m[0]),part,flags=re.I)
        chunks[i] = FUNCTION.sub(lambda m:names.get(m[0].upper().removeprefix("_XLFN.").removeprefix("_XLWS."),m[0]),part)
    return ''.join(chunks)


def portable(formula):
    chunks=QUOTED.split(formula)
    def name(m):
        fn=m[0].upper()
        if fn in ('FILTER','SORT'):return '_xlfn._xlws.'+fn
        if fn in ('LET','IFNA','IFS','SWITCH','AGGREGATE','XLOOKUP','SEQUENCE','UNIQUE','CONCAT','STDEV.S','STDEV.P','VAR.S','VAR.P','RANK.EQ','PERCENTILE.INC','QUARTILE.INC','TEXTJOIN','MINIFS','MAXIFS','DAYS'):return '_xlfn.'+fn
        return m[0]
    for i in range(0,len(chunks),2):chunks[i]=FUNCTION.sub(name,chunks[i])
    return ''.join(chunks)
