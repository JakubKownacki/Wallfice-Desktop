"""Additional local spreadsheet functions, without evaluating code from workbooks."""
import math,calendar,statistics
from datetime import datetime,date,timedelta
from decimal import Decimal
from openpyxl.utils.datetime import to_excel,from_excel
from .formula import numeric as num, CalcError, Area

OPS=set("""SQRT POWER INT SIGN EXP LN LOG LOG10 PI SIN COS TAN DEGREES RADIANS RAND
LARGE SMALL STDEV STDEV.S STDEVP STDEV.P VAR VAR.S VARP VAR.P RANK RANK.EQ
COUNTBLANK SUMSQ GEOMEAN AVERAGEIFS MAXIFS MINIFS PERCENTILE PERCENTILE.INC QUARTILE QUARTILE.INC
ISBLANK ISTEXT ISNUMBER ISLOGICAL ISNONTEXT EXACT FIND SEARCH SUBSTITUTE REPLACE REPT PROPER CLEAN TEXTJOIN
DATE TODAY NOW DAY MONTH YEAR DAYS EDATE EOMONTH WEEKDAY TIME HOUR MINUTE SECOND NETWORKDAYS WORKDAY
PMT PV FV NPV""".split())

def calc(op,values,epoch):
    from .formula import meets_criterion
    def vec(x):return x.cells if isinstance(x,Area) else [x]
    def real(v):return isinstance(v,(int,float,Decimal)) and not isinstance(v,bool)
    def numbers(v):return [num(x) for a in v for x in vec(a) if real(x)]
    def text(x):return "" if x is None else str(x)
    def require(ok,error="#VALUE!"):
        if not ok:raise CalcError(error)
    def length(s):
        require(len(s)<=32767)
        return s
    def day(value):
        serial=int(num(value))
        require(0<=serial<=2958465,"#NUM!")
        if serial==0:return date(1904,1,1) if epoch.year==1904 else date(1899,12,31)
        return from_excel(serial,epoch).date()
    def nth(n):return num(values[n]) if n<len(values) else Decimal(0)
    count=len(values)
    a=values[0] if count else None
    if op in ("PI","RAND","NOW","TODAY"):
        require(not count)
        if op=="PI":return num(math.pi)
        if op=="RAND":
            import random
            return num(random.random())
        return num(to_excel(datetime.now() if op=="NOW" else date.today(),epoch))
    if op in ("ISBLANK","ISTEXT","ISNUMBER","ISLOGICAL","ISNONTEXT"):
        require(count==1)
        return {"ISBLANK":a is None,"ISTEXT":isinstance(a,str),"ISNUMBER":real(a),
                "ISLOGICAL":isinstance(a,bool),"ISNONTEXT":not isinstance(a,str)}[op]
    if op in ("COUNTBLANK","SUMSQ","GEOMEAN"):
        require(count>0)
        if op=="COUNTBLANK":return sum(x in (None,"") for v in values for x in vec(v))
        ns=numbers(values)
        if op=="SUMSQ":return sum((n*n for n in ns),Decimal(0))
        require(ns and min(ns)>0,"#NUM!")
        return num(statistics.geometric_mean(ns))
    if op in ("AVERAGEIFS","MINIFS","MAXIFS"):
        require(count>=3 and count%2==1)
        col=vec(a)
        pairs=[(vec(values[i]),values[i+1]) for i in range(1,count,2)]
        require(all(len(c)==len(col) for c,_ in pairs))
        ns=[num(x) for j,x in enumerate(col) if real(x) and all(meets_criterion(c[j],f) for c,f in pairs)]
        if op=="AVERAGEIFS":
            require(ns,"#DIV/0!")
            return sum(ns)/len(ns)
        return (max if op=="MAXIFS" else min)(ns,default=Decimal(0))
    if op.startswith(("STDEV","VAR")):
        ns=numbers(values)
        population=op in ("STDEVP","STDEV.P","VARP","VAR.P")
        require(len(ns)>int(not population),"#DIV/0!")
        var=(statistics.pvariance if population else statistics.variance)(ns)
        return var.sqrt() if op.startswith("STDEV") else var
    if op in ("RANK","RANK.EQ"):
        require(count in (2,3))
        ns=sorted(numbers([values[1]]),reverse=not nth(2))
        require(num(a) in ns,"#N/A")
        return ns.index(num(a))+1
    if op in ("SMALL","LARGE","PERCENTILE","PERCENTILE.INC","QUARTILE","QUARTILE.INC"):
        require(count==2)
        ns=sorted(numbers([a]),reverse=op=="LARGE")
        k=nth(1)
        if op in ("SMALL","LARGE"):
            require(1<=k<=len(ns),"#NUM!")
            return ns[math.ceil(k)-1]
        if op.startswith("QUARTILE"):k=Decimal(int(k))/4
        require(ns and 0<=k<=1,"#NUM!")
        i=k*(len(ns)-1)
        return ns[int(i)]+(ns[math.ceil(i)]-ns[int(i)])*(i-int(i))
    if op in ("EXACT","FIND","SEARCH","REPLACE","SUBSTITUTE","REPT","PROPER","CLEAN","TEXTJOIN"):
        s=text(a)
        if op=="TEXTJOIN":
            require(count>=3)
            acc=[]
            size=0
            for v in values[2:]:
                for item in vec(v):
                    if values[1] and item in (None,""):continue
                    size+=len(text(item))+(len(s) if acc else 0)
                    require(size<=32767)
                    acc.append(text(item))
            return s.join(acc)
        if op=="EXACT":
            require(count==2)
            return s==text(values[1])
        if op in ("FIND","SEARCH"):
            require(count in (2,3))
            val=text(values[1])
            start=int(nth(2))-1 if count==3 else 0
            require(0<=start<=len(val))
            if op=="SEARCH":
                import re
                parts=[]
                i=0
                while i<len(s):
                    if s[i]=="~" and i+1<len(s):
                        i+=1
                        parts.append(re.escape(s[i]))
                    elif s[i]=="*":parts.append(".*")
                    elif s[i]=="?":parts.append(".")
                    else:parts.append(re.escape(s[i]))
                    i+=1
                require(len(parts)<1000 and parts.count(".*")<=2)
                hit=re.compile("".join(parts),re.I|re.S).search(val,start)
                require(hit)
                return hit.start()+1
            index=val.find(s,start)
            require(index>=0)
            return index+1
        if op=="REPLACE":
            require(count==4 and nth(1)>=1 and nth(2)>=0)
            i=int(nth(1))-1
            return length(s[:i]+text(values[3])+s[i+int(nth(2)):])
        if op=="SUBSTITUTE":
            require(count in (3,4))
            old,new=map(text,values[1:3])
            if not old:return s
            if count==3:
                require(len(s)+s.count(old)*(len(new)-len(old))<=32767)
                return s.replace(old,new)
            n=int(nth(3))
            require(n>0)
            if n>s.count(old):return s
            parts=s.split(old,n)
            return length(old.join(parts[:-1])+new+parts[-1])
        if op=="REPT":
            require(count==2 and nth(1)>=0 and nth(1)<=32767 and len(s)*int(nth(1))<=32767)
            return s*int(nth(1))
        require(count==1)
        return s.title() if op=="PROPER" else "".join(ch for ch in s if ord(ch)>=32)
    if op in ("DATE","TIME"):
        require(count==3)
        y,m,d=[int(num(v)) for v in values]
        if op=="TIME":
            n=y*3600+m*60+d
            require(n>=0 and max(y,m,d)<=32767,"#NUM!")
            return Decimal(n%86400)/86400
        require(0<=y<=9999,"#NUM!")
        y+=1900 if y<1900 else 0
        y+=(m-1)//12
        return num(to_excel(date(y,(m-1)%12+1,1)+timedelta(days=d-1),epoch))
    if op in ("DAY","MONTH","YEAR","HOUR","MINUTE","SECOND"):
        require(count==1)
        if op in ("DAY","MONTH","YEAR"):
            if epoch.year==1899 and int(num(a))==60:return {"DAY":29,"MONTH":2,"YEAR":1900}[op]
            return getattr(day(a),op.lower())
        seconds=round(num(a)*86400)%86400
        return {"HOUR":seconds//3600,"MINUTE":seconds//60%60,"SECOND":seconds%60}[op]
    if op in ("WEEKDAY","DAYS","EDATE","EOMONTH"):
        if op=="WEEKDAY":
            require(count in (1,2))
            kind=int(nth(1)) if count>1 else 1
            require(kind in (1,2,3) or 11<=kind<=17,"#NUM!")
            return (day(a).weekday()-({1:6,2:0,3:0}.get(kind,kind-11)))%7+int(kind!=3)
        require(count==2)
        if op=="DAYS":return int(num(a))-int(nth(1))
        dt=day(a)
        year,month=divmod(dt.year*12+dt.month-1+int(nth(1)),12)
        last=calendar.monthrange(year,month+1)[1]
        return num(to_excel(date(year,month+1,last if op=="EOMONTH" else min(dt.day,last)),epoch))
    if op in ("WORKDAY","NETWORKDAYS"):
        require(count in (2,3))
        holidays={day(i) for i in vec(values[2]) if i is not None} if count==3 else set()
        start=day(a)
        if op=="NETWORKDAYS":
            end=day(values[1])
            left,right=sorted([start,end])
            weeks,extra=divmod((right-left).days+1,7)
            n=5*weeks+sum((left.weekday()+i)%7<5 for i in range(extra))
            n-=sum(left<=h<=right and h.weekday()<5 for h in holidays)
            return n if start<=end else -n
        days=int(nth(1))
        require(abs(days)<=100000,"#NUM!")
        step=1 if days>=0 else -1
        while days:
            start+=timedelta(days=step)
            if start.weekday()<5 and start not in holidays:days-=step
        return num(to_excel(start,epoch))
    if op=="NPV":
        require(count>1 and num(a)>-1,"#NUM!")
        discount=1+num(a)
        result=Decimal(0)
        for amt in reversed(numbers(values[1:])):result=(amt+result)/discount
        return result
    if op in ("PV","FV","PMT"):
        require(3<=count<=5)
        rate,period,x,y,when=[nth(i) for i in range(5)]
        require(when in (0,1) and abs(period)<=10000 and rate>-1,"#NUM!")
        factor=(1+rate)**period
        annuity=(1+rate*when)*((factor-1)/rate if rate else period)
        if op=="PMT":
            require(annuity,"#DIV/0!")
            return -(x*factor+y)/annuity
        return -(y+x*annuity)/factor if op=="PV" else -(y*factor+x*annuity)
    require(count==1 or (op in ("POWER","LOG") and count==2))
    n=num(a)
    if op=="POWER":
        require(count==2 and abs(nth(1))<=1000,"#NUM!")
        return n**nth(1)
    if op=="LOG":
        base=nth(1) if count==2 else 10
        require(n>0 and base>0 and base!=1,"#NUM!")
        return num(math.log(n,base))
    if op=="SIGN":return int(n>0)-int(n<0)
    if op=="INT":return math.floor(n)
    try:return num(getattr(math,{"LN":"log"}.get(op,op.lower()))(n))
    except (ValueError,OverflowError):raise CalcError("#NUM!")
