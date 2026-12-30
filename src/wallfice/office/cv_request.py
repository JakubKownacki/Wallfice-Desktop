"""Conservative local draft for a CV brief. Never infer identity, dates or skills."""
import re
from .intent import clean
from .templates import Template

ROLES = [
    (r"sklep|sprzeda[żz]|sprzedawc|kasjer", "Sprzedaż i obsługa klienta", "Przystań"),
    (r"recepc|hotel", "Recepcja", "Lawenda"),
    (r"magazyn|logist", "Magazyn i logistyka", "Rajd"),
    (r"programist|informat|branzy it|developer", "IT", "Neon"),
    (r"grafik|projektant|design", "Projektowanie graficzne", "Błękitny profil"),
    (r"biur|administrac", "Administracja biurowa", "Rubin"),
    (r"anality|analiz", "Analiza danych", "Atrament"),
    (r"restaurac|gastronom|kawiar|barist|kelner", "Gastronomia", "Koral"),
    (r"marketing|social media", "Marketing", "Wernisaż"),
]


def matches(text,paths=()):
    if paths:
        return False
    q=clean(text).strip()
    if re.search(r"\b(?:pdf|docx|wyslij|opublikuj|zapisz|anuluj|usun|pptx|list motywacyjny)\b",q):
        return False
    return bool(re.match(r"^(?:ai:\s*)?(?:prosze[ ,]+)?(?:(?:zrob|napisz|stworz|przygotuj|wygeneruj|uloz|utworz|chce|potrzebuje)\s+(?:mi |moje |dla mnie |profesjonalne |nowe |proste ){0,3})?(?:cv|zyciorys)\b\s+.{3,}",q))


def draft(text):
    def field(name):
        m=re.search(r"(?i)\b(?:"+name+r")\s*[:=]\s*([^;\n]+)",text)
        return m.group(1).strip() if m else ""
    target=re.split(r"[.;!\n]|\b(?:mam|pracowa|skończy|studiu)",text,maxsplit=1,flags=re.I)[0]
    role,theme=next(((r,t) for pat,r,t in ROLES if re.search(pat,clean(target))),("","Szałwia"))
    role=field("stanowisko") or role
    if not role:
        role=re.sub(r"(?i)^.*?\b(?:cv|życiorys)\b\s*(?:do pracy |na stanowisko |jako |dla )?","",target).strip(" ,:-")
    fields=dict(name=field("imię(?: i nazwisko)?|imie")[:220], role=role[:220],
                contact=field("kontakt"),skills=field("umiejętności|umiejetnosci"),languages=field("języki"))
    if not fields["name"]:
        m=re.search(r"(?i:nazywam się|mam na imię)\s+([A-ZĄĆĘŁŃÓŚŹŻ][\w-]+(?: [A-ZĄĆĘŁŃÓŚŹŻ][\w-]+)?)",text)
        if m:
            fields["name"]=m.group(1)
    if not fields["contact"]:
        fields["contact"]="\n".join(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(?:\+48[ -]?)?(?:\d[ -]?){8}\d\b",text))
    study=re.search(r"(?i)\b(?:ukończył[ae]m|skończył[ae]m|uczę się w|studiuję)\s+(.+?)(?=[.,;\n]| i (?:prac|mam|umiem|znam)|$)",text)
    education=field("wykształcenie") or (study.group(1) if study and not re.search(r"(?i)nie\s+$",text[:study.start()]) else "")
    if education:
        fields["school"]=education[:1].upper()+education[1:]
    work=re.search(r"(?i)\b(?:pracował[ae]m|pracuję|odbył[ae]m (?:staż|praktyki))\s+[^.;\n]+",text)
    job=field("doświadczenie") or (work.group() if work and not re.search(r"(?i)nie\s+$",text[:work.start()]) else "")
    if job:
        fields["jobs"]=job[:1].upper()+job[1:].strip()+"."
    facts=[]
    if education and study:
        facts.append(study.group()[:1].upper()+study.group()[1:].strip()+".")
    if job and "restaurac" in clean(job) and theme=="Przystań":
        facts.append("Doświadczenie z pracy w restauracji chcę wykorzystać w obsłudze klientów sklepu.")
    elif role:
        facts.append("Interesuje mnie praca w obszarze „"+role+"”.")
    fields["bio"]=field("profil") or " ".join(facts)
    return Template("CV","CV z opisu","cv",theme,fields)
